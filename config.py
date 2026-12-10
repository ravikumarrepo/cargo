"""
Cargo Configuration
Environment and settings for the application
"""

import os
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = str(Path(__file__).resolve().parent)
load_dotenv(Path(BASE_DIR) / ".env", override=False)
IS_VERCEL = os.environ.get("VERCEL") == "1"

# Database Configuration
DATABASE_URL = os.environ.get('DATABASE_URL')

# Flask Configuration
DEBUG = os.environ.get('FLASK_DEBUG', '').lower() in ('1', 'true', 'yes')

SECRET_KEY = os.environ.get('SECRET_KEY')
if not SECRET_KEY:
    if not IS_VERCEL and (DEBUG or not DATABASE_URL):
        # Local development only
        SECRET_KEY = 'cargo-dev-key-change-in-production'
    else:
        # In production with a real database, refuse to start with a
        # predictable key — sessions and password resets are signed with it.
        raise RuntimeError(
            "SECRET_KEY must be set in the environment when running "
            "with a production database."
        )

# File storage is temporary on Vercel; no server PDF processing is used.
MAX_CONTENT_LENGTH = 16 * 1024 * 1024
STORAGE_DIR = '/tmp/cargo' if IS_VERCEL else BASE_DIR
UPLOAD_FOLDER = os.path.join(STORAGE_DIR, 'temp')
GENERATED_FOLDER = os.path.join(STORAGE_DIR, 'generated_pdfs')
TEMPLATES_FOLDER = os.path.join(STORAGE_DIR, 'templates_data')
for folder in (UPLOAD_FOLDER, GENERATED_FOLDER, TEMPLATES_FOLDER):
    os.makedirs(folder, exist_ok=True)

if not DATABASE_URL:
    if IS_VERCEL:
        raise RuntimeError('Set DATABASE_URL on Vercel (persistent PostgreSQL required).')
    DATABASE_URL = 'sqlite:///' + (Path(BASE_DIR) / 'cargo.db').as_posix()
elif DATABASE_URL.startswith('postgres://'):
    DATABASE_URL = DATABASE_URL.replace('postgres://', 'postgresql://', 1)
# The installed driver is psycopg v3, not psycopg2.
if DATABASE_URL.startswith('postgresql://'):
    DATABASE_URL = DATABASE_URL.replace('postgresql://', 'postgresql+psycopg://', 1)

SESSION_COOKIE_SECURE = IS_VERCEL

SQLALCHEMY_DATABASE_URI = DATABASE_URL
SQLALCHEMY_TRACK_MODIFICATIONS = False

# Connection pool resilience
# - pool_pre_ping: validates connections before use, replacing dead ones
#   silently (essential for Neon, which closes idle connections)
# - pool_recycle: proactively rotate connections before the server drops them
if DATABASE_URL.startswith('postgresql'):
    SQLALCHEMY_ENGINE_OPTIONS = {
        'pool_pre_ping': True,
        'pool_recycle': int(os.environ.get('DB_POOL_RECYCLE', 280)),
        'pool_size': int(os.environ.get('DB_POOL_SIZE', 2)),
        'max_overflow': int(os.environ.get('DB_MAX_OVERFLOW', 3)),
        'pool_timeout': int(os.environ.get('DB_POOL_TIMEOUT', 30)),
        'connect_args': {
            'connect_timeout': int(os.environ.get('DB_CONNECT_TIMEOUT', 15)),
            'application_name': 'cargo-pdf-generator',
        },
    }
else:
    # SQLite needs no pooling
    SQLALCHEMY_ENGINE_OPTIONS = {}

# Authentication Configuration
SESSION_TIMEOUT = int(os.environ.get('SESSION_TIMEOUT', 28800))  # 8 hours (extended from 15 min)
REFRESH_TOKEN_EXPIRY = int(os.environ.get('REFRESH_TOKEN_EXPIRY', 604800))  # 7 days
LOGIN_RATE_LIMIT = os.environ.get('LOGIN_RATE_LIMIT', '5/minute')  # Max 5 attempts per minute per email

# Admin Configuration
ADMIN_EMAIL = os.environ.get('ADMIN_EMAIL', 'dmtoravi@gmail.com')

# Logging
LOG_LEVEL = os.environ.get('LOG_LEVEL', 'INFO')
