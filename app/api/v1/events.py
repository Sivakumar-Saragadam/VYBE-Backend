from typing import List

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user
from app.db.session import get_db
from app.models.event import Event
from app.models.user import User
from app.schemas.event import EventCreateRequest, EventResponse, EventUpdateRequest, NearbyEventResponse
from app.services.event_service import (
    create_event,
    get_event_by_id,
    get_event_coordinates,
    get_events,
    update_event,
    delete_event,
    get_nearby_events,
    get_nearby_events_with_distance,
)

from geoalchemy2.elements import WKTElement
from geoalchemy2.functions import ST_Distance
from sqlalchemy import select



router = APIRouter(
    prefix="/events",
    tags=["Events"],
)


def build_event_response(
    db: Session,
    event: Event,
) -> EventResponse:

    latitude, longitude = get_event_coordinates(
        db=db,
        event=event,
    )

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
        latitude=latitude,
        longitude=longitude,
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

        return build_event_response(
            db=db,
            event=event,
        )

    except ValueError as error:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(error),
        )


@router.get(
    "",
    response_model=List[EventResponse],
)
def get_events_endpoint(
    db: Session = Depends(get_db),
):
    events = get_events(
        db=db,
    )

    return [
        build_event_response(
            db=db,
            event=event,
        )
        for event in events
    ]


@router.get(
    "/nearby",
    response_model=List[NearbyEventResponse],
)
def get_nearby_events_endpoint(
    latitude: float,
    longitude: float,
    radius: float = 5000,
    db: Session = Depends(get_db),
):
    results = get_nearby_events_with_distance(
        db=db,
        latitude=latitude,
        longitude=longitude,
        radius=radius,
    )

    return [
        NearbyEventResponse(
            id=str(event.id),
            title=event.title,
            description=event.description,
            category=event.category,
            image_url=event.image_url,
            start_time=event.start_time,
            end_time=event.end_time,
            venue=event.venue,
            city=event.city,
            latitude=float(latitude_value),
            longitude=float(longitude_value),
            created_by=str(event.created_by),
            distance_meters=float(distance_meters),
        )
        for (
            event,
            distance_meters,
            latitude_value,
            longitude_value,
        ) in results
    ]


@router.get(
    "/{event_id}",
    response_model=EventResponse,
)
def get_event_endpoint(
    event_id: str,
    db: Session = Depends(get_db),
):
    try:
        event = get_event_by_id(
            db=db,
            event_id=event_id,
        )

        return build_event_response(
            db=db,
            event=event,
        )

    except ValueError as error:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(error),
        )


@router.put(
    "/{event_id}",
    response_model=EventResponse,
)
def update_event_endpoint(
    event_id: str,
    request: EventUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        event = get_event_by_id(
            db=db,
            event_id=event_id,
        )

        if event.created_by != current_user.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You can only update your own events.",
            )

        event = update_event(
            db=db,
            event=event,
            request=request,
        )

        return build_event_response(
            db=db,
            event=event,
        )

    except ValueError as error:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(error),
        )


@router.delete(
    "/{event_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_event_endpoint(
    event_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        event = get_event_by_id(
            db=db,
            event_id=event_id,
        )

        if event.created_by != current_user.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You can only delete your own events.",
            )

        delete_event(
            db=db,
            event=event,
        )

        return None

    except ValueError as error:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(error),
        )


def build_nearby_event_response(
    db: Session,
    event: Event,
    latitude: float,
    longitude: float,
) -> NearbyEventResponse:

    event_latitude, event_longitude = get_event_coordinates(
        db=db,
        event=event,
    )

    user_location = WKTElement(
        f"POINT({longitude} {latitude})",
        srid=4326,
    )

    result = db.execute(
        select(
            ST_Distance(
                Event.location,
                user_location,
            )
        ).where(
            Event.id == event.id
        )
    ).scalar()

    return NearbyEventResponse(
        id=str(event.id),
        title=event.title,
        description=event.description,
        category=event.category,
        image_url=event.image_url,
        start_time=event.start_time,
        end_time=event.end_time,
        venue=event.venue,
        city=event.city,
        latitude=event_latitude,
        longitude=event_longitude,
        created_by=str(event.created_by),
        distance_meters=float(result),
    )

