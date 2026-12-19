import os
from dotenv import load_dotenv

load_dotenv()

IS_PRODUCTION = (
    os.getenv("APP_ENV", "").lower() == "production"
    or os.getenv("RENDER", "").lower() == "true"
)

secret_key = os.getenv("SECRET_KEY")

if IS_PRODUCTION and not secret_key:
    raise RuntimeError("SECRET_KEY must be configured in production.")

class Config:
    SECRET_KEY = secret_key or "local-development-only-change-this-key"

    database_url = os.getenv(
        "DATABASE_URL",
        "sqlite:///medical_claims.db"
    )

    if database_url.startswith("postgres://"):
        database_url = database_url.replace(
            "postgres://", "postgresql://", 1
        )

    SQLALCHEMY_DATABASE_URI = database_url
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = IS_PRODUCTION

    MAX_CONTENT_LENGTH = 55 * 1024 * 1024
    DEBUG = os.getenv("FLASK_DEBUG", "0") == "1"
