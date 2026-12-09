from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import jwt

from app.config import SECRET_KEY
from app.models.campus import Campus
from app.models.checkin import Checkin
from app.models.pledge import WeeklyPledge
from app.models.pod import Pod
from app.models.pod_member import PodMember
from app.models.rescue_credit import RescueCredit
from app.models.streak import PodStreak
from app.models.subject import Subject
from app.models.user import User
from app.services.auth_service import ALGORITHM, hash_password
from app.services.streak_service import StreakService
from scripts.close_week import evaluate_week

IST = ZoneInfo("Asia/Kolkata")


def _register_and_login(
    client,
    name: str,
    email: str,
    campus_id: int | None = None,
) -> tuple[dict, int, str]:
    payload = {
        "name": name,
        "email": email,
        "password": "password123",
    }
    if campus_id is not None:
        payload["campus_id"] = campus_id

    reg = client.post("/auth/register", json=payload)
    assert reg.status_code == 201
    user_id = reg.json()["user"]["id"]

    login = client.post(
        "/auth/login",
        json={"email": email, "password": "password123"},
    )
    assert login.status_code == 200
    token = login.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}, user_id, token


def _seed_user_directly(
    client,
    name: str,
    email: str,
    role: str,
    campus_id: int | None = None,
) -> tuple[dict, int]:
    db = client.app.state.testing_session_local()
    try:
        user = User(
            name=name,
            email=email.lower(),
            password_hash=hash_password("password123"),
            role=role,
            campus_id=campus_id,
        )
        db.add(user)
        db.commit()
        db.refresh(user)
        user_id = user.id
    finally:
        db.close()

    login = client.post(
        "/auth/login",
        json={"email": email, "password": "password123"},
    )
    assert login.status_code == 200
    token = login.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}, user_id


def test_jwt_claims_and_duplicate_email_409(client):
    db = client.app.state.testing_session_local()
    campus = Campus(name="Pune Campus", location="Pune")
    db.add(campus)
    db.commit()
    db.refresh(campus)
    campus_id = campus.id
    db.close()

    headers, user_id, token = _register_and_login(
        client, "Asha", "Asha@Example.com", campus_id=campus_id
    )
    claims = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
    assert claims is not None
    assert claims["sub"] == str(user_id)
    assert claims["role"] == "student"
    assert claims["campus_id"] == campus_id

    dup = client.post(
        "/auth/register",
        json={
            "name": "Asha Duplicate",
            "email": "asha@example.com",
            "password": "password123",
        },
    )
    assert dup.status_code == 409

    me_resp = client.get("/auth/me", headers=headers)
    assert me_resp.status_code == 200
    assert me_resp.json()["campus_id"] == campus_id


def test_sunday_2350_and_monday_0010_ist_separate_iso_weeks(client):
    sunday_late_ist = datetime(2026, 12, 6, 23, 50, tzinfo=IST)
    monday_early_ist = datetime(2026, 12, 7, 0, 10, tzinfo=IST)

    ws_sun = StreakService.get_week_start(sunday_late_ist)
    ws_mon = StreakService.get_week_start(monday_early_ist)

    assert ws_sun != ws_mon
    assert ws_sun.strftime("%GW%V") == "2026W49"
    assert ws_mon.strftime("%GW%V") == "2026W50"


def test_pair_up_rescue_credits_both_and_blocks_self_rescue(client, monkeypatch):
    # Ensure rescue eligibility time is Friday afternoon IST regardless of wall-clock day
    fixed_friday_ist = datetime(2026, 12, 11, 16, 0, tzinfo=IST)

    class FixedDateTime(datetime):
        @classmethod
        def now(cls, tz=None):
            if tz is None:
                return fixed_friday_ist.replace(tzinfo=None)
            return fixed_friday_ist.astimezone(tz)

    monkeypatch.setattr("app.routers.rescues.datetime", FixedDateTime)

    db = client.app.state.testing_session_local()
    campus = Campus(name="Dantewada", location="Chhattisgarh")
    subj = Subject(slug="sql", name="SQL", description="SQL Joins", is_active=True)
    db.add_all([campus, subj])
    db.commit()
    db.refresh(campus)
    db.refresh(subj)
    campus_id, subject_id = campus.id, subj.id
    db.close()

    req_headers, req_id, _ = _register_and_login(client, "Kabir", "kabir@example.com", campus_id)
    helper_headers, helper_id, _ = _register_and_login(client, "Meena", "meena@example.com", campus_id)
    outsider_headers, _, _ = _register_and_login(client, "Outsider", "outsider_r@example.com", campus_id)

    pod_resp = client.post(
        "/pods/",
        headers=req_headers,
        json={"name": "Night Owls", "campus_id": campus_id},
    )
    assert pod_resp.status_code == 201
    pod_id = pod_resp.json()["id"]
    invite_code = pod_resp.json()["invite_code"]

    join_resp = client.post("/pods/join", headers=helper_headers, json={"invite_code": invite_code})
    assert join_resp.status_code == 200

    # Requester has 0 check-ins on Friday -> behind pace -> 201 rescue created
    create_rescue = client.post(
        f"/pods/{pod_id}/rescues",
        headers=req_headers,
        json={"subject_id": subject_id, "topic_note": "Need help on SQL outer joins and subqueries"},
    )
    assert create_rescue.status_code == 201
    rescue_id = create_rescue.json()["id"]

    # Self-rescue blocked with 409 (BR-11)
    self_complete = client.post(
        f"/rescues/{rescue_id}/complete",
        headers=req_headers,
        json={"duration_minutes": 60},
    )
    assert self_complete.status_code == 409

    # Outsider blocked with 403 (BR-11)
    outsider_complete = client.post(
        f"/rescues/{rescue_id}/complete",
        headers=outsider_headers,
        json={"duration_minutes": 60},
    )
    assert outsider_complete.status_code == 403

    # Helper completes joint 60-minute rescue -> 200 and credits both members
    complete_resp = client.post(
        f"/rescues/{rescue_id}/complete",
        headers=helper_headers,
        json={"duration_minutes": 60},
    )
    assert complete_resp.status_code == 200
    assert complete_resp.json()["status"] == "completed"

    db = client.app.state.testing_session_local()
    try:
        credits = db.query(RescueCredit).filter(RescueCredit.rescue_id == rescue_id).all()
        assert len(credits) == 2
        by_user = {c.user_id: c for c in credits}
        assert by_user[req_id].credit_minutes == 60
        assert by_user[req_id].assist_points == 0
        assert by_user[helper_id].credit_minutes == 60
        assert by_user[helper_id].assist_points == 1
    finally:
        db.close()


def test_close_week_threshold_reset_and_idempotent(client):
    db = client.app.state.testing_session_local()
    try:
        campus = Campus(name="Bengaluru", location="KA")
        db.add(campus)
        db.flush()

        week_start = StreakService.get_week_start(datetime.now(IST)) - timedelta(days=7)
        week_key = week_start.strftime("%GW%V")
        week_start_utc, _ = StreakService.get_week_bounds_utc(week_start)

        users = []
        for idx in range(5):
            u = User(
                name=f"Member {idx}",
                email=f"cw_user_{idx}@example.com",
                password_hash="x",
                role="student",
                campus_id=campus.id,
            )
            db.add(u)
            users.append(u)
        db.flush()

        # Pod A: 4 of 5 members meet pledge (80%) -> streak increments from 0 to 1
        pod_a = Pod(name="Pod 80%", invite_code="CW80PODA", created_by=users[0].id, campus_id=campus.id)
        # Pod B: starts with streak 2, only 3 of 5 meet pledge (60%) -> resets to 0
        pod_b = Pod(
            name="Pod 60%",
            invite_code="CW60PODB",
            created_by=users[0].id,
            campus_id=campus.id,
            current_streak=2,
            best_streak=2,
        )
        db.add_all([pod_a, pod_b])
        db.flush()
        db.add(PodStreak(pod_id=pod_b.id, current_streak=2, best_streak=2, last_evaluated_week=week_start - timedelta(days=7)))

        for idx, u in enumerate(users):
            db.add(PodMember(pod_id=pod_a.id, user_id=u.id, role="owner" if idx == 0 else "member"))
            db.add(PodMember(pod_id=pod_b.id, user_id=u.id, role="owner" if idx == 0 else "member"))
            db.add(WeeklyPledge(pod_id=pod_a.id, user_id=u.id, week_key=week_key, target_sessions=3, effective_target_sessions=3, target_minutes=120, effective_target_minutes=120))
            db.add(WeeklyPledge(pod_id=pod_b.id, user_id=u.id, week_key=week_key, target_sessions=3, effective_target_sessions=3, target_minutes=120, effective_target_minutes=120))

        # Give users 0..3 three 45-min sessions (=135m >= 120m, 3 >= 3) -> Pod A has 4/5 meeting pledge
        # Note: pod_b shares the same 5 users? Use dedicated 5 users for pod_b so progress doesn't mix!
        pod_b_users = []
        for idx in range(5):
            u = User(
                name=f"B Member {idx}",
                email=f"cwb_user_{idx}@example.com",
                password_hash="x",
                role="student",
                campus_id=campus.id,
            )
            db.add(u)
            pod_b_users.append(u)
        db.flush()

        # Replace Pod B members/pledges with pod_b_users
        db.query(PodMember).filter(PodMember.pod_id == pod_b.id).delete()
        db.query(WeeklyPledge).filter(WeeklyPledge.pod_id == pod_b.id).delete()
        for idx, u in enumerate(pod_b_users):
            db.add(PodMember(pod_id=pod_b.id, user_id=u.id, role="owner" if idx == 0 else "member"))
            db.add(WeeklyPledge(pod_id=pod_b.id, user_id=u.id, week_key=week_key, target_sessions=3, effective_target_sessions=3, target_minutes=120, effective_target_minutes=120))

        for u in users[:4]:
            for s in range(3):
                start = week_start_utc + timedelta(days=s, hours=4)
                db.add(Checkin(user_id=u.id, pod_id=pod_a.id, started_at=start, ended_at=start + timedelta(minutes=45), duration_minutes=45, topic_note=f"Study block {s}", created_at=start))

        for u in pod_b_users[:3]:
            for s in range(3):
                start = week_start_utc + timedelta(days=s, hours=4)
                db.add(Checkin(user_id=u.id, pod_id=pod_b.id, started_at=start, ended_at=start + timedelta(minutes=45), duration_minutes=45, topic_note=f"Study block B {s}", created_at=start))

        db.commit()

        # First execution
        res1 = evaluate_week(db, week_start)
        by_pod_1 = {r["pod_id"]: r for r in res1}
        assert by_pod_1[pod_a.id]["successful"] is True
        assert by_pod_1[pod_a.id]["streak_after"] == 1
        assert by_pod_1[pod_b.id]["successful"] is False
        assert by_pod_1[pod_b.id]["streak_after"] == 0

        # Second execution for same week must be idempotent
        res2 = evaluate_week(db, week_start)
        by_pod_2 = {r["pod_id"]: r for r in res2}
        assert by_pod_2[pod_a.id]["streak_after"] == 1
        assert by_pod_2[pod_a.id]["already_evaluated"] is True
        assert by_pod_2[pod_b.id]["streak_after"] == 0
    finally:
        db.close()


def test_campus_admin_cross_campus_403_and_digest_replacement(client):
    db = client.app.state.testing_session_local()
    c1 = Campus(name="Campus One", location="City 1")
    c2 = Campus(name="Campus Two", location="City 2")
    subj = Subject(slug="python", name="Python", description="Py", is_active=True)
    db.add_all([c1, c2, subj])
    db.commit()
    db.refresh(c1)
    db.refresh(c2)
    db.refresh(subj)
    c1_id, c2_id, subj_id = c1.id, c2.id, subj.id
    db.close()

    student_headers, _, _ = _register_and_login(client, "Student C1", "sc1@example.com", c1_id)
    admin_c2_headers, _ = _seed_user_directly(client, "Admin C2", "ac2@example.com", "campus_admin", c2_id)
    org_headers, _ = _seed_user_directly(client, "Org Admin", "org@example.com", "org_admin", c1_id)

    now = datetime.now(timezone.utc)
    # Create two identical topic notes -> triggers duplicate_topic_note AnomalyFlag
    for idx in range(2):
        start = now - timedelta(hours=4 - idx * 2)
        resp = client.post(
            "/checkins/",
            headers=student_headers,
            json={
                "subject_id": subj_id,
                "started_at": start.isoformat(),
                "ended_at": (start + timedelta(minutes=45)).isoformat(),
                "topic_note": "Identical duplicated note for anomaly testing",
            },
        )
        assert resp.status_code == 201

    flags_org = client.get("/moderation/flags", headers=org_headers)
    assert flags_org.status_code == 200
    assert len(flags_org.json()) >= 1
    flag_id = flags_org.json()[0]["flag_id"]

    # Campus 2 admin trying to invalidate Campus 1 student flag -> 403 (BR-14)
    cross_resolve = client.patch(
        f"/moderation/flags/{flag_id}",
        headers=admin_c2_headers,
        json={"resolution": "invalidate"},
    )
    assert cross_resolve.status_code == 403

    # Regenerating weekly digest twice for same week + campus replaces record (BR-15)
    week_key = datetime.now(IST).strftime("%GW%V")
    d1 = client.post("/digest/generate", headers=org_headers, json={"week_key": week_key, "campus_id": c1_id})
    assert d1.status_code == 200
    id1 = d1.json()["id"]

    d2 = client.post("/digest/generate", headers=org_headers, json={"week_key": week_key, "campus_id": c1_id})
    assert d2.status_code == 200
    assert d2.json()["id"] == id1

    # Org-wide digest (campus_id = null)
    d_org1 = client.post("/digest/generate", headers=org_headers, json={"week_key": week_key})
    assert d_org1.status_code == 200
    d_org2 = client.post("/digest/generate", headers=org_headers, json={"week_key": week_key})
    assert d_org2.status_code == 200
    assert d_org2.json()["id"] == d_org1.json()["id"]

    fetch_org = client.get(f"/digest/?week_key={week_key}", headers=student_headers)
    assert fetch_org.status_code == 200

    lb_pods = client.get("/leaderboard/pods", headers=student_headers)
    lb_helpers = client.get("/leaderboard/helpers", headers=student_headers)
    assert lb_pods.status_code == 200
    assert lb_helpers.status_code == 200
