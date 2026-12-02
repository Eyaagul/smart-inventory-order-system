"""Authentication, JWT, and RBAC integration tests."""

from app.extensions import db
from app.models.user import User


def test_register_and_login_by_username_and_email(client):
    reg = client.post(
        "/api/auth/register",
        json={
            "username": "newstaff",
            "email": "NewStaff@Example.com",
            "password": "StrongPassword1!",
            "role": "admin",  # Public registration must ignore privilege escalation
        },
    )
    assert reg.status_code == 201
    user_data = reg.get_json()["data"]
    assert user_data["role"] == "staff"
    assert user_data["email"] == "newstaff@example.com"

    # Login by username
    login_user = client.post(
        "/api/auth/login",
        json={"identifier": "newstaff", "password": "StrongPassword1!"},
    )
    assert login_user.status_code == 200
    tokens = login_user.get_json()["data"]
    assert "access_token" in tokens
    assert "refresh_token" in tokens

    # Login by email
    login_email = client.post(
        "/api/auth/login",
        json={"email": "newstaff@example.com", "password": "StrongPassword1!"},
    )
    assert login_email.status_code == 200

    # Verify /me and /refresh
    me = client.get(
        "/api/auth/me",
        headers={"Authorization": f"Bearer {tokens['access_token']}"},
    )
    assert me.status_code == 200
    assert me.get_json()["data"]["username"] == "newstaff"

    refreshed = client.post(
        "/api/auth/refresh",
        headers={"Authorization": f"Bearer {tokens['refresh_token']}"},
    )
    assert refreshed.status_code == 200
    assert "access_token" in refreshed.get_json()["data"]


def test_invalid_login_and_deactivated_user(client, staff_user):
    bad_pw = client.post(
        "/api/auth/login",
        json={"username": "staff_user", "password": "WrongPassword"},
    )
    assert bad_pw.status_code == 401

    missing = client.post(
        "/api/auth/login",
        json={"username": "nobody", "password": "StaffPass123!"},
    )
    assert missing.status_code == 401

    staff_user.is_active = False
    db.session.commit()

    inactive_login = client.post(
        "/api/auth/login",
        json={"username": "staff_user", "password": "StaffPass123!"},
    )
    assert inactive_login.status_code == 403


def test_unauthorized_api_requests_and_rbac(client, staff_headers, admin_headers):
    # Unauthenticated access blocked
    assert client.get("/api/products").status_code == 401
    assert client.get("/api/orders").status_code == 401
    assert client.get("/api/dashboard/summary").status_code == 401

    # Staff cannot access admin-only user management
    assert client.get("/api/users", headers=staff_headers).status_code == 403
    assert (
        client.post(
            "/api/users",
            headers=staff_headers,
            json={
                "username": "xuser",
                "email": "x@example.com",
                "password": "Password123!",
            },
        ).status_code
        == 403
    )

    # Admin can access user management
    res = client.get("/api/users", headers=admin_headers)
    assert res.status_code == 200
