import os

from dotenv import load_dotenv
from pydantic_settings import BaseSettings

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

    REDIS_HOST: str = os.getenv("REDIS_HOST")
    REDIS_PORT: str = os.getenv("REDIS_PORT")
    REDIS_USER: str = os.getenv("REDIS_USER")
    REDIS_PASSWORD: str = os.getenv("REDIS_PASSWORD")
    REDIS_DB: str = os.getenv("REDIS_DB")

    QDRANT_URL: str = os.getenv("QDRANT_URL")
    QDRANT_PORT: str = os.getenv("QDRANT_PORT")
    QDRANT_COLLECTION: str = "user_memory"

    @property
    def pg_url(self):
        return f"{self.PG_USER}:{self.PG_PASSWORD}@{self.PG_HOST}:{self.PG_PORT}/{self.PG_DB}"

    @property
    def redis_url(self):
        return f"{self.REDIS_USER}:{self.REDIS_PASSWORD}@{self.REDIS_HOST}:{self.REDIS_PORT}/{self.REDIS_DB}"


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


settings = Settings()
