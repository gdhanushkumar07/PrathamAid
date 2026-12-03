from __future__ import annotations

import json
import time
import uuid
from datetime import datetime, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db.models import (
    Abstention,
    IntakeVersion,
    Patient,
    QueueEntry,
    QueueEvent,
    RedFlagHit,
    RuleFiring,
    TriageDecision,
    Visit,
)
from app.domain.arbiter.arbiter import ABSTENTION_BANNER_TEXT, arbitrate_decision
from app.domain.model.predictor import PRIORITY_LABELS, run_model_inference
from app.domain.queue.manager import broadcaster
from app.domain.redflags.detector import detect_red_flags
from app.domain.rules.engine import evaluate_safety_rules
from app.domain.text.normalizer import normalize_complaint
from app.domain.validation.validator import validate_intake_vitals
from app.schemas.triage import (
    DataQualityReport,
    ModelSignalOut,
    RedFlagHitOut,
    RuleFiringOut,
    TriageDecisionResponse,
    TriageIntakeRequest,
)
from app.services.audit import record_audit_event


def _age_band(age_years: float) -> str:
    if age_years < 1:
        return "infant"
    if age_years < 12:
        return "child"
    if age_years >= 60:
        return "elderly"
    return "adult"


def _next_token_id(db: Session) -> str:
    count = db.scalar(select(func.count(Visit.id))) or 0
    return f"OPD-{101 + count}"


def _build_response(
    *,
    visit: Visit,
    intake: IntakeVersion,
    decision: TriageDecision,
    data_quality: DataQualityReport,
    red_flags: list[RedFlagHitOut],
    checked_not_present: list[str],
    fired_rules: list[RuleFiringOut],
    signals: list[ModelSignalOut],
    lang_info: dict,
    abstention_reasons: list[str],
    queue_status: str,
) -> TriageDecisionResponse:
    return TriageDecisionResponse(
        visit_id=visit.id,
        token_id=visit.token_id,
        decision_id=decision.id,
        intake_version_id=intake.id,
        version_no=intake.version_no,
        created_at=decision.created_at,
        final_level=decision.final_level,
        priority_label=PRIORITY_LABELS.get(decision.final_level, "Urgent"),
        recommended_department=decision.department_primary,
        secondary_department=decision.department_secondary,
        emergency_probability=decision.emergency_prob,
        confidence_band=decision.confidence_band,  # type: ignore[arg-type]
        model_level=decision.model_level,
        rule_min_level=decision.rule_min_level,
        degraded_mode=decision.degraded_mode,
        is_abstained=decision.is_abstained,
        abstention_banner=ABSTENTION_BANNER_TEXT if decision.is_abstained else None,
        abstention_reasons=abstention_reasons,
        data_quality=data_quality,
        red_flags=red_flags,
        checked_and_not_present=checked_not_present,
        fired_rules=fired_rules,
        model_signals=signals,
        language_info=lang_info,
        model_version=decision.model_version,
        rule_set_version=decision.rule_set_version,
        lexicon_version=decision.lexicon_version,
        latency_ms=decision.latency_ms,
        queue_status=queue_status,  # type: ignore[arg-type]
        is_demo_model=decision.is_demo_model,
    )


def execute_triage_pipeline(
    db: Session,
    req: TriageIntakeRequest,
    *,
    idempotency_key: str | None = None,
    existing_visit: Visit | None = None,
    arrival_at_override: datetime | None = None,
) -> TriageDecisionResponse:
    t0 = time.perf_counter()
    idem = idempotency_key or str(uuid.uuid4())

    # Idempotency check for new visits
    if existing_visit is None and idempotency_key:
        prev_visit = db.scalar(select(Visit).where(Visit.idempotency_key == idempotency_key))
        if prev_visit and prev_visit.intake_versions:
            latest_intake = sorted(prev_visit.intake_versions, key=lambda x: x.version_no)[-1]
            if latest_intake.decision:
                return reconstruct_decision_response(db, prev_visit, latest_intake, latest_intake.decision)

    # 1. Data quality validation
    data_quality, norm_vitals = validate_intake_vitals(req)

    # 2. Text normalization
    norm_text, lang_info = normalize_complaint(req.chief_complaint)

    # 3. Red-flag detection
    red_flags, checked_not_present, lexicon_version = detect_red_flags(norm_text)
    flag_codes = {rf.flag_code for rf in red_flags}

    # 4. Independent safety rule engine
    fired_rules, rule_min_level, rule_dept, rule_version = evaluate_safety_rules(
        age_years=req.age_years,
        vitals=norm_vitals,
        flag_codes=flag_codes,
    )

    # 5. ML model inference
    model_pred = run_model_inference(
        age_years=req.age_years,
        sex=req.sex,
        vitals=norm_vitals,
        normalized_complaint=norm_text,
        known_conditions=req.known_conditions,
        medications=req.medications,
        red_flags=red_flags,
        simulate_model_down=req.simulate_model_down,
    )

    # 6. Safety arbiter
    arbiter = arbitrate_decision(
        data_quality=data_quality,
        red_flags=red_flags,
        fired_rules=fired_rules,
        rule_min_level=rule_min_level,
        rule_department=rule_dept,
        model_pred=model_pred,
    )

    latency_ms = max(1, int((time.perf_counter() - t0) * 1000))

    # 7. Persist in transaction
    if existing_visit is None:
        patient = Patient(sex=req.sex)
        db.add(patient)
        db.flush()

        visit = Visit(
            patient_id=patient.id,
            token_id=_next_token_id(db),
            arrival_at=arrival_at_override or datetime.now(timezone.utc),
            idempotency_key=idem,
            status="needs_reassessment" if arbiter.is_abstained else "waiting",
        )
        db.add(visit)
        db.flush()
        version_no = 1
    else:
        visit = existing_visit
        max_ver = max((iv.version_no for iv in visit.intake_versions), default=0)
        version_no = max_ver + 1
        visit.status = "needs_reassessment" if arbiter.is_abstained else "waiting"

    intake = IntakeVersion(
        visit_id=visit.id,
        version_no=version_no,
        age_years=req.age_years,
        age_band=_age_band(req.age_years),
        sbp=norm_vitals["sbp"],
        dbp=norm_vitals["dbp"],
        pulse=norm_vitals["pulse"],
        temp_c=norm_vitals["temp_c"],
        spo2=norm_vitals["spo2"],
        vital_flags_json=data_quality.model_dump_json(),
        complaint_raw=req.chief_complaint,
        complaint_normalised=norm_text,
        known_conditions_json=json.dumps(req.known_conditions),
        medications_json=json.dumps(req.medications),
        entered_by=req.actor_name,
    )
    db.add(intake)
    db.flush()

    explanation_payload = {
        "signals": [s.model_dump() for s in model_pred.signals],
        "checked_and_not_present": checked_not_present,
        "language_info": lang_info,
    }
    feature_snapshot = {
        "age_years": req.age_years,
        "sex": req.sex,
        "vitals": norm_vitals,
        "flag_codes": sorted(flag_codes),
        "level_probs": model_pred.level_probs,
    }

    decision = TriageDecision(
        intake_version_id=intake.id,
        model_version=model_pred.model_version,
        rule_set_version=rule_version,
        lexicon_version=lexicon_version,
        model_level=model_pred.predicted_level,
        rule_min_level=rule_min_level,
        final_level=arbiter.final_level,
        department_primary=arbiter.recommended_department,
        department_secondary=arbiter.secondary_department,
        emergency_prob=model_pred.emergency_probability,
        confidence_band=arbiter.confidence_band,
        is_abstained=arbiter.is_abstained,
        data_quality=data_quality.badge,
        explanation_json=json.dumps(explanation_payload),
        feature_snapshot_json=json.dumps(feature_snapshot),
        latency_ms=latency_ms,
        degraded_mode=arbiter.degraded_mode,
        is_demo_model=model_pred.is_demo_model,
    )
    db.add(decision)
    db.flush()

    for rf in red_flags:
        db.add(
            RedFlagHit(
                decision_id=decision.id,
                flag_code=rf.flag_code,
                label=rf.label,
                origin=rf.origin,
                matched_text=rf.matched_text,
                score=rf.score,
            )
        )

    for fr in fired_rules:
        db.add(
            RuleFiring(
                decision_id=decision.id,
                rule_code=fr.rule_id,
                rule_name=fr.name,
                min_level=fr.min_level,
                evidence_json=json.dumps(fr.evidence),
            )
        )

    if arbiter.is_abstained:
        db.add(
            Abstention(
                decision_id=decision.id,
                reasons_json=json.dumps(arbiter.abstention_reasons),
            )
        )

    queue_status = "needs_reassessment" if arbiter.is_abstained else "waiting"
    if visit.queue_entry is None:
        q_entry = QueueEntry(
            visit_id=visit.id,
            decision_id=decision.id,
            clinical_level=arbiter.final_level,
            effective_priority=arbiter.final_level,
            ageing_promoted=False,
            status=queue_status,
            enqueued_at=arrival_at_override or datetime.now(timezone.utc),
        )
        db.add(q_entry)
        db.flush()
        db.add(
            QueueEvent(
                queue_entry_id=q_entry.id,
                event_type="enqueued",
                payload_json=json.dumps({"level": arbiter.final_level, "status": queue_status}),
            )
        )
    else:
        q_entry = visit.queue_entry
        q_entry.decision_id = decision.id
        q_entry.clinical_level = arbiter.final_level
        q_entry.effective_priority = arbiter.final_level
        q_entry.status = queue_status
        db.add(
            QueueEvent(
                queue_entry_id=q_entry.id,
                event_type="level_changed",
                payload_json=json.dumps({"level": arbiter.final_level, "status": queue_status, "reason": "re_measure"}),
            )
        )

    record_audit_event(
        db,
        actor_name=req.actor_name,
        actor_role=req.actor_role,
        event_type="triage_decision" if version_no == 1 else "re_measure_decision",
        entity_type="visit",
        entity_id=visit.id,
        token_id=visit.token_id,
        payload={
            "decision_id": decision.id,
            "version_no": version_no,
            "final_level": arbiter.final_level,
            "rule_min_level": rule_min_level,
            "model_level": model_pred.predicted_level,
            "is_abstained": arbiter.is_abstained,
            "abstention_reasons": arbiter.abstention_reasons,
            "fired_rules": [r.rule_id for r in fired_rules],
            "red_flags": [rf.flag_code for rf in red_flags],
            "model_version": model_pred.model_version,
            "rule_set_version": rule_version,
        },
    )

    db.commit()
    db.refresh(visit)
    db.refresh(intake)
    db.refresh(decision)

    broadcaster.publish("queue_updated", {"token_id": visit.token_id, "level": decision.final_level, "status": queue_status})

    return _build_response(
        visit=visit,
        intake=intake,
        decision=decision,
        data_quality=data_quality,
        red_flags=red_flags,
        checked_not_present=checked_not_present,
        fired_rules=fired_rules,
        signals=model_pred.signals,
        lang_info=lang_info,
        abstention_reasons=arbiter.abstention_reasons,
        queue_status=queue_status,
    )


def reconstruct_decision_response(
    db: Session,
    visit: Visit,
    intake: IntakeVersion,
    decision: TriageDecision,
) -> TriageDecisionResponse:
    dq = DataQualityReport.model_validate_json(intake.vital_flags_json)
    expl = json.loads(decision.explanation_json)
    signals = [ModelSignalOut(**s) for s in expl.get("signals", [])]
    checked_not_present = expl.get("checked_and_not_present", [])
    lang_info = expl.get("language_info", {})

    red_flags = [
        RedFlagHitOut(
            flag_code=rf.flag_code,
            label=rf.label,
            origin=rf.origin,  # type: ignore[arg-type]
            matched_text=rf.matched_text,
            score=rf.score,
        )
        for rf in decision.red_flag_hits
    ]
    fired_rules = [
        RuleFiringOut(
            rule_id=fr.rule_code,
            name=fr.rule_name,
            trigger_description="",
            min_level=fr.min_level,
            source_citation="PRD Section 5.3 (Provisional)",
            verified=False,
            evidence=json.loads(fr.evidence_json),
        )
        for fr in decision.rule_firings
    ]
    abst_reasons = json.loads(decision.abstention.reasons_json) if decision.abstention else []
    q_status = visit.queue_entry.status if visit.queue_entry else "waiting"

    return _build_response(
        visit=visit,
        intake=intake,
        decision=decision,
        data_quality=dq,
        red_flags=red_flags,
        checked_not_present=checked_not_present,
        fired_rules=fired_rules,
        signals=signals,
        lang_info=lang_info,
        abstention_reasons=abst_reasons,
        queue_status=q_status,
    )
