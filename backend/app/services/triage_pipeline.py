from __future__ import annotations

import hashlib
import json
import time
import uuid
from datetime import datetime, timezone


from fastapi import HTTPException

from app.db.database import Store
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


def _next_token_id(db: Store) -> str:
    number = db.state("tokens").get("last", 100) + 1
    db.set_state("tokens", {"last": number})
    return f"OPD-{number}"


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
    db: Store,
    req: TriageIntakeRequest,
    *,
    idempotency_key: str | None = None,
    existing_visit: Visit | None = None,
    actor_user_id: str | None = None,
    arrival_at_override: datetime | None = None,
) -> TriageDecisionResponse:
    t0 = time.perf_counter()
    idem = idempotency_key or str(uuid.uuid4())

    visit_key = hashlib.sha256(idem.encode("utf-8")).hexdigest()
    if existing_visit is None:
        prev_visit = db.get(Visit, visit_key)
        if prev_visit:
            original = next(iv for iv in prev_visit.intake_versions if iv.version_no == 1)
            return reconstruct_decision_response(prev_visit, original, original.decision)
    else:
        queue = existing_visit.queue_entry
        if not queue or queue.status not in {"waiting", "needs_reassessment"}:
            raise HTTPException(409, "Only waiting visits can be re-measured")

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
        db.create(patient)

        visit = Visit(
            id=visit_key,
            patient_id=patient.id,
            token_id=_next_token_id(db),
            arrival_at=arrival_at_override or datetime.now(timezone.utc),
            idempotency_key=idem,
            status="needs_reassessment" if arbiter.is_abstained else "waiting",
        )
        db.create(visit)
        version_no = 1
    else:
        visit = existing_visit
        max_ver = max((iv.version_no for iv in visit.intake_versions), default=0)
        version_no = max_ver + 1
        visit.status = "needs_reassessment" if arbiter.is_abstained else "waiting"
        db.save(visit)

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
    db.create(intake)

    explanation_payload = {
        "signals": [s.model_dump() for s in model_pred.signals],
        "checked_and_not_present": checked_not_present,
        "language_info": lang_info,
        "red_flags": [flag.model_dump() for flag in red_flags],
        "fired_rules": [rule.model_dump() for rule in fired_rules],
        "abstention_reasons": arbiter.abstention_reasons,
        "queue_status": visit.status,
    }
    feature_snapshot = {
        "age_years": req.age_years,
        "sex": req.sex,
        "vitals": norm_vitals,
        "flag_codes": sorted(flag_codes),
        "level_probs": model_pred.level_probs,
    }

    decision = TriageDecision(
        id=intake.id,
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
    db.create(decision)

    for rf in red_flags:
        db.create(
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
        db.create(
            RuleFiring(
                decision_id=decision.id,
                rule_code=fr.rule_id,
                rule_name=fr.name,
                min_level=fr.min_level,
                evidence_json=json.dumps(fr.evidence),
            )
        )

    if arbiter.is_abstained:
        db.create(
            Abstention(
                id=decision.id,
                decision_id=decision.id,
                reasons_json=json.dumps(arbiter.abstention_reasons),
            )
        )

    queue_status = "needs_reassessment" if arbiter.is_abstained else "waiting"
    if existing_visit is None:
        q_entry = QueueEntry(
            id=visit.id,
            visit_id=visit.id,
            decision_id=decision.id,
            clinical_level=arbiter.final_level,
            effective_priority=arbiter.final_level,
            ageing_promoted=False,
            status=queue_status,
            enqueued_at=arrival_at_override or datetime.now(timezone.utc),
        )
        db.create(q_entry)
        db.create(
            QueueEvent(
                queue_entry_id=q_entry.id,
                event_type="enqueued",
                payload_json=json.dumps({"level": arbiter.final_level, "status": queue_status}),
            )
        )
    else:
        q_entry = queue
        previous_abstention = db.get(Abstention, q_entry.decision_id)
        if previous_abstention and previous_abstention.resolved_at is None:
            previous_abstention.resolved_at = datetime.now(timezone.utc)
            previous_abstention.resolution = "re_measured"
            previous_abstention.resolved_by = req.actor_name
            db.save(previous_abstention)
        q_entry.decision_id = decision.id
        q_entry.clinical_level = arbiter.final_level
        q_entry.effective_priority = arbiter.final_level
        q_entry.status = queue_status
        q_entry.ageing_promoted = False
        db.save(q_entry)
        db.create(
            QueueEvent(
                queue_entry_id=q_entry.id,
                event_type="level_changed",
                payload_json=json.dumps({"level": arbiter.final_level, "status": queue_status, "reason": "re_measure"}),
            )
        )

    record_audit_event(
        db,
        actor_name=req.actor_name,
        actor_user_id=actor_user_id,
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
    visit: Visit,
    intake: IntakeVersion,
    decision: TriageDecision,
) -> TriageDecisionResponse:
    dq = DataQualityReport.model_validate_json(intake.vital_flags_json)
    expl = json.loads(decision.explanation_json)
    signals = [ModelSignalOut(**s) for s in expl.get("signals", [])]
    checked_not_present = expl.get("checked_and_not_present", [])
    lang_info = expl.get("language_info", {})

    red_flags = [RedFlagHitOut(**flag) for flag in expl["red_flags"]]
    fired_rules = [RuleFiringOut(**rule) for rule in expl["fired_rules"]]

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
        abstention_reasons=expl["abstention_reasons"],
        queue_status=expl["queue_status"],
    )
