from __future__ import annotations

from datetime import datetime
from typing import Any, Literal, Optional
from pydantic import BaseModel, Field

SexType = Literal["female", "male", "other", "unknown"]
TempUnitType = Literal["C", "F"]
VitalStatusType = Literal["valid", "missing", "invalid", "ambiguous_unit"]
DataQualityBadge = Literal["green", "amber", "red"]
ConfidenceBand = Literal["high", "medium", "low"]
RedFlagOrigin = Literal["lexicon", "learned", "both"]
RoleType = Literal["nurse", "doctor", "admin"]
QueueStatus = Literal["waiting", "needs_reassessment", "in_consultation", "done"]


class TriageIntakeRequest(BaseModel):
    age_years: float = Field(..., ge=0, le=120, description="Patient age in years (use decimals for infants, e.g. 0.25 for 3 months)")
    sex: SexType = "unknown"
    sbp: Optional[float] = Field(default=None, description="Systolic BP in mmHg, null if not measured")
    dbp: Optional[float] = Field(default=None, description="Diastolic BP in mmHg, null if not measured")
    pulse: Optional[float] = Field(default=None, description="Pulse in bpm, null if not measured")
    temperature: Optional[float] = Field(default=None, description="Temperature value, null if not measured")
    temperature_unit: TempUnitType = "C"
    spo2: Optional[float] = Field(default=None, description="SpO2 %, null if not measured")
    chief_complaint: str = Field(..., min_length=1, max_length=2000)
    known_conditions: list[str] = Field(default_factory=list)
    medications: list[str] = Field(default_factory=list)
    actor_role: RoleType = "nurse"
    actor_name: str = "Triage Nurse"
    simulate_model_down: bool = False


class VitalValidationResult(BaseModel):
    vital: str
    raw_value: Optional[float] = None
    unit: Optional[str] = None
    normalized_value: Optional[float] = None
    status: VitalStatusType
    message: Optional[str] = None


class DataQualityReport(BaseModel):
    badge: DataQualityBadge
    vitals: dict[str, VitalValidationResult]
    warnings: list[str] = Field(default_factory=list)
    errors: list[str] = Field(default_factory=list)
    requires_remeasurement: bool = False
    missing_critical_count: int = 0
    invalid_critical_count: int = 0


class RedFlagHitOut(BaseModel):
    flag_code: str
    label: str
    origin: RedFlagOrigin
    matched_text: str
    min_level_hint: Optional[int] = None
    department_hint: Optional[str] = None
    score: Optional[float] = None


class RuleFiringOut(BaseModel):
    rule_id: str
    name: str
    trigger_description: str
    min_level: int
    recommended_department: Optional[str] = None
    source_citation: str
    verified: bool
    evidence: dict[str, Any] = Field(default_factory=dict)


class ModelSignalOut(BaseModel):
    signal: str
    impact: Literal["increases_urgency", "decreases_urgency", "neutral"]
    detail: str


class TriageDecisionResponse(BaseModel):
    visit_id: str
    token_id: str
    decision_id: str
    intake_version_id: str
    version_no: int
    created_at: datetime

    # Core decision
    final_level: int = Field(..., ge=1, le=5)
    priority_label: str
    recommended_department: str
    secondary_department: Optional[str] = None
    emergency_probability: Optional[float] = None
    confidence_band: ConfidenceBand
    model_level: Optional[int] = None
    rule_min_level: Optional[int] = None
    degraded_mode: bool = False

    # Safety & Abstention
    is_abstained: bool = False
    abstention_banner: Optional[str] = None
    abstention_reasons: list[str] = Field(default_factory=list)

    # Evidence & Explanations
    data_quality: DataQualityReport
    red_flags: list[RedFlagHitOut] = Field(default_factory=list)
    checked_and_not_present: list[str] = Field(default_factory=list)
    fired_rules: list[RuleFiringOut] = Field(default_factory=list)
    model_signals: list[ModelSignalOut] = Field(default_factory=list)
    language_info: dict[str, Any] = Field(default_factory=dict)
    model_version: str
    rule_set_version: str
    lexicon_version: str
    latency_ms: int
    queue_status: QueueStatus
    is_demo_model: bool = True


class OverrideRequest(BaseModel):
    new_level: int = Field(..., ge=1, le=5)
    reason_code: Optional[str] = None
    reason_text: Optional[str] = None
    actor_name: str = "Triage Nurse"
    actor_role: RoleType = "nurse"


class OverrideResponse(BaseModel):
    override_id: str
    decision_id: str
    visit_id: str
    from_level: int
    to_level: int
    direction: Literal["raise", "lower"]
    overridden_below_rule: bool
    needs_review: bool
    queue_status: QueueStatus
    message: str


class QueueEntryOut(BaseModel):
    queue_entry_id: str
    visit_id: str
    decision_id: str
    token_id: str
    age_years: float
    sex: SexType
    clinical_level: int
    effective_priority: int
    priority_label: str
    chief_complaint: str
    recommended_department: str
    arrival_at: datetime
    enqueued_at: datetime
    waiting_minutes: float
    overdue_safety: bool
    ageing_promoted: bool
    is_abstained: bool
    red_flags: list[RedFlagHitOut] = Field(default_factory=list)
    fired_rules: list[RuleFiringOut] = Field(default_factory=list)
    data_quality_badge: DataQualityBadge
    queue_status: QueueStatus
    assigned_doctor: Optional[str] = None
    claimed_at: Optional[datetime] = None


class CallNextRequest(BaseModel):
    doctor_name: str = "Dr. Sharma"
    department_filter: Optional[str] = None


class ConsultationActionRequest(BaseModel):
    doctor_name: str = "Dr. Sharma"
    notes: Optional[str] = None
