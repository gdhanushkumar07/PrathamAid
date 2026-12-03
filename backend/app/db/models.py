from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import TYPE_CHECKING, ClassVar

if TYPE_CHECKING:
    from app.db.database import Store


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def gen_uuid() -> str:
    return str(uuid.uuid4())


@dataclass(kw_only=True)
class Document:
    id: str = field(default_factory=gen_uuid)
    collection: ClassVar[str]
    _store: ClassVar[Store]


@dataclass(kw_only=True)
class Role(Document):
    collection = "roles"

    name: str
    description: str = ""
    created_at: datetime = field(default_factory=utcnow)


@dataclass(kw_only=True)
class User(Document):
    collection = "users"

    username: str
    email: str
    display_name: str
    department: str = "OPD Department"
    password_hash: str
    role_id: str
    is_active: bool = True
    created_at: datetime = field(default_factory=utcnow)

    @property
    def role(self) -> Role:
        return self._store.get(Role, self.role_id)


@dataclass(kw_only=True)
class UserSession(Document):
    collection = "sessions"

    token_hash: str
    user_id: str
    started_at: datetime = field(default_factory=utcnow)
    expires_at: datetime
    ended_at: datetime | None = None

    @property
    def user(self) -> User:
        return self._store.get(User, self.user_id)


@dataclass(kw_only=True)
class Patient(Document):
    collection = "patients"

    external_ref: str | None = None
    sex: str = "unknown"
    created_at: datetime = field(default_factory=utcnow)


@dataclass(kw_only=True)
class Visit(Document):
    collection = "visits"

    patient_id: str
    token_id: str
    arrival_at: datetime = field(default_factory=utcnow)
    idempotency_key: str
    status: str = "waiting"
    completed_at: datetime | None = None
    created_at: datetime = field(default_factory=utcnow)

    @property
    def patient(self) -> Patient:
        return self._store.get(Patient, self.patient_id)

    @property
    def intake_versions(self) -> list[IntakeVersion]:
        return self._store.list(IntakeVersion, equal=("visit_id", self.id))

    @property
    def queue_entry(self) -> QueueEntry | None:
        return self._store.get(QueueEntry, self.id)


@dataclass(kw_only=True)
class IntakeVersion(Document):
    collection = "intake_versions"

    visit_id: str
    version_no: int = 1
    age_years: float
    age_band: str
    sbp: float | None = None
    dbp: float | None = None
    pulse: float | None = None
    temp_c: float | None = None
    spo2: float | None = None
    vital_flags_json: str
    complaint_raw: str
    complaint_normalised: str
    known_conditions_json: str = "[]"
    medications_json: str = "[]"
    entered_by: str = "Triage Nurse"
    created_at: datetime = field(default_factory=utcnow)

    @property
    def visit(self) -> Visit:
        return self._store.get(Visit, self.visit_id)

    @property
    def decision(self) -> TriageDecision | None:
        return self._store.get(TriageDecision, self.id)


@dataclass(kw_only=True)
class TriageDecision(Document):
    collection = "triage_decisions"

    intake_version_id: str
    model_version: str
    rule_set_version: str
    lexicon_version: str
    model_level: int | None = None
    rule_min_level: int | None = None
    final_level: int
    department_primary: str
    department_secondary: str | None = None
    emergency_prob: float | None = None
    confidence_band: str
    is_abstained: bool = False
    data_quality: str
    explanation_json: str
    feature_snapshot_json: str
    latency_ms: int = 12
    degraded_mode: bool = False
    is_demo_model: bool = True
    created_at: datetime = field(default_factory=utcnow)

    @property
    def intake_version(self) -> IntakeVersion:
        return self._store.get(IntakeVersion, self.intake_version_id)

    @property
    def rule_firings(self) -> list[RuleFiring]:
        return self._store.list(RuleFiring, equal=("decision_id", self.id))

    @property
    def red_flag_hits(self) -> list[RedFlagHit]:
        return self._store.list(RedFlagHit, equal=("decision_id", self.id))

    @property
    def abstention(self) -> Abstention | None:
        return self._store.get(Abstention, self.id)


@dataclass(kw_only=True)
class RuleFiring(Document):
    collection = "rule_firings"

    decision_id: str
    rule_code: str
    rule_name: str
    min_level: int
    evidence_json: str = "{}"
    created_at: datetime = field(default_factory=utcnow)


@dataclass(kw_only=True)
class RedFlagHit(Document):
    collection = "red_flag_hits"

    decision_id: str
    flag_code: str
    label: str
    origin: str
    matched_text: str
    score: float | None = None
    created_at: datetime = field(default_factory=utcnow)


@dataclass(kw_only=True)
class Abstention(Document):
    collection = "abstentions"

    decision_id: str
    reasons_json: str
    resolved_at: datetime | None = None
    resolution: str | None = None
    resolved_by: str | None = None
    created_at: datetime = field(default_factory=utcnow)

    @property
    def decision(self) -> TriageDecision:
        return self._store.get(TriageDecision, self.decision_id)


@dataclass(kw_only=True)
class Override(Document):
    collection = "overrides"

    decision_id: str
    from_level: int
    to_level: int
    direction: str
    reason_code: str | None = None
    reason_text: str | None = None
    overridden_below_rule: bool = False
    actor_name: str
    actor_role: str
    needs_review: bool = False
    created_at: datetime = field(default_factory=utcnow)

    @property
    def decision(self) -> TriageDecision:
        return self._store.get(TriageDecision, self.decision_id)


@dataclass(kw_only=True)
class QueueEntry(Document):
    collection = "queue_entries"

    visit_id: str
    decision_id: str
    clinical_level: int
    effective_priority: int
    ageing_promoted: bool = False
    status: str = "waiting"
    claimed_by: str | None = None
    claimed_by_user_id: str | None = None
    claimed_at: datetime | None = None
    enqueued_at: datetime = field(default_factory=utcnow)
    created_at: datetime = field(default_factory=utcnow)

    @property
    def visit(self) -> Visit:
        return self._store.get(Visit, self.visit_id)


@dataclass(kw_only=True)
class QueueEvent(Document):
    collection = "queue_events"

    queue_entry_id: str
    event_type: str
    payload_json: str = "{}"
    at: datetime = field(default_factory=utcnow)


@dataclass(kw_only=True)
class AuditEvent(Document):
    collection = "audit_events"

    at: datetime = field(default_factory=utcnow)
    actor_name: str
    actor_role: str
    event_type: str
    entity_type: str
    entity_id: str
    token_id: str | None = None
    payload_json: str
    prev_hash: str
    row_hash: str
    actor_user_id: str | None = None


@dataclass(kw_only=True)
class SimulationResult(Document):
    collection = "simulations"

    result_json: str
