"""
tests/test_validators.py — Unit tests for validation and normalisation utilities.
No DB required.
"""

import pytest
from app.utils.validators import (
    validate_email, validate_phone, validate_user_type,
    validate_lat, validate_lon, validate_date, validate_required, parse_bool,
)
from app.utils.normalizers import (
    normalize_lookup, normalize_identifier, normalize_email, normalize_store_id,
)


# ---------------------------------------------------------------------------
# Email
# ---------------------------------------------------------------------------
class TestEmail:
    def test_valid(self):
        ok, msg = validate_email("user@example.com")
        assert ok and msg is None

    def test_missing_at(self):
        ok, msg = validate_email("notanemail.com")
        assert not ok

    def test_empty(self):
        ok, msg = validate_email("")
        assert not ok

    def test_normalised_lowercase(self):
        assert normalize_email("  USER@Example.COM  ") == "user@example.com"


# ---------------------------------------------------------------------------
# Phone
# ---------------------------------------------------------------------------
class TestPhone:
    def test_valid_indian(self):
        ok, _ = validate_phone("+919337895374")
        assert ok

    def test_empty_is_ok(self):
        ok, _ = validate_phone("")
        assert ok   # phone is optional

    def test_letters_invalid(self):
        ok, _ = validate_phone("ABCDEFG")
        assert not ok


# ---------------------------------------------------------------------------
# User type
# ---------------------------------------------------------------------------
class TestUserType:
    @pytest.mark.parametrize("val", ["1", "2", "3", "7"])
    def test_valid_types(self, val):
        ok, _ = validate_user_type(val)
        assert ok

    @pytest.mark.parametrize("val", ["0", "4", "99", "abc"])
    def test_invalid_types(self, val):
        ok, _ = validate_user_type(val)
        assert not ok


# ---------------------------------------------------------------------------
# Latitude / Longitude
# ---------------------------------------------------------------------------
class TestCoordinates:
    def test_valid_lat(self):
        ok, _ = validate_lat("28.6139")
        assert ok

    def test_out_of_range_lat(self):
        ok, _ = validate_lat("91.0")
        assert not ok

    def test_text_lat(self):
        ok, _ = validate_lat("abc")
        assert not ok

    def test_valid_lon(self):
        ok, _ = validate_lon("77.209")
        assert ok

    def test_out_of_range_lon(self):
        ok, _ = validate_lon("181.0")
        assert not ok


# ---------------------------------------------------------------------------
# Date
# ---------------------------------------------------------------------------
class TestDate:
    def test_valid_iso(self):
        ok, _ = validate_date("2026-03-21")
        assert ok

    def test_wrong_format(self):
        ok, _ = validate_date("21-03-2026")
        assert not ok

    def test_garbage(self):
        ok, _ = validate_date("not-a-date")
        assert not ok


# ---------------------------------------------------------------------------
# Required field
# ---------------------------------------------------------------------------
class TestRequired:
    def test_present(self):
        ok, _ = validate_required("STR-0001", "store_id")
        assert ok

    def test_empty_string(self):
        ok, _ = validate_required("", "store_id")
        assert not ok

    def test_whitespace_only(self):
        ok, _ = validate_required("   ", "store_id")
        assert not ok

    def test_none(self):
        ok, _ = validate_required(None, "store_id")
        assert not ok


# ---------------------------------------------------------------------------
# Normalizers
# ---------------------------------------------------------------------------
class TestNormalizers:
    def test_lookup_title_case(self):
        assert normalize_lookup("  star bazaar  ") == "Star Bazaar"
        assert normalize_lookup("NORTH") == "North"
        assert normalize_lookup(" delhi ") == "Delhi"

    def test_lookup_dedup(self):
        """Different raw forms must resolve to same canonical form."""
        assert normalize_lookup("delhi") == normalize_lookup("Delhi") == normalize_lookup(" DELHI ")

    def test_identifier_lowercase(self):
        assert normalize_identifier("Ravi.Reddy26") == "ravi.reddy26"

    def test_store_id_uppercase(self):
        assert normalize_store_id(" str-0001 ") == "STR-0001"

    def test_email_strip_lowercase(self):
        assert normalize_email("  RAVI@EXAMPLE.COM  ") == "ravi@example.com"


# ---------------------------------------------------------------------------
# parse_bool
# ---------------------------------------------------------------------------
class TestParseBool:
    @pytest.mark.parametrize("val", ["True", "true", "TRUE", "1", "yes"])
    def test_truthy(self, val):
        assert parse_bool(val) is True

    @pytest.mark.parametrize("val", ["False", "false", "FALSE", "0", "no"])
    def test_falsy(self, val):
        assert parse_bool(val) is False

    def test_invalid(self):
        assert parse_bool("maybe") is None
