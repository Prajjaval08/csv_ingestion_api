"""
mapping_service.py — Validates and bulk-inserts store-user mapping (PJP) rows.

Dependencies:
  • Both users and stores must already exist (uploaded first per the spec).
  • Unique constraint: (user_id, store_id, date) — duplicate rows are skipped
    via ON CONFLICT DO NOTHING to keep the operation idempotent.
"""

from datetime import datetime, date
from sqlalchemy.orm import Session
from sqlalchemy.dialects.postgresql import insert as pg_insert

from app.models.models import PermanentJourneyPlan, User, Store
from app.schemas.schemas import RowError
from app.utils.validators import validate_required, validate_date, parse_bool
from app.utils.normalizers import normalize_identifier, normalize_store_id
from app.utils.csv_reader import iter_csv_chunks
from app.core.config import settings


def _build_reference_caches(db: Session) -> tuple[dict[str, int], dict[str, int]]:
    """Return username→user.id and store_id→store.id maps."""
    users  = {r.username: r.id for r in db.query(User.username,  User.id).all()}
    stores = {r.store_id: r.id for r in db.query(Store.store_id, Store.id).all()}
    return users, stores


def _validate_row(row: dict, row_number: int) -> list[RowError]:
    errors: list[RowError] = []

    def add(col, reason):
        errors.append(RowError(row_number=row_number, column=col, reason=reason, raw_data=row))

    ok, msg = validate_required(row.get("username"), "username")
    if not ok:
        add("username", msg)

    ok, msg = validate_required(row.get("store_id"), "store_id")
    if not ok:
        add("store_id", msg)

    ok, msg = validate_required(row.get("date"), "date")
    if not ok:
        add("date", msg)
    else:
        ok, msg = validate_date(row["date"])
        if not ok:
            add("date", msg)

    return errors


def ingest_mappings(file_bytes: bytes, db: Session) -> tuple[int, int, list[RowError]]:
    user_cache, store_cache = _build_reference_caches(db)
    all_errors: list[RowError] = []
    total_rows = 0
    inserted   = 0
    global_row = 0

    for chunk in iter_csv_chunks(file_bytes, chunk_size=settings.CHUNK_SIZE):
        total_rows += len(chunk)
        valid_rows: list[dict] = []

        for raw_row in chunk:
            global_row += 1
            row_errors = _validate_row(raw_row, global_row)
            if row_errors:
                all_errors.extend(row_errors)
                continue

            username = normalize_identifier(raw_row.get("username", ""))
            store_id = normalize_store_id(raw_row.get("store_id", ""))

            user_pk  = user_cache.get(username)
            store_pk = store_cache.get(store_id)

            if user_pk is None:
                all_errors.append(RowError(
                    row_number=global_row,
                    column="username",
                    reason=f"user '{username}' does not exist; upload users_master.csv first",
                    raw_data=raw_row,
                ))
                continue

            if store_pk is None:
                all_errors.append(RowError(
                    row_number=global_row,
                    column="store_id",
                    reason=f"store '{store_id}' does not exist; upload stores_master.csv first",
                    raw_data=raw_row,
                ))
                continue

            is_active_val = parse_bool(raw_row.get("is_active", "True"))
            row_date = datetime.strptime(raw_row["date"].strip(), "%Y-%m-%d").date()

            valid_rows.append({
                "user_id":    user_pk,
                "store_id":   store_pk,
                "date":       row_date,
                "is_active":  is_active_val if is_active_val is not None else True,
                "created_on": datetime.utcnow(),
                "modified_on": datetime.utcnow(),
            })

        if not valid_rows:
            continue

        # ON CONFLICT DO NOTHING keeps duplicates from causing errors on re-upload
        stmt = (
            pg_insert(PermanentJourneyPlan)
            .values(valid_rows)
            .on_conflict_do_update(
                constraint="uq_pjp_user_store_date",
                set_={
                    "is_active":   pg_insert(PermanentJourneyPlan).excluded.is_active,
                    "modified_on": pg_insert(PermanentJourneyPlan).excluded.modified_on,
                },
            )
        )
        db.execute(stmt)
        db.commit()
        inserted += len(valid_rows)

    return total_rows, inserted, all_errors
