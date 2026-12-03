from __future__ import annotations

from dataclasses import dataclass

from app.core.config import load_yaml, settings
from app.domain.model.predictor import PRIORITY_LABELS, ModelPrediction
from app.schemas.triage import ConfidenceBand, DataQualityReport, RedFlagHitOut, RuleFiringOut

ABSTENTION_BANNER_TEXT = "Cannot assess safely. Send to nurse for immediate reassessment."


@dataclass
class ArbiterOutput:
    final_level: int
    priority_label: str
    recommended_department: str
    secondary_department: str | None
    confidence_band: ConfidenceBand
    is_abstained: bool
    abstention_banner: str | None
    abstention_reasons: list[str]
    degraded_mode: bool


def arbitrate_decision(
    *,
    data_quality: DataQualityReport,
    red_flags: list[RedFlagHitOut],
    fired_rules: list[RuleFiringOut],
    rule_min_level: int | None,
    rule_department: str | None,
    model_pred: ModelPrediction,
) -> ArbiterOutput:
    thresholds = load_yaml(settings.thresholds_path).get("abstention", {})
    min_conf = float(thresholds.get("min_confidence", 0.52))
    min_margin = float(thresholds.get("min_level_margin", 0.08))

    red_flag_min_level: int | None = None
    for rf in red_flags:
        if rf.min_level_hint is not None:
            if red_flag_min_level is None or rf.min_level_hint < red_flag_min_level:
                red_flag_min_level = rf.min_level_hint

    candidates = [lvl for lvl in (model_pred.predicted_level, rule_min_level, red_flag_min_level) if lvl is not None]
    fused_level = min(candidates) if candidates else 3

    abstention_reasons: list[str] = []

    # (a) Invalid critical vital or too many missing critical vitals without clear rule justification
    if data_quality.invalid_critical_count > 0:
        abstention_reasons.append("critical_vital_invalid")
    elif data_quality.missing_critical_count >= 3 and rule_min_level is None and not red_flags:
        abstention_reasons.append("critical_vitals_missing")

    # (b) Model unavailable without rule/red-flag basis
    degraded_mode = not model_pred.model_available
    if degraded_mode and rule_min_level is None and not red_flags:
        abstention_reasons.append("model_unavailable")

    # (c) Low calibrated confidence or narrow margin (when no deterministic rule already escalated to L1/L2)
    if model_pred.model_available and rule_min_level is None:
        if model_pred.confidence < min_conf or model_pred.margin_top2 < min_margin:
            abstention_reasons.append("low_confidence")

    # (d) Material conflict between model and rules (>= 2 levels apart where rules say urgent and model says non-urgent)
    if model_pred.predicted_level is not None and rule_min_level is not None:
        if model_pred.predicted_level - rule_min_level >= 3:
            abstention_reasons.append("signal_conflict")

    is_abstained = len(abstention_reasons) > 0
    if is_abstained:
        # Per PRD 4.7 / FR-AR-03: abstention queues at Level 2 (or Level 1 if a L1 rule already fired!)
        final_level = 1 if rule_min_level == 1 else 2
        abstention_banner = ABSTENTION_BANNER_TEXT
    else:
        final_level = fused_level
        abstention_banner = None

    if not model_pred.model_available:
        conf_band: ConfidenceBand = "low"
    elif model_pred.confidence >= 0.70 and not is_abstained:
        conf_band = "high"
    elif model_pred.confidence >= 0.52 and not is_abstained:
        conf_band = "medium"
    else:
        conf_band = "low"

    rec_dept = rule_department or model_pred.department_primary or "General Medicine"
    sec_dept = model_pred.department_secondary if rec_dept == model_pred.department_primary else model_pred.department_primary
    if sec_dept == rec_dept:
        sec_dept = None

    return ArbiterOutput(
        final_level=final_level,
        priority_label=PRIORITY_LABELS.get(final_level, "Urgent"),
        recommended_department=rec_dept,
        secondary_department=sec_dept,
        confidence_band=conf_band,
        is_abstained=is_abstained,
        abstention_banner=abstention_banner,
        abstention_reasons=abstention_reasons,
        degraded_mode=degraded_mode,
    )
