from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user
from app.db.session import get_db
from app.models.user import User
from app.schemas.user import (
    UserProfileResponse,
    UserProfileUpdateRequest,
)
from app.services.user_service import (
    get_user_profile,
    update_user_profile,
)


router = APIRouter(
    prefix="/users",
    tags=["Users"],
)


def build_profile_response(
    user: User,
    profile,
) -> UserProfileResponse:
    return UserProfileResponse(
        id=str(user.id),
        email=user.email,
        is_verified=user.is_verified,
        first_name=profile.first_name,
        last_name=profile.last_name,
        username=profile.username,
        bio=profile.bio,
        profile_image_url=profile.profile_image_url,
        date_of_birth=profile.date_of_birth,
        city=profile.city,
        latitude=profile.latitude,
        longitude=profile.longitude,
    )


@router.get(
    "/me",
    response_model=UserProfileResponse,
)
def get_my_profile(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        profile = get_user_profile(
            db=db,
            user=current_user,
        )

        return build_profile_response(
            current_user,
            profile,
        )

    except ValueError as error:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(error),
        )


@router.put(
    "/me",
    response_model=UserProfileResponse,
)
def update_my_profile(
    request: UserProfileUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        profile = update_user_profile(
            db=db,
            user=current_user,
            request=request,
        )

        return build_profile_response(
            current_user,
            profile,
        )

    except ValueError as error:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(error),
        )