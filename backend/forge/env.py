"""Load settings from backend/.env so the API key need not live in the shell."""
from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

DEFAULT_ENV_FILE = Path(__file__).resolve().parent.parent / ".env"


def load_env(path: Path | None = None) -> bool:
    """Load KEY=value lines from the .env file into os.environ.

    Variables already set in the environment win over the file. Set
    FORGE_NO_DOTENV=1 to skip the file entirely (the test suite does).
    Returns True if a file was loaded.
    """
    if os.environ.get("FORGE_NO_DOTENV", "").strip() not in ("", "0"):
        return False
    env_file = path or DEFAULT_ENV_FILE
    if not env_file.is_file():
        return False
    return load_dotenv(env_file, override=False)
