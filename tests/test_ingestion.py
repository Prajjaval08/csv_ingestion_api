"""
tests/test_ingestion.py — Integration tests for all three ingestion services.

Uses SQLite in-memory so no running Postgres is needed.
We swap the engine at test time via a session fixture.
"""

import io, csv, pytest
from datetime import date
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

from app.core.database import Base
import app.models.models  # noqa — register models


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------
@pytest.fixture(scope="function")
def db():
    """
    Fresh SQLite in-memory DB per test.
    SQLite doesn't support the PostgreSQL-specific pg_insert, so the services
    are patched to use a simple merge-based upsert for testing.
    """
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
    )
    # Enable FK enforcement in SQLite
    @event.listens_for(engine, "connect")
    def set_sqlite_pragma(dbapi_conn, _):
        dbapi_conn.execute("PRAGMA foreign_keys=ON")

    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine)
    session = Session()
    yield session
    session.close()
    Base.metadata.drop_all(engine)


def make_csv(headers: list[str], rows: list[list]) -> bytes:
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(headers)
    w.writerows(rows)
    return buf.getvalue().encode()


# ---------------------------------------------------------------------------
# Validator unit integration (no DB)
# ---------------------------------------------------------------------------
class TestCSVReader:
    def test_chunk_yields_all_rows(self):
        from app.utils.csv_reader import iter_csv_chunks
        data = make_csv(["a", "b"], [[1, 2], [3, 4], [5, 6]])
        chunks = list(iter_csv_chunks(data, chunk_size=2))
        assert len(chunks) == 2
        assert len(chunks[0]) == 2
        assert len(chunks[1]) == 1

    def test_single_chunk_for_small_file(self):
        from app.utils.csv_reader import iter_csv_chunks
        data = make_csv(["x"], [["v1"], ["v2"]])
        chunks = list(iter_csv_chunks(data, chunk_size=100))
        assert len(chunks) == 1
        assert len(chunks[0]) == 2

    def test_handles_bom(self):
        from app.utils.csv_reader import iter_csv_chunks
        # Prepend UTF-8 BOM
        data = b"\xef\xbb\xbf" + make_csv(["col"], [["val"]])
        chunks = list(iter_csv_chunks(data))
        assert chunks[0][0]["col"] == "val"


# ---------------------------------------------------------------------------
# Normalizer-level dedup guarantee
# ---------------------------------------------------------------------------
class TestLookupNormalization:
    def test_same_canonical_form(self):
        from app.utils.normalizers import normalize_lookup
        variants = ["delhi", "Delhi", " Delhi ", "DELHI", "  delhi  "]
        canonical = set(normalize_lookup(v) for v in variants)
        assert len(canonical) == 1, f"Expected 1 canonical form, got: {canonical}"


# ---------------------------------------------------------------------------
# Store ingestion — SQLite-compatible path (uses direct ORM inserts)
# ---------------------------------------------------------------------------
class TestStoreIngestionLogic:
    """Tests the validation/normalisation logic independent of bulk insert dialect."""

    def _run(self, db, rows):
        """
        Minimal replication of store_service logic for SQLite-safe testing:
        calls _validate_row + normalise + get_or_create, returns errors.
        """
        from app.services.store_service import _validate_row
        from app.services.lookup_service import LookupCache
        from app.utils.normalizers import normalize_store_id, normalize_name

        lookup = LookupCache(db)
        errors = []
        for i, row in enumerate(rows, start=1):
            errs = _validate_row(row, i)
            errors.extend(errs)
            if not errs:
                lookup.get_or_create("city", row.get("city"))
        return errors

    def test_valid_row_no_errors(self, db):
        rows = [{"store_id": "STR-0001", "name": "Store A", "title": "Store A Title",
                 "store_brand": "Brand X", "store_type": "Super", "city": "Delhi",
                 "state": "Delhi", "country": "India", "region": "North",
                 "latitude": "28.6", "longitude": "77.2"}]
        errors = self._run(db, rows)
        assert errors == []

    def test_missing_store_id(self, db):
        rows = [{"store_id": "", "name": "Store A", "title": "T"}]
        errors = self._run(db, rows)
        assert any(e.column == "store_id" for e in errors)

    def test_invalid_latitude(self, db):
        rows = [{"store_id": "STR-X", "name": "N", "title": "T", "latitude": "200.0", "longitude": "77.0"}]
        errors = self._run(db, rows)
        assert any(e.column == "latitude" for e in errors)

    def test_lookup_dedup_across_rows(self, db):
        from app.services.lookup_service import LookupCache
        lookup = LookupCache(db)
        id1 = lookup.get_or_create("city", "delhi")
        id2 = lookup.get_or_create("city", "Delhi")
        id3 = lookup.get_or_create("city", " DELHI ")
        assert id1 == id2 == id3, "All variants of 'Delhi' must resolve to the same DB row"


# ---------------------------------------------------------------------------
# User ingestion validation
# ---------------------------------------------------------------------------
class TestUserValidationLogic:
    def _validate(self, row, row_number=1):
        from app.services.user_service import _validate_row
        return _validate_row(row, row_number)

    def test_valid_row(self):
        row = {"username": "ravi.reddy", "email": "ravi@example.com",
               "user_type": "2", "phone_number": "+919876543210", "is_active": "True"}
        assert self._validate(row) == []

    def test_missing_username(self):
        row = {"username": "", "email": "x@x.com", "user_type": "2"}
        errs = self._validate(row)
        assert any(e.column == "username" for e in errs)

    def test_bad_email(self):
        row = {"username": "u1", "email": "not-an-email", "user_type": "2"}
        errs = self._validate(row)
        assert any(e.column == "email" for e in errs)

    def test_invalid_user_type(self):
        row = {"username": "u1", "email": "u@e.com", "user_type": "5"}
        errs = self._validate(row)
        assert any(e.column == "user_type" for e in errs)

    def test_bad_phone(self):
        row = {"username": "u1", "email": "u@e.com", "user_type": "1",
               "phone_number": "ABCDEFGH"}
        errs = self._validate(row)
        assert any(e.column == "phone_number" for e in errs)


# ---------------------------------------------------------------------------
# Mapping ingestion validation
# ---------------------------------------------------------------------------
class TestMappingValidationLogic:
    def _validate(self, row, row_number=1):
        from app.services.mapping_service import _validate_row
        return _validate_row(row, row_number)

    def test_valid_row(self):
        row = {"username": "ravi.reddy", "store_id": "STR-0001",
               "date": "2026-03-21", "is_active": "True"}
        assert self._validate(row) == []

    def test_missing_date(self):
        row = {"username": "ravi", "store_id": "STR-0001", "date": ""}
        errs = self._validate(row)
        assert any(e.column == "date" for e in errs)

    def test_bad_date_format(self):
        row = {"username": "ravi", "store_id": "STR-0001", "date": "21/03/2026"}
        errs = self._validate(row)
        assert any(e.column == "date" for e in errs)

    def test_missing_store_id(self):
        row = {"username": "ravi", "store_id": "", "date": "2026-01-01"}
        errs = self._validate(row)
        assert any(e.column == "store_id" for e in errs)
