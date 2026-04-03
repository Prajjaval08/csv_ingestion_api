from pydantic_settings import BaseSettings

class Settings(BaseSettings):
    DATABASE_URL: str = "postgresql://postgres:Prajjaval3438@localhost:5432/csv_ingestion"
    CHUNK_SIZE: int = 1000
    MAX_FILE_SIZE_MB: int = 200

settings = Settings()