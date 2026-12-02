"""Authentication routes."""

from flask import Blueprint, g
from flask_jwt_extended import create_access_token, get_jwt_identity, jwt_required

from app.extensions import db
from app.models.user import User
from app.services.auth_service import authenticate_user, register_user
from app.utils.decorators import active_user_required
from app.utils.responses import error_response, success_response
from app.utils.validators import require_json

auth_bp = Blueprint("auth", __name__, url_prefix="/api/auth")


@auth_bp.post("/register")
def register():
    data = require_json()
    user = register_user(data)
    return success_response(
        data=user.to_dict(),
        message="User registered successfully",
        status_code=201,
    )


@auth_bp.post("/login")
def login():
    data = require_json()
    auth_payload = authenticate_user(data)
    return success_response(
        data=auth_payload,
        message="Login successful",
        status_code=200,
    )


@auth_bp.get("/me")
@active_user_required()
def me():
    return success_response(data=g.current_user.to_dict(), status_code=200)


@auth_bp.post("/refresh")
@jwt_required(refresh=True)
def refresh():
    user_id = get_jwt_identity()
    try:
        uid = int(user_id)
    except (TypeError, ValueError):
        return error_response("Invalid refresh token", 401)

    user = db.session.get(User, uid)
    if not user or not user.is_active:
        return error_response("User account is inactive or not found", 401)

    claims = {"role": user.role, "username": user.username}
    access_token = create_access_token(
        identity=str(user.user_id), additional_claims=claims
    )
    return success_response(
        data={"access_token": access_token, "token_type": "Bearer"},
        message="Token refreshed",
        status_code=200,
    )
