# GroupSprint — Study Pods & Weekly Pledges Testing Guide (Dilip's Module: FR-03 & FR-04)

This guide explains how to start the server, authenticate in Swagger UI (`/docs`), and test every **Study Pods (FR-03)** and **Weekly Pledges (FR-04)** endpoint, including request/response keys, business rules, and expected HTTP status codes.

---

## 1. Server Setup & Starting FastAPI

Make sure `.env` contains both required variables (`DATABASE_URL` and `SECRET_KEY`), then run Uvicorn from inside the **`gsprint-capstone`** directory:

```powershell
cd C:\Users\dilip\groupsprintcapstone\gsprint-capstone
.\.venv\Scripts\activate
python -m uvicorn app.main:app --reload
```

Open Swagger UI in your browser:
- **Swagger UI:** `http://127.0.0.1:8000/docs`

---

## 2. Authentication in Swagger UI

1. **Register User 1** via `POST /auth/register`:
   ```json
   {
     "name": "Dilip",
     "email": "dilip@example.com",
     "password": "password123"
   }
   ```
   - **Expected:** `201 Created`

2. **Login** via `POST /auth/login`:
   ```json
   {
     "email": "dilip@example.com",
     "password": "password123"
   }
   ```
   - **Expected:** `200 OK` with `access_token`

3. **Authorize in Swagger UI:**
   - Click the **Authorize** button (top-right of `/docs`).
   - Paste **only** the `access_token` string (do **not** type `Bearer `).
   - Click **Authorize**, then **Close**.

---

## 3. Prerequisite: Get or Create a `campus_id`

Creating a pod requires an existing `campus_id`.

- **Option A (Campus already exists):** Call `GET /campuses/` and copy an `id` (e.g. `1`).
- **Option B (Create a campus as Admin):**
  1. Promote User 1 to admin in PostgreSQL:
     ```sql
     UPDATE users SET role = 'admin' WHERE email = 'dilip@example.com';
     ```
  2. Call `POST /auth/login` again to get a fresh token and re-authorize in `/docs`.
  3. Call `POST /campuses/`:
     ```json
     {
       "name": "Dantewada Campus",
       "location": "Chhattisgarh"
     }
     ```
     - **Expected:** `201 Created`

---

## 4. Study Pods Endpoints (`/pods`) — FR-03

### 4.1 `POST /pods/` — Create a Study Pod
Creates an active pod, generates a unique 8-character uppercase `invite_code`, and adds the creator as `"owner"`.

- **Auth:** Bearer Token required
- **Request Body:**
  ```json
  {
    "name": "Python Backend Pod",
    "description": "Daily FastAPI practice group",
    "campus_id": 1
  }
  ```
- **Validation & Rules:**
  - `name`: string, 3–100 chars (required)
  - `description`: string | null (optional)
  - `campus_id`: integer (must exist in `campuses`)
  - User can be an active member of **at most 2 active pods**.
- **Expected:** `201 Created` (save `id` and `invite_code` from response)
- **Errors:**
  - `404 Not Found`: `"Campus not found."`
  - `400 Bad Request`: `"You can be a member of at most 2 active pods."`

---

### 4.2 `GET /pods/` — List My Active Pods
Returns all active pods the authenticated user is currently a member of.

- **Auth:** Bearer Token required
- **Expected:** `200 OK` (array of `PodResponse`)

---

### 4.3 `GET /pods/{pod_id}` — Get Pod Details & Capacity Status
Returns pod info, active members list, `active_member_count`, and `is_capacity_valid` (`true` when `3 <= active_member_count <= 6`).

- **Auth:** Bearer Token required (must be an active member)
- **Expected:** `200 OK`
- **Errors:**
  - `403 Forbidden`: `"You are not an active member of this pod."`
  - `404 Not Found`: `"Active pod not found."`

---

### 4.4 `POST /pods/join` — Join a Study Pod via Invite Code
Test with **User 2** (register & login as a second user, then update **Authorize** in Swagger UI).

- **Auth:** Bearer Token required
- **Request Body:**
  ```json
  {
    "invite_code": "CJUU6VN4"
  }
  ```
- **Validation & Rules:**
  - `invite_code`: exact 8 characters (automatically stripped & uppercased)
  - Pod must be `"active"`
  - Pod cannot exceed **6 active members**
  - User cannot belong to more than **2 active pods**
- **Expected:** `200 OK` (returns `PodResponse`)
- **Errors:**
  - `404 Not Found`: `"Active pod not found. Check the invite code."`
  - `409 Conflict`: `"You are already a member of this pod."`
  - `400 Bad Request`: `"This pod already has 6 active members."` or `"You can be a member of at most 2 active pods."`

---

### 4.5 `POST /pods/{pod_id}/leave` — Leave a Study Pod
Marks the user's membership as left (`left_at` set to current UTC time).

- **Auth:** Bearer Token required
- **Request Body:** None
- **Rules:**
  - User must be an active member.
  - Pod **owner** cannot leave before transferring ownership.
- **Expected:** `200 OK`
  ```json
  {
    "message": "You have successfully left the pod.",
    "pod_id": 1
  }
  ```
- **Errors:**
  - `400 Bad Request`: `"Pod owner cannot leave before transferring ownership."`
  - `404 Not Found`: `"Active pod not found."` or `"You are not an active member of this pod."`

---

### 4.6 `POST /pods/{pod_id}/transfer-ownership` — Transfer Ownership
Transfers `"owner"` role from the current owner to another active member.

- **Auth:** Bearer Token required (current pod owner only)
- **Request Body:**
  ```json
  {
    "new_owner_id": 2
  }
  ```
- **Expected:** `200 OK`
  ```json
  {
    "message": "Pod ownership transferred successfully.",
    "pod_id": 1,
    "new_owner_id": 2
  }
  ```
- **Errors:**
  - `403 Forbidden`: `"Only the pod owner can transfer ownership."`
  - `400 Bad Request`: `"You are already the pod owner."`
  - `404 Not Found`: `"Target user is not an active member of this pod."`

---

## 5. Weekly Pledges Endpoints (`/pods/{pod_id}/pledges`) — FR-04

### 5.1 `POST /pods/{pod_id}/pledges/` — Create Weekly Pledge
Creates a weekly study pledge for the current IST week (`%GW%V`, e.g. `2026W50`).

- **Auth:** Bearer Token required (active pod member)
- **Request Body:**
  ```json
  {
    "target_minutes": 420
  }
  ```
- **Rules:**
  - `target_minutes`: integer, `30` to `4200`
  - **Midweek Prorating:** On Monday (`weekday == 0`), `is_prorated = false` and `effective_target_minutes = target_minutes`. On Tuesday–Sunday, `is_prorated = true` and `effective_target_minutes = round(target_minutes * (7 - weekday) / 7)`.
- **Expected:** `201 Created`
- **Errors:**
  - `409 Conflict`: `"Weekly pledge already exists for this week."`
  - `403 Forbidden`: `"You are not an active member of this pod."`

---

### 5.2 `GET /pods/{pod_id}/pledges/me` — Get My Weekly Pledge
Returns your pledge for the current week, with `is_locked` dynamically updated if you have logged an active check-in this week.

- **Expected:** `200 OK`
- **Errors:** `404 Not Found` if no pledge exists for this week.

---

### 5.3 `GET /pods/{pod_id}/pledges/` — List Pod Weekly Pledges
Returns all members' pledges in the pod for the current week.

- **Expected:** `200 OK`

---

### 5.4 `PUT /pods/{pod_id}/pledges/me` — Update My Weekly Pledge
Updates `target_minutes` (and recalculates prorated `effective_target_minutes`) **only if you have not logged an active check-in this week**.

- **Request Body:**
  ```json
  {
    "target_minutes": 600
  }
  ```
- **Expected:**
  - **Before first check-in:** `200 OK`
  - **After first check-in (`POST /checkins/`):** `400 Bad Request` (`"Pledge is locked after your first check-in this week."`)

---

## 6. Quick End-to-End Test Checklist

1. `POST /auth/register` + `POST /auth/login` (User 1) → Authorize in `/docs`.
2. `GET /campuses/` (or create campus as admin) → get `campus_id`.
3. `POST /pods/` → `201`, copy `pod_id` and `invite_code`.
4. `GET /pods/` & `GET /pods/{pod_id}` → `200`.
5. Register/login as User 2 → Authorize as User 2 → `POST /pods/join` → `200`.
6. `POST /pods/{pod_id}/pledges/` → `201` (check `is_prorated` & `effective_target_minutes`).
7. `PUT /pods/{pod_id}/pledges/me` → `200` (before check-in).
8. `POST /checkins/` (15–240 min recent UTC window) → `201`.
9. `GET /pods/{pod_id}/pledges/me` → `is_locked: true`.
10. `PUT /pods/{pod_id}/pledges/me` → `400` (locked).
11. `POST /pods/{pod_id}/leave` as User 2 → `200`.

---

## 7. Run Automated Unit Tests

From inside `gsprint-capstone`:

```powershell
python -m pytest tests/test_pods.py tests/test_pledges.py -v
```
