from __future__ import annotations

import hashlib
import json
from typing import Any

from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.db.models import AuditEvent


def record_audit_event(
    db: Session,
    *,
    actor_name: str,
    actor_role: str,
    event_type: str,
    entity_type: str,
    entity_id: str,
    payload: dict[str, Any],
    token_id: str | None = None,
) -> AuditEvent:
    last = db.scalars(select(AuditEvent).order_by(desc(AuditEvent.at)).limit(1)).first()
    prev_hash = last.row_hash if last else "GENESIS"
    payload_str = json.dumps(payload, sort_keys=True, default=str)
    raw = f"{prev_hash}|{actor_name}|{actor_role}|{event_type}|{entity_type}|{entity_id}|{payload_str}"
    row_hash = hashlib.sha256(raw.encode("utf-8")).hexdigest()

    ev = AuditEvent(
        actor_name=actor_name,
        actor_role=actor_role,
        event_type=event_type,
        entity_type=entity_type,
        entity_id=entity_id,
        token_id=token_id,
        payload_json=payload_str,
        prev_hash=prev_hash,
        row_hash=row_hash,
    )
    db.add(ev)
    return ev
