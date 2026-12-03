from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

BACKEND_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_DIR))
os.environ["DATABASE_URL"] = "sqlite:///:memory:"

from app.core.config import load_yaml, settings  # noqa: E402
from app.domain.rules.engine import SafeRuleEvaluator, evaluate_safety_rules, load_validated_rules  # noqa: E402
from app.main import app  # noqa: E402


def test_yaml_rules_schema_and_self_tests():
    data, checksum = load_validated_rules()
    assert len(checksum) == 16
    for rule in data["rules"]:
        pos = rule["positive_test"]
        neg = rule["negative_test"]

        pos_ctx = {
            "age_years": pos.get("age_years", 30),
            "sbp": pos.get("sbp"),
            "dbp": pos.get("dbp"),
            "pulse": pos.get("pulse"),
            "temp_c": pos.get("temp_c"),
            "spo2": pos.get("spo2"),
        }
        neg_ctx = {
            "age_years": neg.get("age_years", 30),
            "sbp": neg.get("sbp"),
            "dbp": neg.get("dbp"),
            "pulse": neg.get("pulse"),
            "temp_c": neg.get("temp_c"),
            "spo2": neg.get("spo2"),
        }
        assert SafeRuleEvaluator(pos_ctx, set(pos.get("flags", []))).evaluate(rule["condition"]) is True, f"{rule['rule_id']} positive_test failed"
        assert SafeRuleEvaluator(neg_ctx, set(neg.get("flags", []))).evaluate(rule["condition"]) is False, f"{rule['rule_id']} negative_test failed"


def test_triage_pipeline_and_safety_invariants():
    with TestClient(app) as client:
        # 1. Chest pain in Hindi transliteration -> must escalate to Level 2 or 1, Cardiology
        resp = client.post(
            "/api/v1/triage",
            headers={"Idempotency-Key": "test-cp-1"},
            json={
                "age_years": 55,
                "sex": "male",
                "sbp": 100,
                "dbp": 70,
                "pulse": 116,
                "temperature": 37.0,
                "temperature_unit": "C",
                "spo2": 94,
                "chief_complaint": "Seene mein dard aur paseena",
                "known_conditions": [],
                "medications": [],
            },
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["final_level"] <= 2
        assert data["recommended_department"] == "Cardiology"
        assert any(r["rule_id"] == "R-CP-01" for r in data["fired_rules"])

        # 2. Idempotency check
        resp2 = client.post(
            "/api/v1/triage",
            headers={"Idempotency-Key": "test-cp-1"},
            json={
                "age_years": 55,
                "sex": "male",
                "sbp": 100,
                "dbp": 70,
                "pulse": 116,
                "temperature": 37.0,
                "temperature_unit": "C",
                "spo2": 94,
                "chief_complaint": "Seene mein dard aur paseena",
                "known_conditions": [],
                "medications": [],
            },
        )
        assert resp2.json()["visit_id"] == data["visit_id"]

        # 3. Invalid SpO2 -> must abstain at Level 2 with exact banner
        resp_abst = client.post(
            "/api/v1/triage",
            json={
                "age_years": 30,
                "sex": "female",
                "sbp": 120,
                "dbp": 80,
                "pulse": 80,
                "temperature": 37.0,
                "temperature_unit": "C",
                "spo2": 20,
                "chief_complaint": "Mild headache",
            },
        )
        assert resp_abst.status_code == 200
        abst = resp_abst.json()
        assert abst["is_abstained"] is True
        assert abst["final_level"] == 2
        assert abst["abstention_banner"] == "Cannot assess safely. Send to nurse for immediate reassessment."
        assert abst["data_quality"]["badge"] == "red"

        # 4. Lowering override without reason -> 422
        resp_ov_fail = client.post(
            f"/api/v1/decisions/{data['decision_id']}/override",
            json={"new_level": 4, "actor_name": "Nurse A", "actor_role": "nurse"},
        )
        assert resp_ov_fail.status_code == 422

        # 5. Lowering override with reason -> 200 and flagged for review
        resp_ov_ok = client.post(
            f"/api/v1/decisions/{data['decision_id']}/override",
            json={
                "new_level": 3,
                "reason_code": "chronic_baseline",
                "reason_text": "Patient has known musculoskeletal chest pain, ECG normal.",
                "actor_name": "Nurse A",
                "actor_role": "nurse",
            },
        )
        assert resp_ov_ok.status_code == 200
        assert resp_ov_ok.json()["overridden_below_rule"] is True
        assert resp_ov_ok.json()["needs_review"] is True

        # 6. Call next patient atomically
        call_resp = client.post("/api/v1/queue/call-next", json={"doctor_name": "Dr. Rao"})
        assert call_resp.status_code == 200
        claimed_visit = call_resp.json()["visit_id"]

        # 7. Complete consultation
        comp_resp = client.post(f"/api/v1/visits/{claimed_visit}/complete", json={"doctor_name": "Dr. Rao"})
        assert comp_resp.status_code == 200
