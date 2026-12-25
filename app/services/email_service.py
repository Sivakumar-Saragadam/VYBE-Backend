import logging

import httpx

from app.core.config import (
    BREVO_API_KEY,
    BREVO_SENDER_EMAIL,
    BREVO_SENDER_NAME,
    VERIFICATION_CODE_EXPIRE_MINUTES,
)


logger = logging.getLogger(__name__)

BREVO_EMAIL_URL = "https://api.brevo.com/v3/smtp/email"


def _send_code_email(
    recipient_email: str,
    subject: str,
    heading: str,
    intro: str,
    code: str,
    ignore_note: str,
) -> None:
    if not BREVO_API_KEY:
        raise RuntimeError("BREVO_API_KEY is not configured.")

    if not BREVO_SENDER_EMAIL:
        raise RuntimeError("BREVO_SENDER_EMAIL is not configured.")

    expiry = f"{VERIFICATION_CODE_EXPIRE_MINUTES} minutes"

    payload = {
        "sender": {
            "name": BREVO_SENDER_NAME,
            "email": BREVO_SENDER_EMAIL,
        },
        "to": [
            {
                "email": recipient_email,
            }
        ],
        "subject": subject,
        "htmlContent": f"""
            <html>
                <body>
                    <h2>{heading}</h2>

                    <p>{intro}</p>

                    <h1>{code}</h1>

                    <p>
                        This code will expire in {expiry}.
                    </p>

                    <p>
                        {ignore_note}
                    </p>

                    <p>
                       - Siva Kumar Saragadam (VYBE TEAM)
                     </p>
                </body>
            </html>
        """,
        "textContent": f"{intro} {code}. It expires in {expiry}.",
    }

    headers = {
        "accept": "application/json",
        "api-key": BREVO_API_KEY,
        "content-type": "application/json",
    }

    response = httpx.post(
        BREVO_EMAIL_URL,
        headers=headers,
        json=payload,
        timeout=10.0,
    )

    response.raise_for_status()


def send_verification_email(
    recipient_email: str,
    verification_code: str,
) -> None:
    """Runs as a background task, so failures are logged, not raised."""
    try:
        _send_code_email(
            recipient_email=recipient_email,
            subject="Your VYBE verification code",
            heading="Welcome to VYBE",
            intro="Your VYBE verification code is:",
            code=verification_code,
            ignore_note=(
                "If you did not create a VYBE account, "
                "you can safely ignore this email."
            ),
        )
    except Exception:
        logger.exception("Failed to send verification email")


def send_password_reset_email(
    recipient_email: str,
    reset_code: str,
) -> None:
    """Runs as a background task, so failures are logged, not raised."""
    try:
        _send_code_email(
            recipient_email=recipient_email,
            subject="Reset your VYBE password",
            heading="Reset your password",
            intro="Your VYBE password reset code is:",
            code=reset_code,
            ignore_note=(
                "If you did not ask to reset your password, "
                "you can safely ignore this email."
            ),
        )
    except Exception:
        logger.exception("Failed to send password reset email")
