from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.user import User
from app.models.user_profile import UserProfile
from app.schemas.user import UserProfileUpdateRequest


def get_user_profile(
    db: Session,
    user: User,
) -> UserProfile:
    profile = db.scalar(
        select(UserProfile).where(
            UserProfile.user_id == user.id
        )
    )

    if not profile:
        raise ValueError("User profile not found.")

    return profile


def update_user_profile(
    db: Session,
    user: User,
    request: UserProfileUpdateRequest,
) -> UserProfile:

    existing_username = db.scalar(
        select(UserProfile).where(
            UserProfile.username == request.username,
            UserProfile.user_id != user.id,
        )
    )

    if existing_username:
        raise ValueError("Username is already taken.")

    profile = db.scalar(
        select(UserProfile).where(
            UserProfile.user_id == user.id
        )
    )

    if profile:
        profile.first_name = request.first_name
        profile.last_name = request.last_name
        profile.username = request.username
        profile.bio = request.bio
        profile.profile_image_url = request.profile_image_url
        profile.date_of_birth = request.date_of_birth
        profile.city = request.city
        profile.latitude = request.latitude
        profile.longitude = request.longitude

    else:
        profile = UserProfile(
            user_id=user.id,
            first_name=request.first_name,
            last_name=request.last_name,
            username=request.username,
            bio=request.bio,
            profile_image_url=request.profile_image_url,
            date_of_birth=request.date_of_birth,
            city=request.city,
            latitude=request.latitude,
            longitude=request.longitude,
        )

        db.add(profile)

    db.commit()
    db.refresh(profile)

    return profile