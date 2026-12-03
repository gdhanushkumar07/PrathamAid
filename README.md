# PrathamAid — Intelligent OPD Triage & Hospital Queue Management (HC-01)

> **Smarter Triage. Safer Care. Faster Decisions.**

PrathamAid is a safety-first clinical decision-support platform built for high-volume government hospital OPDs (~800 walk-ins/day, 2 doctors), ensuring critical emergencies never wait behind routine cases.

## Repository Structure

```text
PrathamAid/
├── frontend/          # TanStack Start + React 19 + TypeScript + Tailwind v4 UI
├── backend/           # Python 3.12 + FastAPI + Pydantic v2 + SQLAlchemy + SSE
├── ml/                # Phase 0 audit, feature pipeline, 3-head training & evaluation adapter
├── rules/             # Declarative YAML safety escalation rules + JSON Schema
├── lexicon/           # Multilingual red-flag & negation lexicons (EN / HI / TE / translit)
├── config/            # Asymmetric cost matrix (20x miss penalty) & operational thresholds
├── docker-compose.yml # Full stack (PostgreSQL 16 + FastAPI + Frontend)
└── PRD.md             # Product Requirements Document
```

## Running Locally

### 1. Start the Backend API (port `8000`)

```bash
cd backend
.venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8000
```

### 2. Start the Frontend (port `3000`)

```bash
cd frontend
npm install
npm run dev
```

Open `http://localhost:3000` for the PrathamAid homepage, and click **Get Started** or **Launch PrathamAid** to enter `/dashboard`. Use the **Role Switcher** in the header to switch between **Triage Nurse**, **OPD Doctor**, and **Admin / Auditor**.

### 3. Docker Compose (PostgreSQL 16 + FastAPI + Frontend)

```bash
docker compose up --build
```

### 4. Verification & Tests

```bash
# Backend safety & API tests
cd backend && .venv/bin/pytest -v

# Frontend typecheck & production build
cd frontend && npm run build
```
