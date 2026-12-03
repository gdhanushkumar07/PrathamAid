# PrathamAid — Intelligent OPD Triage & Hospital Queue Management (HC-01)

> **Smarter Triage. Safer Care. Faster Decisions.**

PrathamAid is a safety-first clinical decision-support platform built for high-volume government hospital OPDs (~800 walk-ins/day, 2 doctors), ensuring critical emergencies never wait behind routine cases.

## Repository Structure

```text
PrathamAid/
├── frontend/          # TanStack Start + React 19 + TypeScript + Tailwind v4 UI
├── backend/           # Python 3.12 + FastAPI + Pydantic v2 + Firestore + SSE
├── ml/                # Phase 0 audit, feature pipeline, 3-head training & evaluation adapter
├── rules/             # Declarative YAML safety escalation rules + JSON Schema
├── lexicon/           # Multilingual red-flag & negation lexicons (EN / HI / TE / translit)
├── config/            # Asymmetric cost matrix (20x miss penalty) & operational thresholds
├── docker-compose.yml # Full stack (Firestore emulator + FastAPI + Frontend)
└── PRD.md             # Product Requirements Document
```

## Running Locally

Run the frontend, API, and local Firestore emulator from the repository root.

```bash
docker compose up --build
```

Open `http://localhost:3000`. The API is at `http://localhost:8000/api/v1` and its readiness check is at `http://localhost:8000/readyz`. The Compose emulator stores data in memory and starts fresh when its process restarts.

To run the API directly on Windows PowerShell, start Firestore with `docker compose up -d firestore` or start the [Google Cloud Firestore emulator](https://docs.cloud.google.com/firestore/native/docs/emulator) on port 8080. Then run these commands from the repository root.

```powershell
python -m pip install -r backend/requirements.txt
$env:FIRESTORE_PROJECT = "demo-prathamaid"
$env:FIRESTORE_EMULATOR_HOST = "127.0.0.1:8080"
$env:SEED_DEMO_DATA = "true"
python -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000
```

For a hosted synthetic demo, create a Native mode Firestore database with the default database ID. Set `FIRESTORE_PROJECT` and configure [Application Default Credentials](https://docs.cloud.google.com/docs/authentication/application-default-credentials) for the backend service identity. Remove `FIRESTORE_EMULATOR_HOST` and configure the `DEMO_*_PASSWORD` values before explicitly enabling `SEED_DEMO_DATA` in a dedicated demo project. The frontend connects through the API. Legacy SQLite and PostgreSQL records require a separate migration.

### Backend tests

With the emulator running and `FIRESTORE_EMULATOR_HOST` set, run `python -m pytest backend/tests -v` from the repository root. The API tests use isolated emulator project IDs.

## Demo Accounts (Hackathon Presentation)

| User | Email / Username | Password | Role | Default Landing |
|---|---|---|---|---|
| Nurse Priya K. | `nurse@prathamaid.org` / `nurse` | `Nurse@123` | `nurse` | `/dashboard/triage` |
| Dr. Arjun | `doctor@prathamaid.org` / `doctor` | `Doctor@123` | `doctor` | `/dashboard/queue` |
| Admin | `admin@prathamaid.org` / `admin` | `Admin@123` | `admin` | `/dashboard/overview` |
| Shift Supervisor | `supervisor@prathamaid.org` / `supervisor` | `Supervisor@123` | `supervisor` | `/dashboard/overview` |

> Use synthetic data only. A clinician makes the final decision. The demo uses application-level append-only audit writes. Restrict cloud database access to the backend service identity.
