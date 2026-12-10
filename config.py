
"""
Cargo Configuration
Environment and settings for the application
"""

import os

# ==================================================
# BASE DIRECTORY AND ENVIRONMENT
# ==================================================

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

IS_VERCEL = os.environ.get("VERCEL") == "1"

DEBUG = os.environ.get("FLASK_DEBUG", "").lower() in (
    "1", "true", "yes"
)

# ==================================================
# DATABASE CONFIGURATION
# ==================================================

DATABASE_URL = os.environ.get("DATABASE_URL")

if not DATABASE_URL:
    if IS_VERCEL:
        raise RuntimeError(
            "DATABASE_URL must be configured on Vercel."
        )

    # SQLite fallback for local development
    DATABASE_URL = "sqlite:///" + os.path.join(
        BASE_DIR, "cargo.db"
    ).replace("\\", "/")

elif DATABASE_URL.startswith("postgres://"):
    DATABASE_URL = DATABASE_URL.replace(
        "postgres://", "postgresql://", 1
    )

SQLALCHEMY_DATABASE_URI = DATABASE_URL
SQLALCHEMY_TRACK_MODIFICATIONS = False

# ==================================================
# FLASK SECURITY CONFIGURATION
# ==================================================

SECRET_KEY = os.environ.get("SECRET_KEY")

if not SECRET_KEY:
    if not IS_VERCEL and (
        DEBUG or DATABASE_URL.startswith("sqlite")
    ):
        SECRET_KEY = "cargo-dev-key-change-in-production"
    else:
        raise RuntimeError(
            "SECRET_KEY must be set in the environment."
        )

# ==================================================
# FILE UPLOAD AND STORAGE
# ==================================================

MAX_CONTENT_LENGTH = 16 * 1024 * 1024  # 16 MB

if IS_VERCEL:
    STORAGE_DIR = "/tmp/cargo"
else:
    STORAGE_DIR = BASE_DIR

UPLOAD_FOLDER = os.path.join(
    STORAGE_DIR, "temp"
)

GENERATED_FOLDER = os.path.join(
    STORAGE_DIR, "generated_pdfs"
)

TEMPLATES_FOLDER = os.path.join(
    STORAGE_DIR, "templates_data"
)

# Create required directories
for folder in (
    UPLOAD_FOLDER,
    GENERATED_FOLDER,
    TEMPLATES_FOLDER,
):
    os.makedirs(folder, exist_ok=True)

# ==================================================
# DATABASE CONNECTION POOL
# ==================================================

if DATABASE_URL.startswith("postgresql"):

    SQLALCHEMY_ENGINE_OPTIONS = {
        "pool_pre_ping": True,

        "pool_recycle": int(
            os.environ.get("DB_POOL_RECYCLE", 280)
        ),

        "pool_size": int(
            os.environ.get("DB_POOL_SIZE", 2)
        ),

        "max_overflow": int(
            os.environ.get("DB_MAX_OVERFLOW", 3)
        ),

        "pool_timeout": int(
            os.environ.get("DB_POOL_TIMEOUT", 30)
        ),

        "connect_args": {
            "connect_timeout": int(
                os.environ.get("DB_CONNECT_TIMEOUT", 15)
            ),
            "application_name": "cargo-pdf-generator",
        },
    }

else:
    SQLALCHEMY_ENGINE_OPTIONS = {}

# ==================================================
# AUTHENTICATION CONFIGURATION
# ==================================================

SESSION_TIMEOUT = int(
    os.environ.get("SESSION_TIMEOUT", 28800)
)

REFRESH_TOKEN_EXPIRY = int(
    os.environ.get("REFRESH_TOKEN_EXPIRY", 604800)
)

LOGIN_RATE_LIMIT = os.environ.get(
    "LOGIN_RATE_LIMIT", "5/minute"
)

# ==================================================
# ADMIN CONFIGURATION
# ==================================================

ADMIN_EMAIL = os.environ.get(
    "ADMIN_EMAIL", "dmtoravi@gmail.com"
)

# ==================================================
# LOGGING
# ==================================================

LOG_LEVEL = os.environ.get("LOG_LEVEL", "INFO")
