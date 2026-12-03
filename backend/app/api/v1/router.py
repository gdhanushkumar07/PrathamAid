from __future__ import annotations

import asyncio
import csv
import io
import json
from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, Depends, Header, HTTPException, Query
from fastapi.responses import StreamingResponse

from app.api.v1.auth import auth_router
from app.core.config import settings
from app.core.security import AuthenticatedUser, require_roles
from app.db.database import Store, atomic, get_db
from app.db.models import (
    Abstention,
    AuditEvent,
    Override,
    QueueEntry,
    QueueEvent,
    RuleFiring,
    SimulationResult,
    TriageDecision,
    Visit,
)
from app.domain.model.predictor import PRIORITY_LABELS
from app.domain.queue.manager import apply_queue_ageing, is_overdue_safety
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
from app.services.simulation import run_queue_simulation
from app.services.triage_pipeline import execute_triage_pipeline, reconstruct_decision_response

router = APIRouter()
router.include_router(auth_router)


@router.post("/triage", response_model=TriageDecisionResponse)
@atomic
def submit_triage(
    req: TriageIntakeRequest,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
    user: AuthenticatedUser = Depends(require_roles("nurse", "admin")),
    db: Store = Depends(get_db),
):
    req.actor_name = user.display_name
    req.actor_role = user.role  # type: ignore[assignment]
    return execute_triage_pipeline(db, req, idempotency_key=idempotency_key, actor_user_id=user.id)


@router.post("/visits/{visit_id}/re-measure", response_model=TriageDecisionResponse)
@atomic
def remeasure_visit(
    visit_id: str,
    req: TriageIntakeRequest,
    user: AuthenticatedUser = Depends(require_roles("nurse", "admin")),
    db: Store = Depends(get_db),
):
    visit = db.get(Visit, visit_id)
    if not visit:
        raise HTTPException(status_code=404, detail={"code": "VISIT_NOT_FOUND", "message": "Visit not found"})
    req.actor_name = user.display_name
    req.actor_role = user.role  # type: ignore[assignment]
    return execute_triage_pipeline(db, req, existing_visit=visit, actor_user_id=user.id)


@router.post("/decisions/{decision_id}/override", response_model=OverrideResponse)
@atomic
def override_decision(
    decision_id: str,
    req: OverrideRequest,
    user: AuthenticatedUser = Depends(require_roles("nurse", "admin")),
    db: Store = Depends(get_db),
):
    req.actor_name = user.display_name
    req.actor_role = user.role  # type: ignore[assignment]
    decision = db.get(TriageDecision, decision_id)
    if not decision:
        raise HTTPException(status_code=404, detail={"code": "DECISION_NOT_FOUND", "message": "Decision not found"})

    visit = decision.intake_version.visit
    q_entry = visit.queue_entry
    if not q_entry or q_entry.decision_id != decision.id or q_entry.status not in {"waiting", "needs_reassessment"}:
        raise HTTPException(409, "Only the current decision for a waiting visit can be overridden")

    from_level = q_entry.clinical_level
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
    db.create(ov)

    abstention = decision.abstention
    if abstention and abstention.resolved_at is None:
        abstention.resolved_at = datetime.now(timezone.utc)
        abstention.resolution = "overridden"
        abstention.resolved_by = req.actor_name
        db.save(abstention)

    q_entry.clinical_level = to_level
    q_entry.effective_priority = to_level
    q_entry.ageing_promoted = False
    if q_entry.status == "needs_reassessment":
        q_entry.status = "waiting"
    visit.status = q_entry.status
    db.save(q_entry)
    db.save(visit)
    db.create(QueueEvent(
        queue_entry_id=q_entry.id,
        event_type="level_changed",
        payload_json=json.dumps({"from": from_level, "to": to_level, "direction": direction}),
    ))

    record_audit_event(
        db,
        actor_name=req.actor_name,
        actor_user_id=user.id,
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


    return OverrideResponse(
        override_id=ov.id,
        decision_id=decision.id,
        visit_id=visit.id,
        from_level=from_level,
        to_level=to_level,
        direction=direction,  # type: ignore[arg-type]
        overridden_below_rule=overridden_below_rule,
        needs_review=needs_review,
        queue_status=(q_entry.status),  # type: ignore[arg-type]
        message="Urgency override recorded and queue updated.",
    )


def _to_queue_entry_out(q: QueueEntry, now: datetime) -> QueueEntryOut:
    visit = q.visit
    decision = q._store.get(TriageDecision, q.decision_id)
    latest_intake = decision.intake_version
    explanation = json.loads(decision.explanation_json)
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
        is_abstained=q.status == "needs_reassessment",
        red_flags=[RedFlagHitOut(**flag) for flag in explanation["red_flags"]],
        fired_rules=[RuleFiringOut(**rule) for rule in explanation["fired_rules"]],
        data_quality_badge=decision.data_quality,  # type: ignore[arg-type]
        queue_status=q.status,  # type: ignore[arg-type]
        assigned_doctor=q.claimed_by,
        claimed_at=q.claimed_at,
    )


@router.get("/queue")
def get_queue(
    include_done: bool = False,
    _: AuthenticatedUser = Depends(require_roles("nurse", "doctor", "admin", "supervisor")),
    db: Store = Depends(get_db),
):
    db.run(apply_queue_ageing)
    entries = _ordered_queue(db, include_done=include_done)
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


def _ordered_queue(db: Store, *, waiting_only: bool = False, include_done: bool = False) -> list[QueueEntry]:
    if waiting_only:
        entries = db.list(QueueEntry, equal=("status", "waiting"))
    elif include_done:
        entries = db.list(QueueEntry)
    else:
        entries = [
            entry
            for status in ("waiting", "needs_reassessment", "in_consultation")
            for entry in db.list(QueueEntry, equal=("status", status))
        ]
    return sorted(entries, key=lambda entry: (
        entry.effective_priority, entry.clinical_level != entry.effective_priority, entry.enqueued_at, entry.id
    ))


@router.post("/queue/call-next")
@atomic
def call_next_patient(
    req: CallNextRequest,
    user: AuthenticatedUser = Depends(require_roles("doctor", "admin")),
    db: Store = Depends(get_db),
):
    req.doctor_name = user.display_name
    candidates = _ordered_queue(db, waiting_only=True)
    apply_queue_ageing(db, candidates)
    candidates.sort(key=lambda entry: (
        entry.effective_priority, entry.ageing_promoted, entry.enqueued_at, entry.id
    ))
    target = next((
        entry for entry in candidates
        if not req.department_filter or req.department_filter == "All"
        or db.get(TriageDecision, entry.decision_id).department_primary == req.department_filter
    ), None)
    if target is None:
        raise HTTPException(404, detail={"code": "QUEUE_EMPTY", "message": "No eligible waiting patients in queue."})

    target.status = "in_consultation"
    target.claimed_by = req.doctor_name
    target.claimed_by_user_id = user.id
    target.claimed_at = datetime.now(timezone.utc)
    visit = target.visit
    visit.status = "in_consultation"
    db.save(target)
    db.save(visit)
    db.create(
        QueueEvent(
            queue_entry_id=target.id,
            event_type="claimed",
            payload_json=json.dumps({"doctor": req.doctor_name}),
        )
    )
    record_audit_event(
        db,
        actor_name=req.doctor_name,
        actor_user_id=user.id,
        actor_role=user.role,
        event_type="queue_call_next",
        entity_type="visit",
        entity_id=target.visit_id,
        token_id=visit.token_id,
        payload={"doctor": req.doctor_name, "clinical_level": target.clinical_level},
    )
    return _to_queue_entry_out(target, datetime.now(timezone.utc))


@router.post("/visits/{visit_id}/start")
@atomic
def start_consultation(
    visit_id: str,
    req: ConsultationActionRequest,
    user: AuthenticatedUser = Depends(require_roles("doctor", "admin")),
    db: Store = Depends(get_db),
):
    req.doctor_name = user.display_name
    visit = db.get(Visit, visit_id)
    if not visit or not visit.queue_entry:
        raise HTTPException(status_code=404, detail={"code": "VISIT_NOT_FOUND", "message": "Visit not found"})
    q = visit.queue_entry
    if q.status == "in_consultation" and q.claimed_by_user_id != user.id:
        raise HTTPException(status_code=409, detail={"code": "ALREADY_CLAIMED", "message": f"Already claimed by {q.claimed_by}"})
    if q.status == "done":
        raise HTTPException(409, "Visit is already complete")
    if q.status == "in_consultation":
        return _to_queue_entry_out(q, datetime.now(timezone.utc))
    if q.status == "needs_reassessment":
        raise HTTPException(status_code=409, detail={"code": "NEEDS_REASSESSMENT", "message": "Patient requires nurse reassessment before consultation."})

    q.status = "in_consultation"
    q.claimed_by = req.doctor_name
    q.claimed_by_user_id = user.id
    q.claimed_at = datetime.now(timezone.utc)
    visit.status = "in_consultation"
    db.save(q)
    db.save(visit)
    db.create(QueueEvent(queue_entry_id=q.id, event_type="claimed", payload_json=json.dumps({"doctor": req.doctor_name})))
    record_audit_event(
        db,
        actor_name=req.doctor_name,
        actor_user_id=user.id,
        actor_role=user.role,
        event_type="consultation_started",
        entity_type="visit",
        entity_id=visit.id,
        token_id=visit.token_id,
        payload={"doctor": req.doctor_name},
    )
    return _to_queue_entry_out(q, datetime.now(timezone.utc))


@router.post("/visits/{visit_id}/complete")
@atomic
def complete_consultation(
    visit_id: str,
    req: ConsultationActionRequest,
    user: AuthenticatedUser = Depends(require_roles("doctor", "admin")),
    db: Store = Depends(get_db),
):
    req.doctor_name = user.display_name
    visit = db.get(Visit, visit_id)
    if not visit or not visit.queue_entry:
        raise HTTPException(status_code=404, detail={"code": "VISIT_NOT_FOUND", "message": "Visit not found"})
    q = visit.queue_entry
    if q.status == "done" and q.claimed_by_user_id == user.id:
        return {"status": "completed", "visit_id": visit.id, "token_id": visit.token_id}
    if q.status != "in_consultation" or q.claimed_by_user_id != user.id:
        raise HTTPException(409, "Only the assigned doctor can complete an active consultation")
    q.status = "done"
    visit.status = "completed"
    visit.completed_at = datetime.now(timezone.utc)
    db.save(q)
    db.save(visit)
    db.create(QueueEvent(queue_entry_id=q.id, event_type="completed", payload_json=json.dumps({"doctor": req.doctor_name, "notes": req.notes})))
    record_audit_event(
        db,
        actor_name=req.doctor_name,
        actor_user_id=user.id,
        actor_role=user.role,
        event_type="consultation_completed",
        entity_type="visit",
        entity_id=visit.id,
        token_id=visit.token_id,
        payload={"doctor": req.doctor_name, "notes": req.notes},
    )
    return {"status": "completed", "visit_id": visit.id, "token_id": visit.token_id}


@router.get("/stream/queue")
async def stream_queue(db: Store = Depends(get_db)):
    async def event_generator():
        loop = asyncio.get_running_loop()
        changed = asyncio.Event()

        def on_snapshot(_snapshots, _changes, _read_time):
            if not loop.is_closed():
                loop.call_soon_threadsafe(changed.set)

        watch = db.client.collection("_state").document("queue").on_snapshot(on_snapshot)
        try:
            yield 'data: {"event":"connected"}\n\n'
            while True:
                try:
                    await asyncio.wait_for(changed.wait(), timeout=15)
                except TimeoutError:
                    yield ": keepalive\n\n"
                else:
                    changed.clear()
                    yield 'data: {"event":"queue_updated"}\n\n'
        finally:
            await asyncio.to_thread(watch.unsubscribe)

    return StreamingResponse(
        event_generator(), media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@router.get("/patients")
def list_patients(
    search: str = Query(default=""),
    level: int | None = Query(default=None),
    _: AuthenticatedUser = Depends(require_roles("nurse", "doctor", "admin", "supervisor")),
    db: Store = Depends(get_db),
):
    visits = db.list(Visit, order="arrival_at", descending=True)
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
    db: Store = Depends(get_db),
):
    visit = db.get(Visit, visit_id)
    if not visit:
        raise HTTPException(status_code=404, detail={"code": "VISIT_NOT_FOUND", "message": "Visit not found"})
    intakes = sorted(visit.intake_versions, key=lambda x: x.version_no)
    latest = intakes[-1]
    assert latest.decision is not None
    decision_card = reconstruct_decision_response(visit, latest, latest.decision)
    audits = sorted(db.list(AuditEvent, equal=("token_id", visit.token_id)), key=lambda event: event.at)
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
    db: Store = Depends(get_db),
):
    data, checksum = load_validated_rules()
    firings = db.list(RuleFiring)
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
    db: Store = Depends(get_db),
):
    visits = db.list(Visit)
    decisions = db.list(TriageDecision)
    queues = db.list(QueueEntry)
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
    for rf in db.list(RuleFiring):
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
    limit: int = Query(default=100, ge=1, le=500),
    _: AuthenticatedUser = Depends(require_roles("admin")),
    db: Store = Depends(get_db),
):
    equal = None
    if event_type and event_type != "all":
        equal = ("event_type", event_type)
    elif role and role != "all":
        equal = ("actor_role", role)
    if not equal and not token_id:
        candidates = db.list(AuditEvent, order="at", descending=True, limit=limit)
    else:
        candidates = db.list(AuditEvent, equal=equal)
    events = [
        event for event in candidates
        if (not role or role == "all" or event.actor_role == role)
        and (not token_id or token_id.strip().casefold() in (event.token_id or "").casefold())
    ]
    events = sorted(events, key=lambda event: event.at, reverse=True)[:limit]
    return {
        "items": [
            {
                "id": e.id,
                "at": e.at,
                "actor_name": e.actor_name,
                "actor_user_id": e.actor_user_id,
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
    db: Store = Depends(get_db),
):
    ovs = db.list(Override, order="created_at", descending=True)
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
    db: Store = Depends(get_db),
):
    absts = db.list(Abstention, order="created_at", descending=True)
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
    db: Store = Depends(get_db),
):
    ovs = db.list(Override, order="created_at", descending=True)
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
    db: Store = Depends(get_db),
):
    absts = db.list(Abstention, order="created_at", descending=True)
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
    db: Store = Depends(get_db),
):
    decision = db.get(TriageDecision, decision_id)
    if not decision:
        raise HTTPException(status_code=404, detail={"code": "DECISION_NOT_FOUND", "message": "Decision not found"})
    intake = decision.intake_version
    return reconstruct_decision_response(intake.visit, intake, decision)


@router.get("/calibration")
def get_calibration(
    _: AuthenticatedUser = Depends(require_roles("admin")),
    db: Store = Depends(get_db),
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
    db: Store = Depends(get_db),
):
    q_data = get_queue(include_done=False, db=db)
    ovs = db.list(Override, equal=("needs_review", True))
    return {
        "queue_health": q_data["health"],
        "pending_review_overrides": len(ovs),
        "high_acuity_waiting": [i for i in q_data["items"] if i.clinical_level <= 2],
        "abstentions_pending": [i for i in q_data["items"] if i.is_abstained],
    }


@router.get("/waiting-room")
def get_waiting_room_display(db: Store = Depends(get_db)):
    """Public-safe token display (no PHI, no complaints — only token, priority band, dept, status)."""
    entries = _ordered_queue(db)
    return {
        "tokens": [
            {
                "token_id": e.visit.token_id,
                "level": e.clinical_level,
                "status": e.status,
                "department": db.get(TriageDecision, e.decision_id).department_primary,
            }
            for e in entries
        ]
    }


@router.post("/simulations")
@atomic
def create_simulation(
    num_patients: int = 200,
    num_doctors: int = 2,
    _: AuthenticatedUser = Depends(require_roles("admin")),
    db: Store = Depends(get_db),
):
    result = run_queue_simulation(num_patients=num_patients, num_doctors=num_doctors)
    db.create(SimulationResult(id=result["simulation_id"], result_json=json.dumps(result)))
    return result


@router.get("/simulations/{sim_id}")
def get_simulation(
    sim_id: str,
    _: AuthenticatedUser = Depends(require_roles("admin")),
    db: Store = Depends(get_db),
):
    sim = db.get(SimulationResult, sim_id)
    if not sim:
        raise HTTPException(status_code=404, detail={"code": "SIMULATION_NOT_FOUND", "message": "Simulation not found"})
    return json.loads(sim.result_json)
