import uuid
from typing import List, Optional, Tuple

from sqlalchemy import delete, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.event import Event
from app.models.user import User
from app.models.user_block import UserBlock
from app.models.user_profile import UserProfile
from app.models.user_report import UserReport
from app.schemas.user import UserProfileUpdateRequest
from app.services.storage_service import event_image_folder, profile_image_folder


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

    # Only touch fields the client sent, so saving the profile form does not
    # erase the photo or location.
    changes = request.model_dump(exclude_unset=True)

    profile = db.scalar(
        select(UserProfile).where(
            UserProfile.user_id == user.id
        )
    )

    if profile:
        for field, value in changes.items():
            setattr(profile, field, value)

    else:
        profile = UserProfile(user_id=user.id, **changes)
        db.add(profile)

    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise ValueError("Username is already taken.")

    db.refresh(profile)

    return profile


def delete_user_account(
    db: Session,
    user: User,
) -> List[Tuple[str, str]]:
    """Permanently delete the user and everything they own.

    Returns the (image URL, folder) pairs to remove from storage afterwards.
    """
    images = [
        (image_url, event_image_folder(event_id))
        for event_id, image_url in db.execute(
            select(Event.id, Event.image_url).where(
                Event.created_by == user.id,
                Event.image_url.is_not(None),
            )
        )
    ]

    profile_image_url = db.scalar(
        select(UserProfile.profile_image_url).where(
            UserProfile.user_id == user.id
        )
    )

    if profile_image_url:
        images.append((profile_image_url, profile_image_folder(user.id)))

    # Profile, events, favourites, tokens, codes, reports and blocks are
    # removed by ON DELETE CASCADE.
    db.execute(delete(User).where(User.id == user.id))
    db.commit()

    return images


def block_user(
    db: Session,
    blocker_id: uuid.UUID,
    blocked_id: uuid.UUID,
) -> None:
    if not db.scalar(select(User.id).where(User.id == blocked_id)):
        raise ValueError("User not found.")

    db.execute(
        insert(UserBlock)
        .values(id=uuid.uuid4(), blocker_id=blocker_id, blocked_id=blocked_id)
        .on_conflict_do_nothing()
    )
    db.commit()


def report_user(
    db: Session,
    reporter_id: uuid.UUID,
    reported_id: uuid.UUID,
    reason: str,
    details: Optional[str],
) -> None:
    """Save a report. Reporting the same user again updates the reason."""
    if not db.scalar(select(User.id).where(User.id == reported_id)):
        raise ValueError("User not found.")

    statement = insert(UserReport).values(
        id=uuid.uuid4(),
        reporter_id=reporter_id,
        reported_id=reported_id,
        reason=reason,
        details=details,
    )

    db.execute(
        statement.on_conflict_do_update(
            constraint="uq_user_reports_reporter_reported",
            set_={"reason": reason, "details": details},
        )
    )
    db.commit()


def unblock_user(
    db: Session,
    blocker_id: uuid.UUID,
    blocked_id: uuid.UUID,
) -> None:
    db.execute(
        delete(UserBlock).where(
            UserBlock.blocker_id == blocker_id,
            UserBlock.blocked_id == blocked_id,
        )
    )
    db.commit()


def get_blocked_profiles(
    db: Session,
    user_id: uuid.UUID,
) -> List[UserProfile]:
    return db.scalars(
        select(UserProfile)
        .join(UserBlock, UserBlock.blocked_id == UserProfile.user_id)
        .where(UserBlock.blocker_id == user_id)
        .order_by(UserBlock.created_at.desc())
    ).all()
