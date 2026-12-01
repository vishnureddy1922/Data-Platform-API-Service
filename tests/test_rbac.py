import pytest


@pytest.mark.parametrize(
    "path, viewer, analyst, admin",
    [
        ("/api/v1/metrics/daily-sales", 200, 200, 200),
        ("/api/v1/metrics/summary", 200, 200, 200),
        ("/api/v1/customers", 403, 200, 200),
        ("/api/v1/customers/C1/orders", 403, 200, 200),
        ("/api/v1/admin/users", 403, 403, 200),
    ],
)
def test_role_matrix(client, viewer_headers, analyst_headers, admin_headers, path, viewer, analyst, admin):
    assert client.get(path, headers=viewer_headers).status_code == viewer
    assert client.get(path, headers=analyst_headers).status_code == analyst
    assert client.get(path, headers=admin_headers).status_code == admin


def test_analyst_sees_masked_email(client, analyst_headers):
    resp = client.get("/api/v1/customers/C1", headers=analyst_headers)
    assert resp.json()["email"] == "j*******@example.com"


def test_admin_sees_full_email(client, admin_headers):
    resp = client.get("/api/v1/customers/C1", headers=admin_headers)
    assert resp.json()["email"] == "jane.doe@example.com"


def test_admin_can_create_user_who_can_then_log_in(client, admin_headers):
    resp = client.post(
        "/api/v1/admin/users",
        headers=admin_headers,
        json={
            "email": "new.analyst@example.com",
            "full_name": "New Analyst",
            "password": "Str0ng!Passw0rd",
            "role": "analyst",
        },
    )
    assert resp.status_code == 201
    login = client.post(
        "/api/v1/auth/token", data={"username": "new.analyst@example.com", "password": "Str0ng!Passw0rd"}
    )
    assert login.status_code == 200


def test_duplicate_user_is_409(client, admin_headers):
    body = {"email": "viewer@example.com", "full_name": "Dup", "password": "Str0ng!Passw0rd"}
    assert client.post("/api/v1/admin/users", headers=admin_headers, json=body).status_code == 409


def test_weak_password_rejected(client, admin_headers):
    body = {"email": "x@example.com", "full_name": "X", "password": "short"}
    assert client.post("/api/v1/admin/users", headers=admin_headers, json=body).status_code == 422


def test_deactivated_user_loses_access(client, admin_headers, viewer_headers):
    users = client.get("/api/v1/admin/users", headers=admin_headers).json()
    viewer_id = next(u["id"] for u in users if u["role"] == "viewer")
    assert client.patch(f"/api/v1/admin/users/{viewer_id}/deactivate", headers=admin_headers).status_code == 200
    assert client.get("/api/v1/auth/me", headers=viewer_headers).status_code == 401
