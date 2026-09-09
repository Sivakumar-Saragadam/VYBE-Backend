from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user
from app.db.session import get_db
from app.models.user import User
from app.schemas.event import EventCreateRequest, EventResponse
from app.services.event_service import create_event


router = APIRouter(
    prefix="/events",
    tags=["Events"],
)


def build_event_response(
    event,
) -> EventResponse:

    return EventResponse(
        id=str(event.id),
        title=event.title,
        description=event.description,
        category=event.category,
        image_url=event.image_url,
        start_time=event.start_time,
        end_time=event.end_time,
        venue=event.venue,
        city=event.city,
        latitude=0.0,
        longitude=0.0,
        created_by=str(event.created_by),
    )


@router.post(
    "",
    response_model=EventResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_event_endpoint(
    request: EventCreateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        event = create_event(
            db=db,
            user=current_user,
            request=request,
        )

        return build_event_response(event)

    except ValueError as error:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(error),
        )