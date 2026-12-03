from __future__ import annotations

import json
from datetime import datetime, timezone


from app.core.config import load_yaml, settings
from app.db.database import Store
from app.db.models import QueueEntry, QueueEvent


def apply_queue_ageing(db: Store, entries: list[QueueEntry] | None = None) -> None:
    """
    Promote Level 3-5 patients in queue order (effective_priority) after configurable waits.
    Clinical level NEVER changes; Level 1 and 2 are NEVER aged down or reordered by ageing.
    """
    cfg = load_yaml(settings.thresholds_path).get("queue_ageing", {})
    l3_mins = float(cfg.get("level_3_promote_after_minutes", 30))
    l4_mins = float(cfg.get("level_4_promote_after_minutes", 60))
    l5_mins = float(cfg.get("level_5_promote_after_minutes", 90))

    now = datetime.now(timezone.utc)
    if entries is None:
        entries = db.list(QueueEntry, equal=("status", "waiting"))
    for entry in entries:
        if entry.clinical_level < 3:
            continue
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
            db.save(entry)
            db.create(
                QueueEvent(
                    queue_entry_id=entry.id,
                    event_type="ageing_promoted",
                    payload_json=json.dumps({"clinical_level": entry.clinical_level, "effective_priority": target_priority, "wait_minutes": round(wait_mins, 1)}),
                )
            )


def is_overdue_safety(clinical_level: int, wait_minutes: float) -> bool:
    cfg = load_yaml(settings.thresholds_path).get("safety_wait_alerts_minutes", {})
    limit = float(cfg.get(f"level_{clinical_level}", 60))
    return wait_minutes > limit
