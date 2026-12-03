from __future__ import annotations

from app.core.config import load_yaml, settings
from app.schemas.triage import DataQualityReport, TriageIntakeRequest, VitalValidationResult


def validate_intake_vitals(req: TriageIntakeRequest) -> tuple[DataQualityReport, dict[str, float | None]]:
    thresholds = load_yaml(settings.thresholds_path).get("vitals_ranges", {})
    sbp_min = float(thresholds.get("sbp_min", 1))
    sbp_max = float(thresholds.get("sbp_max", 300))
    dbp_min = float(thresholds.get("dbp_min", 1))
    dbp_max = float(thresholds.get("dbp_max", 200))
    pulse_min = float(thresholds.get("pulse_min", 1))
    pulse_max = float(thresholds.get("pulse_max", 250))
    temp_c_min = float(thresholds.get("temp_c_min", 30.0))
    temp_c_max = float(thresholds.get("temp_c_max", 45.0))
    temp_f_min = float(thresholds.get("temp_f_heuristic_min", 85.0))
    temp_f_max = float(thresholds.get("temp_f_heuristic_max", 110.0))
    spo2_min = float(thresholds.get("spo2_min", 50.0))
    spo2_max = float(thresholds.get("spo2_max", 100.0))

    vitals: dict[str, VitalValidationResult] = {}
    warnings: list[str] = []
    errors: list[str] = []
    normalized: dict[str, float | None] = {
        "sbp": None,
        "dbp": None,
        "pulse": None,
        "temp_c": None,
        "spo2": None,
    }

    # SBP
    if req.sbp is None:
        vitals["sbp"] = VitalValidationResult(vital="sbp", unit="mmHg", status="missing", message="Not measured")
    elif req.sbp <= 0 or req.sbp < sbp_min or req.sbp > sbp_max:
        vitals["sbp"] = VitalValidationResult(
            vital="sbp", raw_value=req.sbp, unit="mmHg", status="invalid",
            message=f"Impossible SBP ({req.sbp} mmHg). Expected {sbp_min:.0f}-{sbp_max:.0f}."
        )
        errors.append(f"Invalid Systolic BP: {req.sbp} mmHg")
    else:
        normalized["sbp"] = float(req.sbp)
        vitals["sbp"] = VitalValidationResult(vital="sbp", raw_value=req.sbp, normalized_value=float(req.sbp), unit="mmHg", status="valid")

    # DBP
    if req.dbp is None:
        vitals["dbp"] = VitalValidationResult(vital="dbp", unit="mmHg", status="missing", message="Not measured")
    elif req.dbp <= 0 or req.dbp < dbp_min or req.dbp > dbp_max:
        vitals["dbp"] = VitalValidationResult(
            vital="dbp", raw_value=req.dbp, unit="mmHg", status="invalid",
            message=f"Impossible DBP ({req.dbp} mmHg). Expected {dbp_min:.0f}-{dbp_max:.0f}."
        )
        errors.append(f"Invalid Diastolic BP: {req.dbp} mmHg")
    else:
        normalized["dbp"] = float(req.dbp)
        vitals["dbp"] = VitalValidationResult(vital="dbp", raw_value=req.dbp, normalized_value=float(req.dbp), unit="mmHg", status="valid")

    # Systolic > Diastolic cross-check
    if normalized["sbp"] is not None and normalized["dbp"] is not None and normalized["sbp"] <= normalized["dbp"]:
        msg = f"Systolic BP ({normalized['sbp']:.0f}) must exceed Diastolic BP ({normalized['dbp']:.0f})."
        vitals["sbp"].status = "invalid"
        vitals["sbp"].message = msg
        vitals["dbp"].status = "invalid"
        vitals["dbp"].message = msg
        normalized["sbp"] = None
        normalized["dbp"] = None
        errors.append(msg)

    # Pulse
    if req.pulse is None:
        vitals["pulse"] = VitalValidationResult(vital="pulse", unit="bpm", status="missing", message="Not measured")
    elif req.pulse <= 0 or req.pulse < pulse_min or req.pulse > pulse_max:
        vitals["pulse"] = VitalValidationResult(
            vital="pulse", raw_value=req.pulse, unit="bpm", status="invalid",
            message=f"Impossible Pulse ({req.pulse} bpm). Expected {pulse_min:.0f}-{pulse_max:.0f}."
        )
        errors.append(f"Invalid Pulse: {req.pulse} bpm")
    else:
        normalized["pulse"] = float(req.pulse)
        vitals["pulse"] = VitalValidationResult(vital="pulse", raw_value=req.pulse, normalized_value=float(req.pulse), unit="bpm", status="valid")

    # Temperature with F/C heuristic (FR-DQ-03)
    if req.temperature is None:
        vitals["temp_c"] = VitalValidationResult(vital="temp_c", unit=req.temperature_unit, status="missing", message="Not measured")
    else:
        raw_t = float(req.temperature)
        if req.temperature_unit == "F":
            temp_c = round((raw_t - 32.0) * 5.0 / 9.0, 2)
            if temp_c < temp_c_min or temp_c > temp_c_max:
                vitals["temp_c"] = VitalValidationResult(
                    vital="temp_c", raw_value=raw_t, unit="F", status="invalid",
                    message=f"Impossible temperature ({raw_t} °F -> {temp_c} °C)."
                )
                errors.append(f"Invalid Temperature: {raw_t} °F")
            else:
                normalized["temp_c"] = temp_c
                vitals["temp_c"] = VitalValidationResult(
                    vital="temp_c", raw_value=raw_t, normalized_value=temp_c, unit="F", status="valid",
                    message=f"Converted {raw_t} °F to {temp_c} °C"
                )
        else:
            # C selected, check if probable Fahrenheit entry (85..110)
            if temp_f_min <= raw_t <= temp_f_max:
                temp_c = round((raw_t - 32.0) * 5.0 / 9.0, 2)
                normalized["temp_c"] = temp_c
                msg = f"Entered {raw_t} °C; probable Fahrenheit. Converted to {temp_c} °C — confirm unit."
                vitals["temp_c"] = VitalValidationResult(
                    vital="temp_c", raw_value=raw_t, normalized_value=temp_c, unit="C",
                    status="ambiguous_unit", message=msg
                )
                warnings.append(msg)
            elif raw_t < temp_c_min or raw_t > temp_c_max:
                vitals["temp_c"] = VitalValidationResult(
                    vital="temp_c", raw_value=raw_t, unit="C", status="invalid",
                    message=f"Impossible temperature ({raw_t} °C). Expected {temp_c_min:.0f}-{temp_c_max:.0f} °C."
                )
                errors.append(f"Invalid Temperature: {raw_t} °C")
            else:
                normalized["temp_c"] = raw_t
                vitals["temp_c"] = VitalValidationResult(vital="temp_c", raw_value=raw_t, normalized_value=raw_t, unit="C", status="valid")

    # SpO2
    if req.spo2 is None:
        vitals["spo2"] = VitalValidationResult(vital="spo2", unit="%", status="missing", message="Not measured")
    elif req.spo2 < spo2_min or req.spo2 > spo2_max:
        vitals["spo2"] = VitalValidationResult(
            vital="spo2", raw_value=req.spo2, unit="%", status="invalid",
            message=f"Impossible SpO2 ({req.spo2}%). Expected {spo2_min:.0f}-{spo2_max:.0f}%."
        )
        errors.append(f"Invalid SpO2: {req.spo2}%")
    else:
        normalized["spo2"] = float(req.spo2)
        vitals["spo2"] = VitalValidationResult(vital="spo2", raw_value=req.spo2, normalized_value=float(req.spo2), unit="%", status="valid")

    # Cross-check pulse & SpO2
    if normalized["spo2"] is not None and normalized["spo2"] < 88 and normalized["pulse"] is not None and normalized["pulse"] < 60:
        warnings.append("Low SpO2 with low pulse — verify probe placement and re-measure.")

    missing_critical = sum(1 for k in ("sbp", "dbp", "pulse", "temp_c", "spo2") if vitals[k].status == "missing")
    invalid_critical = sum(1 for k in ("sbp", "dbp", "pulse", "temp_c", "spo2") if vitals[k].status == "invalid")
    ambiguous_count = sum(1 for k in ("sbp", "dbp", "pulse", "temp_c", "spo2") if vitals[k].status == "ambiguous_unit")

    if invalid_critical > 0:
        badge = "red"
    elif missing_critical >= 2 or ambiguous_count > 0 or len(warnings) > 0:
        badge = "amber"
    elif missing_critical == 1:
        badge = "amber"
        warnings.append("One critical vital was not measured.")
    else:
        badge = "green"

    report = DataQualityReport(
        badge=badge,
        vitals=vitals,
        warnings=warnings,
        errors=errors,
        requires_remeasurement=invalid_critical > 0 or ambiguous_count > 0,
        missing_critical_count=missing_critical,
        invalid_critical_count=invalid_critical,
    )
    return report, normalized
