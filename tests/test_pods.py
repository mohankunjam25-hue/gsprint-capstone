from app.database import get_db
from app.main import app
from app.models.campus import Campus


def _register_and_login(client, name: str, email: str, password: str = "password123") -> tuple[dict, int]:
    reg = client.post(
        "/auth/register",
        json={"name": name, "email": email, "password": password},
    )
    assert reg.status_code == 201
    user_id = reg.json()["user"]["id"]

    login = client.post(
        "/auth/login",
        json={"email": email, "password": password},
    )
    assert login.status_code == 200
    token = login.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}, user_id


def _create_campus(client, name: str = "Dantewada Campus") -> int:
    override = app.dependency_overrides[get_db]
    db_gen = override()
    db = next(db_gen)
    try:
        campus = Campus(name=name, location="Chhattisgarh")
        db.add(campus)
        db.commit()
        db.refresh(campus)
        return campus.id
    finally:
        db_gen.close()


def test_create_pod_and_list(client):
    headers, user_id = _register_and_login(client, "Dilip", "dilip@example.com")
    campus_id = _create_campus(client)

    response = client.post(
        "/pods/",
        headers=headers,
        json={
            "name": "Python Backend Pod",
            "description": "Daily FastAPI practice",
            "campus_id": campus_id,
        },
    )
    assert response.status_code == 201
    data = response.json()
    assert data["name"] == "Python Backend Pod"
    assert data["created_by"] == user_id
    assert data["campus_id"] == campus_id
    assert data["status"] == "active"
    assert len(data["invite_code"]) == 8
    assert data["invite_code"].isalnum()

    list_resp = client.get("/pods/", headers=headers)
    assert list_resp.status_code == 200
    assert len(list_resp.json()) == 1
    assert list_resp.json()[0]["my_role"] == "owner"
    assert list_resp.json()[0]["member_count"] == 1


def test_create_pod_missing_campus_returns_404(client):
    headers, _ = _register_and_login(client, "Dilip", "dilip@example.com")
    response = client.post(
        "/pods/",
        headers=headers,
        json={"name": "Orphan Pod", "campus_id": 9999},
    )
    assert response.status_code == 404


def test_join_leave_and_capacity_limits(client):
    owner_headers, _ = _register_and_login(client, "Owner", "owner@example.com")
    campus_id = _create_campus(client)

    pod_resp = client.post(
        "/pods/",
        headers=owner_headers,
        json={"name": "Study Pod", "campus_id": campus_id},
    )
    assert pod_resp.status_code == 201
    pod_id = pod_resp.json()["id"]
    invite_code = pod_resp.json()["invite_code"]

    member_headers_list = []
    member_ids = []
    for i in range(1, 6):
        h, uid = _register_and_login(client, f"Member {i}", f"m{i}@example.com")
        member_headers_list.append(h)
        member_ids.append(uid)
        join_resp = client.post(
            "/pods/join",
            headers=h,
            json={"invite_code": invite_code.lower()},
        )
        assert join_resp.status_code == 200

    detail_resp = client.get(f"/pods/{pod_id}", headers=owner_headers)
    assert detail_resp.status_code == 200
    assert detail_resp.json()["active_member_count"] == 6
    assert detail_resp.json()["is_capacity_valid"] is True

    extra_headers, _ = _register_and_login(client, "Extra", "extra@example.com")
    full_resp = client.post(
        "/pods/join",
        headers=extra_headers,
        json={"invite_code": invite_code},
    )
    assert full_resp.status_code == 409
    assert "6 active members" in full_resp.json()["detail"]

    owner_leave = client.post(f"/pods/{pod_id}/leave", headers=owner_headers)
    assert owner_leave.status_code == 400

    member_leave = client.post(f"/pods/{pod_id}/leave", headers=member_headers_list[0])
    assert member_leave.status_code == 200
    assert member_leave.json()["pod_id"] == pod_id

    transfer_resp = client.post(
        f"/pods/{pod_id}/transfer-ownership",
        headers=owner_headers,
        json={"new_owner_id": member_ids[1]},
    )
    assert transfer_resp.status_code == 200

    owner_leave_after = client.post(f"/pods/{pod_id}/leave", headers=owner_headers)
    assert owner_leave_after.status_code == 200


def test_join_pod_invalid_code(client, auth_headers):
    response = client.post(
        "/pods/join",
        json={"invite_code": "BADCODE1"},
        headers=auth_headers,
    )
    assert response.status_code == 404


def test_max_two_active_pods_per_user(client):
    headers, _ = _register_and_login(client, "Dilip", "dilip2@example.com")
    campus_id = _create_campus(client, "Raipur Campus")

    for idx in range(2):
        resp = client.post(
            "/pods/",
            headers=headers,
            json={"name": f"Pod {idx}", "campus_id": campus_id},
        )
        assert resp.status_code == 201

    third = client.post(
        "/pods/",
        headers=headers,
        json={"name": "Pod 3", "campus_id": campus_id},
    )
    assert third.status_code == 409
    assert "at most 2 active pods" in third.json()["detail"]
