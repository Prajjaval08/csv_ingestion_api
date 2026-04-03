"""
user_service.py — Validates, normalises, and bulk-inserts user rows.

Special complexity: supervisor_username is a self-referential FK.
Strategy:
  1. Build a username→id cache from existing users before processing.
  2. Process the file in two passes *per chunk*:
       Pass A: insert users whose supervisor is already in DB (or null).
       Pass B: retry deferred rows whose supervisor may now be in DB
               (handles supervisor appearing later in the same file).
  3. Rows whose supervisor is still missing after both passes are skipped
     with a clear error explaining the missing dependency.
"""

from datetime import datetime
from sqlalchemy.orm import Session
from sqlalchemy.dialects.postgresql import insert as pg_insert

from app.models.models import User
from app.schemas.schemas import RowError
from app.utils.validators import validate_required, validate_email, validate_phone, validate_user_type, parse_bool
from app.utils.normalizers import normalize_identifier, normalize_email, normalize_phone, normalize_name
from app.utils.csv_reader import iter_csv_chunks
from app.core.config import settings


def _build_username_cache(db: Session) -> dict[str, int]:
    """username → user.id for all existing users."""
    rows = db.query(User.username, User.id).all()
    return {r.username: r.id for r in rows}


def _validate_row(row: dict, row_number: int) -> list[RowError]:
    errors: list[RowError] = []

    def add(col, reason):
        errors.append(RowError(row_number=row_number, column=col, reason=reason, raw_data=row))

    ok, msg = validate_required(row.get("username"), "username")
    if not ok:
        add("username", msg)

    ok, msg = validate_required(row.get("email"), "email")
    if not ok:
        add("email", msg)
    else:
        ok, msg = validate_email(normalize_email(row["email"]))
        if not ok:
            add("email", msg)

    ok, msg = validate_required(row.get("user_type"), "user_type")
    if not ok:
        add("user_type", msg)
    else:
        ok, msg = validate_user_type(row["user_type"])
        if not ok:
            add("user_type", msg)

    if row.get("phone_number"):
        ok, msg = validate_phone(row["phone_number"])
        if not ok:
            add("phone_number", msg)

    return errors


def _build_record(raw_row: dict, username_cache: dict[str, int]) -> dict | None:
    """
    Returns a dict ready for DB insert, or None if supervisor is still missing.
    """
    supervisor_username = normalize_identifier(raw_row.get("supervisor_username", ""))
    supervisor_id = None

    if supervisor_username:
        supervisor_id = username_cache.get(supervisor_username)
        if supervisor_id is None:
            return None  # deferred

    is_active_raw = raw_row.get("is_active", "True")
    is_active_val = parse_bool(is_active_raw)

    return {
        "username":      normalize_identifier(raw_row["username"]),
        "first_name":    normalize_name(raw_row.get("first_name", "")),
        "last_name":     normalize_name(raw_row.get("last_name", "")),
        "email":         normalize_email(raw_row["email"]),
        "user_type":     int(raw_row["user_type"]),
        "phone_number":  normalize_phone(raw_row.get("phone_number", "")),
        "supervisor_id": supervisor_id,
        "is_active":     is_active_val if is_active_val is not None else True,
        "created_on":    datetime.utcnow(),
        "modified_on":   datetime.utcnow(),
    }


def _bulk_upsert_users(records: list[dict], db: Session) -> int:
    if not records:
        return 0
    stmt = (
        pg_insert(User)
        .values(records)
        .on_conflict_do_update(
            index_elements=["username"],
            set_={
                "first_name":    pg_insert(User).excluded.first_name,
                "last_name":     pg_insert(User).excluded.last_name,
                "email":         pg_insert(User).excluded.email,
                "user_type":     pg_insert(User).excluded.user_type,
                "phone_number":  pg_insert(User).excluded.phone_number,
                "supervisor_id": pg_insert(User).excluded.supervisor_id,
                "is_active":     pg_insert(User).excluded.is_active,
                "modified_on":   pg_insert(User).excluded.modified_on,
            },
        )
    )
    db.execute(stmt)
    db.commit()
    return len(records)


def ingest_users(file_bytes: bytes, db: Session) -> tuple[int, int, list[RowError]]:
    username_cache = _build_username_cache(db)
    all_errors: list[RowError] = []
    total_rows  = 0
    inserted    = 0
    global_row  = 0

    for chunk in iter_csv_chunks(file_bytes, chunk_size=settings.CHUNK_SIZE):
        total_rows += len(chunk)

        valid_rows: list[dict] = []
        deferred: list[tuple[int, dict]] = []   # (global_row, raw_row)

        for raw_row in chunk:
            global_row += 1
            row_errors = _validate_row(raw_row, global_row)
            if row_errors:
                all_errors.extend(row_errors)
                continue

            record = _build_record(raw_row, username_cache)
            if record is None:
                deferred.append((global_row, raw_row))
            else:
                valid_rows.append(record)

        # Insert pass-A rows, refresh cache, retry deferred
        inserted += _bulk_upsert_users(valid_rows, db)

        # Update cache with newly inserted users
        for rec in valid_rows:
            # We need the id — re-query just the inserted usernames
            pass
        # Simpler: reload cache from DB after each pass
        username_cache = _build_username_cache(db)

        # Pass B — retry deferred rows
        retry_valid: list[dict] = []
        for (gr, raw_row) in deferred:
            record = _build_record(raw_row, username_cache)
            if record is None:
                sup_username = normalize_identifier(raw_row.get("supervisor_username", ""))
                all_errors.append(RowError(
                    row_number=gr,
                    column="supervisor_username",
                    reason=f"supervisor '{sup_username}' not found in the file or database",
                    raw_data=raw_row,
                ))
            else:
                retry_valid.append(record)

        inserted += _bulk_upsert_users(retry_valid, db)
        username_cache = _build_username_cache(db)

    return total_rows, inserted, all_errors
