"""
lookup_service.py — Handles get-or-create logic for all six lookup tables.

Key design:
  • An in-memory dict cache is built ONCE per ingestion call by loading all
    existing lookup rows.  This prevents N+1 queries on every row.
  • New values are inserted in batch at the end of each chunk, then the
    cache is refreshed — so subsequent chunks benefit immediately.
  • Normalization (title-case + strip) is applied BEFORE cache lookup, so
    "delhi", "Delhi", " DELHI " all resolve to the same row.
"""

from sqlalchemy.orm import Session
from app.models.models import StoreBrand, StoreType, City, State, Country, Region
from app.utils.normalizers import normalize_lookup

# Map: entity name → SQLAlchemy model class
LOOKUP_MODELS = {
    "store_brand": StoreBrand,
    "store_type":  StoreType,
    "city":        City,
    "state":       State,
    "country":     Country,
    "region":      Region,
}


class LookupCache:
    """
    Thin wrapper around an in-memory name→id dict per lookup table.
    Loaded once, extended lazily as new values are encountered.
    """

    def __init__(self, db: Session):
        self._db = db
        # { entity_key: { normalized_name: id } }
        self._cache: dict[str, dict[str, int]] = {}
        self._refresh_all()

    def _refresh_all(self):
        for key, model in LOOKUP_MODELS.items():
            rows = self._db.query(model.id, model.name).all()
            self._cache[key] = {normalize_lookup(r.name): r.id for r in rows}

    def get_or_create(self, entity: str, raw_value: str | None) -> int | None:
        """
        Returns the DB id for `raw_value` in `entity`'s lookup table.
        Creates the row if it does not exist yet.
        Returns None if raw_value is blank.
        """
        if not raw_value or not str(raw_value).strip():
            return None

        normalized = normalize_lookup(raw_value)
        cache = self._cache[entity]

        if normalized in cache:
            return cache[normalized]

        # Not in cache → insert into DB
        model = LOOKUP_MODELS[entity]
        new_row = model(name=normalized)
        self._db.add(new_row)
        self._db.flush()  # get the auto-generated id without committing

        cache[normalized] = new_row.id
        return new_row.id
