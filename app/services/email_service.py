import httpx

from app.core.config import (
    BREVO_API_KEY,
    BREVO_SENDER_EMAIL,
    BREVO_SENDER_NAME,
)


BREVO_EMAIL_URL = "https://api.brevo.com/v3/smtp/email"


def send_verification_email(
    recipient_email: str,
    verification_code: str,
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
        "subject": "Your VYBE verification code",
        "htmlContent": f"""
            <html>
                <body>
                    <h2>Welcome to VYBE</h2>

                    <p>Your verification code is:</p>

                    <h1>{verification_code}</h1>

                    <p>
                        This code will expire in 10 minutes.
                    </p>

                    <p>
                        If you did not create a VYBE account,
                        you can safely ignore this email.
                    </p>

                    <p>
                       - Siva Kumar Saragadam (VYBE TEAM)
                     </p>
                </body>
            </html>
        """,
        "textContent": (
            f"Your VYBE verification code is "
            f"{verification_code}. "
            f"It expires in 10 minutes."
        ),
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