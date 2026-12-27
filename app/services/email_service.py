import logging
from typing import Optional

import httpx

from app.core.config import (
    BREVO_API_KEY,
    BREVO_SENDER_EMAIL,
    BREVO_SENDER_NAME,
    SUPPORT_EMAIL,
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
    expiry = f"{VERIFICATION_CODE_EXPIRE_MINUTES} minutes"

    _send_email(
        recipient_email=recipient_email,
        subject=subject,
        text=f"{intro} {code}. It expires in {expiry}.",
        html=f"""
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
    )


def _send_email(
    recipient_email: str,
    subject: str,
    text: str,
    html: Optional[str] = None,
) -> None:
    if not BREVO_API_KEY:
        raise RuntimeError("BREVO_API_KEY is not configured.")

    if not BREVO_SENDER_EMAIL:
        raise RuntimeError("BREVO_SENDER_EMAIL is not configured.")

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
        "textContent": text,
    }

    if html:
        payload["htmlContent"] = html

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


def send_report_email(
    kind: str,
    reported_id: str,
    reason: str,
    details: Optional[str],
) -> None:
    """Tell the VYBE team about a report. Failures are logged, not raised."""
    try:
        _send_email(
            recipient_email=SUPPORT_EMAIL,
            subject=f"VYBE report: {kind} ({reason})",
            text=(
                f"A VYBE user reported this {kind}: {reported_id}\n"
                f"Reason: {reason}\n"
                f"Details: {details or 'none'}"
            ),
        )
    except Exception:
        logger.exception("Failed to send report email")
