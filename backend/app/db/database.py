from __future__ import annotations

import json
import os
from contextlib import nullcontext
from dataclasses import asdict
from functools import lru_cache, wraps
from inspect import signature
from pathlib import Path
from threading import Lock
from typing import TypeVar

from google.cloud import firestore
from google.cloud.firestore_v1.base_query import FieldFilter
from google.oauth2 import service_account

from app.core.config import settings
from app.db.models import Document, QueueEvent

T = TypeVar("T", bound=Document)
_EMULATOR_WRITE_LOCK = Lock()
MUTABLE_COLLECTIONS = {"users", "sessions", "visits", "abstentions", "queue_entries"}


@lru_cache
def get_client() -> firestore.Client:
    creds_json = os.getenv("GOOGLE_CREDENTIALS_JSON") or os.getenv("FIREBASE_SERVICE_ACCOUNT_JSON")
    if creds_json:
        info = json.loads(creds_json)
        creds = service_account.Credentials.from_service_account_info(info)
        project = settings.firestore_project or info.get("project_id") or None
        return firestore.Client(project=project, credentials=creds)

    # Auto-detect Render Secret File if GOOGLE_APPLICATION_CREDENTIALS points elsewhere or is missing
    gac = os.getenv("GOOGLE_APPLICATION_CREDENTIALS", "")
    if gac and not Path(gac).exists():
        for fallback in (Path("/etc/secrets/firestore-key.json"), Path("firestore-key.json")):
            if fallback.exists():
                creds = service_account.Credentials.from_service_account_file(str(fallback))
                return firestore.Client(project=settings.firestore_project or None, credentials=creds)

    return firestore.Client(project=settings.firestore_project or None)


class Store:
    """Firestore access for the request or one attempt of a write transaction."""

    def __init__(self, client: firestore.Client, transaction: firestore.Transaction | None = None):
        self.client = client
        self.transaction = transaction
        self.pending = {}

    def _decode(self, model: type[T], snapshot) -> T:
        record = model(**snapshot.to_dict())
        record._store = self
        return record

    def get(self, model: type[T], key: str) -> T | None:
        if not key or "/" in key or key in {".", ".."} or len(key.encode("utf-8")) > 1500:
            return None
        ref = self.client.collection(model.collection).document(key)
        snapshot = ref.get(transaction=self.transaction)
        return self._decode(model, snapshot) if snapshot.exists else None

    def list(
        self,
        model: type[T],
        *,
        equal: tuple[str, object] | None = None,
        order: str | None = None,
        descending: bool = False,
        limit: int | None = None,
    ) -> list[T]:
        query = self.client.collection(model.collection)
        if equal:
            query = query.where(filter=FieldFilter(equal[0], "==", equal[1]))
        if order:
            query = query.order_by(order, direction="DESCENDING" if descending else "ASCENDING")
        if limit is not None:
            query = query.limit(limit)
        return [self._decode(model, snap) for snap in query.stream(transaction=self.transaction)]

    def first(self, model: type[T], *, equal: tuple[str, object]) -> T | None:
        return next(iter(self.list(model, equal=equal, limit=1)), None)

    def create(self, record: Document) -> None:
        self._stage(self.client.collection(record.collection).document(record.id), asdict(record), "create")

    def save(self, record: Document) -> None:
        if record.collection not in MUTABLE_COLLECTIONS:
            raise ValueError(f"{record.collection} is append-only")
        self._stage(self.client.collection(record.collection).document(record.id), asdict(record), "update")

    def state(self, key: str) -> dict:
        ref = self.client.collection("_state").document(key)
        pending = self.pending.get(ref)
        if pending is not None:
            return pending[1]
        return ref.get(transaction=self.transaction).to_dict() or {}

    def set_state(self, key: str, data: dict) -> None:
        self._stage(self.client.collection("_state").document(key), data, "set")

    def _stage(self, ref, data: dict, method: str) -> None:
        if self.transaction is None:
            raise RuntimeError("Writes require a Firestore transaction")
        # Firestore requires all reads to precede SDK writes.
        self.pending[ref] = (method, data)

    def run(self, operation):
        if self.transaction is not None:
            return operation(self)

        @firestore.transactional
        def execute(transaction):
            store = Store(self.client, transaction)
            result = operation(store)
            for ref, (method, data) in store.pending.items():
                getattr(transaction, method)(ref, data)
            if any(ref.parent.id == QueueEvent.collection for ref in store.pending):
                transaction.set(self.client.collection("_state").document("queue"), {"updated_at": firestore.SERVER_TIMESTAMP})
            return result

        # The emulator takes shared read locks that can deadlock on concurrent
        # upgrades within one process. Firestore still owns the atomic commit.
        emulator_lock = _EMULATOR_WRITE_LOCK if os.environ.get("FIRESTORE_EMULATOR_HOST") else nullcontext()
        with emulator_lock:
            return execute(self.client.transaction())


def atomic(handler):
    @wraps(handler)
    def wrapped(**kwargs):
        store = kwargs.pop("db")
        return store.run(lambda db: handler(db=db, **kwargs))

    wrapped.__signature__ = signature(handler, eval_str=True)
    return wrapped


def get_db() -> Store:
    return Store(get_client())
