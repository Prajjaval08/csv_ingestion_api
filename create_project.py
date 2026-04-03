import os

# ---------------------------
# Helper function
# ---------------------------
def write_file(path, content):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(content.strip())


# ---------------------------
# Project Structure
# ---------------------------
files = {

"requirements.txt": """
fastapi==0.95.2
uvicorn
sqlalchemy
pydantic==1.10.13
python-multipart
openpyxl
""",

"app/main.py": """
from fastapi import FastAPI
from app.core.database import engine, Base
from app.api.routes import stores, users, mappings

import app.models.models

app = FastAPI()

@app.on_event("startup")
def startup():
    Base.metadata.create_all(bind=engine)

app.include_router(stores.router, prefix="/api/v1")
app.include_router(users.router, prefix="/api/v1")
app.include_router(mappings.router, prefix="/api/v1")

@app.get("/health")
def health():
    return {"status": "ok"}
""",

"app/core/config.py": """
from pydantic import BaseSettings

class Settings(BaseSettings):
    DATABASE_URL: str = "sqlite:///./test.db"
    CHUNK_SIZE: int = 1000
    MAX_FILE_SIZE_MB: int = 200

settings = Settings()
""",

"app/core/database.py": """
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, declarative_base

DATABASE_URL = "sqlite:///./test.db"

engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False})

SessionLocal = sessionmaker(bind=engine)
Base = declarative_base()

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
""",

"app/models/models.py": """
from sqlalchemy import Column, Integer, String, Date, ForeignKey
from app.core.database import Base

class Store(Base):
    __tablename__ = "stores"
    id = Column(Integer, primary_key=True)
    store_id = Column(String, unique=True)
    name = Column(String)

class User(Base):
    __tablename__ = "users"
    id = Column(Integer, primary_key=True)
    username = Column(String, unique=True)

class Mapping(Base):
    __tablename__ = "mapping"
    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"))
    store_id = Column(Integer, ForeignKey("stores.id"))
    date = Column(Date)
""",

"app/api/routes/stores.py": """
from fastapi import APIRouter

router = APIRouter(prefix="/stores")

@router.get("/")
def get_stores():
    return {"message": "stores working"}
""",

"app/api/routes/users.py": """
from fastapi import APIRouter

router = APIRouter(prefix="/users")

@router.get("/")
def get_users():
    return {"message": "users working"}
""",

"app/api/routes/mappings.py": """
from fastapi import APIRouter

router = APIRouter(prefix="/mappings")

@router.get("/")
def get_mappings():
    return {"message": "mappings working"}
""",

"app/utils/csv_reader.py": """
import csv
import io

def iter_csv_chunks(file_bytes, chunk_size=1000):
    text = io.StringIO(file_bytes.decode())
    reader = csv.DictReader(text)

    chunk = []
    for row in reader:
        chunk.append(row)
        if len(chunk) >= chunk_size:
            yield chunk
            chunk = []

    if chunk:
        yield chunk
""",

"app/utils/validators.py": """
def validate_required(value, field):
    if not value:
        return False, f"{field} required"
    return True, None
""",

"app/utils/normalizers.py": """
def normalize(value):
    return str(value).strip()
""",
}


# ---------------------------
# Create files
# ---------------------------
for path, content in files.items():
    write_file(path, content)

print("✅ Project created successfully!")