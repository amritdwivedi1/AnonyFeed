"""OTP delivery and anonymous user tokens for AnonyFeed."""

import hashlib
import hmac
import json
import secrets
import ssl
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

import certifi
from flask import current_app

BREVO_SSL_CONTEXT = ssl.create_default_context()
BREVO_SSL_CONTEXT.load_verify_locations(cafile=certifi.where())


def generate_otp() -> str:
    """Generate a six-digit verification code."""
    return f"{secrets.randbelow(1_000_000):06d}"


def is_allowed_domain(email: str) -> bool:
    """Check that the email belongs to an allowed domain."""
    address = email.strip().lower()

    if address.count("@") != 1 or any(char.isspace() for char in address):
        return False

    local_part, domain = address.split("@")
    return bool(local_part) and domain in current_app.config["ALLOWED_EMAIL_DOMAINS"]


def hash_token(email: str) -> str:
    """Derive an anonymous token from the verified email."""
    pepper = current_app.config["HMAC_PEPPER"]
    return hmac.new(
        pepper.encode("utf-8"),
        email.strip().lower().encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()


def send_otp_email(to_email: str, otp: str) -> bool:
    """Send an OTP through Brevo."""
    config = current_app.config
    api_key = config.get("BREVO_API_KEY", "").strip()
    sender_email = config.get("BREVO_SENDER_EMAIL", "").strip() or "indshadowyt1st@gmail.com"

    if not api_key:
        current_app.logger.error("BREVO_API_KEY is missing. Check .env and config.py.")
        return False

    expiry_minutes = config["OTP_EXPIRY_SECONDS"] // 60
    payload = {
        "sender": {"name": "AnonyFeed", "email": sender_email},
        "to": [{"email": to_email.strip()}],
        "subject": "Your AnonyFeed verification code",
        "textContent": (
            f"Your AnonyFeed verification code is: {otp}\n"
            f"It expires in {expiry_minutes} minutes.\n\n"
            "If you didn't request this code, you can ignore this email."
        ),
    }

    email_request = Request(
        "https://api.brevo.com/v3/smtp/email",
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "api-key": api_key,
            "Content-Type": "application/json",
            "Accept": "application/json",
        },
        method="POST",
    )

    try:
        with urlopen(email_request, timeout=15, context=BREVO_SSL_CONTEXT) as response:
            return 200 <= response.status < 300
    except HTTPError as error:
        if error.code in (401, 403):
            hint = "check that the API key is valid and enabled"
        elif error.code == 400:
            hint = "check that the sender is verified and the recipient is valid"
        elif error.code == 429:
            hint = "Brevo rate limit reached; wait before retrying"
        else:
            hint = "check the Brevo account and service status"
        current_app.logger.error("Brevo rejected the email (HTTP %s); %s.", error.code, hint)
    except URLError as error:
        current_app.logger.error("Brevo connection failed: %s", error.reason)
    except TimeoutError:
        current_app.logger.error("Brevo request timed out.")

    return False