# PrathamAid Demo-Day & Operations Runbook

## 1. Start Full Stack (Docker Compose)
```bash
docker compose up --build
```
- Frontend: `http://localhost:3000`
- Backend API: `http://localhost:8000` (`/healthz`, `/readyz`, `/docs`)

## 2. Start Locally (Without Docker)
```bash
# Terminal 1 — Backend
cd backend && .venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8000

# Terminal 2 — Frontend
cd frontend && npm run dev
```

## 3. Demo Walkthrough
1. Open `http://localhost:3000` → click **Get Started** → `/login`.
2. Click **Continue as Nurse** (`nurse@prathamaid.org` / `Nurse@123`) → lands on `/dashboard/triage`.
3. Test **Chest Pain (Hindi Translit)** preset (`Seene mein dard aur paseena`) → escalates to L1/L2 Cardiology.
4. Test **Invalid Vital (Abstention)** preset (`SpO2 = 35`, `Temp = 99.4°C`) → triggers Level 2 abstention banner.
5. Sign out → **Continue as Doctor** (`doctor@prathamaid.org` / `Doctor@123`) → `/dashboard/queue` → click **Call Next Patient** → **Complete**.
6. Sign out → **Continue as Admin** (`admin@prathamaid.org` / `Admin@123`) → inspect `/dashboard/analytics`, `/dashboard/safety-rules`, `/dashboard/audit`, `/dashboard/users`.
7. Sign out → **Continue as Supervisor** (`supervisor@prathamaid.org` / `Supervisor@123`) → verify read-only `/dashboard/overview` and `/dashboard/queue`.
