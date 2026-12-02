
from datetime import datetime, timedelta, timezone

import pytest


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

    assert response.status_code == 400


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

    assert response.status_code == 400


def test_create_checkin_overlapping_session(client, auth_headers):
    first_payload = get_session_times(duration_minutes=60)

    first_response = client.post(
        "/checkins/",
        json=first_payload,
        headers=auth_headers,
    )

    assert first_response.status_code == 201

    # Second session overlaps with the first session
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

    assert second_response.status_code == 400


def test_void_checkin_success(client, auth_headers):
    payload = get_session_times()

    create_response = client.post(
        "/checkins/",
        json=payload,
        headers=auth_headers,
    )

    assert create_response.status_code == 201

    checkin_id = create_response.json()["id"]

    void_response = client.patch(
        f"/checkins/{checkin_id}/void",
        headers=auth_headers,
    )

    assert void_response.status_code == 200
    assert void_response.json()["voided_at"] is not None


def test_void_nonexistent_checkin(client, auth_headers):
    response = client.patch(
        "/checkins/999999/void",
        headers=auth_headers,
    )

    assert response.status_code == 400
