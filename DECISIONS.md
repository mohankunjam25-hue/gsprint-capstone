# Architecture & Design Decisions

This document records the team's decisions for the open questions in Section 6 of Capstone Spec 4 (`GroupSprint`).

## 1. Cross-Midnight IST Sessions (23:30 IST Sunday to 00:30 IST Monday)

- **Decision:** Attribute a study session's **IST calendar day** and **ISO week (`week_key`)** to its **`started_at` timestamp converted to IST (`Asia/Kolkata`)**.
- **Alternatives Considered:** Splitting a single check-in proportionally across two days/weeks, or attributing it to `ended_at`.
- **Why:** Attributing by `started_at` keeps each check-in atomic (one database row equals one session, one daily cap bucket, and one ISO week) without inventing synthetic split rows, while preserving exact `[started_at, ended_at)` UTC intervals for overlap detection (`BR-6`).

## 2. Check-ins When a Member Belongs to 2 Active Pods

- **Decision:** `pod_id` on `checkins` is optional and acts as context for filtering a pod's feed, while weekly pledge progress (`get_member_weekly_progress`), daily study cap (`BR-7`), and time-overlap detection (`BR-6`) evaluate a learner's non-voided check-ins + completed `RescueCredit` rows across all pods for that IST week.
- **Alternatives Considered:** Requiring a strict pod FK on every check-in and isolating minutes per pod.
- **Why:** A learner studying a shared topic once shouldn't have to fake-duplicate sessions across pods (which would violate `BR-6` overlap checks), and keeping `pod_id` nullable maintains full compatibility with the frontend check-in logger.

## 3. Idempotent Weekly Streak Evaluation (`close_week.py`)

- **Decision:** Use a dedicated `pod_streak_evaluations` table with a unique constraint on `(pod_id, week_start)` alongside `pod_streaks` (and cached `current_streak` / `best_streak` columns on `pods`).
- **Alternatives Considered:** Storing only `current_streak` and `last_evaluated_week` on `pods`.
- **Why:** Recording an immutable row per `(pod_id, week_start)` in `pod_streak_evaluations` provides an audit trail (`active_member_count`, `pledged_member_count`, `successful`, `streak_after_evaluation`) and guarantees `scripts/close_week.py` returns the cached result if run twice for the same week without double-incrementing or resetting streaks (`BR-12`).

## 4. Pod Active Status & Streaks When Dropping Below 3 Members

- **Decision:** Allow a non-owner member to leave (`left_at = now`), while rejecting pod evaluation (`successful = False` / streak reset to 0) in `close_week.py` if active membership falls below 3 at week close (`BR-12`), without automatically deleting or archiving historical data.
- **Alternatives Considered:** Auto-archiving the pod immediately on leave or blocking all leaves below 3 members.
- **Why:** Learners should never be trapped inside a pod they no longer participate in, and another teammate can join mid-week before Sunday 23:59:59 IST to restore the minimum capacity of 3 (`BR-1`).

## 5. PostgreSQL `NULL` Uniqueness for Org-Wide Digests `(week_key, campus_id)`

- **Decision:** Store org-wide digests with `campus_id = NULL` and enforce uniqueness in PostgreSQL via two partial unique indexes (`WHERE campus_id IS NOT NULL` on `(week_key, campus_id)` and `WHERE campus_id IS NULL` on `(week_key)`), plus application-level lookup and in-place replacement in `digest_service.py` (`BR-15`).
- **Alternatives Considered:** Sentinel `campus_id = 0` row or `NULLS NOT DISTINCT` (PostgreSQL 15+ only).
- **Why:** Standard `UNIQUE(week_key, campus_id)` treats multiple `NULL` rows as distinct in SQL. Two partial unique indexes work reliably across PostgreSQL versions and SQLite tests while keeping `campus_id` clean as a real foreign key.

## 6. Pagination on List Endpoints (`GET /leaderboard/*` and Check-in Feeds)

- **Decision:** Use explicit `limit` and `offset` query parameters with a default `limit=20` (max `100`) on `GET /leaderboard/pods`, `GET /leaderboard/helpers`, and check-in history endpoints.
- **Alternatives Considered:** Keyset/cursor pagination or unpaginated full-table responses.
- **Why:** `limit` + `offset` is simple for beginners and React/Swagger clients to consume, easy to jump across pages, and prevents unbounded queries as check-in volume grows.

## 7. Front Door Choice (React + Vite Single-Page Web Application)

- **Decision:** Built a React + Vite web application (`frontend/`) paired with FastAPI CORS and static OpenAPI/Swagger UI (`/docs`), communicating exclusively via REST API endpoints.
- **Alternatives Considered:** Terminal CLI menu or Discord bot.
- **Why:** A browser web UI makes live projector demos easy—showing real-time pod progress bars, pledges, check-ins, Pair-Up Rescues, leaderboards, campus moderation, and team chat without database coupling.
