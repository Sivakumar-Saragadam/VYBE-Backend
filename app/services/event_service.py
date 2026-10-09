from typing import List

from geoalchemy2.functions import ST_X, ST_Y

from geoalchemy2.elements import WKTElement
from sqlalchemy.orm import Session

from app.models.event import Event
from app.models.user import User
from app.schemas.event import (EventCreateRequest, EventUpdateRequest)
from sqlalchemy import cast, func, select, or_
from geoalchemy2 import Geometry
from geoalchemy2.functions import ST_DWithin, ST_Distance





def create_event(
    db: Session,
    user: User,
    request: EventCreateRequest,
) -> Event:

    location = WKTElement(
        f"POINT({request.longitude} {request.latitude})",
        srid=4326,
    )

    event = Event(
        title=request.title,
        description=request.description,
        category=request.category,
        image_url=request.image_url,
        start_time=request.start_time,
        end_time=request.end_time,
        venue=request.venue,
        city=request.city,
        location=location,
        created_by=user.id,
    )

    db.add(event)
    db.commit()
    db.refresh(event)

    return event


def get_events(
    db: Session,
) -> List[Event]:

    events = db.scalars(
        select(Event)
        .where(
            or_(
                Event.end_time.is_(None),
                Event.end_time >= func.now(),
            )
        )
        .order_by(Event.start_time.asc())
    ).all()

    return events


def get_event_coordinates(
    db: Session,
    event: Event,
):
    result = db.execute(
        select(
            ST_X(cast(Event.location, Geometry)),
            ST_Y(cast(Event.location, Geometry)),
        ).where(
            Event.id == event.id
        )
    ).first()

    if not result:
        return 0.0, 0.0

    longitude, latitude = result

    return latitude, longitude


def get_event_by_id(
    db: Session,
    event_id,
) -> Event:

    event = db.scalar(
        select(Event).where(
            Event.id == event_id
        )
    )

    if not event:
        raise ValueError("Event not found.")

    return event


def update_event(
    db: Session,
    event: Event,
    request: EventUpdateRequest,
) -> Event:

    event.title = request.title
    event.description = request.description
    event.category = request.category
    event.image_url = request.image_url
    event.start_time = request.start_time
    event.end_time = request.end_time
    event.venue = request.venue
    event.city = request.city

    event.location = WKTElement(
        f"POINT({request.longitude} {request.latitude})",
        srid=4326,
    )

    db.commit()
    db.refresh(event)

    return event


def delete_event(
    db: Session,
    event: Event,
) -> None:

    db.delete(event)
    db.commit()


def get_nearby_events(
    db: Session,
    latitude: float,
    longitude: float,
    radius: float,
) -> List[Event]:

    user_location = WKTElement(
        f"POINT({longitude} {latitude})",
        srid=4326,
    )

    distance = ST_Distance(
        Event.location,
        user_location,
    )

    events = db.scalars(
        select(Event)
        .where(
            ST_DWithin(
                Event.location,
                user_location,
                radius,
            )
        )
        .order_by(distance.asc())
    ).all()

    return events


def get_nearby_events_with_distance(
    db: Session,
    latitude: float,
    longitude: float,
    radius: float,
):
    user_location = WKTElement(
        f"POINT({longitude} {latitude})",
        srid=4326,
    )

    distance = ST_Distance(
        Event.location,
        user_location,
    )

    longitude_value = ST_X(
        cast(Event.location, Geometry)
    )

    latitude_value = ST_Y(
        cast(Event.location, Geometry)
    )

    results = db.execute(
        select(
            Event,
            distance.label("distance_meters"),
            latitude_value.label("latitude"),
            longitude_value.label("longitude"),
        )
        .where(
            ST_DWithin(
                Event.location,
                user_location,
                radius,
            ),
            or_(
                Event.end_time.is_(None),
                Event.end_time >= func.now(),
            ),
        )
        .order_by(
            distance.asc()
        )
    ).all()

    return results



def get_events_in_viewport(
    db: Session,
    min_lat: float,
    min_lon: float,
    max_lat: float,
    max_lon: float,
    limit: int = 300,
):
    envelope = func.ST_MakeEnvelope(
        min_lon,
        min_lat,
        max_lon,
        max_lat,
        4326,
    )

    longitude_value = ST_X(
        cast(Event.location, Geometry)
    )

    latitude_value = ST_Y(
        cast(Event.location, Geometry)
    )

    results = db.execute(
        select(
            Event,
            latitude_value.label("latitude"),
            longitude_value.label("longitude"),
        )
        .where(
            func.ST_Intersects(
                cast(Event.location, Geometry),
                envelope,
            ),
            or_(
                Event.end_time.is_(None),
                Event.end_time >= func.now(),
            ),
        )
        .order_by(Event.start_time.asc())
        .limit(limit)
    ).all()

    return results
