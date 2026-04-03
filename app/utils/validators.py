"""
validators.py — Field-level validation functions.

Each function returns (is_valid: bool, error_message: str | None).
"""

import re
from datetime import date, datetime


# ---------------------------------------------------------------------------
# Email
# ---------------------------------------------------------------------------
_EMAIL_RE = re.compile(r"^[^\s@]+@[^\s@]+\.[^\s@]+$")


def validate_email(value: str) -> tuple[bool, str | None]:
    if not value:
        return False, "email is required"
    if not _EMAIL_RE.match(value):
        return False, f"invalid email format: '{value}'"
    return True, None


# ---------------------------------------------------------------------------
# Phone
# ---------------------------------------------------------------------------
_PHONE_RE = re.compile(r"^\+?[\d\s\-().]{7,32}$")


def validate_phone(value: str) -> tuple[bool, str | None]:
    """
    Permissive validation — accepts international formats like +91-9876543210.
    An empty phone is allowed (field is optional in the schema).
    """
    if not value:
        return True, None   # optional field
    if not _PHONE_RE.match(value):
        return False, f"invalid phone format: '{value}'"
    return True, None


# ---------------------------------------------------------------------------
# User type
# ---------------------------------------------------------------------------
VALID_USER_TYPES = {1, 2, 3, 7}


def validate_user_type(value: str) -> tuple[bool, str | None]:
    try:
        int_val = int(value)
    except (ValueError, TypeError):
        return False, f"user_type must be an integer, got: '{value}'"
    if int_val not in VALID_USER_TYPES:
        return False, f"user_type '{int_val}' not in allowed values {VALID_USER_TYPES}"
    return True, None


# ---------------------------------------------------------------------------
# Boolean
# ---------------------------------------------------------------------------
TRUE_VALUES  = {"true", "1", "yes"}
FALSE_VALUES = {"false", "0", "no"}


def parse_bool(value: str) -> bool | None:
    """Returns True/False, or None if unparsable."""
    lower = str(value).strip().lower()
    if lower in TRUE_VALUES:
        return True
    if lower in FALSE_VALUES:
        return False
    return None


def validate_bool(value: str, field: str) -> tuple[bool, str | None]:
    if parse_bool(value) is None:
        return False, f"'{field}' must be true/false, got: '{value}'"
    return True, None


# ---------------------------------------------------------------------------
# Latitude / Longitude
# ---------------------------------------------------------------------------
def validate_lat(value: str) -> tuple[bool, str | None]:
    try:
        f = float(value)
        if not (-90 <= f <= 90):
            return False, f"latitude {f} out of range [-90, 90]"
    except (ValueError, TypeError):
        return False, f"latitude must be a number, got: '{value}'"
    return True, None


def validate_lon(value: str) -> tuple[bool, str | None]:
    try:
        f = float(value)
        if not (-180 <= f <= 180):
            return False, f"longitude {f} out of range [-180, 180]"
    except (ValueError, TypeError):
        return False, f"longitude must be a number, got: '{value}'"
    return True, None


# ---------------------------------------------------------------------------
# Date
# ---------------------------------------------------------------------------
def validate_date(value: str) -> tuple[bool, str | None]:
    try:
        datetime.strptime(value.strip(), "%Y-%m-%d")
    except (ValueError, AttributeError):
        return False, f"date must be YYYY-MM-DD, got: '{value}'"
    return True, None


# ---------------------------------------------------------------------------
# Required field present
# ---------------------------------------------------------------------------
def validate_required(value: str | None, field: str) -> tuple[bool, str | None]:
    if not value or not str(value).strip():
        return False, f"'{field}' is required and cannot be empty"
    return True, None
