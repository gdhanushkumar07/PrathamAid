from __future__ import annotations

from datetime import datetime, timedelta, timezone
import os

from app.core.security import hash_password
from app.db.database import Store
from app.db.models import Role, User
from app.schemas.triage import TriageIntakeRequest
from app.services.triage_pipeline import execute_triage_pipeline


def seed_users_and_roles_if_empty(db: Store) -> None:
    if db.state("demo_users").get("seeded"):
        return

    roles_data = [
        ("nurse", "Triage Nurse — intake, vitals, triage, and overrides"),
        ("doctor", "Medical Officer — prioritized queue, call-next, and consultations"),
        ("admin", "Admin / Auditor — governance, rules, ML evaluation, audit logs, users"),
        ("supervisor", "Shift Supervisor — read-only queue and operational monitoring"),
    ]
    role_map: dict[str, Role] = {}
    for name, desc in roles_data:
        r = Role(name=name, description=desc)
        db.create(r)
        role_map[name] = r

    demo_users = [
        ("nurse", "nurse@prathamaid.org", "Nurse Priya K.", "OPD Triage Desk 1", os.getenv("DEMO_NURSE_PASSWORD", "Nurse@123"), "nurse"),
        ("doctor", "doctor@prathamaid.org", "Dr. Arjun", "OPD Consultation Room 1", os.getenv("DEMO_DOCTOR_PASSWORD", "Doctor@123"), "doctor"),
        ("admin", "admin@prathamaid.org", "Admin", "Clinical Governance", os.getenv("DEMO_ADMIN_PASSWORD", "Admin@123"), "admin"),
        ("supervisor", "supervisor@prathamaid.org", "Shift Supervisor", "OPD Operations", os.getenv("DEMO_SUPERVISOR_PASSWORD", "Supervisor@123"), "supervisor"),
    ]
    for username, email, display_name, dept, pwd, role_name in demo_users:
        db.create(
            User(
                username=username,
                email=email,
                display_name=display_name,
                department=dept,
                password_hash=hash_password(pwd),
                role_id=role_map[role_name].id,
                is_active=True,
            )
        )

    db.set_state("demo_users", {"seeded": True})


def seed_demo_data_if_empty(db: Store) -> None:
    db.run(seed_users_and_roles_if_empty)
    if db.state("demo_visits").get("seeded"):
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
        db.run(lambda tx: execute_triage_pipeline(
            tx, req, idempotency_key=f"demo-seed-{idx + 1}", arrival_at_override=arrival_at
        ))
    db.run(lambda tx: tx.set_state("demo_visits", {"seeded": True}))
