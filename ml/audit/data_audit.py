from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd


def audit_dataset(csv_path: Path, out_path: Path | None = None) -> dict[str, Any]:
    """Phase 0 data and language audit for HC-01 synthetic intake records."""
    df = pd.read_csv(csv_path)
    report: dict[str, Any] = {
        "row_count": int(len(df)),
        "columns": list(df.columns),
        "missing_rates": {col: round(float(df[col].isna().mean()), 4) for col in df.columns},
    }

    for col in ("triage_level", "department", "is_emergency"):
        if col in df.columns:
            report[f"{col}_distribution"] = df[col].value_counts(dropna=False).to_dict()

    if "chief_complaint" in df.columns:
        complaints = df["chief_complaint"].fillna("").astype(str)
        report["duplicate_complaint_rate"] = round(float(1.0 - complaints.nunique() / max(1, len(complaints))), 4)
        report["has_devanagari"] = int(complaints.str.contains(r"[\u0900-\u097F]", regex=True).sum())
        report["has_telugu"] = int(complaints.str.contains(r"[\u0C00-\u0C7F]", regex=True).sum())

    if "temperature" in df.columns:
        temps = pd.to_numeric(df["temperature"], errors="coerce")
        report["temp_probable_fahrenheit_count"] = int(((temps >= 85) & (temps <= 110)).sum())

    if out_path:
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(report, indent=2), encoding="utf-8")

    return report


if __name__ == "__main__":
    raw = Path(__file__).resolve().parents[2] / "data" / "raw" / "hc01_train.csv"
    if raw.exists():
        res = audit_dataset(raw, Path(__file__).resolve().parents[2] / "data" / "interim" / "audit_report.json")
        print(json.dumps(res, indent=2))
    else:
        print(f"Dataset not found at {raw}. Place HC-01 CSV at data/raw/hc01_train.csv to run Phase 0 audit.")
