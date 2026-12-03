from __future__ import annotations

import sys
from pathlib import Path

from fastapi.testclient import TestClient

BACKEND_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_DIR))

from app.domain.rules.engine import SafeRuleEvaluator, load_validated_rules  # noqa: E402
from app.main import app  # noqa: E402


def _login(client: TestClient, identifier: str, password: str) -> str:
    res = client.post("/api/v1/auth/login", json={"identifier": identifier, "password": password})
    assert res.status_code == 200, res.text
    return res.json()["token"]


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
        assert SafeRuleEvaluator(pos_ctx, set(pos.get("flags", []))).evaluate(rule["condition"]) is True
        assert SafeRuleEvaluator(neg_ctx, set(neg.get("flags", []))).evaluate(rule["condition"]) is False


def test_rbac_and_triage_workflow_for_all_roles(firestore_emulator):
    with TestClient(app) as client:
        # Unauthenticated request must fail with 401
        assert client.get("/api/v1/queue").status_code == 401

        # 1. NURSE: sign in, triage, override, blocked from admin/doctor endpoints
        nurse_tok = _login(client, "nurse@prathamaid.org", "Nurse@123")
        nurse_hdr = {"Authorization": f"Bearer {nurse_tok}"}

        assert client.get("/api/v1/rules", headers=nurse_hdr).status_code == 403
        assert client.get("/api/v1/audit", headers=nurse_hdr).status_code == 403
        assert client.post("/api/v1/queue/call-next", json={}, headers=nurse_hdr).status_code == 403

        resp = client.post(
            "/api/v1/triage",
            headers={**nurse_hdr, "Idempotency-Key": "test-cp-1"},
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
            },
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["final_level"] <= 2
        assert data["recommended_department"] == "Cardiology"

        # Lowering override without reason -> 422
        assert (
            client.post(
                f"/api/v1/decisions/{data['decision_id']}/override",
                headers=nurse_hdr,
                json={"new_level": 4},
            ).status_code
            == 422
        )

        # Lowering override with reason -> 200
        ov_ok = client.post(
            f"/api/v1/decisions/{data['decision_id']}/override",
            headers=nurse_hdr,
            json={"new_level": 3, "reason_code": "chronic_baseline", "reason_text": "ECG normal, musculoskeletal."},
        )
        assert ov_ok.status_code == 200

        replay = client.get(f"/api/v1/decisions/{data['decision_id']}/replay", headers=nurse_hdr)
        assert replay.status_code == 200
        assert replay.json() == data

        # 2. DOCTOR: sign in, call next, complete, blocked from triage & admin rules
        doc_tok = _login(client, "doctor@prathamaid.org", "Doctor@123")
        doc_hdr = {"Authorization": f"Bearer {doc_tok}"}

        assert client.get("/api/v1/rules", headers=doc_hdr).status_code == 403
        assert client.post("/api/v1/triage", headers=doc_hdr, json={"age_years": 30, "chief_complaint": "cough"}).status_code == 403

        call_resp = client.post("/api/v1/queue/call-next", headers=doc_hdr, json={})
        assert call_resp.status_code == 200
        claimed_visit = call_resp.json()["visit_id"]
        assert call_resp.json()["assigned_doctor"] == "Dr. Arjun"

        assert client.post(f"/api/v1/visits/{claimed_visit}/complete", headers=doc_hdr, json={}).status_code == 200

        # 3. SUPERVISOR: read-only operational metrics, blocked from writes & audit
        sup_tok = _login(client, "supervisor@prathamaid.org", "Supervisor@123")
        sup_hdr = {"Authorization": f"Bearer {sup_tok}"}

        m_sup = client.get("/api/v1/metrics", headers=sup_hdr)
        assert m_sup.status_code == 200
        assert m_sup.json()["ml_evaluation"] is None
        assert client.get("/api/v1/audit", headers=sup_hdr).status_code == 403
        assert client.post("/api/v1/queue/call-next", headers=sup_hdr, json={}).status_code == 403

        # 4. ADMIN: full access to metrics, rules, audit, users
        adm_tok = _login(client, "admin@prathamaid.org", "Admin@123")
        adm_hdr = {"Authorization": f"Bearer {adm_tok}"}

        m_adm = client.get("/api/v1/metrics", headers=adm_hdr)
        assert m_adm.status_code == 200
        assert m_adm.json()["ml_evaluation"] is not None
        assert client.get("/api/v1/rules", headers=adm_hdr).status_code == 200
        assert client.get("/api/v1/audit", headers=adm_hdr).status_code == 200
        assert client.get("/api/v1/auth/users", headers=adm_hdr).status_code == 200

        # 5. LOGOUT invalidates session
        assert client.post("/api/v1/auth/logout", headers=nurse_hdr).status_code == 200
        assert client.get("/api/v1/queue", headers=nurse_hdr).status_code == 401
