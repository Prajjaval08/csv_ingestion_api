"""
normalizers.py — Pure functions that clean raw string values.

Rules applied before any DB write:
  • strip leading/trailing whitespace
  • collapse internal multiple spaces to one
  • title-case for human-readable lookup values (city, state, country, region, brand, type)
  • lowercase for identifiers (username, email)
"""

import re


def _clean(value: str | None) -> str:
    """Strip and collapse whitespace."""
    if value is None:
        return ""
    return re.sub(r"\s+", " ", str(value).strip())


def normalize_lookup(value: str | None) -> str:
    """
    Canonical form for lookup table values.
    '  star bazaar ' → 'Star Bazaar'
    ' NORTH ' → 'North'
    """
    return _clean(value).title()


def normalize_identifier(value: str | None) -> str:
    """Lowercase identifier — used for username, store_id."""
    return _clean(value).lower()


def normalize_email(value: str | None) -> str:
    return _clean(value).lower()


def normalize_phone(value: str | None) -> str:
    return _clean(value)


def normalize_name(value: str | None) -> str:
    """Human name — keep original casing after strip."""
    return _clean(value)


def normalize_store_id(value: str | None) -> str:
    """Store IDs are uppercase identifiers like STR-0001."""
    return _clean(value).upper()
