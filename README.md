# CSV Ingestion API

A production-grade FastAPI + PostgreSQL service that bulk-ingests store, user, and store-user mapping CSVs with full validation, normalisation, and structured error reporting.

---

## Project Structure

```
csv_ingestion_api/
├── app/
│   ├── main.py                  # FastAPI app, router registration, startup hook
│   ├── core/
│   │   ├── config.py            # Settings via pydantic-settings (.env)
│   │   └── database.py          # SQLAlchemy engine, session factory, get_db()
│   ├── models/
│   │   └── models.py            # ORM models: lookups, Store, User, PermanentJourneyPlan
│   ├── schemas/
│   │   └── schemas.py           # Pydantic response shapes: RowError, IngestionResponse
│   ├── api/routes/
│   │   ├── stores.py            # POST /api/v1/stores/upload
│   │   ├── users.py             # POST /api/v1/users/upload
│   │   └── mappings.py          # POST /api/v1/mappings/upload
│   ├── services/
│   │   ├── lookup_service.py    # In-memory LookupCache + get-or-create logic
│   │   ├── store_service.py     # Store validation, normalisation, bulk upsert
│   │   ├── user_service.py      # User validation, two-pass supervisor resolution
│   │   └── mapping_service.py   # PJP validation, FK resolution, bulk upsert
│   └── utils/
│       ├── csv_reader.py        # Streaming chunked CSV reader
│       ├── validators.py        # Field-level validators (email, phone, lat/lon, date…)
│       └── normalizers.py       # Normalisation functions (title-case, lowercase, strip)
├── tests/
│   ├── conftest.py
│   ├── test_validators.py       # 43 unit tests — no DB required
│   └── test_ingestion.py        # 17 integration tests — SQLite in-memory
├── alembic/
│   └── env.py
├── alembic.ini
├── docker-compose.yml
├── Dockerfile
├── requirements.txt
└── .env.example
```

---

## Quick Start

### 1. Clone and configure

```bash
cp .env.example .env
# Edit DATABASE_URL in .env if needed
```

### 2a. Docker (recommended)

```bash
docker-compose up --build
```

### 2b. Local

```bash
pip install -r requirements.txt
# Ensure PostgreSQL is running and DATABASE_URL is set in .env
uvicorn app.main:app --reload
```

### 3. Upload CSVs (order matters)

```bash
# Step 1 — upload independently
curl -X POST http://localhost:8000/api/v1/stores/upload \
     -F "file=@stores_master.csv"

curl -X POST http://localhost:8000/api/v1/users/upload \
     -F "file=@users_master.csv"

# Step 2 — requires stores + users to exist
curl -X POST http://localhost:8000/api/v1/mappings/upload \
     -F "file=@store_user_mapping.csv"
```

### 4. Interactive docs

```
http://localhost:8000/docs
```

---

## API Reference

### `POST /api/v1/stores/upload`
Upload `stores_master.csv`.

### `POST /api/v1/users/upload`
Upload `users_master.csv`.

### `POST /api/v1/mappings/upload`
Upload `store_user_mapping.csv` — stores and users must already be loaded.

### Response shape (all three endpoints)

```json
{
  "file": "stores_master.csv",
  "total_rows": 100,
  "inserted": 96,
  "skipped": 4,
  "errors": [
    {
      "row_number": 12,
      "column": "latitude",
      "reason": "latitude 200.0 out of range [-90, 90]",
      "raw_data": { "store_id": "STR-0012", "..." : "..." }
    }
  ]
}
```

---

## Key Design Decisions

### Failure strategy: skip bad rows
Invalid rows are skipped and logged — ingestion continues for the rest of the file. This is better than rejecting the whole file because partial progress on a 500k-row file is valuable, and operators can fix only the bad rows and re-upload.

### Idempotent upserts
All three endpoints use `INSERT ... ON CONFLICT DO UPDATE`, so re-uploading the same file does not create duplicates. This is safe for production pipelines where the same file might be retried.

### Normalisation before dedup
Lookup values are normalised to `Title Case` after stripping whitespace *before* any DB lookup. This means `"delhi"`, `"Delhi"`, `" DELHI "` all resolve to the same `cities` row (`"Delhi"`). Without this, you'd silently accumulate duplicate lookup rows.

### In-memory LookupCache
The `LookupCache` class loads all six lookup tables into Python dicts once per request. During chunk processing, all get-or-create operations are cache hits (O(1)), with only genuinely new values hitting the DB via `flush()`. This avoids N×6 queries for a 500k-row file.

### Chunked streaming for large files
`iter_csv_chunks()` reads the CSV row-by-row using Python's `csv.DictReader` and yields lists of `chunk_size` rows (default 1 000). Memory footprint stays constant regardless of file size — the 500k-row file stays well within limits.

### Two-pass supervisor resolution (users)
The `users` CSV can reference a `supervisor_username` that appears *later* in the same file. The service handles this with two passes per chunk: insert rows with known supervisors first, refresh the username→id cache, then retry deferred rows. Any still-unresolvable supervisors are reported as errors.

---

## Running Tests

```bash
pytest                     # all 60 tests
pytest tests/test_validators.py -v   # unit tests only (no DB)
pytest tests/test_ingestion.py  -v   # integration tests (SQLite in-memory)
```

---

## Environment Variables

| Variable           | Default                                              | Description                      |
|--------------------|------------------------------------------------------|----------------------------------|
| `DATABASE_URL`     | `postgresql://postgres:password@localhost:5432/...`  | PostgreSQL connection string      |
| `CHUNK_SIZE`       | `1000`                                               | Rows per processing chunk         |
| `MAX_FILE_SIZE_MB` | `200`                                                | Hard limit on upload size         |

---

## Performance Notes (500k rows)

- Chunked reading: constant memory, ~1 000 rows in RAM at a time
- Bulk insert via `pg_insert().values(chunk)`: single round-trip per chunk
- LookupCache: zero DB queries for repeated lookup values
- At 1 000 rows/chunk → 500 DB round-trips for 500k rows (vs 500 000 for row-by-row)
- Estimated ingestion time: **30–90 seconds** depending on hardware and index load
