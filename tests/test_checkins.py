from datetime import datetime, timedelta, timezone

from app.models.checkin import Checkin


def get_session_times(duration_minutes: int = 60):
    now = datetime.now(timezone.utc)

    started_at = now - timedelta(minutes=duration_minutes)
    ended_at = now

    return {
        "started_at": started_at.isoformat(),
        "ended_at": ended_at.isoformat(),
        "topic_note": "Practiced Python backend development.",
    }


def test_create_checkin_success(client, auth_headers):
    payload = get_session_times()

    response = client.post(
        "/checkins/",
        json=payload,
        headers=auth_headers,
    )

    assert response.status_code == 201

    data = response.json()

    assert data["duration_minutes"] == 60
    assert data["topic_note"] == payload["topic_note"]
    assert data["id"] is not None


def test_create_checkin_invalid_duration(client, auth_headers):
    payload = get_session_times(duration_minutes=10)

    response = client.post(
        "/checkins/",
        json=payload,
        headers=auth_headers,
    )

    assert response.status_code == 422


def test_create_checkin_future_time(client, auth_headers):
    future_time = datetime.now(timezone.utc) + timedelta(hours=1)

    payload = {
        "started_at": future_time.isoformat(),
        "ended_at": (future_time + timedelta(minutes=60)).isoformat(),
        "topic_note": "Practiced Python backend development.",
    }

    response = client.post(
        "/checkins/",
        json=payload,
        headers=auth_headers,
    )

    assert response.status_code == 422


def test_create_checkin_overlapping_session(client, auth_headers):
    first_payload = get_session_times(duration_minutes=60)

    first_response = client.post(
        "/checkins/",
        json=first_payload,
        headers=auth_headers,
    )

    assert first_response.status_code == 201

    second_payload = {
        "started_at": first_payload["started_at"],
        "ended_at": first_payload["ended_at"],
        "topic_note": "Worked on another backend topic.",
    }

    second_response = client.post(
        "/checkins/",
        json=second_payload,
        headers=auth_headers,
    )

    assert second_response.status_code == 409

    # Voiding the first session within 30 minutes allows the new check-in to succeed
    first_id = first_response.json()["id"]
    del_resp = client.delete(f"/checkins/{first_id}", headers=auth_headers)
    assert del_resp.status_code == 200

    retry_response = client.post(
        "/checkins/",
        json=second_payload,
        headers=auth_headers,
    )
    assert retry_response.status_code == 201


def test_void_checkin_after_30_minutes(client, auth_headers):
    payload = get_session_times()

    create_response = client.post(
        "/checkins/",
        json=payload,
        headers=auth_headers,
    )

    assert create_response.status_code == 201

    checkin_id = create_response.json()["id"]

    TestingSessionLocal = client.app.state.testing_session_local
    db = TestingSessionLocal()

    checkin = (
        db.query(Checkin)
        .filter(Checkin.id == checkin_id)
        .first()
    )

    checkin.created_at = datetime.now(timezone.utc) - timedelta(
        minutes=31
    )

    db.commit()
    db.close()

    response = client.patch(
        f"/checkins/{checkin_id}/void",
        headers=auth_headers,
    )

    assert response.status_code == 409


def test_void_nonexistent_checkin(client, auth_headers):
    response = client.patch(
        "/checkins/999999/void",
        headers=auth_headers,
    )

    assert response.status_code == 404


def test_create_checkin_older_than_24_hours(client, auth_headers):
    old_time = datetime.now(timezone.utc) - timedelta(hours=25)

    payload = {
        "started_at": old_time.isoformat(),
        "ended_at": (old_time + timedelta(minutes=60)).isoformat(),
        "topic_note": "Practiced Python backend development.",
    }

    response = client.post(
        "/checkins/",
        json=payload,
        headers=auth_headers,
    )

    assert response.status_code == 422


def test_create_checkin_daily_limit(client, auth_headers):
    from zoneinfo import ZoneInfo

    ist = ZoneInfo("Asia/Kolkata")
    now_ist = datetime.now(ist)

    if now_ist.hour >= 11:
        base = now_ist.replace(hour=0, minute=10, second=0, microsecond=0)
    else:
        yesterday = (now_ist - timedelta(days=1)).date()
        base = datetime(yesterday.year, yesterday.month, yesterday.day, 13, 0, tzinfo=ist)

    # Create 4 sessions of 150 minutes = 600 minutes
    for i in range(4):
        started_at = base + timedelta(minutes=i * 150)
        ended_at = started_at + timedelta(minutes=150)

        payload = {
            "started_at": started_at.isoformat(),
            "ended_at": ended_at.isoformat(),
            "topic_note": f"Practiced Python backend development session {i}.",
        }

        response = client.post(
            "/checkins/",
            json=payload,
            headers=auth_headers,
        )

        assert response.status_code == 201

    # Try to add another 60-minute session on the same IST calendar day -> 429
    started_at = base + timedelta(minutes=600)
    ended_at = started_at + timedelta(minutes=60)

    payload = {
        "started_at": started_at.isoformat(),
        "ended_at": ended_at.isoformat(),
        "topic_note": "Practiced Python backend development overflow.",
    }

    response = client.post(
        "/checkins/",
        json=payload,
        headers=auth_headers,
    )

    assert response.status_code == 429

def test_void_checkin_success(client, auth_headers):
    payload = get_session_times()
    response = client.post(
        "/checkins/",
        json=payload,
        headers=auth_headers,
    )

    checkin_id = response.json()["id"]

    void_response = client.patch(
        f"/checkins/{checkin_id}/void",
        headers=auth_headers,
    )

    assert void_response.status_code == 200
    

def test_create_checkin_invalid_topic_note(client, auth_headers):
    payload = get_session_times()
    payload["topic_note"] = "Short"

    response = client.post(
        "/checkins/",
        json=payload,
        headers=auth_headers,
    )

    assert response.status_code == 422