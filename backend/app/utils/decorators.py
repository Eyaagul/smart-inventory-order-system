"""Authentication and role-based access control decorators."""

from functools import wraps

from flask import g
from flask_jwt_extended import get_jwt_identity, verify_jwt_in_request

from app.extensions import db
from app.models.user import User
from app.utils.responses import error_response


def active_user_required():
    """Ensure the request carries a valid JWT belonging to an active user."""

    def decorator(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            verify_jwt_in_request()
            user_id = get_jwt_identity()
            try:
                uid = int(user_id)
            except (TypeError, ValueError):
                return error_response("Invalid authentication token", 401)

            user = db.session.get(User, uid)
            if not user or not user.is_active:
                return error_response("User account is inactive or not found", 401)

            g.current_user = user
            return fn(*args, **kwargs)

        return wrapper

    return decorator


def role_required(*allowed_roles: str):
    """Ensure the authenticated active user holds one of the allowed roles."""

    def decorator(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            verify_jwt_in_request()
            user_id = get_jwt_identity()
            try:
                uid = int(user_id)
            except (TypeError, ValueError):
                return error_response("Invalid authentication token", 401)

            user = db.session.get(User, uid)
            if not user or not user.is_active:
                return error_response("User account is inactive or not found", 401)

            if user.role not in allowed_roles:
                return error_response("Insufficient permissions for this action", 403)

            g.current_user = user
            return fn(*args, **kwargs)

        return wrapper

    return decorator
