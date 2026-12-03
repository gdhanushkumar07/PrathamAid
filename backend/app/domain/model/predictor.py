from __future__ import annotations

import pickle
from dataclasses import dataclass
from typing import Any

from app.core.config import load_yaml, settings
from app.schemas.triage import ModelSignalOut, RedFlagHitOut


PRIORITY_LABELS = {
    1: "Resuscitation",
    2: "Emergent",
    3: "Urgent",
    4: "Less Urgent",
    5: "Non-Urgent",
}


@dataclass
class ModelPrediction:
    model_available: bool
    is_demo_model: bool
    model_version: str
    level_probs: dict[int, float]
    predicted_level: int | None
    department_primary: str
    department_secondary: str | None
    emergency_probability: float | None
    confidence: float
    margin_top2: float
    signals: list[ModelSignalOut]


def _choose_cost_sensitive_level(level_probs: dict[int, float], emergency_prob: float) -> int:
    cost_cfg = load_yaml(settings.cost_matrix_path).get("costs", {})
    c_emerg_under = float(cost_cfg.get("emergency_under_triage_per_level", 20.0))
    c_non_over = float(cost_cfg.get("non_emergency_over_triage_per_level", 1.0))
    c_non_under = float(cost_cfg.get("non_emergency_under_triage_per_level", 2.0))

    best_level = 3
    best_cost = float("inf")
    for pred in range(1, 6):
        expected_cost = 0.0
        for true_lvl, p_lvl in level_probs.items():
            if pred > true_lvl:  # under-triaged
                diff = pred - true_lvl
                w = c_emerg_under if true_lvl <= 2 else c_non_under
                expected_cost += p_lvl * w * diff
            elif pred < true_lvl:  # over-triaged
                diff = true_lvl - pred
                expected_cost += p_lvl * c_non_over * diff
        # Extra emergency safety penalty if emergency_prob is meaningful
        if pred >= 3 and emergency_prob >= 0.05:
            expected_cost += emergency_prob * c_emerg_under * (pred - 2)
        if expected_cost < best_cost:
            best_cost = expected_cost
            best_level = pred
    return best_level


def run_model_inference(
    *,
    age_years: float,
    sex: str,
    vitals: dict[str, float | None],
    normalized_complaint: str,
    known_conditions: list[str],
    medications: list[str],
    red_flags: list[RedFlagHitOut],
    simulate_model_down: bool = False,
) -> ModelPrediction:
    if simulate_model_down:
        return ModelPrediction(
            model_available=False,
            is_demo_model=True,
            model_version="unavailable",
            level_probs={},
            predicted_level=None,
            department_primary="General Medicine",
            department_secondary=None,
            emergency_probability=None,
            confidence=0.0,
            margin_top2=0.0,
            signals=[
                ModelSignalOut(
                    signal="Model Service Unavailable",
                    impact="neutral",
                    detail="Degraded to deterministic safety rules + red-flag layer.",
                )
            ],
        )

    bundle_path = settings.model_artifact_dir / "model_bundle.pkl"
    if bundle_path.exists():
        try:
            with bundle_path.open("rb") as f:
                bundle = pickle.load(f)
            # Trained artifact path if user trains on HC-01 dataset
            return _predict_from_bundle(
                bundle=bundle,
                age_years=age_years,
                sex=sex,
                vitals=vitals,
                normalized_complaint=normalized_complaint,
                known_conditions=known_conditions,
                medications=medications,
                red_flags=red_flags,
            )
        except Exception:
            pass

    # Deterministic clinical-feature demo scorer (clearly marked is_demo_model=True)
    return _demo_clinical_scorer(
        age_years=age_years,
        vitals=vitals,
        normalized_complaint=normalized_complaint,
        known_conditions=known_conditions,
        red_flags=red_flags,
    )


def _predict_from_bundle(**kwargs: Any) -> ModelPrediction:
    bundle = kwargs["bundle"]
    from ml.features.pipeline import build_single_feature_row

    X = build_single_feature_row(
        age_years=kwargs["age_years"],
        sex=kwargs["sex"],
        vitals=kwargs["vitals"],
        normalized_complaint=kwargs["normalized_complaint"],
        known_conditions=kwargs["known_conditions"],
        medications=kwargs["medications"],
        red_flags=kwargs["red_flags"],
        vectorizer=bundle["tfidf"],
    )
    lvl_probs_arr = bundle["level_model"].predict_proba(X)[0]
    classes = list(bundle["level_model"].classes_)
    level_probs = {int(c): float(p) for c, p in zip(classes, lvl_probs_arr)}
    for lvl in range(1, 6):
        level_probs.setdefault(lvl, 0.0)

    emerg_prob = float(bundle["emergency_model"].predict_proba(X)[0][1])
    dept_probs = bundle["dept_model"].predict_proba(X)[0]
    dept_classes = list(bundle["dept_model"].classes_)
    dept_sorted = sorted(zip(dept_classes, dept_probs), key=lambda x: x[1], reverse=True)
    dept_primary = str(dept_sorted[0][0])
    dept_secondary = str(dept_sorted[1][0]) if len(dept_sorted) > 1 and (dept_sorted[0][1] - dept_sorted[1][1]) < 0.15 else None

    pred_level = _choose_cost_sensitive_level(level_probs, emerg_prob)
    sorted_p = sorted(level_probs.values(), reverse=True)
    conf = sorted_p[0]
    margin = sorted_p[0] - sorted_p[1] if len(sorted_p) > 1 else sorted_p[0]

    return ModelPrediction(
        model_available=True,
        is_demo_model=False,
        model_version=str(bundle.get("version", "hc01-lgbm-v1")),
        level_probs=level_probs,
        predicted_level=pred_level,
        department_primary=dept_primary,
        department_secondary=dept_secondary,
        emergency_probability=round(emerg_prob, 4),
        confidence=round(conf, 4),
        margin_top2=round(margin, 4),
        signals=[
            ModelSignalOut(
                signal="Trained Clinical Model",
                impact="increases_urgency" if pred_level <= 2 else "neutral",
                detail=f"Calibrated emergency probability {emerg_prob:.1%}; cost-optimal level {pred_level}.",
            )
        ],
    )


def _demo_clinical_scorer(
    *,
    age_years: float,
    vitals: dict[str, float | None],
    normalized_complaint: str,
    known_conditions: list[str],
    red_flags: list[RedFlagHitOut],
) -> ModelPrediction:
    score = 0.0
    signals: list[ModelSignalOut] = []

    spo2 = vitals.get("spo2")
    sbp = vitals.get("sbp")
    pulse = vitals.get("pulse")
    temp_c = vitals.get("temp_c")

    if spo2 is not None:
        if spo2 < 90:
            score += 4.0
            signals.append(ModelSignalOut(signal="Low SpO2", impact="increases_urgency", detail=f"SpO2 {spo2:.0f}% indicates significant hypoxemia."))
        elif spo2 < 94:
            score += 2.0
            signals.append(ModelSignalOut(signal="Borderline SpO2", impact="increases_urgency", detail=f"SpO2 {spo2:.0f}% is mildly reduced."))

    if sbp is not None and pulse is not None and sbp > 0:
        shock_index = pulse / sbp
        if shock_index >= 1.0 or sbp < 90:
            score += 3.2
            signals.append(ModelSignalOut(signal="Elevated Shock Index / Hypotension", impact="increases_urgency", detail=f"Pulse/SBP ratio {shock_index:.2f} (BP {sbp:.0f}, HR {pulse:.0f})."))
        elif sbp >= 180:
            score += 2.1
            signals.append(ModelSignalOut(signal="Hypertensive Urgency", impact="increases_urgency", detail=f"Systolic BP {sbp:.0f} mmHg is markedly elevated."))

    if temp_c is not None:
        if temp_c >= 39.5 or temp_c < 35.5:
            score += 1.8
            signals.append(ModelSignalOut(signal="Abnormal Temperature", impact="increases_urgency", detail=f"Temperature {temp_c:.1f} °C."))
        elif temp_c >= 38.0:
            score += 0.9
            signals.append(ModelSignalOut(signal="Fever", impact="increases_urgency", detail=f"Temperature {temp_c:.1f} °C."))

    if red_flags:
        score += 3.0 + 0.8 * min(len(red_flags), 3)
        signals.append(
            ModelSignalOut(
                signal="Red-Flag Symptoms",
                impact="increases_urgency",
                detail=f"Detected: {', '.join(rf.label for rf in red_flags)}.",
            )
        )

    if age_years >= 70 or age_years < 1:
        score += 0.8
        signals.append(ModelSignalOut(signal="Vulnerable Age Band", impact="increases_urgency", detail=f"Age {age_years:g} yrs increases clinical risk."))

    if any(k in normalized_complaint for k in ("mild", "cold", "cough", "checkup", "refill", "prescription", "itching", "rash")):
        if not red_flags:
            score -= 0.7
            signals.append(ModelSignalOut(signal="Low-Acuity Presentation", impact="decreases_urgency", detail="Complaint suggests routine/mild outpatient presentation."))

    if len(known_conditions) >= 2:
        score += 0.5
        signals.append(ModelSignalOut(signal="Comorbidity Burden", impact="increases_urgency", detail=f"{len(known_conditions)} known chronic conditions."))

    if not signals:
        signals.append(ModelSignalOut(signal="Baseline Vitals", impact="neutral", detail="No extreme vital deviations detected by heuristic scorer."))

    # Map continuous score to calibrated-like level distribution
    if score >= 6.0:
        probs = {1: 0.62, 2: 0.28, 3: 0.08, 4: 0.015, 5: 0.005}
        emerg_prob = 0.89
    elif score >= 3.5:
        probs = {1: 0.14, 2: 0.61, 3: 0.20, 4: 0.04, 5: 0.01}
        emerg_prob = 0.68
    elif score >= 1.8:
        probs = {1: 0.03, 2: 0.16, 3: 0.62, 4: 0.16, 5: 0.03}
        emerg_prob = 0.14
    elif score >= 0.6:
        probs = {1: 0.01, 2: 0.05, 3: 0.24, 4: 0.54, 5: 0.16}
        emerg_prob = 0.03
    else:
        # Check if complaint is very vague/short -> lower confidence so abstention can trigger when vitals missing
        if len(normalized_complaint) < 5:
            probs = {1: 0.05, 2: 0.22, 3: 0.30, 4: 0.25, 5: 0.18}
            emerg_prob = 0.12
        else:
            probs = {1: 0.005, 2: 0.025, 3: 0.12, 4: 0.30, 5: 0.55}
            emerg_prob = 0.015

    pred_level = _choose_cost_sensitive_level(probs, emerg_prob)
    sorted_p = sorted(probs.values(), reverse=True)
    conf = sorted_p[0]
    margin = sorted_p[0] - sorted_p[1]

    # Department mapping
    dept_primary = "General Medicine"
    dept_secondary: str | None = None
    for rf in red_flags:
        if rf.department_hint:
            dept_primary = rf.department_hint
            break
    if dept_primary == "General Medicine":
        if age_years < 14:
            dept_primary = "Pediatrics"
        elif any(w in normalized_complaint for w in ("fracture", "sprain", "joint", "knee", "back pain", "bone")):
            dept_primary = "Orthopedics"
            dept_secondary = "General Medicine"
        elif any(w in normalized_complaint for w in ("rash", "itching", "skin", "allergy")):
            dept_primary = "Dermatology"
            dept_secondary = "General Medicine"
        elif any(w in normalized_complaint for w in ("ear", "throat", "tonsil", "sinus", "nose")):
            dept_primary = "ENT"
            dept_secondary = "General Medicine"
        elif any(w in normalized_complaint for w in ("pregnant", "period", "pelvic", "obstetric")):
            dept_primary = "OB/GYN"

    return ModelPrediction(
        model_available=True,
        is_demo_model=True,
        model_version="demo-clinical-heuristic-v1",
        level_probs=probs,
        predicted_level=pred_level,
        department_primary=dept_primary,
        department_secondary=dept_secondary,
        emergency_probability=round(emerg_prob, 4),
        confidence=round(conf, 4),
        margin_top2=round(margin, 4),
        signals=signals[:4],
    )
