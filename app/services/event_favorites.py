import uuid
from typing import List

from sqlalchemy import delete, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.models.event import Event
from app.models.event_favorite import EventFavorite
from app.services.event_service import (
    LATITUDE,
    LONGITUDE,
    EventRow,
    not_ended,
    visible_to,
)


def add_event_favorite(
    db: Session,
    user_id: uuid.UUID,
    event_id: uuid.UUID,
) -> None:
    # A quick double tap must not fail on the unique constraint.
    db.execute(
        insert(EventFavorite)
        .values(id=uuid.uuid4(), user_id=user_id, event_id=event_id)
        .on_conflict_do_nothing()
    )
    db.commit()


def remove_event_favorite(
    db: Session,
    user_id: uuid.UUID,
    event_id: uuid.UUID,
) -> None:
    db.execute(
        delete(EventFavorite).where(
            EventFavorite.user_id == user_id,
            EventFavorite.event_id == event_id,
        )
    )
    db.commit()


def is_event_favorited(
    db: Session,
    user_id: uuid.UUID,
    event_id: uuid.UUID,
) -> bool:
    favorite_id = db.scalar(
        select(EventFavorite.id).where(
            EventFavorite.user_id == user_id,
            EventFavorite.event_id == event_id,
        )
    )

    return favorite_id is not None


def get_user_event_favorites(
    db: Session,
    user_id: uuid.UUID,
) -> List[EventRow]:
    return db.execute(
        select(Event, LATITUDE, LONGITUDE)
        .join(
            EventFavorite,
            EventFavorite.event_id == Event.id,
        )
        .where(
            EventFavorite.user_id == user_id,
            not_ended(),
            *visible_to(user_id),
        )
        .order_by(Event.start_time.asc())
    ).all()
