import uuid

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.models.event import Event
from app.models.event_favorite import EventFavorite


def add_event_favorite(
    db: Session,
    user_id: uuid.UUID,
    event_id: uuid.UUID,
) -> EventFavorite:

    event = db.scalar(
        select(Event).where(
            Event.id == event_id
        )
    )

    if not event:
        raise ValueError("Event not found.")

    existing_favorite = db.scalar(
        select(EventFavorite).where(
            EventFavorite.user_id == user_id,
            EventFavorite.event_id == event_id,
        )
    )

    if existing_favorite:
        return existing_favorite

    favorite = EventFavorite(
        user_id=user_id,
        event_id=event_id,
    )

    db.add(favorite)
    db.commit()
    db.refresh(favorite)

    return favorite


def remove_event_favorite(
    db: Session,
    user_id: uuid.UUID,
    event_id: uuid.UUID,
) -> None:

    favorite = db.scalar(
        select(EventFavorite).where(
            EventFavorite.user_id == user_id,
            EventFavorite.event_id == event_id,
        )
    )

    if favorite:
        db.delete(favorite)
        db.commit()


def is_event_favorited(
    db: Session,
    user_id: uuid.UUID,
    event_id: uuid.UUID,
) -> bool:

    favorite = db.scalar(
        select(EventFavorite).where(
            EventFavorite.user_id == user_id,
            EventFavorite.event_id == event_id,
        )
    )

    return favorite is not None

def get_user_event_favorites(
    db: Session,
    user_id: uuid.UUID,
) -> list[Event]:
    return db.scalars(
        select(Event)
        .join(
            EventFavorite,
            EventFavorite.event_id == Event.id,
        )
        .where(
            EventFavorite.user_id == user_id,
            or_(
                Event.end_time.is_(None),
                Event.end_time >= func.now(),
            ),
        )
        .order_by(Event.start_time.asc())
    ).all()