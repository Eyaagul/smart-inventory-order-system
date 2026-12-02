"""Environment-driven configuration for development, testing, and production."""

import os
from datetime import timedelta
from urllib.parse import quote_plus


def _build_mysql_uri() -> str:
    """Build SQLAlchemy MySQL+PyMySQL URI from environment variables."""
    direct_url = os.getenv("DATABASE_URL")
    if direct_url:
        return direct_url

    db_user = os.getenv("DB_USER", "root")
    db_password = quote_plus(os.getenv("DB_PASSWORD", ""))
    db_host = os.getenv("DB_HOST", "127.0.0.1")
    db_port = os.getenv("DB_PORT", "3306")
    db_name = os.getenv("DB_NAME", "smart_inventory_db")
    return f"mysql+pymysql://{db_user}:{db_password}@{db_host}:{db_port}/{db_name}?charset=utf8mb4"


class BaseConfig:
    """Base configuration shared across environments."""

    SECRET_KEY = os.getenv("SECRET_KEY", "dev-insecure-secret-key-at-least-32-bytes")
    JWT_SECRET_KEY = os.getenv(
        "JWT_SECRET_KEY", "dev-insecure-jwt-secret-key-at-least-32-bytes"
    )

    JWT_ACCESS_TOKEN_EXPIRES = timedelta(
        minutes=int(os.getenv("JWT_ACCESS_TOKEN_EXPIRES_MINUTES", "60"))
    )
    JWT_REFRESH_TOKEN_EXPIRES = timedelta(
        days=int(os.getenv("JWT_REFRESH_TOKEN_EXPIRES_DAYS", "7"))
    )
    JWT_TOKEN_LOCATION = ["headers"]

    SQLALCHEMY_TRACK_MODIFICATIONS = False
    JSON_SORT_KEYS = False

    CORS_ORIGINS = [
        origin.strip()
        for origin in os.getenv(
            "CORS_ORIGINS",
            "http://localhost:3000,http://127.0.0.1:3000,http://localhost:5173,http://127.0.0.1:5173",
        ).split(",")
        if origin.strip()
    ]


class DevelopmentConfig(BaseConfig):
    """Local development configuration targeting MySQL 8."""

    DEBUG = True
    SQLALCHEMY_DATABASE_URI = _build_mysql_uri()
    SQLALCHEMY_ENGINE_OPTIONS = {
        "pool_pre_ping": True,
        "pool_recycle": 280,
    }


class TestingConfig(BaseConfig):
    """Testing configuration using TEST_DATABASE_URL (MySQL) or SQLite in-memory."""

    TESTING = True
    DEBUG = False
    SECRET_KEY = "testing-only-secret-key-minimum-32-bytes-long"
    JWT_SECRET_KEY = "testing-only-jwt-secret-key-minimum-32-bytes"
    SQLALCHEMY_DATABASE_URI = os.getenv("TEST_DATABASE_URL", "sqlite:///:memory:")


class ProductionConfig(BaseConfig):
    """Production configuration for containerized / AWS EC2 deployments."""

    DEBUG = False
    SQLALCHEMY_DATABASE_URI = _build_mysql_uri()
    SQLALCHEMY_ENGINE_OPTIONS = {
        "pool_pre_ping": True,
        "pool_recycle": 280,
        "pool_size": int(os.getenv("DB_POOL_SIZE", "10")),
        "max_overflow": int(os.getenv("DB_MAX_OVERFLOW", "20")),
    }


CONFIG_MAP = {
    "development": DevelopmentConfig,
    "testing": TestingConfig,
    "production": ProductionConfig,
}
