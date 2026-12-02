"""Authentication service for registration and JWT login."""

from flask_jwt_extended import create_access_token, create_refresh_token
from sqlalchemy import or_

from app.extensions import db
from app.models.user import User
from app.utils.validators import (
    AppValidationError,
    require_non_empty_str,
    validate_email,
    validate_username,
)


def register_user(data: dict) -> User:
    """Create a new staff user with hashed password."""
    username = validate_username(data.get("username"))
    email = validate_email(data.get("email"))
    password = data.get("password")
    if not isinstance(password, str) or len(password) < 8:
        raise AppValidationError("password must be at least 8 characters long", 400)

    if User.query.filter_by(username=username).first():
        raise AppValidationError("Username is already taken", 409)
    if User.query.filter_by(email=email).first():
        raise AppValidationError("Email is already registered", 409)

    user = User(
        username=username,
        email=email,
        role=User.ROLE_STAFF,
        is_active=True,
    )
    user.set_password(password)
    db.session.add(user)
    db.session.commit()
    return user


def authenticate_user(data: dict) -> dict:
    """Verify user credentials (username or email) and issue JWT tokens."""
    identifier = (
        data.get("identifier") or data.get("username") or data.get("email")
    )
    cleaned_identifier = require_non_empty_str(
        identifier, "username or email", max_length=120
    )
    password = data.get("password")
    if not isinstance(password, str) or not password:
        raise AppValidationError("password is required", 400)

    user = User.query.filter(
        or_(
            User.username == cleaned_identifier,
            User.email == cleaned_identifier.lower(),
        )
    ).first()

    if not user or not user.check_password(password):
        raise AppValidationError("Invalid credentials", 401)

    if not user.is_active:
        raise AppValidationError("Account is deactivated. Contact an administrator.", 403)

    claims = {"role": user.role, "username": user.username}
    access_token = create_access_token(
        identity=str(user.user_id), additional_claims=claims
    )
    refresh_token = create_refresh_token(
        identity=str(user.user_id), additional_claims=claims
    )

    return {
        "access_token": access_token,
        "refresh_token": refresh_token,
        "token_type": "Bearer",
        "user": user.to_dict(),
    }
