import os
from datetime import timedelta

BASE_DIR = os.path.abspath(os.path.dirname(__file__))


class Config:
    """Application configuration supporting SQLite (default) and MySQL."""

    SECRET_KEY = os.environ.get("SECRET_KEY", "dplbes-dev-secret-key-change-in-production")

    # Database: SQLite by default; set DATABASE_URL for MySQL (e.g. mysql+pymysql://user:pass@localhost/library_db)
    SQLALCHEMY_DATABASE_URI = os.environ.get(
        "DATABASE_URL",
        f"sqlite:///{os.path.join(BASE_DIR, 'instance', 'library.db')}",
    )
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    # File upload settings
    UPLOAD_FOLDER = os.path.join(BASE_DIR, "static", "uploads", "covers")
    MAX_CONTENT_LENGTH = 5 * 1024 * 1024  # 5 MB
    ALLOWED_IMAGE_EXTENSIONS = {"png", "jpg", "jpeg", "webp", "gif"}

    # Session & security
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    REMEMBER_COOKIE_DURATION = timedelta(days=7)
    WTF_CSRF_TIME_LIMIT = 3600

    # Library defaults
    DEFAULT_BORROW_DAYS = 14
    SUPPORTED_LANGUAGES = ("en", "kn", "hi")
