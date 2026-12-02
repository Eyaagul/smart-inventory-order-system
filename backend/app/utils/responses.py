"""Standardized JSON API response helpers."""

from flask import jsonify


def success_response(data=None, message: str | None = None, status_code: int = 200, meta: dict | None = None):
    """Build a consistent JSON success envelope."""
    payload = {"success": True}
    if message is not None:
        payload["message"] = message
    if data is not None:
        payload["data"] = data
    if meta is not None:
        payload["meta"] = meta
    return jsonify(payload), status_code


def error_response(message: str, status_code: int = 400, errors=None):
    """Build a consistent JSON error envelope."""
    payload = {
        "success": False,
        "message": message,
    }
    if errors is not None:
        payload["errors"] = errors
    return jsonify(payload), status_code


def paginated_response(pagination, items=None, message: str | None = None):
    """Build a consistent paginated JSON response from a SQLAlchemy Pagination object."""
    serialized = items if items is not None else [item.to_dict() for item in pagination.items]
    meta = {
        "page": pagination.page,
        "per_page": pagination.per_page,
        "total": pagination.total,
        "pages": pagination.pages,
        "has_next": pagination.has_next,
        "has_prev": pagination.has_prev,
    }
    return success_response(data=serialized, message=message, status_code=200, meta=meta)
