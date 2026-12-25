import uuid
from datetime import timedelta
from typing import List, Optional, Tuple

from geoalchemy2 import Geometry
from geoalchemy2.elements import WKTElement
from geoalchemy2.functions import ST_X, ST_Y, ST_Distance, ST_DWithin
from sqlalchemy import and_, cast, exists, func, or_, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.models.event import Event
from app.models.event_report import EventReport
from app.models.user import User
from app.models.user_block import UserBlock
from app.schemas.event import EventCreateRequest, EventUpdateRequest


# Events without an end time are treated as over this long after they start.
OPEN_ENDED_EVENT_DURATION = timedelta(hours=24)

LATITUDE = ST_Y(cast(Event.location, Geometry)).label("latitude")
LONGITUDE = ST_X(cast(Event.location, Geometry)).label("longitude")

EventRow = Tuple[Event, float, float]


def make_point(latitude: float, longitude: float) -> WKTElement:
    return WKTElement(
        f"POINT({longitude} {latitude})",
        srid=4326,
    )


def not_ended():
    return or_(
        Event.end_time >= func.now(),
        and_(
            Event.end_time.is_(None),
            Event.start_time >= func.now() - OPEN_ENDED_EVENT_DURATION,
        ),
    )


def visible_to(viewer_id: Optional[uuid.UUID]) -> list:
    """Hide events the viewer reported and events from blocked users.

    Blocking hides events in both directions.
    """
    if viewer_id is None:
        return []

    return [
        ~exists().where(
            or_(
                and_(
                    UserBlock.blocker_id == viewer_id,
                    UserBlock.blocked_id == Event.created_by,
                ),
                and_(
                    UserBlock.blocker_id == Event.created_by,
                    UserBlock.blocked_id == viewer_id,
                ),
            )
        ),
        ~exists().where(
            EventReport.reporter_id == viewer_id,
            EventReport.event_id == Event.id,
        ),
    ]


def create_event(
    db: Session,
    user: User,
    request: EventCreateRequest,
) -> Event:
    event = Event(
        title=request.title,
        description=request.description,
        category=request.category,
        image_url=request.image_url,
        start_time=request.start_time,
        end_time=request.end_time,
        venue=request.venue,
        city=request.city,
        location=make_point(request.latitude, request.longitude),
        created_by=user.id,
    )

    db.add(event)
    db.commit()
    db.refresh(event)

    return event


def get_events(
    db: Session,
    viewer_id: Optional[uuid.UUID] = None,
    limit: int = 100,
    offset: int = 0,
) -> List[EventRow]:
    return db.execute(
        select(Event, LATITUDE, LONGITUDE)
        .where(not_ended(), *visible_to(viewer_id))
        .order_by(Event.start_time.asc(), Event.id.asc())
        .limit(limit)
        .offset(offset)
    ).all()


def get_event_by_id(
    db: Session,
    event_id: uuid.UUID,
) -> Event:
    event = db.get(Event, event_id)

    if not event:
        raise ValueError("Event not found.")

    return event


def get_event_coordinates(
    db: Session,
    event: Event,
) -> Tuple[float, float]:
    latitude, longitude = db.execute(
        select(LATITUDE, LONGITUDE).where(Event.id == event.id)
    ).one()

    return latitude, longitude


def update_event(
    db: Session,
    event: Event,
    request: EventUpdateRequest,
) -> Event:
    event.title = request.title
    event.description = request.description
    event.category = request.category
    event.start_time = request.start_time
    event.end_time = request.end_time
    event.venue = request.venue
    event.city = request.city
    event.location = make_point(request.latitude, request.longitude)

    # Leaving image_url out keeps the current image.
    if "image_url" in request.model_fields_set:
        event.image_url = request.image_url

    db.commit()
    db.refresh(event)

    return event


def delete_event(
    db: Session,
    event: Event,
) -> None:
    db.delete(event)
    db.commit()


def get_nearby_events_with_distance(
    db: Session,
    latitude: float,
    longitude: float,
    radius: float,
    viewer_id: Optional[uuid.UUID] = None,
    limit: int = 200,
) -> List[Tuple[Event, float, float, float]]:
    user_location = make_point(latitude, longitude)

    distance = ST_Distance(
        Event.location,
        user_location,
    ).label("distance_meters")

    return db.execute(
        select(Event, LATITUDE, LONGITUDE, distance)
        .where(
            ST_DWithin(
                Event.location,
                user_location,
                radius,
            ),
            not_ended(),
            *visible_to(viewer_id),
        )
        .order_by(distance.asc())
        .limit(limit)
    ).all()


def get_events_in_viewport(
    db: Session,
    min_lat: float,
    min_lon: float,
    max_lat: float,
    max_lon: float,
    limit: int = 300,
    viewer_id: Optional[uuid.UUID] = None,
) -> List[EventRow]:
    envelope = func.ST_MakeEnvelope(
        min_lon,
        min_lat,
        max_lon,
        max_lat,
        4326,
    )

    return db.execute(
        select(Event, LATITUDE, LONGITUDE)
        .where(
            func.ST_Intersects(
                cast(Event.location, Geometry),
                envelope,
            ),
            not_ended(),
            *visible_to(viewer_id),
        )
        .order_by(Event.start_time.asc())
        .limit(limit)
    ).all()


def report_event(
    db: Session,
    reporter_id: uuid.UUID,
    event_id: uuid.UUID,
    reason: str,
    details: Optional[str],
) -> None:
    """Save a report. Reporting the same event again updates the reason."""
    statement = insert(EventReport).values(
        id=uuid.uuid4(),
        reporter_id=reporter_id,
        event_id=event_id,
        reason=reason,
        details=details,
    )

    db.execute(
        statement.on_conflict_do_update(
            constraint="uq_event_reports_reporter_event",
            set_={"reason": reason, "details": details},
        )
    )
    db.commit()
