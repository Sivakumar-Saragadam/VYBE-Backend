from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user
from app.core.jwt import (
    create_access_token,
    create_refresh_token,
    decode_token,
    get_refresh_token_expiration,
)
from app.core.rate_limit import (
    email_code_hour_limiter,
    email_code_minute_limiter,
    login_limiter,
)
from app.db.session import get_db
from app.models.refresh_token import RefreshToken
from app.models.user import User
from app.schemas.auth import (
    EmailRequest,
    LoginRequest,
    LoginResponse,
    LogoutRequest,
    LogoutResponse,
    MeResponse,
    MessageResponse,
    RefreshTokenRequest,
    RefreshTokenResponse,
    RegisterRequest,
    RegisterResponse,
    ResetPasswordRequest,
    VerifyEmailRequest,
    VerifyEmailResponse,
)
from app.services.auth_service import (
    create_password_reset_code,
    create_verification_code,
    login_user,
    normalize_email,
    register_user,
    reset_password,
    verify_email,
)
from app.services.email_service import (
    send_password_reset_email,
    send_verification_email,
)


router = APIRouter(
    prefix="/auth",
    tags=["Authentication"],
)


def limit_email_codes(kind: str, email: str) -> None:
    # Applied before looking the account up, so the response is the same
    # whether or not the email is registered.
    key = f"{kind}:{normalize_email(email)}"
    email_code_minute_limiter.hit(key)
    email_code_hour_limiter.hit(key)


@router.post(
    "/register",
    response_model=RegisterResponse,
    status_code=status.HTTP_201_CREATED,
)
def register(
    request: RegisterRequest,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
):
    try:
        user, code = register_user(
            db=db,
            full_name=request.full_name,
            email=request.email,
            password=request.password,
        )

        background_tasks.add_task(
            send_verification_email,
            recipient_email=user.email,
            verification_code=code,
        )

        return RegisterResponse(
            id=str(user.id),
            email=user.email,
            is_verified=user.is_verified,
            message="Registration successful.",
        )

    except ValueError as error:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(error),
        )

    


@router.post(
    "/verify-email",
    response_model=VerifyEmailResponse,
)
def verify_email_endpoint(
    request: VerifyEmailRequest,
    db: Session = Depends(get_db),
):
    try:
        verify_email(
            db=db,
            email=request.email,
            code=request.code,
        )

        return VerifyEmailResponse(
            message="Email verified successfully.",
        )

    except ValueError as error:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(error),
        )


@router.post(
    "/resend-verification",
    response_model=MessageResponse,
)
def resend_verification(
    request: EmailRequest,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
):
    limit_email_codes("verify", request.email)

    result = create_verification_code(db=db, email=request.email)

    if result:
        email, code = result
        background_tasks.add_task(
            send_verification_email,
            recipient_email=email,
            verification_code=code,
        )

    return MessageResponse(
        message=(
            "If this email needs verification, a new code has been sent."
        ),
    )


@router.post(
    "/forgot-password",
    response_model=MessageResponse,
)
def forgot_password(
    request: EmailRequest,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
):
    limit_email_codes("reset", request.email)

    result = create_password_reset_code(db=db, email=request.email)

    if result:
        email, code = result
        background_tasks.add_task(
            send_password_reset_email,
            recipient_email=email,
            reset_code=code,
        )

    return MessageResponse(
        message=(
            "If this email is registered, a password reset code has been sent."
        ),
    )


@router.post(
    "/reset-password",
    response_model=MessageResponse,
)
def reset_password_endpoint(
    request: ResetPasswordRequest,
    db: Session = Depends(get_db),
):
    try:
        reset_password(
            db=db,
            email=request.email,
            code=request.code,
            new_password=request.new_password,
        )

    except ValueError as error:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(error),
        )

    login_limiter.clear(normalize_email(request.email))

    return MessageResponse(
        message="Password reset successfully. Please sign in.",
    )


@router.post(
    "/login",
    response_model=LoginResponse,
)
def login(
    request: LoginRequest,
    db: Session = Depends(get_db),
):
    limiter_key = normalize_email(request.email)
    login_limiter.check(limiter_key)

    try:
        user = login_user(
            db=db,
            email=request.email,
            password=request.password,
        )

        login_limiter.clear(limiter_key)

        access_token = create_access_token(
            user_id=str(user.id),
        )

        refresh_expires_at = get_refresh_token_expiration()

        refresh_token = create_refresh_token(
            user_id=str(user.id),
            expires_at=refresh_expires_at,
        )

        db_refresh_token = RefreshToken(
            user_id=user.id,
            token=refresh_token,
            expires_at=refresh_expires_at,
        )

        db.add(db_refresh_token)
        db.commit()

        return LoginResponse(
            access_token=access_token,
            refresh_token=refresh_token,
        )

    except ValueError as error:
        login_limiter.add(limiter_key)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=str(error),
        )



@router.get(
    "/me",
    response_model=MeResponse,
)
def get_me(
    current_user: User = Depends(get_current_user),
):
    return MeResponse(
        id=str(current_user.id),
        email=current_user.email,
        full_name=current_user.profile.full_name,
        is_verified=current_user.is_verified,
        is_active=current_user.is_active,
    )


@router.post(
    "/refresh",
    response_model=RefreshTokenResponse,
)
def refresh_token(
    request: RefreshTokenRequest,
    db: Session = Depends(get_db),
):
    try:
        payload = decode_token(request.refresh_token)

        if payload.get("type") != "refresh":
            raise ValueError("Invalid refresh token.")

        user_id = payload.get("sub")

        if not user_id:
            raise ValueError("Invalid refresh token.")

        stored_token = db.scalar(
            select(RefreshToken).where(
                RefreshToken.token == request.refresh_token,
                RefreshToken.revoked.is_(False),
            )
        )

        if not stored_token:
            raise ValueError("Refresh token has been revoked or is invalid.")

        user = db.get(User, user_id)

        if not user:
            raise ValueError("User not found.")

        if not user.is_active:
            raise ValueError("User account is inactive.")

        access_token = create_access_token(
            user_id=str(user.id),
        )

        return RefreshTokenResponse(
            access_token=access_token,
        )

    except ValueError as error:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=str(error),
        )


@router.post(
    "/logout",
    response_model=LogoutResponse,
)
def logout(
    request: LogoutRequest,
    db: Session = Depends(get_db),
):
    stored_token = db.scalar(
        select(RefreshToken).where(
            RefreshToken.token == request.refresh_token,
            RefreshToken.revoked.is_(False),
        )
    )

    if stored_token:
        stored_token.revoked = True
        db.commit()

    return LogoutResponse(
        message="Logged out successfully.",
    )
