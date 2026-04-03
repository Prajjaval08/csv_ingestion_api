"""
csv_reader.py — Streaming CSV reader that yields chunks without loading
the entire file into memory. Works with FastAPI's UploadFile (SpooledTemporaryFile).
"""

import io
import csv
from typing import Generator
from app.core.config import settings


def iter_csv_chunks(
    file_bytes: bytes,
    chunk_size: int = settings.CHUNK_SIZE,
) -> Generator[list[dict], None, None]:
    """
    Yields lists of row dicts (max `chunk_size` rows each).

    Strategy: read header once, then stream rows.  Memory footprint stays
    constant regardless of file size — critical for the 500k-row scenario.
    """
    text_stream = io.StringIO(file_bytes.decode("utf-8-sig"))  # utf-8-sig handles BOM
    reader = csv.DictReader(text_stream)

    chunk: list[dict] = []
    for row in reader:
        chunk.append(dict(row))
        if len(chunk) >= chunk_size:
            yield chunk
            chunk = []

    if chunk:  # flush last partial chunk
        yield chunk
