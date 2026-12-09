# AI Usage Log

Per Section 5 of Capstone Spec 4, this log documents where AI coding tools assisted the team, what we kept, and what we modified after review.

## 1. Backend Bug Analysis, Spec Alignment & Test Hardening
- **Tool Used:** Antigravity AI Assistant
- **What We Asked:** Audit existing routers/services (`pods`, `pledges`, `checkins`, `rescues`, `moderation`, `auth`, `streak`, `leaderboard`, `digest`) against BR-1 to BR-16 and Section 4 status code requirements; identify gaps and missing scripts.
- **What We Kept:**
  - Standardized HTTP status codes across services/routers (`409` for pod capacity/limits, pledge lowering, overlapping sessions, void past 30m, self-rescue; `422` for input bounds & 24h/future timestamps; `429` for 600-minute IST daily cap; `403` for non-author void and out-of-scope moderation).
  - `ensure_schema_columns()` helper in `app/database.py` so existing PostgreSQL data stays intact when new columns (`target_sessions`, `current_streak`, `best_streak`, `slug`, `is_active`, `pod_id`, `subject_id`, `rescue_id`) are added.
  - Idempotent `scripts/close_week.py` and `digest_service.py` + `leaderboard.py` routers.
- **What We Changed / Verified Manually:**
  - Adjusted `POST /auth/register` default role to `"student"` and `CheckinCreate.subject_id` to optional so the existing React frontend continues working without breaking changes.
  - Replaced UTC midnight test logic in `tests/test_checkins.py` (`test_create_checkin_daily_limit`) with IST-aware (`Asia/Kolkata`) boundary calculation.
  - Executed the full `pytest` suite (`45+` tests) and live HTTP end-to-end verification across all endpoints to confirm real behavior.

## 2. Realistic Database Seeding (`scripts/seed.py`)
- **Tool Used:** Antigravity AI Assistant
- **What We Asked:** Generate an idempotent seed script matching Section 4 demo volumes (4 campuses, 7 subjects, ~60 users, 12 pods, 3 IST weeks, ~400 check-ins, rescues, anomaly flags, streaks, and digests).
- **What We Kept:** Deterministic non-overlapping time-slot allocation per `(user_id, ist_date)` and pre-computed `bcrypt` password hash for fast seeding.
- **What We Changed:** Restricted seed check-ins to completed time slots so live demo check-ins added later never collide with seeded future hours on the current day.

## 3. React Front Door (`frontend/`)
- **Tool Used:** AI-assisted scaffolding refined during integration testing
- **What We Asked:** Build a lightweight React + Vite dashboard talking solely to the FastAPI REST API for login/register, pods, weekly pledges, study check-ins + reactions, Pair-Up Rescues, admin moderation, and live pod/meeting chat.
- **What We Kept:** Token-based auth storage, error message extraction for `409`/`422`/`429`/`403` responses, and responsive multi-tab dashboard.
- **What We Changed:** Fixed CORS origin configuration (`http://localhost:5173`, `http://127.0.0.1:5173`) and aligned frontend API payloads with updated backend schemas.
