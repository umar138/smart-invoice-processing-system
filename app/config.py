"""
config.py
---------
Centralized configuration loaded from environment variables (.env).
Following 12-factor app principles: no secrets/paths hardcoded in code.
"""

import os
from pathlib import Path
from dotenv import load_dotenv

# Load variables from a .env file if present
BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")


def _bool(value: str, default: bool = False) -> bool:
    if value is None:
        return default
    return value.strip().lower() in ("1", "true", "yes", "on")


class Settings:
    # --- General ---
    APP_NAME: str = os.getenv("APP_NAME", "Smart Invoice Processing System")
    ENV: str = os.getenv("ENV", "development")
    DEBUG: bool = _bool(os.getenv("DEBUG"), default=True)

    # --- Paths ---
    BASE_DIR: Path = BASE_DIR
    DATA_DIR: Path = Path(os.getenv("DATA_DIR", BASE_DIR / "data"))
    INVOICE_UPLOAD_DIR: Path = Path(
        os.getenv("INVOICE_UPLOAD_DIR", DATA_DIR / "invoices")
    )
    EXPORT_DIR: Path = Path(os.getenv("EXPORT_DIR", DATA_DIR / "exports"))
    LOG_DIR: Path = Path(os.getenv("LOG_DIR", DATA_DIR / "logs"))

    # --- Database ---
    DATABASE_URL: str = os.getenv(
        "DATABASE_URL", f"sqlite:///{DATA_DIR / 'invoices.db'}"
    )

    # --- Validation ---
    ALLOWED_EXTENSIONS = {".pdf"}
    MAX_FILE_SIZE_MB: int = int(os.getenv("MAX_FILE_SIZE_MB", "20"))

    # --- Scheduler (bonus feature) ---
    BATCH_FOLDER: Path = Path(os.getenv("BATCH_FOLDER", DATA_DIR / "incoming"))
    BATCH_INTERVAL_MINUTES: int = int(os.getenv("BATCH_INTERVAL_MINUTES", "30"))

    # --- Logging ---
    LOG_LEVEL: str = os.getenv("LOG_LEVEL", "INFO")

    @classmethod
    def ensure_dirs(cls):
        for d in [
            cls.DATA_DIR,
            cls.INVOICE_UPLOAD_DIR,
            cls.EXPORT_DIR,
            cls.LOG_DIR,
            cls.BATCH_FOLDER,
        ]:
            d.mkdir(parents=True, exist_ok=True)


settings = Settings()
settings.ensure_dirs()
