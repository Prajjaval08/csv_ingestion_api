from pydantic import BaseModel
from typing import Any, List, Optional


class RowError(BaseModel):
    row_number: int
    column: Optional[str]
    reason: str
    raw_data: dict[str, Any]


class IngestionResponse(BaseModel):
    file: str
    total_rows: int
    inserted: int
    skipped: int
    errors: List[RowError]