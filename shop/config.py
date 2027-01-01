"""All settings in one place, read from environment variables or .env."""

import os
import tempfile
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent


@dataclass(frozen=True)
class Settings:
    db_path: str
    chat_model: str
    vision_model: str
    upload_dir: str
    max_steps: int


def load_settings() -> Settings:
    load_dotenv(ROOT / ".env")
    return Settings(
        db_path=os.getenv("DB_PATH") or str(ROOT / "store.db"),
        chat_model=os.getenv("GROQ_MODEL") or "openai/gpt-oss-20b",
        vision_model=os.getenv("GROQ_VISION_MODEL") or "qwen/qwen3.8-27b",
        upload_dir=os.getenv("UPLOAD_DIR") or tempfile.gettempdir(),
        max_steps=int(os.getenv("MAX_STEPS") or 6),
    )
