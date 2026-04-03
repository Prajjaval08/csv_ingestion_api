"""
store_service.py — Validates, normalises, and bulk-inserts store rows.

Failure strategy: SKIP invalid rows — log each failure with row number,
column, and reason, then continue.  The caller receives a full error report.
This is preferable to rejecting the whole file because:
  • partial progress is valuable for large files
  • operators can fix and re-upload only the bad rows
"""

from datetime import datetime
from sqlalchemy.orm import Session
from sqlalchemy.dialects.postgresql import insert as pg_insert

from app.models.models import Store
from app.schemas.schemas import RowError
from app.services.lookup_service import LookupCache
from app.utils.validators import (
    validate_required, validate_lat, validate_lon, validate_bool, parse_bool,
)
from app.utils.normalizers import normalize_store_id, normalize_name, normalize_lookup
from app.utils.csv_reader import iter_csv_chunks
from app.core.config import settings

# Required columns (absence of these = hard error)
REQUIRED_COLUMNS = {"store_id", "name", "title"}


def _validate_row(row: dict, row_number: int) -> list[RowError]:
    """Returns a list of RowErrors for this row (empty = valid)."""
    errors: list[RowError] = []

    def add(col, reason):
        errors.append(RowError(row_number=row_number, column=col, reason=reason, raw_data=row))

    for field in REQUIRED_COLUMNS:
        ok, msg = validate_required(row.get(field), field)
        if not ok:
            add(field, msg)

    if row.get("latitude"):
        ok, msg = validate_lat(row["latitude"])
        if not ok:
            add("latitude", msg)

    if row.get("longitude"):
        ok, msg = validate_lon(row["longitude"])
        if not ok:
            add("longitude", msg)

    return errors


def ingest_stores(
    file_bytes: bytes,
    db: Session,
) -> tuple[int, int, list[RowError]]:
    """
    Main entry point called by the API route.

    Returns (total_rows, inserted_count, error_list).
    """
    lookup = LookupCache(db)
    all_errors: list[RowError] = []
    total_rows  = 0
    inserted    = 0
    global_row  = 0  # absolute row number across all chunks (for error reporting)

    for chunk in iter_csv_chunks(file_bytes, chunk_size=settings.CHUNK_SIZE):
        total_rows += len(chunk)
        valid_rows: list[dict] = []

        for local_idx, raw_row in enumerate(chunk):
            global_row += 1
            row_errors = _validate_row(raw_row, global_row)
            if row_errors:
                all_errors.extend(row_errors)
                continue

            # --- normalise ---
            try:
                record = {
                    "store_id":          normalize_store_id(raw_row.get("store_id")),
                    "store_external_id": normalize_name(raw_row.get("store_external_id", "")),
                    "name":              normalize_name(raw_row.get("name")),
                    "title":             normalize_name(raw_row.get("title")),
                    "store_brand_id":    lookup.get_or_create("store_brand", raw_row.get("store_brand")),
                    "store_type_id":     lookup.get_or_create("store_type",  raw_row.get("store_type")),
                    "city_id":           lookup.get_or_create("city",        raw_row.get("city")),
                    "state_id":          lookup.get_or_create("state",       raw_row.get("state")),
                    "country_id":        lookup.get_or_create("country",     raw_row.get("country")),
                    "region_id":         lookup.get_or_create("region",      raw_row.get("region")),
                    "latitude":          float(raw_row["latitude"])  if raw_row.get("latitude")  else 0.0,
                    "longitude":         float(raw_row["longitude"]) if raw_row.get("longitude") else 0.0,
                    "is_active":         True,
                    "created_on":        datetime.utcnow(),
                    "modified_on":       datetime.utcnow(),
                }
            except Exception as exc:
                all_errors.append(RowError(
                    row_number=global_row,
                    column=None,
                    reason=f"unexpected normalisation error: {exc}",
                    raw_data=raw_row,
                ))
                continue

            valid_rows.append(record)

        if not valid_rows:
            continue

        # --- Bulk upsert (INSERT ... ON CONFLICT DO UPDATE) ---
        # Using PostgreSQL-specific upsert so re-uploads are idempotent.
        stmt = (
            pg_insert(Store)
            .values(valid_rows)
            .on_conflict_do_update(
                index_elements=["store_id"],
                set_={
                    "name":              pg_insert(Store).excluded.name,
                    "title":             pg_insert(Store).excluded.title,
                    "store_brand_id":    pg_insert(Store).excluded.store_brand_id,
                    "store_type_id":     pg_insert(Store).excluded.store_type_id,
                    "city_id":           pg_insert(Store).excluded.city_id,
                    "state_id":          pg_insert(Store).excluded.state_id,
                    "country_id":        pg_insert(Store).excluded.country_id,
                    "region_id":         pg_insert(Store).excluded.region_id,
                    "latitude":          pg_insert(Store).excluded.latitude,
                    "longitude":         pg_insert(Store).excluded.longitude,
                    "modified_on":       pg_insert(Store).excluded.modified_on,
                },
            )
        )
        db.execute(stmt)
        db.commit()
        inserted += len(valid_rows)

    return total_rows, inserted, all_errors
