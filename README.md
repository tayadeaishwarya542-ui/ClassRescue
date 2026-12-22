# ClassRescue — AI-Powered Smart Timetable Management System

Built for **AIgnite 2026** (ACES, Department of Computer Engineering, JSPM's RSCOE, Pune).

ClassRescue is a complete full-stack web application that lets college timetable coordinators report unexpected disruptions in everyday language, computes valid clash-free replacements using an **independent deterministic scheduling & validation engine**, updates the persisted timetable atomically after approval, handles **multiple consecutive disruptions**, and generates ready-to-share **student notices**.

---

## Architecture

- **Frontend:** React 18, Vite, TypeScript, Tailwind CSS v4, Lucide React icons, React Router v6
- **Backend:** FastAPI (Python 3.12+), SQLAlchemy 2.0 ORM, Pydantic v2, JWT (access + rotating refresh tokens), bcrypt password hashing, sliding-window rate limiting
- **Database:** PostgreSQL-ready via `DATABASE_URL` (includes `backend/migrations/001_initial_postgresql.sql` & `docker-compose.yml`). Defaults to SQLite (`sqlite:///./classrescue.db`) for zero-config local execution when PostgreSQL isn't running.
- **AI Disruption Understanding:** Supports **Google Gemini API** (`GEMINI_API_KEY`) and **OpenAI API** (`OPENAI_API_KEY`) with strict structured JSON output and automatic fallback to a deterministic NLP parser when no API key is configured.
- **Deterministic Clash & Rescheduling Engine:** Completely independent of the LLM (`backend/app/services/clash_engine.py` & `rescheduler.py`). Checks faculty clashes, class clashes, room clashes, laboratory constraints, capacity warnings, declared free periods, and subject expertise before committing anything.

---

## Preloaded Demo Accounts & Hackathon Dataset

| Role | Email | Password |
|---|---|---|
| Coordinator | `coordinator@rscoe.edu.in` | `ClassRescue@2026` |
| Admin | `admin@rscoe.edu.in` | `AdminRescue@2026` |

> You can also register a new account and college from `/register` — each college gets its own tenant-isolated workspace.

### Preloaded AIgnite 2026 Timetable (`JSPM's RSCOE, Pune`)

| Time | Class | Subject | Faculty | Room |
|---|---|---|---|---|
| 10:00–11:00 | SY-A | DSA | Patil | 301 |
| 11:00–12:00 | SY-A | DBMS Lab | Kulkarni | Lab 2 |
| 11:00–12:00 | SY-B | DSA | Patil | 302 |
| 12:00–13:00 | SY-B | Maths | Joshi | 302 |

### Declared Free Periods (Strictly Enforced)

| Resource | Free Period | Notes |
|---|---|---|
| Joshi | 10:00–12:00 | Configured expertise: Maths |
| Deshmukh | 11:00–13:00 | Configured expertise: DSA (for demonstration) |
| Kulkarni | 12:00–13:00 | Configured expertise: DBMS Lab |
| Room 303 | 10:00–13:00 | Classroom |
| Lab 1 | 12:00–13:00 | Laboratory |

---

## Quick Local Setup

### 1. Backend

```powershell
cd backend
copy .env.example .env
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

API docs available at: `http://localhost:8000/docs`

### 2. Frontend

```powershell
cd frontend
npm install
npm run dev
```

Frontend available at: `http://localhost:5173` (proxies `/api` → `http://localhost:8000`).

### 3. Run End-to-End Backend Tests

```powershell
python backend/tests/verify_backend.py
```

---

## PostgreSQL Setup & Migration

1. Create a database named `classrescue` in PostgreSQL.
2. Update `backend/.env`:
   ```env
   DATABASE_URL=postgresql+psycopg2://postgres:YOUR_PASSWORD@localhost:5432/classrescue
   ```
3. Run the SQL migration:
   ```bash
   psql "$DATABASE_URL" -f backend/migrations/001_initial_postgresql.sql
   ```
4. Start the FastAPI server — it seeds roles and the baseline RSCOE dataset idempotently.

---

## Deployment with Docker Compose (PostgreSQL + Backend + Frontend)

```bash
docker compose up --build -d
```

- Frontend (Nginx): `http://localhost:3000`
- Backend API: `http://localhost:8000`
- PostgreSQL 16: `localhost:5432`

Set `JWT_SECRET_KEY`, `JWT_REFRESH_SECRET_KEY`, and optionally `GEMINI_API_KEY` or `OPENAI_API_KEY` in your deployment environment before starting.

---

## Key Workflows to Demo

1. **First Disruption:** Go to **AI Rescheduler** and enter `"Patil sir is on leave after 11"`.
   - Identifies `SY-B DSA (11–12)`, assigns **Deshmukh** (free 11–1, DSA expertise, 0 clashes).
   - Click **Approve & Apply Timetable** → updates DB + generates short student notice.
2. **Alternate Phrasing:** Enter `"Patil sir won't be there post 11"` → recognized identically; recognizes `SY-B DSA` is already reassigned.
3. **Second Consecutive Disruption:** Enter `"Lab 2 PCs are down today"`.
   - Starts from the **updated** timetable (preserving Deshmukh's fix!).
   - Cannot place DBMS Lab in Room 303 (classroom ≠ lab) or Lab 1 at 11–12 (Lab 1 free only 12–1).
   - Automatically shifts `SY-A DBMS Lab (Kulkarni)` to **12:00–13:00 in Lab 1** (both free 12–1, SY-A free 12–1, 0 clashes).
4. **Impossible Disruption:** Enter `"Lab 1 is unavailable today"` → honestly admits **no valid solution exists** for `SY-A DBMS Lab` and explains why without inventing rooms or teachers.
5. **Ambiguous Input:** Enter `"Patil sir is on leave"` → asks for the missing time window instead of guessing.
6. **Undo & Reset:** Undo the latest approved batch safely from **Timetable**, or reset to the baseline dataset from **Settings**.

