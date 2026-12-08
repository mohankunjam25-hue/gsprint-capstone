from app.database import get_db
from app.main import app
from app.models.campus import Campus


def create_test_campus() -> int:
    override = app.dependency_overrides[get_db]
    db_gen = override()
    db = next(db_gen)
    try:
        campus = Campus(name="Dantewada Campus", location="Chhattisgarh")
        db.add(campus)
        db.commit()
        db.refresh(campus)
        return campus.id
    finally:
        db_gen.close()


def register_and_login(client, email: str, name: str = "Pod Member") -> dict:
    register_response = client.post(
        "/auth/register",
        json={"name": name, "email": email, "password": "password123"},
    )
    assert register_response.status_code == 201

    login_response = client.post(
        "/auth/login",
        json={"email": email, "password": "password123"},
    )
    assert login_response.status_code == 200
    token = login_response.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_create_pod_success(client, auth_headers):
    campus_id = create_test_campus()

    response = client.post(
        "/pods/",
        json={
            "name": "Python Pod",
            "description": "Daily backend study group",
            "campus_id": campus_id,
        },
        headers=auth_headers,
    )

    assert response.status_code == 201
    data = response.json()
    assert data["name"] == "Python Pod"
    assert data["campus_id"] == campus_id
    assert data["status"] == "active"
    assert len(data["invite_code"]) == 8


def test_create_pod_campus_not_found(client, auth_headers):
    response = client.post(
        "/pods/",
        json={"name": "Missing Campus Pod", "campus_id": 9999},
        headers=auth_headers,
    )

    assert response.status_code == 404


def test_join_and_leave_pod_flow(client, auth_headers):
    campus_id = create_test_campus()

    create_response = client.post(
        "/pods/",
        json={"name": "FastAPI Pod", "campus_id": campus_id},
        headers=auth_headers,
    )
    assert create_response.status_code == 201
    pod = create_response.json()

    member_headers = register_and_login(client, "member2@example.com")

    join_response = client.post(
        "/pods/join",
        json={"invite_code": pod["invite_code"]},
        headers=member_headers,
    )
    assert join_response.status_code == 200
    assert join_response.json()["id"] == pod["id"]

    # Owner cannot leave before transferring ownership
    owner_leave = client.post(f"/pods/{pod['id']}/leave", headers=auth_headers)
    assert owner_leave.status_code == 400

    # Regular member can leave
    member_leave = client.post(f"/pods/{pod['id']}/leave", headers=member_headers)
    assert member_leave.status_code == 200
    assert member_leave.json()["pod_id"] == pod["id"]


def test_join_pod_invalid_code(client, auth_headers):
    response = client.post(
        "/pods/join",
        json={"invite_code": "BADCODE1"},
        headers=auth_headers,
    )

    assert response.status_code == 404
