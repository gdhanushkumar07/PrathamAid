from __future__ import annotations

from datetime import datetime, timedelta, timezone
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db.models import Visit
from app.schemas.triage import TriageIntakeRequest
from app.services.triage_pipeline import execute_triage_pipeline


def seed_demo_data_if_empty(db: Session) -> None:
    count = db.scalar(select(func.count(Visit.id))) or 0
    if count > 0:
        return

    now = datetime.now(timezone.utc)

    demo_cases = [
        (
            TriageIntakeRequest(
                age_years=58,
                sex="male",
                sbp=92,
                dbp=60,
                pulse=118,
                temperature=37.1,
                temperature_unit="C",
                spo2=88,
                chief_complaint="Seene mein dard aur paseena aa raha hai, sans phoolna",
                known_conditions=["Hypertension", "Type 2 Diabetes"],
                medications=["Metformin", "Amlodipine"],
            ),
            now - timedelta(minutes=7),
        ),
        (
            TriageIntakeRequest(
                age_years=67,
                sex="female",
                sbp=164,
                dbp=94,
                pulse=92,
                temperature=36.8,
                temperature_unit="C",
                spo2=96,
                chief_complaint="Sudden face droop and left arm weakness, slurred speech",
                known_conditions=["Hypertension"],
                medications=["Telmisartan"],
            ),
            now - timedelta(minutes=18),
        ),
        (
            TriageIntakeRequest(
                age_years=26,
                sex="female",
                sbp=104,
                dbp=68,
                pulse=108,
                temperature=37.2,
                temperature_unit="C",
                spo2=98,
                chief_complaint="7 months pregnant, vaginal bleeding and severe abdominal pain",
                known_conditions=[],
                medications=["Iron + Folic Acid"],
            ),
            now - timedelta(minutes=11),
        ),
        (
            TriageIntakeRequest(
                age_years=34,
                sex="male",
                sbp=None,
                dbp=None,
                pulse=88,
                temperature=99.8,
                temperature_unit="C",  # triggers ambiguous_unit; missing BP + invalid/ambiguous
                spo2=40,  # invalid SpO2 -> triggers abstention!
                chief_complaint="Gundello noppi and dizziness since morning",
                known_conditions=[],
                medications=[],
            ),
            now - timedelta(minutes=4),
        ),
        (
            TriageIntakeRequest(
                age_years=41,
                sex="male",
                sbp=128,
                dbp=82,
                pulse=96,
                temperature=38.6,
                temperature_unit="C",
                spo2=97,
                chief_complaint="High fever for 3 days with body ache and cough",
                known_conditions=[],
                medications=["Paracetamol"],
            ),
            now - timedelta(minutes=36),
        ),
        (
            TriageIntakeRequest(
                age_years=19,
                sex="female",
                sbp=116,
                dbp=74,
                pulse=76,
                temperature=36.9,
                temperature_unit="C",
                spo2=99,
                chief_complaint="Mild sore throat and runny nose since yesterday",
                known_conditions=[],
                medications=[],
            ),
            now - timedelta(minutes=22),
        ),
        (
            TriageIntakeRequest(
                age_years=49,
                sex="male",
                sbp=132,
                dbp=84,
                pulse=80,
                temperature=36.7,
                temperature_unit="C",
                spo2=99,
                chief_complaint="Routine diabetes medication refill and mild knee pain",
                known_conditions=["Type 2 Diabetes"],
                medications=["Metformin"],
            ),
            now - timedelta(minutes=48),
        ),
    ]

    for idx, (req, arrival_at) in enumerate(demo_cases):
        execute_triage_pipeline(
            db,
            req,
            idempotency_key=f"demo-seed-{idx + 1}",
            arrival_at_override=arrival_at,
        )
