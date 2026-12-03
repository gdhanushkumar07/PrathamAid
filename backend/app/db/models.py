from __future__ import annotations

import uuid
from datetime import datetime, timezone
from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.database import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def gen_uuid() -> str:
    return str(uuid.uuid4())


class Role(Base):
    __tablename__ = "roles"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=gen_uuid)
    name: Mapped[str] = mapped_column(String(32), unique=True, index=True)
    description: Mapped[str] = mapped_column(String(256), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    users: Mapped[list["User"]] = relationship(back_populates="role")


class User(Base):
    __tablename__ = "users"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=gen_uuid)
    username: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    email: Mapped[str] = mapped_column(String(128), unique=True, index=True)
    display_name: Mapped[str] = mapped_column(String(128))
    department: Mapped[str] = mapped_column(String(128), default="OPD Department")
    password_hash: Mapped[str] = mapped_column(String(256))
    role_id: Mapped[str] = mapped_column(ForeignKey("roles.id"), index=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    role: Mapped["Role"] = relationship(back_populates="users")
    sessions: Mapped[list["UserSession"]] = relationship(back_populates="user")


class UserSession(Base):
    __tablename__ = "sessions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=gen_uuid)
    token_hash: Mapped[str] = mapped_column(String(128), unique=True, index=True)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    user: Mapped["User"] = relationship(back_populates="sessions")


class Patient(Base):
    __tablename__ = "patients"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=gen_uuid)
    external_ref: Mapped[str | None] = mapped_column(String(64), unique=True, nullable=True)
    sex: Mapped[str] = mapped_column(String(16), default="unknown")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    visits: Mapped[list["Visit"]] = relationship(back_populates="patient")


class Visit(Base):
    __tablename__ = "visits"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=gen_uuid)
    patient_id: Mapped[str] = mapped_column(ForeignKey("patients.id"), index=True)
    token_id: Mapped[str] = mapped_column(String(24), unique=True, index=True)
    arrival_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)
    idempotency_key: Mapped[str] = mapped_column(String(128), unique=True, index=True)
    status: Mapped[str] = mapped_column(String(32), default="waiting", index=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    patient: Mapped["Patient"] = relationship(back_populates="visits")
    intake_versions: Mapped[list["IntakeVersion"]] = relationship(back_populates="visit")
    queue_entry: Mapped["QueueEntry | None"] = relationship(back_populates="visit", uselist=False)


class IntakeVersion(Base):
    __tablename__ = "intake_versions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=gen_uuid)
    visit_id: Mapped[str] = mapped_column(ForeignKey("visits.id"), index=True)
    version_no: Mapped[int] = mapped_column(Integer, default=1)
    age_years: Mapped[float] = mapped_column(Float)
    age_band: Mapped[str] = mapped_column(String(16))
    sbp: Mapped[float | None] = mapped_column(Float, nullable=True)
    dbp: Mapped[float | None] = mapped_column(Float, nullable=True)
    pulse: Mapped[float | None] = mapped_column(Float, nullable=True)
    temp_c: Mapped[float | None] = mapped_column(Float, nullable=True)
    spo2: Mapped[float | None] = mapped_column(Float, nullable=True)
    vital_flags_json: Mapped[str] = mapped_column(Text)
    complaint_raw: Mapped[str] = mapped_column(Text)
    complaint_normalised: Mapped[str] = mapped_column(Text)
    known_conditions_json: Mapped[str] = mapped_column(Text, default="[]")
    medications_json: Mapped[str] = mapped_column(Text, default="[]")
    entered_by: Mapped[str] = mapped_column(String(64), default="Triage Nurse")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    visit: Mapped["Visit"] = relationship(back_populates="intake_versions")
    decision: Mapped["TriageDecision | None"] = relationship(back_populates="intake_version", uselist=False)


class TriageDecision(Base):
    __tablename__ = "triage_decisions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=gen_uuid)
    intake_version_id: Mapped[str] = mapped_column(ForeignKey("intake_versions.id"), unique=True, index=True)
    model_version: Mapped[str] = mapped_column(String(64))
    rule_set_version: Mapped[str] = mapped_column(String(32))
    lexicon_version: Mapped[str] = mapped_column(String(32))
    model_level: Mapped[int | None] = mapped_column(Integer, nullable=True)
    rule_min_level: Mapped[int | None] = mapped_column(Integer, nullable=True)
    final_level: Mapped[int] = mapped_column(Integer, index=True)
    department_primary: Mapped[str] = mapped_column(String(64))
    department_secondary: Mapped[str | None] = mapped_column(String(64), nullable=True)
    emergency_prob: Mapped[float | None] = mapped_column(Float, nullable=True)
    confidence_band: Mapped[str] = mapped_column(String(16))
    is_abstained: Mapped[bool] = mapped_column(Boolean, default=False)
    data_quality: Mapped[str] = mapped_column(String(16))
    explanation_json: Mapped[str] = mapped_column(Text)
    feature_snapshot_json: Mapped[str] = mapped_column(Text)
    latency_ms: Mapped[int] = mapped_column(Integer, default=12)
    degraded_mode: Mapped[bool] = mapped_column(Boolean, default=False)
    is_demo_model: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    intake_version: Mapped["IntakeVersion"] = relationship(back_populates="decision")
    rule_firings: Mapped[list["RuleFiring"]] = relationship(back_populates="decision")
    red_flag_hits: Mapped[list["RedFlagHit"]] = relationship(back_populates="decision")
    abstention: Mapped["Abstention | None"] = relationship(back_populates="decision", uselist=False)
    overrides: Mapped[list["Override"]] = relationship(back_populates="decision")


class RuleFiring(Base):
    __tablename__ = "rule_firings"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=gen_uuid)
    decision_id: Mapped[str] = mapped_column(ForeignKey("triage_decisions.id"), index=True)
    rule_code: Mapped[str] = mapped_column(String(32), index=True)
    rule_name: Mapped[str] = mapped_column(String(128))
    min_level: Mapped[int] = mapped_column(Integer)
    evidence_json: Mapped[str] = mapped_column(Text, default="{}")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    decision: Mapped["TriageDecision"] = relationship(back_populates="rule_firings")


class RedFlagHit(Base):
    __tablename__ = "red_flag_hits"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=gen_uuid)
    decision_id: Mapped[str] = mapped_column(ForeignKey("triage_decisions.id"), index=True)
    flag_code: Mapped[str] = mapped_column(String(64))
    label: Mapped[str] = mapped_column(String(128))
    origin: Mapped[str] = mapped_column(String(16))
    matched_text: Mapped[str] = mapped_column(String(256))
    score: Mapped[float | None] = mapped_column(Float, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    decision: Mapped["TriageDecision"] = relationship(back_populates="red_flag_hits")


class Abstention(Base):
    __tablename__ = "abstentions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=gen_uuid)
    decision_id: Mapped[str] = mapped_column(ForeignKey("triage_decisions.id"), unique=True, index=True)
    reasons_json: Mapped[str] = mapped_column(Text)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    resolution: Mapped[str | None] = mapped_column(String(32), nullable=True)
    resolved_by: Mapped[str | None] = mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    decision: Mapped["TriageDecision"] = relationship(back_populates="abstention")


class Override(Base):
    __tablename__ = "overrides"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=gen_uuid)
    decision_id: Mapped[str] = mapped_column(ForeignKey("triage_decisions.id"), index=True)
    from_level: Mapped[int] = mapped_column(Integer)
    to_level: Mapped[int] = mapped_column(Integer)
    direction: Mapped[str] = mapped_column(String(16))
    reason_code: Mapped[str | None] = mapped_column(String(64), nullable=True)
    reason_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    overridden_below_rule: Mapped[bool] = mapped_column(Boolean, default=False)
    actor_name: Mapped[str] = mapped_column(String(64))
    actor_role: Mapped[str] = mapped_column(String(16))
    needs_review: Mapped[bool] = mapped_column(Boolean, default=False, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    decision: Mapped["TriageDecision"] = relationship(back_populates="overrides")


class QueueEntry(Base):
    __tablename__ = "queue_entries"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=gen_uuid)
    visit_id: Mapped[str] = mapped_column(ForeignKey("visits.id"), unique=True, index=True)
    decision_id: Mapped[str] = mapped_column(ForeignKey("triage_decisions.id"), index=True)
    clinical_level: Mapped[int] = mapped_column(Integer)
    effective_priority: Mapped[int] = mapped_column(Integer, index=True)
    ageing_promoted: Mapped[bool] = mapped_column(Boolean, default=False)
    status: Mapped[str] = mapped_column(String(32), default="waiting", index=True)
    claimed_by: Mapped[str | None] = mapped_column(String(64), nullable=True)
    claimed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    enqueued_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    visit: Mapped["Visit"] = relationship(back_populates="queue_entry")
    events: Mapped[list["QueueEvent"]] = relationship(back_populates="queue_entry")


class QueueEvent(Base):
    __tablename__ = "queue_events"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=gen_uuid)
    queue_entry_id: Mapped[str] = mapped_column(ForeignKey("queue_entries.id"), index=True)
    event_type: Mapped[str] = mapped_column(String(32))
    payload_json: Mapped[str] = mapped_column(Text, default="{}")
    at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    queue_entry: Mapped["QueueEntry"] = relationship(back_populates="events")


class AuditEvent(Base):
    __tablename__ = "audit_events"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=gen_uuid)
    at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)
    actor_name: Mapped[str] = mapped_column(String(64))
    actor_role: Mapped[str] = mapped_column(String(16), index=True)
    event_type: Mapped[str] = mapped_column(String(48), index=True)
    entity_type: Mapped[str] = mapped_column(String(32))
    entity_id: Mapped[str] = mapped_column(String(64), index=True)
    token_id: Mapped[str | None] = mapped_column(String(24), nullable=True, index=True)
    payload_json: Mapped[str] = mapped_column(Text)
    prev_hash: Mapped[str] = mapped_column(String(64))
    row_hash: Mapped[str] = mapped_column(String(64))
