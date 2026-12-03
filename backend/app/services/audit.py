from __future__ import annotations

import hashlib
import json
from typing import Any


from app.db.database import Store
from app.db.models import AuditEvent


def record_audit_event(
    db: Store,
    *,
    actor_name: str,
    actor_role: str,
    event_type: str,
    entity_type: str,
    entity_id: str,
    payload: dict[str, Any],
    token_id: str | None = None,
    actor_user_id: str | None = None,
) -> AuditEvent:
    prev_hash = db.state("audit").get("row_hash", "GENESIS")
    payload_str = json.dumps(payload, sort_keys=True, default=str)
    raw = f"{prev_hash}|{actor_user_id or ''}|{actor_name}|{actor_role}|{event_type}|{entity_type}|{entity_id}|{payload_str}"
    row_hash = hashlib.sha256(raw.encode("utf-8")).hexdigest()

    ev = AuditEvent(
        actor_name=actor_name,
        actor_user_id=actor_user_id,
        actor_role=actor_role,
        event_type=event_type,
        entity_type=entity_type,
        entity_id=entity_id,
        token_id=token_id,
        payload_json=payload_str,
        prev_hash=prev_hash,
        row_hash=row_hash,
    )
    db.create(ev)
    db.set_state("audit", {"row_hash": row_hash})
    return ev
