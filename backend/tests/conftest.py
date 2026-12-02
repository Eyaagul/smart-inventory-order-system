"""Pytest fixtures for Flask + SQLAlchemy integration testing."""

import pytest

from app import create_app
from app.extensions import db
from app.models.user import User


@pytest.fixture()
def app():
    """Create a fresh isolated Flask application and database per test."""
    application = create_app("testing")
    with application.app_context():
        db.create_all()
        yield application
        db.session.remove()
        db.drop_all()


@pytest.fixture()
def client(app):
    """Flask test client."""
    return app.test_client()


@pytest.fixture()
def admin_user(app):
    """Create an active administrator user."""
    user = User(
        username="admin_user",
        email="admin@example.com",
        role=User.ROLE_ADMIN,
        is_active=True,
    )
    user.set_password("AdminPass123!")
    db.session.add(user)
    db.session.commit()
    return user


@pytest.fixture()
def staff_user(app):
    """Create an active staff user."""
    user = User(
        username="staff_user",
        email="staff@example.com",
        role=User.ROLE_STAFF,
        is_active=True,
    )
    user.set_password("StaffPass123!")
    db.session.add(user)
    db.session.commit()
    return user


@pytest.fixture()
def admin_headers(client, admin_user):
    """Return Authorization headers for an authenticated admin."""
    res = client.post(
        "/api/auth/login",
        json={"identifier": "admin_user", "password": "AdminPass123!"},
    )
    token = res.get_json()["data"]["access_token"]
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture()
def staff_headers(client, staff_user):
    """Return Authorization headers for an authenticated staff user."""
    res = client.post(
        "/api/auth/login",
        json={"identifier": "staff_user", "password": "StaffPass123!"},
    )
    token = res.get_json()["data"]["access_token"]
    return {"Authorization": f"Bearer {token}"}
