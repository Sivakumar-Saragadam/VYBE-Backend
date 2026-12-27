from typing import List
from uuid import UUID

from fastapi import (
    APIRouter,
    BackgroundTasks,
    Depends,
    File,
    HTTPException,
    UploadFile,
    status,
)
from sqlalchemy.orm import Session

from app.api.v1.uploads import store_image
from app.core.dependencies import get_current_user
from app.core.rate_limit import login_limiter
from app.core.security import verify_password
from app.db.session import get_db
from app.models.user import User
from app.schemas.user import (
    BlockedUserResponse,
    BlockResponse,
    DeleteAccountRequest,
    UserProfileResponse,
    UserProfileUpdateRequest,
    UserReportRequest,
    UserReportResponse,
)
from app.services.auth_service import normalize_email
from app.services.email_service import send_report_email
from app.services.storage_service import delete_image, profile_image_folder
from app.services.user_service import (
    block_user,
    delete_user_account,
    get_blocked_profiles,
    get_user_profile,
    report_user,
    unblock_user,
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
        full_name=profile.full_name,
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


@router.delete(
    "/me",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_my_account(
    request: DeleteAccountRequest,
    background_tasks: BackgroundTasks,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    limiter_key = normalize_email(current_user.email)
    login_limiter.check(limiter_key)

    if not verify_password(request.password, current_user.password_hash):
        login_limiter.add(limiter_key)
        # Not a 401: the app would treat that as an expired session.
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Incorrect password.",
        )

    images = delete_user_account(db=db, user=current_user)

    for image_url, folder in images:
        background_tasks.add_task(delete_image, image_url, folder)


@router.post(
    "/me/image",
    response_model=UserProfileResponse,
)
def upload_my_profile_image(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        profile = get_user_profile(db=db, user=current_user)
    except ValueError as error:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(error),
        )

    folder = profile_image_folder(current_user.id)
    old_image_url = profile.profile_image_url

    profile.profile_image_url = store_image(file=file, folder=folder)
    db.commit()
    db.refresh(profile)

    background_tasks.add_task(delete_image, old_image_url, folder)

    return build_profile_response(current_user, profile)


@router.get(
    "/me/blocks",
    response_model=List[BlockedUserResponse],
)
def get_my_blocked_users(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return [
        BlockedUserResponse(
            id=str(profile.user_id),
            username=profile.username,
            full_name=profile.full_name,
            profile_image_url=profile.profile_image_url,
        )
        for profile in get_blocked_profiles(db=db, user_id=current_user.id)
    ]


@router.post(
    "/{user_id}/block",
    response_model=BlockResponse,
)
def block_user_endpoint(
    user_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if user_id == current_user.id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="You cannot block yourself.",
        )

    try:
        block_user(db=db, blocker_id=current_user.id, blocked_id=user_id)
    except ValueError as error:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(error),
        )

    return BlockResponse(user_id=str(user_id), is_blocked=True)


@router.delete(
    "/{user_id}/block",
    response_model=BlockResponse,
)
def unblock_user_endpoint(
    user_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    unblock_user(db=db, blocker_id=current_user.id, blocked_id=user_id)

    return BlockResponse(user_id=str(user_id), is_blocked=False)


@router.post(
    "/{user_id}/report",
    response_model=UserReportResponse,
)
def report_user_endpoint(
    user_id: UUID,
    request: UserReportRequest,
    background_tasks: BackgroundTasks,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if user_id == current_user.id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="You cannot report yourself.",
        )

    try:
        report_user(
            db=db,
            reporter_id=current_user.id,
            reported_id=user_id,
            reason=request.reason,
            details=request.details,
        )
    except ValueError as error:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(error),
        )

    background_tasks.add_task(
        send_report_email,
        "user",
        str(user_id),
        request.reason,
        request.details,
    )

    return UserReportResponse(
        user_id=str(user_id),
        message="Thanks for letting us know. We will review this person.",
    )
