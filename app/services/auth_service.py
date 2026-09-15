from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import hash_password, verify_password
from app.core.verification import generate_verification_code
from app.core.config import VERIFICATION_CODE_EXPIRE_MINUTES
from app.models.email_verification import EmailVerification
from app.models.user import User
from app.models.user_profile import UserProfile
from app.services.email_service import send_verification_email
from app.core.jwt import create_access_token, create_refresh_token
from app.models.refresh_token import RefreshToken


def register_user(
    db: Session,
    full_name: str,
    email: str,
    password: str,
) -> User:
    existing_user = db.scalar(
        select(User).where(User.email == email)
    )

    if existing_user:
        raise ValueError("Email is already registered.")

    user = User(
        email=email,
        password_hash=hash_password(password),
    )

    db.add(user)
    db.flush()

    profile = UserProfile(
        user_id=user.id,
        full_name=full_name,
        username=email.split("@")[0],
    )

    db.add(profile)

    verification_code = generate_verification_code()

    verification = EmailVerification(
        user_id=user.id,
        code=verification_code,
        expires_at=datetime.now(timezone.utc)
        + timedelta(minutes=VERIFICATION_CODE_EXPIRE_MINUTES),
    )

    db.add(verification)

    db.commit()
    db.refresh(user)

    try:
        send_verification_email(
            recipient_email=user.email,
            verification_code=verification_code,
        )
    except Exception as error:
        print(
            f"Failed to send verification email: {error}"
        )

    return user




def verify_email(
    db: Session,
    email: str,
    code: str,
) -> None:
    user = db.scalar(
        select(User).where(User.email == email)
    )

    if not user:
        raise ValueError("Invalid email or verification code.")

    if user.is_verified:
        raise ValueError("Email is already verified.")

    verification = db.scalar(
        select(EmailVerification)
        .where(
            EmailVerification.user_id == user.id,
            EmailVerification.code == code,
            EmailVerification.used.is_(False),
        )
        .order_by(EmailVerification.created_at.desc())
    )

    if not verification:
        raise ValueError("Invalid email or verification code.")

    if verification.expires_at < datetime.now(timezone.utc):
        raise ValueError("Verification code has expired.")

    user.is_verified = True
    verification.used = True

    db.commit()

# Login user function
def login_user(
    db: Session,
    email: str,
    password: str,
) -> User:
    user = db.scalar(
        select(User).where(User.email == email)
    )

    if not user:
        raise ValueError("Invalid email or password.")

    if not verify_password(
        password,
        user.password_hash,
    ):
        raise ValueError("Invalid email or password.")

    if not user.is_verified:
        raise ValueError("Please verify your email before logging in.")

    if not user.is_active:
        raise ValueError("User account is inactive.")

    return user