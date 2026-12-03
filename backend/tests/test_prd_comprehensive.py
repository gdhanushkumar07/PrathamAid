from __future__ import annotations

import random
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from fastapi.testclient import TestClient

BACKEND_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_DIR))

from app.domain.arbiter.arbiter import arbitrate_decision  # noqa: E402
from app.domain.model.predictor import run_model_inference  # noqa: E402
from app.domain.redflags.detector import detect_red_flags  # noqa: E402
from app.domain.rules.engine import evaluate_safety_rules  # noqa: E402
from app.domain.text.normalizer import normalize_complaint  # noqa: E402
from app.domain.validation.validator import validate_intake_vitals  # noqa: E402
from app.main import app  # noqa: E402
from app.schemas.triage import TriageIntakeRequest  # noqa: E402


def _login(client: TestClient, identifier: str, password: str) -> dict[str, str]:
    res = client.post("/api/v1/auth/login", json={"identifier": identifier, "password": password})
    assert res.status_code == 200
    return {"Authorization": f"Bearer {res.json()['token']}"}


def test_data_quality_edge_cases():
    # BP = 0 -> invalid
    dq, norm = validate_intake_vitals(
        TriageIntakeRequest(age_years=40, sbp=0, dbp=80, pulse=80, temperature=37.0, spo2=98, chief_complaint="Dizziness")
    )
    assert dq.vitals["sbp"].status == "invalid"
    assert norm["sbp"] is None
    assert dq.badge == "red"

    # Temperature 96 in C mode -> ambiguous_unit, converted to 35.56 C
    dq_t, norm_t = validate_intake_vitals(
        TriageIntakeRequest(age_years=40, sbp=120, dbp=80, pulse=80, temperature=96, temperature_unit="C", spo2=98, chief_complaint="Fever")
    )
    assert dq_t.vitals["temp_c"].status == "ambiguous_unit"
    assert norm_t["temp_c"] == 35.56
    assert dq_t.badge == "amber"
    assert dq_t.requires_remeasurement is True

    # Swapped SBP <= DBP -> both invalid
    dq_swap, _ = validate_intake_vitals(
        TriageIntakeRequest(age_years=40, sbp=70, dbp=110, pulse=80, temperature=37.0, spo2=98, chief_complaint="Headache")
    )
    assert dq_swap.vitals["sbp"].status == "invalid"
    assert dq_swap.vitals["dbp"].status == "invalid"


def test_multilingual_red_flags_and_negation():
    # Devanagari chest pain
    norm_hi, lang_hi = normalize_complaint("सीने में दर्द और पसीना")
    flags_hi, _, _ = detect_red_flags(norm_hi)
    assert lang_hi["primary_script"] == "devanagari"
    assert any(f.flag_code == "chest_pain" for f in flags_hi)

    # Telugu chest pain
    norm_te, lang_te = normalize_complaint("గుండెల్లో నొప్పి")
    flags_te, _, _ = detect_red_flags(norm_te)
    assert lang_te["primary_script"] == "telugu"
    assert any(f.flag_code == "chest_pain" for f in flags_te)

    # Clear negation -> does NOT fire
    norm_neg, _ = normalize_complaint("no chest pain, mild cough")
    flags_neg, _, _ = detect_red_flags(norm_neg)
    assert not any(f.flag_code == "chest_pain" for f in flags_neg)

    # Ambiguous negation -> safe default STILL FIRES
    norm_amb, _ = normalize_complaint("possible chest pain? unsure")
    flags_amb, _, _ = detect_red_flags(norm_amb)
    assert any(f.flag_code == "chest_pain" for f in flags_amb)


def test_property_upward_only_escalation():
    rng = random.Random(123)
    complaints = [
        "mild cold",
        "seene mein dard aur paseena",
        "face droop and slurred speech",
        "pregnant bleeding",
        "unconscious",
        "cough for 2 days",
    ]
    for _ in range(40):
        req = TriageIntakeRequest(
            age_years=rng.choice([0.2, 4.0, 28.0, 55.0, 75.0]),
            sbp=rng.choice([None, 82.0, 120.0, 175.0]),
            dbp=rng.choice([None, 55.0, 80.0]),
            pulse=rng.choice([None, 42.0, 82.0, 155.0]),
            temperature=rng.choice([None, 36.8, 38.9]),
            spo2=rng.choice([None, 83.0, 89.0, 98.0]),
            chief_complaint=rng.choice(complaints),
        )
        dq, norm = validate_intake_vitals(req)
        nt, _ = normalize_complaint(req.chief_complaint)
        rfs, _, _ = detect_red_flags(nt)
        fired, rule_min, rule_dept, _ = evaluate_safety_rules(
            age_years=req.age_years, vitals=norm, flag_codes={r.flag_code for r in rfs}
        )
        pred = run_model_inference(
            age_years=req.age_years,
            sex=req.sex,
            vitals=norm,
            normalized_complaint=nt,
            known_conditions=[],
            medications=[],
            red_flags=rfs,
        )
        arb = arbitrate_decision(
            data_quality=dq,
            red_flags=rfs,
            fired_rules=fired,
            rule_min_level=rule_min,
            rule_department=rule_dept,
            model_pred=pred,
        )
        if rule_min is not None:
            assert arb.final_level <= rule_min, f"Upward-only violated: final={arb.final_level} > rule={rule_min}"


def test_degraded_mode_remeasure_replay_concurrency_and_load(firestore_emulator):
    with TestClient(app) as client:
        nurse_hdr = _login(client, "nurse@prathamaid.org", "Nurse@123")
        doc_hdr = _login(client, "doctor@prathamaid.org", "Doctor@123")
        admin_hdr = _login(client, "admin@prathamaid.org", "Admin@123")

        # 1. Degraded mode (model down) WITHOUT rule basis -> MUST ABSTAIN at L2
        res_deg = client.post(
            "/api/v1/triage",
            headers=nurse_hdr,
            json={
                "age_years": 32,
                "sbp": 118,
                "dbp": 76,
                "pulse": 78,
                "temperature": 37.0,
                "spo2": 98,
                "chief_complaint": "Mild throat irritation",
                "simulate_model_down": True,
            },
        )
        assert res_deg.status_code == 200
        d_deg = res_deg.json()
        assert d_deg["degraded_mode"] is True
        assert d_deg["is_abstained"] is True
        assert d_deg["final_level"] == 2

        # 2. Re-measure creates immutable version 2
        res_rm = client.post(
            f"/api/v1/visits/{d_deg['visit_id']}/re-measure",
            headers=nurse_hdr,
            json={
                "age_years": 32,
                "sbp": 118,
                "dbp": 76,
                "pulse": 78,
                "temperature": 37.0,
                "spo2": 98,
                "chief_complaint": "Mild throat irritation",
                "simulate_model_down": False,
            },
        )
        assert res_rm.status_code == 200
        d_rm = res_rm.json()
        assert d_rm["version_no"] == 2
        assert d_rm["is_abstained"] is False

        # 3. Decision Replay reproduces identical level & department
        replay = client.get(f"/api/v1/decisions/{d_rm['decision_id']}/replay", headers=nurse_hdr)
        assert replay.status_code == 200
        assert replay.json()["final_level"] == d_rm["final_level"]
        assert replay.json()["recommended_department"] == d_rm["recommended_department"]

        # 4. Request ID header present on responses & error envelopes
        assert "X-Request-ID" in replay.headers

        # 5. Concurrent call-next never double-claims
        def _call_one(_):
            return client.post("/api/v1/queue/call-next", headers=doc_hdr, json={})

        with ThreadPoolExecutor(max_workers=4) as pool:
            results = list(pool.map(_call_one, range(4)))
        claimed_ids = [r.json()["visit_id"] for r in results if r.status_code == 200]
        assert len(claimed_ids) == 4, [r.text for r in results]
        assert len(claimed_ids) == len(set(claimed_ids)), "Duplicate patient claim detected!"

        # Retried concurrent submissions return the original committed card.
        def submit_same_intake(_):
            return client.post(
                "/api/v1/triage",
                headers={**nurse_hdr, "Idempotency-Key": "concurrent-intake"},
                json={"age_years": 31, "chief_complaint": "Routine synthetic intake"},
            )

        with ThreadPoolExecutor(max_workers=2) as pool:
            duplicates = list(pool.map(submit_same_intake, range(2)))
        assert all(response.status_code == 200 for response in duplicates)
        assert duplicates[0].json() == duplicates[1].json()

        # 6. Simulation & Handover & Waiting Room
        sim = client.post("/api/v1/simulations?num_patients=200&num_doctors=2", headers=admin_hdr)
        assert sim.status_code == 200
        sim_data = sim.json()
        assert sim_data["triage"]["emergency_mean_wait_minutes"] < sim_data["fcfs"]["emergency_mean_wait_minutes"]
        assert client.get(f"/api/v1/simulations/{sim_data['simulation_id']}", headers=admin_hdr).status_code == 200
        assert client.get("/api/v1/handover", headers=doc_hdr).status_code == 200
        assert client.get("/api/v1/waiting-room").status_code == 200

        # 7. Burst load / latency check (30 triage requests -> p95 < 1000ms)
        latencies = []
        for i in range(30):
            t0 = time.perf_counter()
            r = client.post(
                "/api/v1/triage",
                headers=nurse_hdr,
                json={
                    "age_years": 40,
                    "sbp": 122,
                    "dbp": 80,
                    "pulse": 82,
                    "temperature": 37.1,
                    "spo2": 98,
                    "chief_complaint": f"Routine cough sample {i}",
                },
            )
            assert r.status_code == 200
            latencies.append((time.perf_counter() - t0) * 1000.0)
        latencies.sort()
        p95 = latencies[int(0.95 * len(latencies)) - 1]
        print(f"\n[LOAD BENCHMARK] 30 triage requests: p50={latencies[14]:.1f}ms, p95={p95:.1f}ms")
        assert p95 < 1000.0
