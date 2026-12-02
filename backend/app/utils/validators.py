"""Input validation helpers and domain validation exception."""

import re
from datetime import datetime, time, timedelta
from decimal import Decimal, InvalidOperation

from flask import request

EMAIL_REGEX = re.compile(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$")
PHONE_REGEX = re.compile(r"^\+?[0-9\s\-()]{7,20}$")
USERNAME_REGEX = re.compile(r"^[A-Za-z0-9_.-]{3,80}$")


class AppValidationError(Exception):
    """Domain/input validation error mapped to a clean JSON HTTP response."""

    def __init__(self, message: str, status_code: int = 400, errors=None):
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.errors = errors


def require_json() -> dict:
    """Parse and validate that the request body is a JSON object."""
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        raise AppValidationError("Request body must be a valid JSON object", 400)
    return data


def require_non_empty_str(value, field_name: str, max_length: int | None = None) -> str:
    """Validate that a value is a non-empty string after stripping whitespace."""
    if not isinstance(value, str) or not value.strip():
        raise AppValidationError(f"{field_name} is required", 400)
    cleaned = value.strip()
    if max_length is not None and len(cleaned) > max_length:
        raise AppValidationError(
            f"{field_name} must be at most {max_length} characters", 400
        )
    return cleaned


def validate_email(email: str) -> str:
    """Validate and normalize an email address."""
    cleaned = require_non_empty_str(email, "email", max_length=120).lower()
    if not EMAIL_REGEX.match(cleaned):
        raise AppValidationError("Invalid email format", 400)
    return cleaned


def validate_phone(phone: str) -> str:
    """Validate a phone number string."""
    cleaned = require_non_empty_str(phone, "phone", max_length=30)
    digits_only = re.sub(r"\D", "", cleaned)
    if not PHONE_REGEX.match(cleaned) or len(digits_only) < 7 or len(digits_only) > 15:
        raise AppValidationError("Invalid phone number format", 400)
    return cleaned


def validate_username(username: str) -> str:
    """Validate username format (3-80 chars, alphanumeric plus _ . -)."""
    cleaned = require_non_empty_str(username, "username", max_length=80)
    if not USERNAME_REGEX.match(cleaned):
        raise AppValidationError(
            "username must be 3-80 characters and contain only letters, numbers, '_', '.', or '-'",
            400,
        )
    return cleaned


def parse_positive_int(value, field_name: str) -> int:
    """Parse an integer strictly greater than zero."""
    if isinstance(value, bool):
        raise AppValidationError(f"{field_name} must be a positive integer", 400)
    try:
        parsed = int(value)
    except (TypeError, ValueError):
        raise AppValidationError(f"{field_name} must be a positive integer", 400)
    if parsed <= 0:
        raise AppValidationError(f"{field_name} must be greater than 0", 400)
    return parsed


def parse_non_negative_int(value, field_name: str) -> int:
    """Parse an integer greater than or equal to zero."""
    if isinstance(value, bool):
        raise AppValidationError(f"{field_name} must be a non-negative integer", 400)
    try:
        parsed = int(value)
    except (TypeError, ValueError):
        raise AppValidationError(f"{field_name} must be a non-negative integer", 400)
    if parsed < 0:
        raise AppValidationError(f"{field_name} cannot be negative", 400)
    return parsed


def parse_non_negative_decimal(value, field_name: str) -> Decimal:
    """Parse a non-negative Decimal rounded to 2 decimal places."""
    if isinstance(value, bool) or value is None:
        raise AppValidationError(f"{field_name} must be a non-negative number", 400)
    try:
        parsed = Decimal(str(value))
    except (InvalidOperation, ValueError):
        raise AppValidationError(f"{field_name} must be a valid decimal number", 400)
    if parsed.is_nan() or parsed.is_infinite() or parsed < 0:
        raise AppValidationError(f"{field_name} cannot be negative", 400)
    return parsed.quantize(Decimal("0.01"))


def parse_pagination(args, default_per_page: int = 20, max_per_page: int = 100) -> tuple[int, int]:
    """Extract safe (page, per_page) query parameters."""
    raw_page = args.get("page", 1)
    raw_per_page = args.get("per_page", default_per_page)
    try:
        page = max(1, int(raw_page))
    except (TypeError, ValueError):
        raise AppValidationError("page must be a positive integer", 400)
    try:
        per_page = int(raw_per_page)
    except (TypeError, ValueError):
        raise AppValidationError("per_page must be a positive integer", 400)
    if per_page < 1:
        raise AppValidationError("per_page must be at least 1", 400)
    per_page = min(per_page, max_per_page)
    return page, per_page


def parse_bool_param(value: str | None) -> bool | None:
    """Parse optional boolean query string parameter."""
    if value is None or value == "":
        return None
    lowered = value.strip().lower()
    if lowered in ("true", "1", "yes"):
        return True
    if lowered in ("false", "0", "no"):
        return False
    raise AppValidationError(f"Invalid boolean parameter value: {value}", 400)


def parse_date_range(
    start_str: str | None, end_str: str | None
) -> tuple[datetime | None, datetime | None]:
    """Parse optional ISO start_date and end_date query parameters."""
    start_dt = _parse_single_datetime(start_str, is_end=False) if start_str else None
    end_dt = _parse_single_datetime(end_str, is_end=True) if end_str else None
    if start_dt and end_dt and start_dt > end_dt:
        raise AppValidationError("start_date cannot be after end_date", 400)
    return start_dt, end_dt


def _parse_single_datetime(raw: str, is_end: bool) -> datetime:
    cleaned = raw.strip()
    try:
        if len(cleaned) == 10:
            parsed_date = datetime.strptime(cleaned, "%Y-%m-%d").date()
            return (
                datetime.combine(parsed_date, time(23, 59, 59, 999999))
                if is_end
                else datetime.combine(parsed_date, time.min)
            )
        dt = datetime.fromisoformat(cleaned.replace("Z", "+00:00"))
        if dt.tzinfo is not None:
            dt = dt.astimezone(tz=None).replace(tzinfo=None) - timedelta(0)
        return dt
    except ValueError:
        raise AppValidationError(
            f"Invalid date format '{raw}'. Expected YYYY-MM-DD or ISO-8601 datetime",
            400,
        )
