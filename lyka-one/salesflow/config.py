import os
import logging

logger = logging.getLogger(__name__)


class Config:
    BASE_DIR = os.path.abspath(os.path.dirname(__file__))
    DATA_DIR = os.environ.get('DATA_DIR', BASE_DIR)

    _db_url = os.environ.get('DATABASE_URL')
    if _db_url:
        if _db_url.startswith('postgres://'):
            _db_url = _db_url.replace('postgres://', 'postgresql://', 1)
        SQLALCHEMY_DATABASE_URI = _db_url
    else:
        os.makedirs(DATA_DIR, exist_ok=True)
        SQLALCHEMY_DATABASE_URI = 'sqlite:///' + os.path.join(DATA_DIR, 'salesflow.db')

    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ENGINE_OPTIONS = {"pool_pre_ping": True}

    _env_secret = os.environ.get('SECRET_KEY')
    if not _env_secret:
        logger.warning("SECRET_KEY environment variable not set; using development fallback key.")
    SECRET_KEY = _env_secret or 'lyka-dev-secret-change-in-production'

    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = 'Lax'

    HRMS_URL = os.environ.get("HRMS_URL", "http://127.0.0.1:5001")
    SALESFLOW_URL = os.environ.get("SALESFLOW_URL", "http://127.0.0.1:5000")
    FRONTEND_URL = os.environ.get("FRONTEND_URL", "*")

    # Email Configuration
    MAIL_SERVER = os.environ.get('MAIL_SERVER', '')
    MAIL_PORT = os.environ.get('MAIL_PORT', '587')
    MAIL_USERNAME = os.environ.get('MAIL_USERNAME', '')
    MAIL_PASSWORD = os.environ.get('MAIL_PASSWORD', '')
    MAIL_USE_TLS = os.environ.get('MAIL_USE_TLS', 'True').lower() in ['true', '1', 't']
    MAIL_DEFAULT_SENDER = os.environ.get('MAIL_DEFAULT_SENDER', 'noreply@lyka.local')
