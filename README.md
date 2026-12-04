# PrathamAid — Intelligent OPD Triage & Hospital Queue Management (HC-01)

> **Smarter Triage. Safer Care. Faster Decisions.**  
> **MLRIT ZENITH 2K26 · Healthcare Track (HC-01) · Team Ctrl+Alt+Defeat (CBIT)**

- **Live Web App (Vercel):** https://pratham-aid.vercel.app/
- **Live Backend API (Render):** https://prathamaid-1.onrender.com (`/healthz`, `/readyz`, `/docs`)

---

## Problem Statement

An overloaded government hospital OPD receives roughly **800 walk-in patients daily** with only **2 doctors**. Under traditional first-come-first-served (FCFS) queues and ~30-second manual assessments, life-threatening emergencies (chest pain, hypoxia, stroke, obstetric danger) can wait behind dozens of mild cases.

## How PrathamAid Solves It

PrathamAid separates deterministic clinical safety from probabilistic ML scoring:

1. **60-Second Nurse Intake & Data Quality Gate** — Captures vitals and free-text complaints in English, Hindi (Devanagari), Telugu, and transliteration. Missing vitals stay unmeasured (never silently zeroed); impossible values (`BP = 0`, `SpO2 < 50`, `SBP <= DBP`) and `°C / °F` ambiguities trigger immediate warnings and re-measurement.
2. **Multilingual Red-Flag Detector** — Combines a versioned multilingual lexicon (`lexicon/v1/red_flags.yaml`) with learned paraphrase patterns and conservative negation handling (ambiguous negation still fires).
3. **Independent YAML Safety Engine** — Declarative, JSON-Schema-validated escalation rules (`rules/v1/rules.yaml`) that can only **raise** urgency and continue running even if the ML service is down.
4. **Cost-Sensitive ML + Safety Arbiter** — 3-head scoring (triage level, department, emergency probability) using a **20x asymmetric emergency miss cost** (`config/cost_matrix.yaml`). When vitals are invalid or confidence is low, the arbiter **abstains** and holds the patient at **Level 2** for immediate nurse reassessment.
5. **Prioritized Doctor Queue & Immutable Audit** — Live Server-Sent Events (SSE) queue ordered by acuity (`L1 → L5`) then arrival time, atomic `call-next` locking (no double-claims), non-clinical queue ageing for `L3–L5`, and hash-chained audit logs.

---

## Repository Structure

```text
PrathamAid/
├── frontend/          # TanStack Start + React 19 + TypeScript + Tailwind v4 UI
├── backend/           # Python 3.12 + FastAPI + Pydantic v2 + Firestore + SSE
├── ml/                # Phase 0 audit, char n-gram TF-IDF features, 3-head training & evaluate.py adapter
├── rules/             # Declarative YAML safety escalation rules + JSON Schema
├── lexicon/           # Multilingual red-flag & negation YAML lexicons
├── config/            # Asymmetric cost matrix & operational thresholds
├── docker-compose.yml # Local multi-service container setup
└── README.md
```

---

## Demo Accounts & Role-Based Access

All routes and API endpoints enforce server-validated sessions and role permissions:

| User | Email / Username | Password | Role | Default Workspace |
|---|---|---|---|---|
| **Nurse Priya K.** | `nurse@prathamaid.org` / `nurse` | `Nurse@123` | `nurse` | `/dashboard/triage` |
| **Dr. Arjun** | `doctor@prathamaid.org` / `doctor` | `Doctor@123` | `doctor` | `/dashboard/queue` |
| **Admin** | `admin@prathamaid.org` / `admin` | `Admin@123` | `admin` | `/dashboard/overview` |
| **Shift Supervisor** | `supervisor@prathamaid.org` / `supervisor` | `Supervisor@123` | `supervisor` | `/dashboard/overview` (read-only) |

*(One-click **Demo Access** shortcuts are available on `/login`, and **Story Mode** provides an interactive 7-step guided tour.)*

---

## Running Locally

### 1. Backend (`backend/`)
```bash
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
# Set FIRESTORE_PROJECT and GOOGLE_APPLICATION_CREDENTIALS (or FIRESTORE_EMULATOR_HOST for local emulator)
uvicorn app.main:app --host 127.0.0.1 --port 8000
```

### 2. Frontend (`frontend/`)
```bash
cd frontend
npm install
npm run dev
```
Open `http://localhost:3000`.

### 3. Tests & Verification
```bash
# Backend safety, rules, and API tests
cd backend && .venv/bin/pytest -v

# Frontend production build & TypeScript check
cd frontend && npm run build
```

---

## Clinical Safety & Data Statement

This system is a **clinical decision-support prototype** using synthetic data only—no real patient PHI is stored. Example rule thresholds in `rules/v1/rules.yaml` are marked `verified: false` (provisional) until confirmed against the official HC-01 domain primer. When the system cannot assess safely, it abstains and routes the patient to a nurse for immediate reassessment.
