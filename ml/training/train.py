from __future__ import annotations

import hashlib
import json
import pickle
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.calibration import CalibratedClassifierCV
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import StratifiedGroupKFold

from ml.evaluation.evaluate_adapter import compute_evaluation_report
from ml.features.pipeline import build_single_feature_row


def train_pipeline(csv_path: Path, artifact_dir: Path) -> None:
    """
    Train calibrated 3-head triage model (level, department, emergency) on HC-01 dataset.
    Uses StratifiedGroupKFold grouped by normalized complaint to prevent near-duplicate leakage.
    """
    df = pd.read_csv(csv_path)
    df["complaint_norm"] = df["chief_complaint"].fillna("").astype(str).str.lower().str.strip()

    tfidf = TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), max_features=3000, sublinear_tf=True)
    tfidf.fit(df["complaint_norm"])

    rows = []
    for _, r in df.iterrows():
        vitals = {
            "sbp": None if pd.isna(r.get("sbp")) else float(r["sbp"]),
            "dbp": None if pd.isna(r.get("dbp")) else float(r["dbp"]),
            "pulse": None if pd.isna(r.get("pulse")) else float(r["pulse"]),
            "temp_c": None if pd.isna(r.get("temp_c")) else float(r["temp_c"]),
            "spo2": None if pd.isna(r.get("spo2")) else float(r["spo2"]),
        }
        rows.append(
            build_single_feature_row(
                age_years=float(r["age_years"]),
                sex=str(r.get("sex", "unknown")),
                vitals=vitals,
                normalized_complaint=r["complaint_norm"],
                known_conditions=[],
                medications=[],
                red_flags=[],
                vectorizer=tfidf,
            )
        )

    from scipy.sparse import vstack

    X = vstack(rows)
    y_level = df["triage_level"].astype(int).to_numpy()
    y_emerg = df["is_emergency"].astype(int).to_numpy()
    y_dept = df["department"].astype(str).to_numpy()
    groups = df["complaint_norm"].to_numpy()

    splitter = StratifiedGroupKFold(n_splits=5)
    train_idx, test_idx = next(splitter.split(X, y_emerg, groups))

    X_train, X_test = X[train_idx], X[test_idx]
    level_model = CalibratedClassifierCV(LogisticRegression(max_iter=500, class_weight="balanced"), method="isotonic", cv=3)
    level_model.fit(X_train, y_level[train_idx])

    emergency_model = CalibratedClassifierCV(LogisticRegression(max_iter=500, class_weight="balanced"), method="isotonic", cv=3)
    emergency_model.fit(X_train, y_emerg[train_idx])

    dept_model = LogisticRegression(max_iter=500, class_weight="balanced")
    dept_model.fit(X_train, y_dept[train_idx])

    # Evaluate on held-out test fold
    emerg_probs = emergency_model.predict_proba(X_test)[:, 1]
    pred_levels = level_model.predict(X_test)
    pred_depts = dept_model.predict(X_test)

    report = compute_evaluation_report(
        y_true_level=y_level[test_idx],
        y_pred_level=pred_levels,
        y_true_emerg=y_emerg[test_idx],
        y_pred_emerg_prob=emerg_probs,
        y_true_dept=y_dept[test_idx],
        y_pred_dept=pred_depts,
    )

    artifact_dir.mkdir(parents=True, exist_ok=True)
    bundle = {
        "version": "hc01-calibrated-v1",
        "tfidf": tfidf,
        "level_model": level_model,
        "emergency_model": emergency_model,
        "dept_model": dept_model,
    }
    bundle_path = artifact_dir / "model_bundle.pkl"
    with bundle_path.open("wb") as f:
        pickle.dump(bundle, f)

    checksum = hashlib.sha256(bundle_path.read_bytes()).hexdigest()[:16]
    report["artifact_checksum"] = checksum
    (artifact_dir / "eval_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"Trained model saved to {bundle_path} (checksum={checksum})")


if __name__ == "__main__":
    root = Path(__file__).resolve().parents[2]
    raw_csv = root / "data" / "raw" / "hc01_train.csv"
    if raw_csv.exists():
        train_pipeline(raw_csv, root / "ml" / "artifacts")
    else:
        print(f"Dataset not found at {raw_csv}. Place HC-01 CSV at data/raw/hc01_train.csv to train.")
