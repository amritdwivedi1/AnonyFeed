"""Environment configuration for AnonyFeed."""

import os

from dotenv import load_dotenv

load_dotenv()


def _split_domains(raw: str) -> list[str]:
    """Parse a comma-separated list of allowed email domains."""
    return [domain.strip().lower() for domain in raw.split(",") if domain.strip()]


class Config:
    # Session signing and anonymous user IDs.
    SECRET_KEY = os.environ.get("SECRET_KEY", "dev-only-CHANGE-ME")
    HMAC_PEPPER = os.environ.get("HMAC_PEPPER", "dev-only-pepper-CHANGE-ME")

    # Local SQLite by default. Set DATABASE_URL for PostgreSQL.
    SQLALCHEMY_DATABASE_URI = os.environ.get(
        "DATABASE_URL", "sqlite:///anonyfeed.db"
    )
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    # Only Gmail addresses can receive OTPs by default.
    ALLOWED_EMAIL_DOMAINS = _split_domains(
        os.environ.get("ALLOWED_EMAIL_DOMAINS", "gmail.com")
    )

    # Admin dashboard credentials.
    ADMIN_USERNAME = os.environ.get("ADMIN_USERNAME", "admin")
    ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD", "admin123")

    # Brevo transactional email settings.
    BREVO_API_KEY = os.environ.get("BREVO_API_KEY", "").strip()
    BREVO_SENDER_EMAIL = os.environ.get("BREVO_SENDER_EMAIL", "").strip()

    OTP_EXPIRY_SECONDS = 300
    MAX_OTP_ATTEMPTS = 5