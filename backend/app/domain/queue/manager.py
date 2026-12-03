from __future__ import annotations

import asyncio
import json
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import load_yaml, settings
from app.db.models import QueueEntry, QueueEvent


class QueueBroadcaster:
    """In-memory SSE broadcaster for real-time queue updates."""

    def __init__(self) -> None:
        self._subscribers: set[asyncio.Queue[str]] = set()

    def subscribe(self) -> asyncio.Queue[str]:
        q: asyncio.Queue[str] = asyncio.Queue()
        self._subscribers.add(q)
        return q

    def unsubscribe(self, q: asyncio.Queue[str]) -> None:
        self._subscribers.discard(q)

    def publish(self, event_type: str, payload: dict[str, Any]) -> None:
        msg = json.dumps({"event": event_type, "data": payload, "ts": datetime.now(timezone.utc).isoformat()})
        for q in list(self._subscribers):
            try:
                q.put_nowait(msg)
            except Exception:
                self._subscribers.discard(q)


broadcaster = QueueBroadcaster()


def apply_queue_ageing(db: Session) -> None:
    """
    Promote Level 3-5 patients in queue order (effective_priority) after configurable waits.
    Clinical level NEVER changes; Level 1 and 2 are NEVER aged down or reordered by ageing.
    """
    cfg = load_yaml(settings.thresholds_path).get("queue_ageing", {})
    l3_mins = float(cfg.get("level_3_promote_after_minutes", 30))
    l4_mins = float(cfg.get("level_4_promote_after_minutes", 60))
    l5_mins = float(cfg.get("level_5_promote_after_minutes", 90))

    now = datetime.now(timezone.utc)
    entries = db.scalars(
        select(QueueEntry).where(QueueEntry.status == "waiting", QueueEntry.clinical_level >= 3)
    ).all()

    changed = False
    for entry in entries:
        enq = entry.enqueued_at
        if enq.tzinfo is None:
            enq = enq.replace(tzinfo=timezone.utc)
        wait_mins = (now - enq).total_seconds() / 60.0

        target_priority = entry.clinical_level
        if entry.clinical_level == 3 and wait_mins >= l3_mins:
            target_priority = 2
        elif entry.clinical_level == 4 and wait_mins >= l4_mins:
            target_priority = 3
        elif entry.clinical_level == 5 and wait_mins >= l5_mins:
            target_priority = 4

        if target_priority < entry.effective_priority:
            entry.effective_priority = target_priority
            entry.ageing_promoted = True
            db.add(
                QueueEvent(
                    queue_entry_id=entry.id,
                    event_type="ageing_promoted",
                    payload_json=json.dumps({"clinical_level": entry.clinical_level, "effective_priority": target_priority, "wait_minutes": round(wait_mins, 1)}),
                )
            )
            changed = True

    if changed:
        db.commit()


def is_overdue_safety(clinical_level: int, wait_minutes: float) -> bool:
    cfg = load_yaml(settings.thresholds_path).get("safety_wait_alerts_minutes", {})
    limit = float(cfg.get(f"level_{clinical_level}", 60))
    return wait_minutes > limit
