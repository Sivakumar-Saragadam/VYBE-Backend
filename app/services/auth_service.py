import re
import secrets
from datetime import datetime, timedelta, timezone
from typing import Optional, Tuple

from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import (
    VERIFICATION_CODE_EXPIRE_MINUTES,
    VERIFICATION_CODE_MAX_ATTEMPTS,
)
from app.core.security import hash_password, verify_password
from app.core.verification import generate_verification_code
from app.models.email_verification import (
    PURPOSE_RESET_PASSWORD,
    PURPOSE_VERIFY_EMAIL,
    EmailVerification,
)
from app.models.refresh_token import RefreshToken
from app.models.user import User
from app.models.user_profile import UserProfile


INVALID_CODE_MESSAGE = "Invalid email or verification code."


def normalize_email(email: str) -> str:
    return email.strip().lower()


def get_user_by_email(db: Session, email: str) -> Optional[User]:
    # Accounts created before emails were lowercased may be mixed case and
    # may even exist twice, so an exact match wins.
    return db.scalar(
        select(User)
        .where(func.lower(User.email) == normalize_email(email))
        .order_by((User.email == email).desc(), User.created_at.asc())
        .limit(1)
    )


def generate_username(db: Session, email: str) -> str:
    base = re.sub(r"[^a-z0-9._]", "", email.split("@")[0].lower())[:40]

    if len(base) < 3:
        base = f"user{base}"

    username = base

    while db.scalar(
        select(UserProfile.id).where(UserProfile.username == username)
    ):
        username = f"{base}{secrets.randbelow(1_000_000):06d}"

    return username


def issue_code(db: Session, user: User, purpose: str) -> str:
    """Create a fresh code and cancel earlier ones. The caller commits."""
    db.execute(
        update(EmailVerification)
        .where(
            EmailVerification.user_id == user.id,
            EmailVerification.purpose == purpose,
            EmailVerification.used.is_(False),
        )
        .values(used=True)
    )

    code = generate_verification_code()

    db.add(
        EmailVerification(
            user_id=user.id,
            code=code,
            purpose=purpose,
            expires_at=datetime.now(timezone.utc)
            + timedelta(minutes=VERIFICATION_CODE_EXPIRE_MINUTES),
        )
    )

    return code


def consume_code(db: Session, user: User, code: str, purpose: str) -> None:
    """Check a code and mark it used. The caller commits on success."""
    # The row lock stops parallel guesses from sharing one attempt.
    verification = db.scalar(
        select(EmailVerification)
        .where(
            EmailVerification.user_id == user.id,
            EmailVerification.purpose == purpose,
            EmailVerification.used.is_(False),
        )
        .order_by(EmailVerification.created_at.desc())
        .limit(1)
        .with_for_update()
    )

    if not verification:
        raise ValueError(INVALID_CODE_MESSAGE)

    if verification.expires_at < datetime.now(timezone.utc):
        raise ValueError("Verification code has expired.")

    if verification.attempts >= VERIFICATION_CODE_MAX_ATTEMPTS:
        raise ValueError(
            "Too many incorrect attempts. Please request a new code."
        )

    if not secrets.compare_digest(verification.code, code):
        verification.attempts += 1
        db.commit()
        raise ValueError(INVALID_CODE_MESSAGE)

    verification.used = True


def register_user(
    db: Session,
    full_name: str,
    email: str,
    password: str,
) -> Tuple[User, str]:
    """Create the account and return it with its verification code."""
    if get_user_by_email(db, email):
        raise ValueError("Email is already registered.")

    email = normalize_email(email)

    user = User(
        email=email,
        password_hash=hash_password(password),
    )

    try:
        db.add(user)
        db.flush()

        db.add(
            UserProfile(
                user_id=user.id,
                full_name=full_name,
                username=generate_username(db, email),
            )
        )

        code = issue_code(db, user, PURPOSE_VERIFY_EMAIL)

        db.commit()

    except IntegrityError:
        # Two sign-ups raced for the same email or username.
        db.rollback()

        if get_user_by_email(db, email):
            raise ValueError("Email is already registered.")

        raise ValueError("Could not create the account. Please try again.")

    db.refresh(user)

    return user, code


def create_verification_code(db: Session, email: str) -> Optional[Tuple[str, str]]:
    """Return (email, code), or None if there is nothing to verify."""
    user = get_user_by_email(db, email)

    if not user or user.is_verified or not user.is_active:
        return None

    code = issue_code(db, user, PURPOSE_VERIFY_EMAIL)
    db.commit()

    return user.email, code


def create_password_reset_code(db: Session, email: str) -> Optional[Tuple[str, str]]:
    """Return (email, code), or None if there is no usable account."""
    user = get_user_by_email(db, email)

    if not user or not user.is_active:
        return None

    code = issue_code(db, user, PURPOSE_RESET_PASSWORD)
    db.commit()

    return user.email, code


def verify_email(
    db: Session,
    email: str,
    code: str,
) -> None:
    user = get_user_by_email(db, email)

    if not user:
        raise ValueError(INVALID_CODE_MESSAGE)

    if user.is_verified:
        raise ValueError("Email is already verified.")

    consume_code(db, user, code, PURPOSE_VERIFY_EMAIL)

    user.is_verified = True

    db.commit()


def reset_password(
    db: Session,
    email: str,
    code: str,
    new_password: str,
) -> None:
    user = get_user_by_email(db, email)

    if not user or not user.is_active:
        raise ValueError(INVALID_CODE_MESSAGE)

    consume_code(db, user, code, PURPOSE_RESET_PASSWORD)

    user.password_hash = hash_password(new_password)
    # Receiving the code proves the user owns this email address.
    user.is_verified = True

    # Sign out every device.
    db.execute(
        update(RefreshToken)
        .where(
            RefreshToken.user_id == user.id,
            RefreshToken.revoked.is_(False),
        )
        .values(revoked=True)
    )

    db.commit()


def login_user(
    db: Session,
    email: str,
    password: str,
) -> User:
    user = get_user_by_email(db, email)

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
