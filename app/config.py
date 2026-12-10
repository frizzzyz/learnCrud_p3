import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")


def _env(key: str, default: str = "") -> str:
    return os.environ.get(key, default).strip()


DATABASE_URL = _env("DATABASE_URL")
if not DATABASE_URL:
    raise RuntimeError(
        "DATABASE_URL kosong. Salin .env.example ke .env lalu isi kredensial database."
    )
SESSION_SECRET = _env("SESSION_SECRET")
SESSION_EPOCH = _env("SESSION_EPOCH")
APP_PEPPER = _env("APP_PEPPER")
APP_NAME = "Inventaris Kampus"
ADMIN_EMAIL = _env("ADMIN_EMAIL")
ADMIN_PASSWORD = _env("ADMIN_PASSWORD")
ADMIN_NAME = _env("ADMIN_NAME", "Admin")

SESSION_COOKIE = "inv_session"
CSRF_COOKIE = "inv_csrf"
SESSION_TTL = 8 * 3600
