from fastapi.testclient import TestClient

from tests.conftest import register_and_auth


def test_user_registration_and_current_user(client: TestClient) -> None:
    data = register_and_auth(
        client,
        email="alice@example.com",
        full_name="Alice Vance",
        organization_name="Vance Systems",
    )
    assert "access_token" in data
    assert data["user"]["email"] == "alice@example.com"
    assert data["user"]["full_name"] == "Alice Vance"
    assert "password_hash" not in data["user"]
    assert len(data["organizations"]) == 1
    assert data["organizations"][0]["role"] == "OWNER"

    me_resp = client.get(
        "/api/auth/me",
        headers={"Authorization": f"Bearer {data['access_token']}"},
    )
    assert me_resp.status_code == 200
    me_data = me_resp.json()
    assert me_data["user"]["email"] == "alice@example.com"
    assert me_data["organizations"][0]["organization_name"] == "Vance Systems"


def test_duplicate_email_registration_rejected(client: TestClient) -> None:
    register_and_auth(client, email="dup@example.com")
    resp = client.post(
        "/api/auth/register",
        json={
            "email": "dup@example.com",
            "password": "AnotherPassword123!",
            "full_name": "Duplicate User",
        },
    )
    assert resp.status_code == 409


def test_user_login_and_logout(client: TestClient) -> None:
    register_and_auth(client, email="bob@example.com", password="StrongPassword99!")
    login_resp = client.post(
        "/api/auth/login",
        json={"email": "bob@example.com", "password": "StrongPassword99!"},
    )
    assert login_resp.status_code == 200
    token = login_resp.json()["access_token"]

    logout_resp = client.post(
        "/api/auth/logout",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert logout_resp.status_code == 200


def test_invalid_credentials_rejected(client: TestClient) -> None:
    register_and_auth(client, email="carol@example.com", password="RightPassword1!")

    wrong_pw = client.post(
        "/api/auth/login",
        json={"email": "carol@example.com", "password": "WrongPassword1!"},
    )
    assert wrong_pw.status_code == 401

    unknown_user = client.post(
        "/api/auth/login",
        json={"email": "nobody@example.com", "password": "RightPassword1!"},
    )
    assert unknown_user.status_code == 401

    unauth_me = client.get("/api/auth/me")
    assert unauth_me.status_code == 401
