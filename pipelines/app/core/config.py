import os

from dotenv import load_dotenv
from pydantic_settings import BaseSettings
from urllib.parse import quote_plus

load_dotenv(
    dotenv_path="C:\\Users\Николай\Documents\Portfolio\Hackatons\task-repo\.env"
)


class DBSettings(BaseSettings):
    """
    Класс настроек Postgres и Redis
    """

    PG_HOST: str = os.getenv("POSTGRES_HOST")
    PG_PORT: str = os.getenv("POSTGRES_PORT")
    PG_USER: str = os.getenv("POSTGRES_USER")
    PG_PASSWORD: str = os.getenv("POSTGRES_PASSWORD")
    PG_DB: str = os.getenv("POSTGRES_DB")
    DATABASE_URL: str | None = os.getenv("DATABASE_URL")

    REDIS_HOST: str = os.getenv("REDIS_HOST")
    REDIS_PORT: str = os.getenv("REDIS_PORT")
    REDIS_USER: str | None = os.getenv("REDIS_USER")
    REDIS_PASSWORD: str | None = os.getenv("REDIS_PASSWORD")
    REDIS_DB: str = os.getenv("REDIS_DB")
    REDIS_URL: str | None = os.getenv("REDIS_URL")

    QDRANT_URL: str = os.getenv("QDRANT_URL")
    QDRANT_PORT: str = os.getenv("QDRANT_PORT")
    QDRANT_COLLECTION: str = "user_memory"

    @property
    def pg_url(self) -> str:
        if self.DATABASE_URL:
            return self.DATABASE_URL
        return (
            f"postgresql+asyncpg://"
            f"{quote_plus(self.PG_USER)}:{quote_plus(self.PG_PASSWORD)}"
            f"@{self.PG_HOST}:{self.PG_PORT}/{self.PG_DB}"
        )
 
    @property
    def redis_url(self) -> str:
        if self.REDIS_URL:
            return self.REDIS_URL

        auth = ""
        if self.REDIS_USER and self.REDIS_PASSWORD:
            auth = f"{quote_plus(self.REDIS_USER)}:{quote_plus(self.REDIS_PASSWORD)}@"
        elif self.REDIS_PASSWORD:
            auth = f":{quote_plus(self.REDIS_PASSWORD)}@"

        return f"redis://{auth}{self.REDIS_HOST}:{self.REDIS_PORT}/{self.REDIS_DB}"



class MWSSettings(BaseSettings):
    """
    Класс настроек моделей для задач
    """

    MWS_BASE_URL: str = "https://api.gpt.mws.ru/v1"
    MWS_API_KEY: str = os.getenv("MWS_API_KEY")

    LLM_MODEL: str = "Qwen3-235B-A22B-Instruct-2507-FP8"
    VLM_MODEL: str = "mws-gpt-4o-vision"
    IMAGE_GEN_MODEL: str = "qwen-image-lightning"
    ASR_MODEL: str = "mws-whisper-large"
    TTS_MODEL: str = "mws-tts-1"
    EMBEDDING_MODEL: str = "bge-m3"


class MemorySettings(BaseSettings):
    """
    Класс настроек памяти
    """

    MEMORY_MAX_TOKENS: int = 400
    MEMORY_THRESHOLD: int = 20
    VECTOR_DB_PATH: str = "vector"

class RAGSettings(BaseSettings):
    """
    Класс настроек RAG (retrieval-augmented generation)
    """

    QDRANT_DOCS_COLLECTION: str = "document_chunks"
    CHUNK_MAX_SENTENCES: int = 5
    CHUNK_OVERLAP_SENTENCES: int = 1


class FileSettings(BaseSettings):
    """
    Класс настроек обработки файлов
    """

    MAX_FILE_SIZE: int = 50  # MB
    ALLOWED_EXTENSIONS: list[str] = [
        "pdf",
        "txt",
        "docx",
        "xlsx",
        "csv",
        "png",
        "jpg",
        "jpeg",
        "webp",
        "mp3",
        "wav",
    ]


class Settings(BaseSettings):
    """
    Общий класс настроек
    """

    DB_SETTINGS: DBSettings = DBSettings()
    MWS_SETTINGS: MWSSettings = MWSSettings()
    MEMORY_SETTINGS: MemorySettings = MemorySettings()
    FILE_SETTINGS: FileSettings = FileSettings()
    RAG_SETTINGS: RAGSettings = RAGSettings()


settings = Settings()
