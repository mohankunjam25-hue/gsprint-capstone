from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from app.database import get_db
from app.main import app
from app.models.campus import Campus
from app.services.pledge_service import calculate_prorated_minutes


def _register_and_login(client, name: str, email: str, password: str = "password123") -> dict:
    reg = client.post(
        "/auth/register",
        json={"name": name, "email": email, "password": password},
    )
    assert reg.status_code == 201

    login = client.post(
        "/auth/login",
        json={"email": email, "password": password},
    )
    assert login.status_code == 200
    token = login.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def _create_campus_and_pod(client, headers) -> int:
    override = app.dependency_overrides[get_db]
    db = next(override())
    try:
        campus = Campus(name="Pledge Campus", location="CG")
        db.add(campus)
        db.commit()
        db.refresh(campus)
        campus_id = campus.id
    finally:
        db.close()

    pod_resp = client.post(
        "/pods/",
        headers=headers,
        json={"name": "Pledge Pod", "campus_id": campus_id},
    )
    assert pod_resp.status_code == 201
    return pod_resp.json()["id"]


def test_prorating_logic():
    ist = ZoneInfo("Asia/Kolkata")
    monday = datetime(2026, 12, 7, 10, 0, tzinfo=ist)  # Monday
    eff_mon, prorated_mon = calculate_prorated_minutes(700, monday)
    assert eff_mon == 700
    assert prorated_mon is False

    wednesday = datetime(2026, 12, 9, 10, 0, tzinfo=ist)  # Wednesday (5 days left)
    eff_wed, prorated_wed = calculate_prorated_minutes(700, wednesday)
    assert eff_wed == 500
    assert prorated_wed is True

    sunday = datetime(2026, 12, 13, 10, 0, tzinfo=ist)  # Sunday (1 day left)
    eff_sun, prorated_sun = calculate_prorated_minutes(700, sunday)
    assert eff_sun == 100
    assert prorated_sun is True


def test_create_get_update_and_lock_pledge(client):
    headers = _register_and_login(client, "Dilip", "dilip_pledge@example.com")
    pod_id = _create_campus_and_pod(client, headers)

    # Create weekly pledge
    create_resp = client.post(
        f"/pods/{pod_id}/pledges/",
        headers=headers,
        json={"target_minutes": 420},
    )
    assert create_resp.status_code == 201
    pledge = create_resp.json()
    assert pledge["pod_id"] == pod_id
    assert pledge["target_minutes"] == 420
    assert pledge["is_locked"] is False

    # Duplicate create in same week -> 409
    dup_resp = client.post(
        f"/pods/{pod_id}/pledges/",
        headers=headers,
        json={"target_minutes": 500},
    )
    assert dup_resp.status_code == 409

    # Update before first check-in -> 200
    update_resp = client.put(
        f"/pods/{pod_id}/pledges/me",
        headers=headers,
        json={"target_minutes": 600},
    )
    assert update_resp.status_code == 200
    assert update_resp.json()["target_minutes"] == 600

    # List pod pledges
    list_resp = client.get(f"/pods/{pod_id}/pledges/", headers=headers)
    assert list_resp.status_code == 200
    assert len(list_resp.json()) == 1

    # Log a valid check-in in the current week -> locks pledge
    now_utc = datetime.now(timezone.utc)
    started_at = (now_utc - timedelta(hours=2)).isoformat()
    ended_at = (now_utc - timedelta(hours=1)).isoformat()
    checkin_resp = client.post(
        "/checkins/",
        headers=headers,
        json={
            "started_at": started_at,
            "ended_at": ended_at,
            "topic_note": "Practicing weekly pledges and locking",
        },
    )
    assert checkin_resp.status_code == 201

    # GET reflects is_locked == True
    get_resp = client.get(f"/pods/{pod_id}/pledges/me", headers=headers)
    assert get_resp.status_code == 200
    assert get_resp.json()["is_locked"] is True

    # PUT lowering pledge after first check-in -> 409 conflict (BR-2)
    lower_update = client.put(
        f"/pods/{pod_id}/pledges/me",
        headers=headers,
        json={"target_minutes": 300},
    )
    assert lower_update.status_code == 409
    assert "lower" in lower_update.json()["detail"].lower()

    # Raising pledge after first check-in is allowed -> 200
    raise_update = client.put(
        f"/pods/{pod_id}/pledges/me",
        headers=headers,
        json={"target_minutes": 700},
    )
    assert raise_update.status_code == 200
    assert raise_update.json()["target_minutes"] == 700


def test_non_member_cannot_create_pledge(client):
    owner_headers = _register_and_login(client, "Owner", "owner_p@example.com")
    other_headers = _register_and_login(client, "Outsider", "outsider_p@example.com")
    pod_id = _create_campus_and_pod(client, owner_headers)

    resp = client.post(
        f"/pods/{pod_id}/pledges/",
        headers=other_headers,
        json={"target_minutes": 300},
    )
    assert resp.status_code == 403


def test_thursday_prorating_sessions_and_minutes():
    from app.services.pledge_service import calculate_prorated_targets

    ist = ZoneInfo("Asia/Kolkata")
    thursday = datetime(2026, 12, 10, 14, 0, tzinfo=ist)  # 4 remaining days (Thu-Sun)
    eff_sessions, eff_minutes, is_prorated = calculate_prorated_targets(5, 350, thursday)

    assert is_prorated is True
    assert eff_sessions == 3  # ceil(5 * 4 / 7) = 3
    assert eff_minutes == 200  # ceil(350 * 4 / 7) = 200


def test_pledge_bounds_and_met_pledge_status(client):
    headers = _register_and_login(client, "Meena", "meena_pledge@example.com")
    pod_id = _create_campus_and_pod(client, headers)

    # Out-of-bounds sessions & minutes -> 422 (BR-2)
    bad_resp = client.post(
        f"/pods/{pod_id}/pledges/",
        headers=headers,
        json={"target_sessions": 2, "target_minutes": 100},
    )
    assert bad_resp.status_code == 422

    # Valid minimum pledge: 3 sessions, 120 minutes
    create_resp = client.post(
        f"/pods/{pod_id}/pledges/",
        headers=headers,
        json={"target_sessions": 3, "target_minutes": 120},
    )
    assert create_resp.status_code == 201

    now_utc = datetime.now(timezone.utc)
    for idx in range(3):
        start = now_utc - timedelta(hours=(idx + 1) * 2)
        end = start + timedelta(minutes=45)
        chk = client.post(
            "/checkins/",
            headers=headers,
            json={
                "pod_id": pod_id,
                "started_at": start.isoformat(),
                "ended_at": end.isoformat(),
                "topic_note": f"Focused DSA problem solving session {idx + 1}",
            },
        )
        assert chk.status_code == 201

    me_pledge = client.get(f"/pods/{pod_id}/pledges/me", headers=headers)
    assert me_pledge.status_code == 200
    body = me_pledge.json()
    assert body["logged_sessions"] >= 3
    assert body["logged_minutes"] >= 135
    assert body["met_pledge"] is True
