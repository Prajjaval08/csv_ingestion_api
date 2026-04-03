"""
routes/stores.py — Upload endpoint for stores_master.csv
"""

from fastapi import APIRouter, UploadFile, File, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.config import settings
from app.schemas.schemas import IngestionResponse
from app.services.store_service import ingest_stores

router = APIRouter(prefix="/stores", tags=["Stores"])


@router.post("/upload", response_model=IngestionResponse)
async def upload_stores(
    file: UploadFile = File(..., description="stores_master.csv"),
    db: Session = Depends(get_db),
):
    """
    Upload a stores CSV file.

    - Validates every row (required fields, coordinate ranges)
    - Normalises lookup values and resolves them via get-or-create
    - Bulk-upserts valid rows; skips invalid ones
    - Returns a detailed error report for every skipped row
    """
    if not file.filename.endswith(".csv"):
        raise HTTPException(status_code=400, detail="Only .csv files are accepted")

    file_bytes = await file.read()

    # Guard against absurdly large uploads (coarse check — real guard is streaming)
    size_mb = len(file_bytes) / (1024 * 1024)
    if size_mb > settings.MAX_FILE_SIZE_MB:
        raise HTTPException(
            status_code=413,
            detail=f"File too large ({size_mb:.1f} MB). Max allowed: {settings.MAX_FILE_SIZE_MB} MB",
        )

    total, inserted, errors = ingest_stores(file_bytes, db)

    return IngestionResponse(
        file=file.filename,
        total_rows=total,
        inserted=inserted,
        skipped=total - inserted,
        errors=errors,
    )
