from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from sqlalchemy import select
from app import db
from app.db.session import get_db
from app.schemas.auth import LogoutRequest, LogoutResponse, MeResponse, RefreshTokenRequest, RefreshTokenResponse, RegisterRequest, RegisterResponse
from app.services.auth_service import register_user

from app.schemas.auth import (
    RegisterRequest,
    RegisterResponse,
    VerifyEmailRequest,
    VerifyEmailResponse,
)

from app.core.jwt import (
    create_access_token,
    create_refresh_token,
    decode_token,
    get_refresh_token_expiration,
)

from app.schemas.auth import (
    LoginRequest,
    LoginResponse,
    RegisterRequest,
    RegisterResponse,
    VerifyEmailRequest,
    VerifyEmailResponse,
    MeResponse,
)

from app.services.auth_service import (
    login_user,
    register_user,
    verify_email,
)

from app.core.dependencies import get_current_user
from app.models.user import User


from app.models.refresh_token import RefreshToken


router = APIRouter(
    prefix="/auth",
    tags=["Authentication"],
)


@router.post(
    "/register",
    response_model=RegisterResponse,
    status_code=status.HTTP_201_CREATED,
)
def register(
    request: RegisterRequest,
    db: Session = Depends(get_db),
):
    try:
        user = register_user(
            db=db,
            full_name=request.full_name,
            email=request.email,
            password=request.password,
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
    "/login",
    response_model=LoginResponse,
)
def login(
    request: LoginRequest,
    db: Session = Depends(get_db),
):
    try:
        user = login_user(
            db=db,
            email=request.email,
            password=request.password,
        )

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