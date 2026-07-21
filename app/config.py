"""Application configuration loaded from environment variables."""

from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parent.parent
load_dotenv(PROJECT_ROOT / ".env")

DATABASE_PATH = Path(
    os.getenv("DATABASE_PATH", str(PROJECT_ROOT / "data" / "novacart.db"))
)
DOCUMENTS_FOLDER = Path(
    os.getenv("DOCUMENTS_FOLDER", str(PROJECT_ROOT / "documents"))
)
CHROMA_FOLDER = Path(
    os.getenv("CHROMA_FOLDER", str(PROJECT_ROOT / "data" / "chroma"))
)
CHROMA_COLLECTION = os.getenv("CHROMA_COLLECTION", "company_documents")

DEEPSEEK_API_KEY = os.getenv("DEEPSEEK_API_KEY", "")
DEEPSEEK_BASE_URL = os.getenv("DEEPSEEK_BASE_URL", "https://api.deepseek.com")
DEEPSEEK_MODEL = os.getenv("DEEPSEEK_MODEL", "deepseek-chat")

_configured_log_path = Path(os.getenv("LOG_FILE_PATH", "logs/novacart.log"))
LOG_FILE_PATH = (
    _configured_log_path
    if _configured_log_path.is_absolute()
    else PROJECT_ROOT / _configured_log_path
)

_configured_log_level = os.getenv("LOG_LEVEL", "INFO").upper()
LOG_LEVEL = (
    _configured_log_level
    if _configured_log_level in {"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"}
    else "INFO"
)
