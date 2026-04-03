"""
main.py — FastAPI application entry point.

Registers all routers and creates DB tables on startup (dev convenience).
In production, use Alembic migrations instead of create_all().
"""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.database import engine, Base
from app.api.routes import stores, users, mappings

# Import all models so that Base.metadata knows about them before create_all()
import app.models.models  # noqa: F401

app = FastAPI(
    title="CSV Ingestion API",
    description=(
        "Bulk-ingest stores, users, and store-user mapping CSVs into PostgreSQL. "
        "Validates every row, normalises lookup values, and returns a detailed error report."
    ),
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


# ---------------------------------------------------------------------------
# Startup: auto-create tables (dev/test only — use Alembic in prod)
# ---------------------------------------------------------------------------
@app.on_event("startup")
def create_tables():
    Base.metadata.create_all(bind=engine)


# ---------------------------------------------------------------------------
# Routers
# ---------------------------------------------------------------------------
app.include_router(stores.router,   prefix="/api/v1")
app.include_router(users.router,    prefix="/api/v1")
app.include_router(mappings.router, prefix="/api/v1")


@app.get("/health", tags=["Health"])
def health_check():
    return {"status": "ok"}
