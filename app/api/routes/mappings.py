"""
routes/mappings.py — Upload endpoint for store_user_mapping.csv
"""

from fastapi import APIRouter, UploadFile, File, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.config import settings
from app.schemas.schemas import IngestionResponse
from app.services.mapping_service import ingest_mappings

router = APIRouter(prefix="/mappings", tags=["Store-User Mappings"])


@router.post("/upload", response_model=IngestionResponse)
async def upload_mappings(
    file: UploadFile = File(..., description="store_user_mapping.csv"),
    db: Session = Depends(get_db),
):
    """
    Upload a store-user mapping (PJP) CSV file.

    Prerequisites: stores_master.csv and users_master.csv must be uploaded first.

    - Validates username/store_id references against existing DB records
    - Validates date format (YYYY-MM-DD)
    - Upserts on (user_id, store_id, date) — re-uploads are idempotent
    """
    if not file.filename.endswith(".csv"):
        raise HTTPException(status_code=400, detail="Only .csv files are accepted")

    file_bytes = await file.read()

    size_mb = len(file_bytes) / (1024 * 1024)
    if size_mb > settings.MAX_FILE_SIZE_MB:
        raise HTTPException(status_code=413, detail=f"File too large ({size_mb:.1f} MB)")

    total, inserted, errors = ingest_mappings(file_bytes, db)

    return IngestionResponse(
        file=file.filename,
        total_rows=total,
        inserted=inserted,
        skipped=total - inserted,
        errors=errors,
    )
