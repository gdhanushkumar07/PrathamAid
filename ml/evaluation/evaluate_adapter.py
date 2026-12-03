from __future__ import annotations

import math
from typing import Any

import numpy as np


def wilson_ci(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    if n == 0:
        return (0.0, 0.0)
    p = k / n
    denom = 1.0 + z * z / n
    center = (p + z * z / (2 * n)) / denom
    margin = (z * math.sqrt((p * (1 - p) + z * z / (4 * n)) / n)) / denom
    return (round(max(0.0, center - margin), 4), round(min(1.0, center + margin), 4))


def compute_asymmetric_cost(
    y_true_level: np.ndarray,
    y_pred_level: np.ndarray,
    y_true_emerg: np.ndarray,
    miss_multiplier: float = 20.0,
) -> float:
    total = 0.0
    n = len(y_true_level)
    for t_lvl, p_lvl, is_e in zip(y_true_level, y_pred_level, y_true_emerg):
        if p_lvl > t_lvl:
            diff = int(p_lvl - t_lvl)
            total += (miss_multiplier if is_e else 2.0) * diff
        elif p_lvl < t_lvl:
            total += 1.0 * int(t_lvl - p_lvl)
    return round(total / max(1, n), 4)


def compute_evaluation_report(
    *,
    y_true_level: np.ndarray,
    y_pred_level: np.ndarray,
    y_true_emerg: np.ndarray,
    y_pred_emerg_prob: np.ndarray,
    y_true_dept: np.ndarray,
    y_pred_dept: np.ndarray,
    emerg_threshold: float = 0.0476,
) -> dict[str, Any]:
    emerg_pred = (y_pred_emerg_prob >= emerg_threshold).astype(int)
    tp = int(((y_true_emerg == 1) & (emerg_pred == 1)).sum())
    fn = int(((y_true_emerg == 1) & (emerg_pred == 0)).sum())
    n_emerg = tp + fn
    recall = round(tp / max(1, n_emerg), 4)
    ci_low, ci_high = wilson_ci(tp, n_emerg)

    under_triage = int((y_pred_level > y_true_level).sum())
    over_triage = int((y_pred_level < y_true_level).sum())
    n = len(y_true_level)

    cm = []
    for t in range(1, 6):
        row: dict[str, Any] = {"true_level": f"L{t}"}
        for p in range(1, 6):
            row[f"L{p}"] = int(((y_true_level == t) & (y_pred_level == p)).sum())
        cm.append(row)

    return {
        "is_demo_dataset": False,
        "emergency_recall": recall,
        "emergency_recall_ci_low": ci_low,
        "emergency_recall_ci_high": ci_high,
        "asymmetric_cost_per_patient": compute_asymmetric_cost(y_true_level, y_pred_level, y_true_emerg, 20.0),
        "asymmetric_cost_sensitivity": {
            "10x": compute_asymmetric_cost(y_true_level, y_pred_level, y_true_emerg, 10.0),
            "20x": compute_asymmetric_cost(y_true_level, y_pred_level, y_true_emerg, 20.0),
            "40x": compute_asymmetric_cost(y_true_level, y_pred_level, y_true_emerg, 40.0),
        },
        "under_triage_count": under_triage,
        "under_triage_rate": round(under_triage / max(1, n), 4),
        "over_triage_rate": round(over_triage / max(1, n), 4),
        "department_accuracy": round(float((y_true_dept == y_pred_dept).mean()), 4),
        "confusion_matrix": cm,
    }


def to_official_evaluate_format(
    record_ids: list[str],
    pred_levels: list[int],
    pred_depts: list[str],
    pred_emerg_flags: list[bool],
    abstained: list[bool],
) -> list[dict[str, Any]]:
    """Adapter converting internal predictions to the official evaluate.py contract (PRD Section 8.6)."""
    return [
        {
            "id": rid,
            "triage_level": lvl,
            "department": dept,
            "is_emergency": emerg,
            "abstained": abst,
        }
        for rid, lvl, dept, emerg, abst in zip(record_ids, pred_levels, pred_depts, pred_emerg_flags, abstained)
    ]
