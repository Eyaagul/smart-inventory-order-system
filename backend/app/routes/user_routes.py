"""Administrator user management routes."""

from flask import Blueprint, g, request
from sqlalchemy import or_

from app.extensions import db
from app.models.user import User
from app.utils.decorators import role_required
from app.utils.responses import paginated_response, success_response
from app.utils.validators import (
    AppValidationError,
    parse_bool_param,
    parse_pagination,
    require_json,
    validate_email,
    validate_username,
)

user_bp = Blueprint("users", __name__, url_prefix="/api/users")


@user_bp.get("")
@role_required(User.ROLE_ADMIN)
def list_users():
    page, per_page = parse_pagination(request.args)
    search = (request.args.get("search") or "").strip()
    role = (request.args.get("role") or "").strip()
    is_active = parse_bool_param(request.args.get("is_active"))

    query = User.query
    if search:
        like = f"%{search}%"
        query = query.filter(or_(User.username.ilike(like), User.email.ilike(like)))
    if role:
        if role not in User.VALID_ROLES:
            raise AppValidationError("Invalid role filter", 400)
        query = query.filter(User.role == role)
    if is_active is not None:
        query = query.filter(User.is_active.is_(is_active))

    pagination = query.order_by(User.created_at.desc()).paginate(
        page=page, per_page=per_page, error_out=False
    )
    return paginated_response(pagination)


@user_bp.post("")
@role_required(User.ROLE_ADMIN)
def create_user():
    data = require_json()
    username = validate_username(data.get("username"))
    email = validate_email(data.get("email"))
    password = data.get("password")
    if not isinstance(password, str) or len(password) < 8:
        raise AppValidationError("password must be at least 8 characters long", 400)

    role = data.get("role", User.ROLE_STAFF)
    if role not in User.VALID_ROLES:
        raise AppValidationError(
            f"role must be one of: {', '.join(User.VALID_ROLES)}", 400
        )

    if User.query.filter_by(username=username).first():
        raise AppValidationError("Username is already taken", 409)
    if User.query.filter_by(email=email).first():
        raise AppValidationError("Email is already registered", 409)

    user = User(
        username=username,
        email=email,
        role=role,
        is_active=bool(data.get("is_active", True)),
    )
    user.set_password(password)
    db.session.add(user)
    db.session.commit()
    return success_response(
        data=user.to_dict(), message="User created successfully", status_code=201
    )


@user_bp.patch("/<int:user_id>")
@role_required(User.ROLE_ADMIN)
def update_user(user_id: int):
    user = db.session.get(User, user_id)
    if not user:
        raise AppValidationError("User not found", 404)

    data = require_json()
    if "role" in data:
        if data["role"] not in User.VALID_ROLES:
            raise AppValidationError(
                f"role must be one of: {', '.join(User.VALID_ROLES)}", 400
            )
        if user.user_id == g.current_user.user_id and data["role"] != User.ROLE_ADMIN:
            raise AppValidationError("Cannot demote your own admin account", 409)
        user.role = data["role"]

    if "is_active" in data:
        if not isinstance(data["is_active"], bool):
            raise AppValidationError("is_active must be a boolean", 400)
        if user.user_id == g.current_user.user_id and not data["is_active"]:
            raise AppValidationError("Cannot deactivate your own account", 409)
        user.is_active = data["is_active"]

    if "email" in data:
        new_email = validate_email(data["email"])
        conflict = User.query.filter(
            User.email == new_email, User.user_id != user.user_id
        ).first()
        if conflict:
            raise AppValidationError("Email is already registered", 409)
        user.email = new_email

    if "password" in data and data["password"] is not None:
        if not isinstance(data["password"], str) or len(data["password"]) < 8:
            raise AppValidationError("password must be at least 8 characters long", 400)
        user.set_password(data["password"])

    db.session.commit()
    return success_response(data=user.to_dict(), message="User updated successfully")


@user_bp.delete("/<int:user_id>")
@role_required(User.ROLE_ADMIN)
def deactivate_user(user_id: int):
    user = db.session.get(User, user_id)
    if not user:
        raise AppValidationError("User not found", 404)
    if user.user_id == g.current_user.user_id:
        raise AppValidationError("Cannot deactivate your own account", 409)

    user.is_active = False
    db.session.commit()
    return success_response(data=user.to_dict(), message="User deactivated successfully")
