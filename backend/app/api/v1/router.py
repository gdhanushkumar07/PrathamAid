from __future__ import annotations

import csv
import io
import json
import threading
from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, Depends, Header, HTTPException, Query
from fastapi.responses import StreamingResponse
from sqlalchemy import desc, select, update
from sqlalchemy.orm import Session

from app.api.v1.auth import auth_router
from app.core.config import settings
from app.core.security import AuthenticatedUser, require_roles
from app.db.database import get_db
from app.db.models import (
    Abstention,
    AuditEvent,
    IntakeVersion,
    Override,
    QueueEntry,
    QueueEvent,
    RuleFiring,
    TriageDecision,
    Visit,
)
from app.domain.model.predictor import PRIORITY_LABELS
from app.domain.queue.manager import apply_queue_ageing, broadcaster, is_overdue_safety
from app.domain.rules.engine import load_validated_rules
from app.schemas.triage import (
    CallNextRequest,
    ConsultationActionRequest,
    OverrideRequest,
    OverrideResponse,
    QueueEntryOut,
    RedFlagHitOut,
    RuleFiringOut,
    TriageDecisionResponse,
    TriageIntakeRequest,
)
from app.services.audit import record_audit_event
from app.services.simulation import SIMULATION_STORE, run_queue_simulation
from app.services.triage_pipeline import execute_triage_pipeline, reconstruct_decision_response

router = APIRouter()
router.include_router(auth_router)


@router.post("/triage", response_model=TriageDecisionResponse)
def submit_triage(
    req: TriageIntakeRequest,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
    user: AuthenticatedUser = Depends(require_roles("nurse", "admin")),
    db: Session = Depends(get_db),
):
    req.actor_name = user.display_name
    req.actor_role = user.role  # type: ignore[assignment]
    return execute_triage_pipeline(db, req, idempotency_key=idempotency_key)


@router.post("/visits/{visit_id}/re-measure", response_model=TriageDecisionResponse)
def remeasure_visit(
    visit_id: str,
    req: TriageIntakeRequest,
    user: AuthenticatedUser = Depends(require_roles("nurse", "admin")),
    db: Session = Depends(get_db),
):
    visit = db.get(Visit, visit_id)
    if not visit:
        raise HTTPException(status_code=404, detail={"code": "VISIT_NOT_FOUND", "message": "Visit not found"})
    req.actor_name = user.display_name
    req.actor_role = user.role  # type: ignore[assignment]
    return execute_triage_pipeline(db, req, existing_visit=visit)


@router.post("/decisions/{decision_id}/override", response_model=OverrideResponse)
def override_decision(
    decision_id: str,
    req: OverrideRequest,
    user: AuthenticatedUser = Depends(require_roles("nurse", "admin")),
    db: Session = Depends(get_db),
):
    req.actor_name = user.display_name
    req.actor_role = user.role  # type: ignore[assignment]
    decision = db.get(TriageDecision, decision_id)
    if not decision:
        raise HTTPException(status_code=404, detail={"code": "DECISION_NOT_FOUND", "message": "Decision not found"})

    from_level = decision.final_level
    to_level = req.new_level
    if from_level == to_level:
        raise HTTPException(status_code=400, detail={"code": "NO_CHANGE", "message": "New level must differ from current level"})

    direction = "raise" if to_level < from_level else "lower"
    if direction == "lower" and (not req.reason_text or not req.reason_text.strip()):
        raise HTTPException(
            status_code=422,
            detail={"code": "REASON_REQUIRED", "message": "Lowering triage urgency requires a mandatory explanation."},
        )

    overridden_below_rule = decision.rule_min_level is not None and to_level > decision.rule_min_level
    needs_review = direction == "lower" or overridden_below_rule

    ov = Override(
        decision_id=decision.id,
        from_level=from_level,
        to_level=to_level,
        direction=direction,
        reason_code=req.reason_code or ("clinical_judgement" if direction == "lower" else None),
        reason_text=req.reason_text,
        overridden_below_rule=overridden_below_rule,
        actor_name=req.actor_name,
        actor_role=req.actor_role,
        needs_review=needs_review,
    )
    db.add(ov)
    db.flush()

    decision.final_level = to_level
    if decision.is_abstained and decision.abstention:
        decision.is_abstained = False
        decision.abstention.resolved_at = datetime.now(timezone.utc)
        decision.abstention.resolution = "overridden"
        decision.abstention.resolved_by = req.actor_name

    visit = decision.intake_version.visit
    q_entry = visit.queue_entry
    if q_entry:
        q_entry.clinical_level = to_level
        q_entry.effective_priority = to_level
        if q_entry.status == "needs_reassessment":
            q_entry.status = "waiting"
        visit.status = q_entry.status
        db.add(
            QueueEvent(
                queue_entry_id=q_entry.id,
                event_type="level_changed",
                payload_json=json.dumps({"from": from_level, "to": to_level, "direction": direction}),
            )
        )

    record_audit_event(
        db,
        actor_name=req.actor_name,
        actor_role=req.actor_role,
        event_type="triage_override",
        entity_type="decision",
        entity_id=decision.id,
        token_id=visit.token_id,
        payload={
            "from_level": from_level,
            "to_level": to_level,
            "direction": direction,
            "reason_code": ov.reason_code,
            "reason_text": ov.reason_text,
            "overridden_below_rule": overridden_below_rule,
        },
    )

    db.commit()
    broadcaster.publish("queue_updated", {"token_id": visit.token_id, "level": to_level, "status": q_entry.status if q_entry else "waiting"})

    return OverrideResponse(
        override_id=ov.id,
        decision_id=decision.id,
        visit_id=visit.id,
        from_level=from_level,
        to_level=to_level,
        direction=direction,  # type: ignore[arg-type]
        overridden_below_rule=overridden_below_rule,
        needs_review=needs_review,
        queue_status=(q_entry.status if q_entry else "waiting"),  # type: ignore[arg-type]
        message="Urgency override recorded and queue updated.",
    )


def _to_queue_entry_out(q: QueueEntry, now: datetime) -> QueueEntryOut:
    visit = q.visit
    latest_intake = sorted(visit.intake_versions, key=lambda x: x.version_no)[-1]
    decision = latest_intake.decision
    assert decision is not None
    enq = q.enqueued_at if q.enqueued_at.tzinfo else q.enqueued_at.replace(tzinfo=timezone.utc)
    wait_mins = max(0.0, round((now - enq).total_seconds() / 60.0, 1))

    return QueueEntryOut(
        queue_entry_id=q.id,
        visit_id=visit.id,
        decision_id=decision.id,
        token_id=visit.token_id,
        age_years=latest_intake.age_years,
        sex=visit.patient.sex,  # type: ignore[arg-type]
        clinical_level=q.clinical_level,
        effective_priority=q.effective_priority,
        priority_label=PRIORITY_LABELS.get(q.clinical_level, "Urgent"),
        chief_complaint=latest_intake.complaint_raw,
        recommended_department=decision.department_primary,
        arrival_at=visit.arrival_at,
        enqueued_at=q.enqueued_at,
        waiting_minutes=wait_mins,
        overdue_safety=q.status in ("waiting", "needs_reassessment") and is_overdue_safety(q.clinical_level, wait_mins),
        ageing_promoted=q.ageing_promoted,
        is_abstained=decision.is_abstained,
        red_flags=[
            RedFlagHitOut(
                flag_code=rf.flag_code,
                label=rf.label,
                origin=rf.origin,  # type: ignore[arg-type]
                matched_text=rf.matched_text,
                score=rf.score,
            )
            for rf in decision.red_flag_hits
        ],
        fired_rules=[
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
        ],
        data_quality_badge=decision.data_quality,  # type: ignore[arg-type]
        queue_status=q.status,  # type: ignore[arg-type]
        assigned_doctor=q.claimed_by,
        claimed_at=q.claimed_at,
    )


@router.get("/queue")
def get_queue(
    include_done: bool = False,
    _: AuthenticatedUser = Depends(require_roles("nurse", "doctor", "admin", "supervisor")),
    db: Session = Depends(get_db),
):
    apply_queue_ageing(db)
    stmt = select(QueueEntry)
    if not include_done:
        stmt = stmt.where(QueueEntry.status != "done")
    stmt = stmt.order_by(QueueEntry.effective_priority.asc(), QueueEntry.enqueued_at.asc())
    entries = db.scalars(stmt).all()
    now = datetime.now(timezone.utc)
    items = [_to_queue_entry_out(e, now) for e in entries]

    waiting_items = [i for i in items if i.queue_status in ("waiting", "needs_reassessment")]
    health = {
        "total_waiting": len(waiting_items),
        "in_consultation": sum(1 for i in items if i.queue_status == "in_consultation"),
        "needs_reassessment": sum(1 for i in items if i.queue_status == "needs_reassessment"),
        "overdue_count": sum(1 for i in waiting_items if i.overdue_safety),
        "by_level": {str(lvl): sum(1 for i in waiting_items if i.clinical_level == lvl) for lvl in range(1, 6)},
        "oldest_wait_minutes": max((i.waiting_minutes for i in waiting_items), default=0.0),
    }
    return {"health": health, "items": items}


_CALL_NEXT_LOCK = threading.Lock()


@router.post("/queue/call-next")
def call_next_patient(
    req: CallNextRequest,
    user: AuthenticatedUser = Depends(require_roles("doctor", "admin")),
    db: Session = Depends(get_db),
):
    req.doctor_name = user.display_name
    with _CALL_NEXT_LOCK:
        apply_queue_ageing(db)
        stmt = (
            select(QueueEntry)
            .where(QueueEntry.status == "waiting")
            .order_by(QueueEntry.effective_priority.asc(), QueueEntry.enqueued_at.asc())
        )
        if db.bind and db.bind.dialect.name == "postgresql":
            stmt = stmt.with_for_update(skip_locked=True)

        candidates = db.scalars(stmt).all()
        target: QueueEntry | None = None
        for c in candidates:
            if req.department_filter and req.department_filter != "All":
                latest_intake = sorted(c.visit.intake_versions, key=lambda x: x.version_no)[-1]
                if latest_intake.decision and latest_intake.decision.department_primary != req.department_filter:
                    continue
            target = c
            break

        if target is None:
            raise HTTPException(status_code=404, detail={"code": "QUEUE_EMPTY", "message": "No eligible waiting patients in queue."})

        now = datetime.now(timezone.utc)
        res = db.execute(
            update(QueueEntry)
            .where(QueueEntry.id == target.id, QueueEntry.status == "waiting")
            .values(status="in_consultation", claimed_by=req.doctor_name, claimed_at=now)
        )
        if res.rowcount != 1:
            db.rollback()
            raise HTTPException(status_code=409, detail={"code": "CLAIM_CONFLICT", "message": "Patient was just claimed by another doctor. Retry."})

        target.visit.status = "in_consultation"
        db.add(
            QueueEvent(
                queue_entry_id=target.id,
                event_type="claimed",
                payload_json=json.dumps({"doctor": req.doctor_name}),
            )
        )
        record_audit_event(
            db,
            actor_name=req.doctor_name,
            actor_role="doctor",
            event_type="queue_call_next",
            entity_type="visit",
            entity_id=target.visit_id,
            token_id=target.visit.token_id,
            payload={"doctor": req.doctor_name, "clinical_level": target.clinical_level},
        )
        db.commit()
        db.refresh(target)
        broadcaster.publish("queue_updated", {"token_id": target.visit.token_id, "status": "in_consultation", "doctor": req.doctor_name})
        return _to_queue_entry_out(target, datetime.now(timezone.utc))


@router.post("/visits/{visit_id}/start")
def start_consultation(
    visit_id: str,
    req: ConsultationActionRequest,
    user: AuthenticatedUser = Depends(require_roles("doctor", "admin")),
    db: Session = Depends(get_db),
):
    req.doctor_name = user.display_name
    visit = db.get(Visit, visit_id)
    if not visit or not visit.queue_entry:
        raise HTTPException(status_code=404, detail={"code": "VISIT_NOT_FOUND", "message": "Visit not found"})
    q = visit.queue_entry
    if q.status == "in_consultation" and q.claimed_by != req.doctor_name:
        raise HTTPException(status_code=409, detail={"code": "ALREADY_CLAIMED", "message": f"Already claimed by {q.claimed_by}"})
    if q.status == "needs_reassessment":
        raise HTTPException(status_code=409, detail={"code": "NEEDS_REASSESSMENT", "message": "Patient requires nurse reassessment before consultation."})

    q.status = "in_consultation"
    q.claimed_by = req.doctor_name
    q.claimed_at = datetime.now(timezone.utc)
    visit.status = "in_consultation"
    db.add(QueueEvent(queue_entry_id=q.id, event_type="claimed", payload_json=json.dumps({"doctor": req.doctor_name})))
    record_audit_event(
        db,
        actor_name=req.doctor_name,
        actor_role="doctor",
        event_type="consultation_started",
        entity_type="visit",
        entity_id=visit.id,
        token_id=visit.token_id,
        payload={"doctor": req.doctor_name},
    )
    db.commit()
    broadcaster.publish("queue_updated", {"token_id": visit.token_id, "status": "in_consultation"})
    return _to_queue_entry_out(q, datetime.now(timezone.utc))


@router.post("/visits/{visit_id}/complete")
def complete_consultation(
    visit_id: str,
    req: ConsultationActionRequest,
    user: AuthenticatedUser = Depends(require_roles("doctor", "admin")),
    db: Session = Depends(get_db),
):
    req.doctor_name = user.display_name
    visit = db.get(Visit, visit_id)
    if not visit or not visit.queue_entry:
        raise HTTPException(status_code=404, detail={"code": "VISIT_NOT_FOUND", "message": "Visit not found"})
    q = visit.queue_entry
    q.status = "done"
    visit.status = "completed"
    visit.completed_at = datetime.now(timezone.utc)
    db.add(QueueEvent(queue_entry_id=q.id, event_type="completed", payload_json=json.dumps({"doctor": req.doctor_name, "notes": req.notes})))
    record_audit_event(
        db,
        actor_name=req.doctor_name,
        actor_role="doctor",
        event_type="consultation_completed",
        entity_type="visit",
        entity_id=visit.id,
        token_id=visit.token_id,
        payload={"doctor": req.doctor_name, "notes": req.notes},
    )
    db.commit()
    broadcaster.publish("queue_updated", {"token_id": visit.token_id, "status": "done"})
    return {"status": "completed", "visit_id": visit.id, "token_id": visit.token_id}


@router.get("/stream/queue")
async def stream_queue():
    async def event_generator():
        q = broadcaster.subscribe()
        try:
            yield f"data: {json.dumps({'event': 'connected'})}\n\n"
            while True:
                msg = await q.get()
                yield f"data: {msg}\n\n"
        finally:
            broadcaster.unsubscribe(q)

    return StreamingResponse(event_generator(), media_type="text/event-stream")


@router.get("/patients")
def list_patients(
    search: str = Query(default=""),
    level: int | None = Query(default=None),
    _: AuthenticatedUser = Depends(require_roles("nurse", "doctor", "admin", "supervisor")),
    db: Session = Depends(get_db),
):
    visits = db.scalars(select(Visit).order_by(desc(Visit.arrival_at))).all()
    rows: list[dict[str, Any]] = []
    q_search = search.strip().lower()
    for v in visits:
        if not v.intake_versions:
            continue
        latest = sorted(v.intake_versions, key=lambda x: x.version_no)[-1]
        dec = latest.decision
        if not dec:
            continue
        if level is not None and dec.final_level != level:
            continue
        if q_search and q_search not in v.token_id.lower() and q_search not in latest.complaint_raw.lower() and q_search not in dec.department_primary.lower():
            continue
        rows.append(
            {
                "visit_id": v.id,
                "token_id": v.token_id,
                "age_years": latest.age_years,
                "sex": v.patient.sex,
                "final_level": dec.final_level,
                "priority_label": PRIORITY_LABELS.get(dec.final_level, "Urgent"),
                "department": dec.department_primary,
                "chief_complaint": latest.complaint_raw,
                "status": v.status,
                "data_quality": dec.data_quality,
                "is_abstained": dec.is_abstained,
                "emergency_probability": dec.emergency_prob,
                "arrival_at": v.arrival_at,
                "version_count": len(v.intake_versions),
            }
        )
    return {"items": rows}


@router.get("/patients/{visit_id}")
def get_patient_detail(
    visit_id: str,
    _: AuthenticatedUser = Depends(require_roles("nurse", "doctor", "admin", "supervisor")),
    db: Session = Depends(get_db),
):
    visit = db.get(Visit, visit_id)
    if not visit:
        raise HTTPException(status_code=404, detail={"code": "VISIT_NOT_FOUND", "message": "Visit not found"})
    intakes = sorted(visit.intake_versions, key=lambda x: x.version_no)
    latest = intakes[-1]
    assert latest.decision is not None
    decision_card = reconstruct_decision_response(db, visit, latest, latest.decision)
    audits = db.scalars(select(AuditEvent).where(AuditEvent.token_id == visit.token_id).order_by(AuditEvent.at.asc())).all()
    return {
        "visit_id": visit.id,
        "token_id": visit.token_id,
        "arrival_at": visit.arrival_at,
        "status": visit.status,
        "decision": decision_card,
        "intake_versions": [
            {
                "version_no": iv.version_no,
                "created_at": iv.created_at,
                "age_years": iv.age_years,
                "sbp": iv.sbp,
                "dbp": iv.dbp,
                "pulse": iv.pulse,
                "temp_c": iv.temp_c,
                "spo2": iv.spo2,
                "complaint_raw": iv.complaint_raw,
                "entered_by": iv.entered_by,
            }
            for iv in intakes
        ],
        "audit_trail": [
            {
                "id": a.id,
                "at": a.at,
                "actor_name": a.actor_name,
                "actor_role": a.actor_role,
                "event_type": a.event_type,
                "payload": json.loads(a.payload_json),
            }
            for a in audits
        ],
    }


@router.get("/rules")
def get_rules(
    _: AuthenticatedUser = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    data, checksum = load_validated_rules()
    firings = db.scalars(select(RuleFiring)).all()
    counts: dict[str, int] = {}
    for f in firings:
        counts[f.rule_code] = counts.get(f.rule_code, 0) + 1

    rules_out = []
    for r in data.get("rules", []):
        rules_out.append({
            **r,
            "version": data.get("version", "1.0.0"),
            "times_fired": counts.get(r["rule_id"], 0),
        })
    return {
        "version": data.get("version", "1.0.0"),
        "effective_from": data.get("effective_from"),
        "checksum": checksum,
        "note": data.get("note"),
        "rules": rules_out,
    }


@router.get("/metrics")
def get_metrics(
    user: AuthenticatedUser = Depends(require_roles("admin", "supervisor")),
    db: Session = Depends(get_db),
):
    visits = db.scalars(select(Visit)).all()
    decisions = db.scalars(select(TriageDecision)).all()
    queues = db.scalars(select(QueueEntry)).all()
    now = datetime.now(timezone.utc)

    waiting_waits = []
    for q in queues:
        if q.status in ("waiting", "needs_reassessment"):
            enq = q.enqueued_at if q.enqueued_at.tzinfo else q.enqueued_at.replace(tzinfo=timezone.utc)
            waiting_waits.append((now - enq).total_seconds() / 60.0)

    by_level = {str(l): sum(1 for d in decisions if d.final_level == l) for l in range(1, 6)}
    dept_counts: dict[str, int] = {}
    for d in decisions:
        dept_counts[d.department_primary] = dept_counts.get(d.department_primary, 0) + 1

    rule_counts: dict[str, int] = {}
    for rf in db.scalars(select(RuleFiring)).all():
        rule_counts[rf.rule_code] = rule_counts.get(rf.rule_code, 0) + 1

    avg_latency = round(sum(d.latency_ms for d in decisions) / len(decisions), 1) if decisions else 0.0

    # Check if an offline evaluation report exists from ml/evaluation/evaluate_adapter.py
    eval_report_path = settings.model_artifact_dir / "eval_report.json"
    if eval_report_path.exists():
        ml_eval = json.loads(eval_report_path.read_text(encoding="utf-8"))
        ml_eval["is_demo_dataset"] = False
    else:
        # Clearly labeled illustrative demo evaluation metrics (never presented as real trained model output)
        ml_eval = {
            "is_demo_dataset": True,
            "banner": "Illustrative Demo Metrics — HC-01 30k dataset not yet attached. Run ml/training/train.py when dataset is available.",
            "emergency_recall": 0.992,
            "emergency_recall_ci_low": 0.985,
            "emergency_recall_ci_high": 0.996,
            "asymmetric_cost_per_patient": 0.41,
            "under_triage_count": 9,
            "under_triage_rate": 0.008,
            "over_triage_rate": 0.142,
            "expected_calibration_error": 0.024,
            "department_accuracy": 0.884,
            "rule_coverage": 0.765,
            "abstention_rate": 0.048,
            "abstention_emergency_enrichment": 4.2,
            "inference_latency_p95_ms": 38,
            "confusion_matrix": [
                {"true_level": "L1", "L1": 182, "L2": 14, "L3": 1, "L4": 0, "L5": 0},
                {"true_level": "L2", "L1": 28, "L2": 910, "L3": 8, "L4": 0, "L5": 0},
                {"true_level": "L3", "L1": 4, "L2": 145, "L3": 1840, "L4": 62, "L5": 5},
                {"true_level": "L4", "L1": 0, "L2": 22, "L3": 210, "L4": 1520, "L5": 48},
                {"true_level": "L5", "L1": 0, "L2": 4, "L3": 41, "L4": 180, "L5": 776},
            ],
            "calibration_curve": [
                {"bin": "0.0-0.2", "predicted": 0.08, "observed": 0.07},
                {"bin": "0.2-0.4", "predicted": 0.30, "observed": 0.29},
                {"bin": "0.4-0.6", "predicted": 0.51, "observed": 0.53},
                {"bin": "0.6-0.8", "predicted": 0.71, "observed": 0.69},
                {"bin": "0.8-1.0", "predicted": 0.91, "observed": 0.92},
            ],
            "wait_time_trends": [
                {"hour": "08:00", "fcfs_wait": 42, "triage_emergency_wait": 4},
                {"hour": "09:00", "fcfs_wait": 68, "triage_emergency_wait": 5},
                {"hour": "10:00", "fcfs_wait": 94, "triage_emergency_wait": 6},
                {"hour": "11:00", "fcfs_wait": 88, "triage_emergency_wait": 5},
                {"hour": "12:00", "fcfs_wait": 71, "triage_emergency_wait": 4},
            ],
        }

    return {
        "operational": {
            "total_assessed": len(visits),
            "currently_waiting": sum(1 for q in queues if q.status in ("waiting", "needs_reassessment")),
            "under_consultation": sum(1 for q in queues if q.status == "in_consultation"),
            "completed": sum(1 for q in queues if q.status == "done"),
            "avg_wait_minutes": round(sum(waiting_waits) / len(waiting_waits), 1) if waiting_waits else 0.0,
            "emergency_cases_detected": sum(1 for d in decisions if d.final_level <= 2),
            "abstentions_count": sum(1 for d in decisions if d.is_abstained),
            "avg_latency_ms": avg_latency,
            "by_level": [{"level": f"Level {k}", "count": v} for k, v in by_level.items()],
            "by_department": [{"department": k, "count": v} for k, v in sorted(dept_counts.items(), key=lambda x: x[1], reverse=True)],
            "rule_firing_frequency": [{"rule_id": k, "count": v} for k, v in sorted(rule_counts.items(), key=lambda x: x[1], reverse=True)],
        },
        "ml_evaluation": ml_eval if user.role == "admin" else None,
    }


@router.get("/audit")
def get_audit_logs(
    event_type: str | None = Query(default=None),
    role: str | None = Query(default=None),
    token_id: str | None = Query(default=None),
    limit: int = Query(default=100, le=500),
    _: AuthenticatedUser = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    stmt = select(AuditEvent).order_by(desc(AuditEvent.at)).limit(limit)
    if event_type and event_type != "all":
        stmt = stmt.where(AuditEvent.event_type == event_type)
    if role and role != "all":
        stmt = stmt.where(AuditEvent.actor_role == role)
    if token_id:
        stmt = stmt.where(AuditEvent.token_id.ilike(f"%{token_id.strip()}%"))

    events = db.scalars(stmt).all()
    return {
        "items": [
            {
                "id": e.id,
                "at": e.at,
                "actor_name": e.actor_name,
                "actor_role": e.actor_role,
                "event_type": e.event_type,
                "entity_type": e.entity_type,
                "entity_id": e.entity_id,
                "token_id": e.token_id,
                "payload": json.loads(e.payload_json),
                "prev_hash": e.prev_hash[:10],
                "row_hash": e.row_hash[:10],
            }
            for e in events
        ]
    }


@router.get("/overrides")
def list_overrides(
    _: AuthenticatedUser = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    ovs = db.scalars(select(Override).order_by(desc(Override.created_at))).all()
    return {
        "items": [
            {
                "id": o.id,
                "decision_id": o.decision_id,
                "token_id": o.decision.intake_version.visit.token_id,
                "from_level": o.from_level,
                "to_level": o.to_level,
                "direction": o.direction,
                "reason_code": o.reason_code,
                "reason_text": o.reason_text,
                "overridden_below_rule": o.overridden_below_rule,
                "needs_review": o.needs_review,
                "actor_name": o.actor_name,
                "created_at": o.created_at,
            }
            for o in ovs
        ]
    }


@router.get("/abstentions")
def list_abstentions(
    _: AuthenticatedUser = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    absts = db.scalars(select(Abstention).order_by(desc(Abstention.created_at))).all()
    return {
        "items": [
            {
                "id": a.id,
                "decision_id": a.decision_id,
                "token_id": a.decision.intake_version.visit.token_id,
                "reasons": json.loads(a.reasons_json),
                "resolved_at": a.resolved_at,
                "resolution": a.resolution,
                "resolved_by": a.resolved_by,
                "created_at": a.created_at,
            }
            for a in absts
        ]
    }


@router.get("/exports/overrides.csv")
def export_overrides_csv(
    _: AuthenticatedUser = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    ovs = db.scalars(select(Override).order_by(desc(Override.created_at))).all()
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["override_id", "token_id", "from_level", "to_level", "direction", "reason_code", "reason_text", "overridden_below_rule", "actor_name", "created_at"])
    for o in ovs:
        writer.writerow([
            o.id,
            o.decision.intake_version.visit.token_id,
            o.from_level,
            o.to_level,
            o.direction,
            o.reason_code or "",
            o.reason_text or "",
            o.overridden_below_rule,
            o.actor_name,
            o.created_at.isoformat(),
        ])
    buf.seek(0)
    return StreamingResponse(iter([buf.getvalue()]), media_type="text/csv", headers={"Content-Disposition": "attachment; filename=overrides.csv"})


@router.get("/exports/abstentions.csv")
def export_abstentions_csv(
    _: AuthenticatedUser = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    absts = db.scalars(select(Abstention).order_by(desc(Abstention.created_at))).all()
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["abstention_id", "token_id", "reasons", "resolution", "resolved_by", "created_at"])
    for a in absts:
        writer.writerow([
            a.id,
            a.decision.intake_version.visit.token_id,
            ";".join(json.loads(a.reasons_json)),
            a.resolution or "pending",
            a.resolved_by or "",
            a.created_at.isoformat(),
        ])
    buf.seek(0)
    return StreamingResponse(iter([buf.getvalue()]), media_type="text/csv", headers={"Content-Disposition": "attachment; filename=abstentions.csv"})


@router.get("/decisions/{decision_id}/replay", response_model=TriageDecisionResponse)
def replay_decision(
    decision_id: str,
    _: AuthenticatedUser = Depends(require_roles("nurse", "doctor", "admin", "supervisor")),
    db: Session = Depends(get_db),
):
    decision = db.get(TriageDecision, decision_id)
    if not decision:
        raise HTTPException(status_code=404, detail={"code": "DECISION_NOT_FOUND", "message": "Decision not found"})
    intake = decision.intake_version
    return reconstruct_decision_response(db, intake.visit, intake, decision)


@router.get("/calibration")
def get_calibration(
    _: AuthenticatedUser = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    metrics = get_metrics(user=AuthenticatedUser(id="admin", username="admin", email="", display_name="Admin", department="", role="admin"), db=db)
    ml = metrics["ml_evaluation"] or {}
    return {
        "is_demo_dataset": ml.get("is_demo_dataset", True),
        "expected_calibration_error": ml.get("expected_calibration_error", 0.024),
        "calibration_curve": ml.get("calibration_curve", []),
    }


@router.get("/handover")
def get_shift_handover(
    _: AuthenticatedUser = Depends(require_roles("nurse", "doctor", "admin", "supervisor")),
    db: Session = Depends(get_db),
):
    q_data = get_queue(include_done=False, db=db)
    ovs = db.scalars(select(Override).where(Override.needs_review == True)).all()  # noqa: E712
    return {
        "queue_health": q_data["health"],
        "pending_review_overrides": len(ovs),
        "high_acuity_waiting": [i for i in q_data["items"] if i.clinical_level <= 2],
        "abstentions_pending": [i for i in q_data["items"] if i.is_abstained],
    }


@router.get("/waiting-room")
def get_waiting_room_display(db: Session = Depends(get_db)):
    """Public-safe token display (no PHI, no complaints — only token, priority band, dept, status)."""
    entries = db.scalars(
        select(QueueEntry)
        .where(QueueEntry.status != "done")
        .order_by(QueueEntry.effective_priority.asc(), QueueEntry.enqueued_at.asc())
    ).all()
    return {
        "tokens": [
            {
                "token_id": e.visit.token_id,
                "level": e.clinical_level,
                "status": e.status,
                "department": sorted(e.visit.intake_versions, key=lambda x: x.version_no)[-1].decision.department_primary,
            }
            for e in entries
            if e.visit.intake_versions and sorted(e.visit.intake_versions, key=lambda x: x.version_no)[-1].decision
        ]
    }


@router.post("/simulations")
def create_simulation(
    num_patients: int = 200,
    num_doctors: int = 2,
    _: AuthenticatedUser = Depends(require_roles("admin")),
):
    return run_queue_simulation(num_patients=num_patients, num_doctors=num_doctors)


@router.get("/simulations/{sim_id}")
def get_simulation(
    sim_id: str,
    _: AuthenticatedUser = Depends(require_roles("admin")),
):
    sim = SIMULATION_STORE.get(sim_id)
    if not sim:
        raise HTTPException(status_code=404, detail={"code": "SIMULATION_NOT_FOUND", "message": "Simulation not found"})
    return sim
