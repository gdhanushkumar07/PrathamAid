# PrathamAid — Intelligent OPD Triage & Hospital Queue Management (HC-01)

> **Smarter Triage. Safer Care. Faster Decisions.**  
> **MLRIT ZENITH 2K26 · Healthcare Track (HC-01) · Team Ctrl+Alt+Defeat (CBIT)**

- **Live Web App (Vercel):** https://pratham-aid.vercel.app/
- **Live Backend API (Render):** https://prathamaid-1.onrender.com (`/healthz`, `/readyz`, `/docs`)

---

## Problem Statement

An overloaded government hospital OPD receives roughly **800 walk-in patients daily** with only **2 doctors**. Under traditional first-come-first-served (FCFS) queues and ~30-second manual assessments, life-threatening emergencies (chest pain, hypoxia, stroke, obstetric danger) can wait behind dozens of mild cases.

---

## Architecture Diagrams

### 1. Clinical Triage & Safety Pipeline

```mermaid
flowchart TD
    A["Patient Intake (Vitals + Multilingual Text)"] --> B["Data Quality Gate (Valid / Missing / Invalid / C-F Ambiguity)"]
    B --> C["Multilingual Red-Flag Detector (EN / HI / TE / Translit + Negation)"]
    C --> D["Independent Safety Rules (YAML, Upward-Only)"]
    C --> E["Cost-Sensitive ML Scorer (3 Heads + 20x Cost Matrix)"]
    D --> F["Safety Arbiter (Most Urgent Wins / Abstain to Level 2)"]
    E --> F
    F --> G["Explainable Triage Card (Nurse Review / Override)"]
    G --> H["Prioritized Doctor Queue (SSE + Atomic Call-Next)"]
    H --> I["Immutable Hash-Chained Audit & Evaluation"]
```

### 2. Role-Based Access & User Flow

```mermaid
flowchart LR
    Home["/ Public Homepage"] --> Login["/login (Auth + Demo Access)"]
    Login -->|nurse| Nurse["/dashboard/triage (60s Intake & Overrides)"]
    Login -->|doctor| Doctor["/dashboard/queue (Call Next & Consultations)"]
    Login -->|admin| Admin["/dashboard/overview (Analytics, Rules, Audit, Users)"]
    Login -->|supervisor| Sup["/dashboard/overview (Read-Only Ops Monitoring)"]
```

---

## How PrathamAid Solves It

1. **60-Second Nurse Intake & Data Quality Gate** — Captures vitals and free-text complaints in English, Hindi (Devanagari), Telugu, and transliteration. Missing vitals stay unmeasured (never silently zeroed); impossible values (`BP = 0`, `SpO2 < 50`, `SBP <= DBP`) and `°C / °F` ambiguities trigger warnings and re-measurement.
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

## Environment Variables & API Keys Setup

*(Never commit real service-account JSON keys or secrets to Git. Configure these in your deployment dashboard or local `.env`.)*

### Backend (Render / Local `.env`)

| Variable | Description | Example / Value |
|---|---|---|
| `FIRESTORE_PROJECT` | Firebase / GCP Project ID | `prathamaid-f93c6` |
| `GOOGLE_CREDENTIALS_JSON` | Full Firebase service-account JSON string *(Option A)* | `{"type":"service_account",...}` |
| `GOOGLE_APPLICATION_CREDENTIALS` | Path to mounted Secret File *(Option B)* | `/etc/secrets/firestore-key.json` |
| `SEED_DEMO_DATA` | Seed demo users & sample OPD visits on startup | `true` |
| `FIRESTORE_EMULATOR_HOST` | Local emulator host (leave **unset** in production) | `127.0.0.1:8080` |

### Frontend (Vercel / Local `.env`)

| Variable | Description | Example / Value |
|---|---|---|
| `VITE_API_BASE_URL` | Backend FastAPI base URL | `https://prathamaid-1.onrender.com/api/v1` |
| `SESSION_SECRET` | 32+ char secret for HTTP-only `iron-session` cookies | `$(openssl rand -base64 32)` |

---

## Demo Accounts & Role-Based Access

| User | Email / Username | Password | Role | Default Workspace |
|---|---|---|---|---|
| **Nurse Priya K.** | `nurse@prathamaid.org` / `nurse` | `Nurse@123` | `nurse` | `/dashboard/triage` |
| **Dr. Arjun** | `doctor@prathamaid.org` / `doctor` | `Doctor@123` | `doctor` | `/dashboard/queue` |
| **Admin** | `admin@prathamaid.org` / `admin` | `Admin@123` | `admin` | `/dashboard/overview` |
| **Shift Supervisor** | `supervisor@prathamaid.org` / `supervisor` | `Supervisor@123` | `supervisor` | `/dashboard/overview` (read-only) |

*(One-click **Demo Access** shortcuts are available on `/login`, and **Story Mode** provides an interactive 7-step guided tour.)*

---

## Running Locally & Tests

```bash
# 1. Backend (port 8000)
cd backend && python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --host 127.0.0.1 --port 8000

# 2. Frontend (port 3000)
cd frontend && npm install && npm run dev

# 3. Verification
cd backend && .venv/bin/pytest -v
cd frontend && npm run build
```

---

## Clinical Safety & Data Statement

This system is a **clinical decision-support prototype** using synthetic data only—no real patient PHI is stored. Example rule thresholds in `rules/v1/rules.yaml` are marked `verified: false` (provisional) until confirmed against the official HC-01 domain primer. When the system cannot assess safely, it abstains and routes the patient to a nurse for immediate reassessment.
