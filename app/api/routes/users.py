"""
routes/users.py — Upload endpoint for users_master.csv
"""

from fastapi import APIRouter, UploadFile, File, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.config import settings
from app.schemas.schemas import IngestionResponse
from app.services.user_service import ingest_users

router = APIRouter(prefix="/users", tags=["Users"])


@router.post("/upload", response_model=IngestionResponse)
async def upload_users(
    file: UploadFile = File(..., description="users_master.csv"),
    db: Session = Depends(get_db),
):
    """
    Upload a users CSV file.

    - Validates email format, phone format, user_type enum
    - Handles self-referential supervisor FK with two-pass resolution
    - Bulk-upserts valid rows; skips invalid ones
    """
    if not file.filename.endswith(".csv"):
        raise HTTPException(status_code=400, detail="Only .csv files are accepted")

    file_bytes = await file.read()

    size_mb = len(file_bytes) / (1024 * 1024)
    if size_mb > settings.MAX_FILE_SIZE_MB:
        raise HTTPException(status_code=413, detail=f"File too large ({size_mb:.1f} MB)")

    total, inserted, errors = ingest_users(file_bytes, db)

    return IngestionResponse(
        file=file.filename,
        total_rows=total,
        inserted=inserted,
        skipped=total - inserted,
        errors=errors,
    )
