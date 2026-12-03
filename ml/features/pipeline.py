from __future__ import annotations

from typing import Any

import numpy as np
from scipy.sparse import hstack, csr_matrix


def build_single_feature_row(
    *,
    age_years: float,
    sex: str,
    vitals: dict[str, float | None],
    normalized_complaint: str,
    known_conditions: list[str],
    medications: list[str],
    red_flags: list[Any],
    vectorizer: Any,
):
    sbp = vitals.get("sbp")
    dbp = vitals.get("dbp")
    pulse = vitals.get("pulse")
    temp_c = vitals.get("temp_c")
    spo2 = vitals.get("spo2")

    shock_index = (pulse / sbp) if (pulse is not None and sbp is not None and sbp > 0) else 0.75
    pulse_pressure = (sbp - dbp) if (sbp is not None and dbp is not None) else 40.0

    num_feats = np.array([[
        float(age_years),
        1.0 if sex == "female" else 0.0,
        1.0 if sex == "male" else 0.0,
        float(sbp) if sbp is not None else 120.0,
        1.0 if sbp is None else 0.0,
        float(dbp) if dbp is not None else 80.0,
        1.0 if dbp is None else 0.0,
        float(pulse) if pulse is not None else 80.0,
        1.0 if pulse is None else 0.0,
        float(temp_c) if temp_c is not None else 37.0,
        1.0 if temp_c is None else 0.0,
        float(spo2) if spo2 is not None else 98.0,
        1.0 if spo2 is None else 0.0,
        float(shock_index),
        float(pulse_pressure),
        float(len(known_conditions)),
        float(len(medications)),
        float(len(red_flags)),
    ]], dtype=np.float32)

    text_feats = vectorizer.transform([normalized_complaint])
    return hstack([csr_matrix(num_feats), text_feats])
