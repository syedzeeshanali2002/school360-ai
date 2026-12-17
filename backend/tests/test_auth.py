from __future__ import annotations

from tests.helpers import create_org


def test_register_creates_tenant_school_and_owner(client):
    org = create_org(client)
    me = org.get("/api/v1/auth/me")
    assert me.status_code == 200
    payload = me.json()
    assert payload["user"]["role_code"] == "school_owner"
    assert payload["user"]["permissions"]
    assert payload["tenant_name"].startswith("Sunrise Academy")
    assert payload["school_name"].startswith("Sunrise School")
    assert payload["user"]["email"] == org.email


def test_duplicate_email_is_rejected(client):
    org = create_org(client)
    response = client.post(
        "/api/v1/auth/register",
        json={
            "owner_full_name": "Someone Else",
            "email": org.email,
            "password": "Password123",
            "tenant_name": "Other Academy",
            "school_name": "Other School",
        },
    )
    assert response.status_code == 409


def test_login_and_wrong_password(client):
    org = create_org(client)
    good = client.post(
        "/api/v1/auth/login", json={"email": org.email, "password": org.password}
    )
    assert good.status_code == 200
    assert good.json()["access_token"]
    bad = client.post("/api/v1/auth/login", json={"email": org.email, "password": "wrong-pass"})
    assert bad.status_code == 401


def test_refresh_rotates_token_and_logout_revokes(client):
    org = create_org(client)
    origin = {"Origin": "http://localhost:3000"}
    first = client.post("/api/v1/auth/refresh", headers=origin)
    assert first.status_code == 200, first.text
    assert first.json()["access_token"]
    logged_out = client.post("/api/v1/auth/logout", headers=origin)
    assert logged_out.status_code == 200
    after = client.post("/api/v1/auth/refresh", headers=origin)
    assert after.status_code == 401


def test_refresh_requires_trusted_origin(client):
    create_org(client)
    response = client.post("/api/v1/auth/refresh", headers={"Origin": "http://evil.example"})
    assert response.status_code == 403
    missing = client.post("/api/v1/auth/refresh")
    assert missing.status_code == 403
