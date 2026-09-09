from geoalchemy2.elements import WKTElement
from sqlalchemy.orm import Session

from app.models.event import Event
from app.models.user import User
from app.schemas.event import EventCreateRequest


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