from datetime import datetime, timedelta, timezone

import jwt

from app.core.config import settings


def test_login_returns_bearer_token(client):
    resp = client.post("/api/v1/auth/token", data={"username": "admin@example.com", "password": "Admin!2345678"})
    body = resp.json()
    assert resp.status_code == 200
    assert body["token_type"] == "bearer"
    assert body["expires_in"] == settings.access_token_minutes * 60


def test_login_is_case_insensitive_on_email(client):
    resp = client.post("/api/v1/auth/token", data={"username": "ADMIN@example.com", "password": "Admin!2345678"})
    assert resp.status_code == 200


def test_wrong_password_is_rejected(client):
    resp = client.post("/api/v1/auth/token", data={"username": "admin@example.com", "password": "nope"})
    assert resp.status_code == 401


def test_me_returns_current_user(client, analyst_headers):
    resp = client.get("/api/v1/auth/me", headers=analyst_headers)
    assert resp.status_code == 200
    assert resp.json()["role"] == "analyst"


def test_missing_token_is_401(client):
    assert client.get("/api/v1/auth/me").status_code == 401


def test_tampered_token_is_401(client):
    forged = jwt.encode({"sub": "1", "role": "admin", "exp": 9999999999, "iat": 0}, "wrong-key", algorithm="HS256")
    resp = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {forged}"})
    assert resp.status_code == 401


def test_expired_token_is_401(client):
    past = datetime.now(timezone.utc) - timedelta(hours=2)
    expired = jwt.encode(
        {"sub": "1", "role": "admin", "iat": past, "exp": past + timedelta(minutes=5), "iss": settings.app_name},
        settings.jwt_secret.get_secret_value(),
        algorithm="HS256",
    )
    resp = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {expired}"})
    assert resp.status_code == 401
