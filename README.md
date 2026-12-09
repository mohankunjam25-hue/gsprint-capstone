# GroupSprint Capstone

A shared study-pod goal and accountability tracker built with **FastAPI**, **PostgreSQL**, **SQLAlchemy**, **JWT Authentication**, and **React + Vite**. Learners across NavGurukul campuses form 3–6 member study pods, commit to weekly study pledges (IST week Monday–Sunday), log time-validated study check-ins, support teammates via Pair-Up Rescues, and protect weekly group streaks.

---

## Architecture Overview

```text
+-----------------------+        HTTP + JWT Bearer        +--------------------------+
|   React + Vite UI     | ------------------------------> |     FastAPI Backend      |
|  (frontend/, :5173)   |                                 |     (app/main.py, :8000) |
+-----------------------+                                 +------------+-------------+
                                                                       |
        +--------------------------------------------------------------+
        |                        |                                     |
        v                        v                                     v
+---------------+      +------------------+                 +----------------------+
| Auth & RBAC   |      | Core Services    |                 | CLI Batch Scripts    |
| - bcrypt +    |      | - Pods & Pledges |                 | - scripts/seed.py    |
|   HS256 JWT   |      | - Check-ins (IST)|                 | - scripts/close_week |
| - Campus /    |      | - Rescues        |                 +----------+-----------+
|   Org Scopes  |      | - Moderation     |                            |
+---------------+      | - Leaderboard    |                            |
                       | - Digests        |                            |
                       +--------+---------+                            |
                                |                                      |
                                v                                      v
                       +-----------------------------------------------+
                       |           PostgreSQL Database (19 Tables)      |
                       +-----------------------------------------------+
```

---

## Quickstart (Run in Under 10 Minutes)

### 1. Prerequisites
- Python 3.12+
- PostgreSQL 15+ running locally
- Node.js 18+ (for the React frontend)

### 2. Backend Setup & Environment
```bash
git clone <repo-url>
cd GroupSprintCapstone

python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Create `.env` in the repository root:
```env
DATABASE_URL=postgresql+psycopg2://postgres:yourpassword@localhost:5432/capstone_groupsprint
SECRET_KEY=replace-with-a-long-random-secret-string
```

Initialize schema (tables also auto-sync on FastAPI startup via `Base.metadata.create_all` + `ensure_schema_columns`):
```bash
psql -U postgres -d capstone_groupsprint -f schema.sql
```

### 3. Seed Demo Data (4 Campuses, 7 Subjects, 60 Users, 12 Pods, 400+ Check-ins)
```bash
.venv/bin/python scripts/seed.py
```
Default seeded login password for all demo users: `password123`  
Sample accounts:
- Org Admin: `orgadmin@groupsprint.dev`
- Campus Admin (Pune): `mentor.pune@groupsprint.dev`
- Learner: `learner01@groupsprint.dev`

### 4. Start Backend & Frontend
Backend API + Swagger Docs:
```bash
.venv/bin/uvicorn app.main:app --reload
# Swagger UI: http://127.0.0.1:8000/docs
```

Frontend UI:
```bash
cd frontend
npm install
npm run dev
# Open: http://localhost:5173
```

### 5. Run Weekly Streak Closing Script & Tests
```bash
# Close last finished IST week idempotently (BR-12)
.venv/bin/python scripts/close_week.py

# Or evaluate a specific ISO week
.venv/bin/python scripts/close_week.py --week 2026-W49

# Run full pytest suite (isolated temporary SQLite DBs)
.venv/bin/pytest -v
```

---

## Core API Flow Examples

1. **Register & Authenticate (`BR-16`)**
   - `POST /auth/register` -> `201 Created` (`409` on duplicate email)
   - `POST /auth/login` -> `200 OK` with 30-minute JWT containing `sub`, `role`, and `campus_id`
2. **Create / Join Pod & Set Pledge (`BR-1`, `BR-2`, `BR-3`)**
   - `POST /pods/` -> generates unique 8-char `invite_code`
   - `POST /pods/join` -> enforces max 6 active members & max 2 active pods (`409`)
   - `POST /pods/{id}/pledges/` -> mid-week joiners are prorated with `ceil((remaining_days / 7))`, min 1 session & 30 minutes
3. **Log & Void Study Check-ins (`BR-4` to `BR-8`, `BR-13`)**
   - `POST /checkins/` -> validates 15–240 min (`422`), 10–500 char note (`422`), active `subject_id` (`422`), <= 24h backdate & no future time (`422`), no overlap (`409`), <= 600 min/IST day (`429`), and auto-creates anomaly flags on 3 consecutive 240-min sessions or duplicate weekly notes
   - `DELETE /checkins/{id}` or `PATCH /checkins/{id}/void` -> allowed for author within 30 minutes (`403` non-author, `409` past 30 min)
4. **Pair-Up Rescue (`BR-10`, `BR-11`)**
   - `POST /pods/{id}/rescues` -> allowed after Wednesday 12:00 IST when behind linear pace (`409` otherwise)
   - `POST /rescues/{id}/complete` -> teammate logs 30–180 min joint session, crediting both users and awarding 1 assist point (`409` self-rescue, `403` outsider)
5. **Moderation, Streaks, Digests & Leaderboards (`BR-12`, `BR-14`, `BR-15`)**
   - `GET /moderation/flags` & `PATCH /moderation/flags/{id}` -> campus-scoped audit (`403` cross-campus)
   - `scripts/close_week.py` -> idempotent `ceil(0.80 * active)` streak evaluator
   - `POST /digest/generate` & `GET /digest/` -> per-campus & org-wide weekly digest replacement
   - `GET /leaderboard/pods` & `GET /leaderboard/helpers` -> paged streak & helper rankings

---

## Team Module Ownership

| Team Member | Primary Areas |
| :--- | :--- |
| **Mohan Kunjam** | Check-in service & IST validation, Anomaly detection, Admin moderation, Seed & Closing scripts, Integration & Bug fixes |
| **Team Contributors** | Auth & Campuses/Subjects RBAC, Pods & Invite system, Weekly Pledges & Prorating, Pair-Up Rescues, Cheer Nudges, Streaks, Frontend UI |

---

## Additional Documentation
- [`DECISIONS.md`](DECISIONS.md): Architectural choices & rationale for all Section 6 open questions.
- [`AI_LOG.md`](AI_LOG.md): Transparency log for AI assistance.
- [`schema.sql`](schema.sql): Complete PostgreSQL DDL for all 19 tables and partial indexes.
