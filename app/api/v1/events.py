from typing import List, Optional
from uuid import UUID

from fastapi import (
    APIRouter,
    BackgroundTasks,
    Depends,
    File,
    HTTPException,
    Query,
    UploadFile,
    status,
)
from sqlalchemy.orm import Session

from app.api.v1.uploads import store_image
from app.core.dependencies import get_current_user, get_optional_user
from app.db.session import get_db
from app.models.event import Event
from app.models.user import User
from app.schemas.event import (
    EventCreateRequest,
    EventFavoriteResponse,
    EventImageResponse,
    EventReportRequest,
    EventReportResponse,
    EventResponse,
    EventUpdateRequest,
    NearbyEventResponse,
)
from app.services.event_favorites import (
    add_event_favorite,
    get_user_event_favorites,
    is_event_favorited,
    remove_event_favorite,
)
from app.services.event_service import (
    create_event,
    delete_event,
    get_event_by_id,
    get_event_coordinates,
    get_events,
    get_events_in_viewport,
    get_nearby_events_with_distance,
    report_event,
    update_event,
)
from app.services.email_service import send_report_email
from app.services.storage_service import delete_image, event_image_folder


router = APIRouter(
    prefix="/events",
    tags=["Events"],
)


def event_fields(event: Event, latitude: float, longitude: float) -> dict:
    return dict(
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


def build_event_response(db: Session, event: Event) -> EventResponse:
    latitude, longitude = get_event_coordinates(db=db, event=event)

    return EventResponse(**event_fields(event, latitude, longitude))


def build_event_list(rows) -> List[EventResponse]:
    return [
        EventResponse(**event_fields(event, latitude, longitude))
        for event, latitude, longitude in rows
    ]


def viewer_id(user: Optional[User]) -> Optional[UUID]:
    return user.id if user else None


def get_event_or_404(
    event_id: UUID,
    db: Session = Depends(get_db),
) -> Event:
    try:
        return get_event_by_id(db=db, event_id=event_id)

    except ValueError as error:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(error),
        )


def require_owner(event: Event, user: User, message: str) -> None:
    if event.created_by != user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=message,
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
    event = create_event(
        db=db,
        user=current_user,
        request=request,
    )

    return build_event_response(db=db, event=event)


@router.get(
    "",
    response_model=List[EventResponse],
)
def get_events_endpoint(
    limit: int = Query(default=100, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    current_user: Optional[User] = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    return build_event_list(
        get_events(
            db=db,
            viewer_id=viewer_id(current_user),
            limit=limit,
            offset=offset,
        )
    )


@router.get(
    "/nearby",
    response_model=List[NearbyEventResponse],
)
def get_nearby_events_endpoint(
    latitude: float = Query(..., ge=-90, le=90),
    longitude: float = Query(..., ge=-180, le=180),
    radius: float = Query(default=5000, gt=0, le=200_000),
    limit: int = Query(default=200, ge=1, le=500),
    current_user: Optional[User] = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    results = get_nearby_events_with_distance(
        db=db,
        latitude=latitude,
        longitude=longitude,
        radius=radius,
        viewer_id=viewer_id(current_user),
        limit=limit,
    )

    return [
        NearbyEventResponse(
            **event_fields(event, event_latitude, event_longitude),
            distance_meters=distance_meters,
        )
        for (
            event,
            event_latitude,
            event_longitude,
            distance_meters,
        ) in results
    ]


@router.get(
    "/favorites",
    response_model=List[EventResponse],
)
def get_favorite_events_endpoint(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return build_event_list(
        get_user_event_favorites(
            db=db,
            user_id=current_user.id,
        )
    )


@router.get(
    "/map",
    response_model=List[EventResponse],
)
def get_map_events_endpoint(
    min_lat: float = Query(..., ge=-90, le=90),
    min_lon: float = Query(..., ge=-180, le=180),
    max_lat: float = Query(..., ge=-90, le=90),
    max_lon: float = Query(..., ge=-180, le=180),
    limit: int = Query(default=300, ge=1, le=500),
    current_user: Optional[User] = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    if min_lat >= max_lat:
        raise HTTPException(
            status_code=422,
            detail="min_lat must be less than max_lat.",
        )

    if min_lon >= max_lon:
        raise HTTPException(
            status_code=422,
            detail="min_lon must be less than max_lon.",
        )

    return build_event_list(
        get_events_in_viewport(
            db=db,
            min_lat=min_lat,
            min_lon=min_lon,
            max_lat=max_lat,
            max_lon=max_lon,
            limit=limit,
            viewer_id=viewer_id(current_user),
        )
    )


@router.post(
    "/{event_id}/favorite",
    response_model=EventFavoriteResponse,
)
def favorite_event_endpoint(
    event: Event = Depends(get_event_or_404),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    event_id = event.id

    add_event_favorite(
        db=db,
        user_id=current_user.id,
        event_id=event_id,
    )

    return EventFavoriteResponse(
        event_id=str(event_id),
        is_favorited=True,
    )


@router.delete(
    "/{event_id}/favorite",
    response_model=EventFavoriteResponse,
)
def unfavorite_event_endpoint(
    event: Event = Depends(get_event_or_404),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    event_id = event.id

    remove_event_favorite(
        db=db,
        user_id=current_user.id,
        event_id=event_id,
    )

    return EventFavoriteResponse(
        event_id=str(event_id),
        is_favorited=False,
    )


@router.get(
    "/{event_id}/favorite",
    response_model=EventFavoriteResponse,
)
def get_event_favorite_endpoint(
    event: Event = Depends(get_event_or_404),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return EventFavoriteResponse(
        event_id=str(event.id),
        is_favorited=is_event_favorited(
            db=db,
            user_id=current_user.id,
            event_id=event.id,
        ),
    )


@router.post(
    "/{event_id}/report",
    response_model=EventReportResponse,
)
def report_event_endpoint(
    request: EventReportRequest,
    background_tasks: BackgroundTasks,
    event: Event = Depends(get_event_or_404),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if event.created_by == current_user.id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="You cannot report your own event.",
        )

    event_id = event.id

    report_event(
        db=db,
        reporter_id=current_user.id,
        event_id=event_id,
        reason=request.reason,
        details=request.details,
    )

    background_tasks.add_task(
        send_report_email,
        "event",
        str(event_id),
        request.reason,
        request.details,
    )

    return EventReportResponse(
        event_id=str(event_id),
        message="Thanks for letting us know. We will review this event.",
    )


@router.get(
    "/{event_id}",
    response_model=EventResponse,
)
def get_event_endpoint(
    event: Event = Depends(get_event_or_404),
    db: Session = Depends(get_db),
):
    return build_event_response(db=db, event=event)


@router.put(
    "/{event_id}",
    response_model=EventResponse,
)
def update_event_endpoint(
    request: EventUpdateRequest,
    event: Event = Depends(get_event_or_404),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    require_owner(event, current_user, "You can only update your own events.")

    event = update_event(
        db=db,
        event=event,
        request=request,
    )

    return build_event_response(db=db, event=event)


@router.delete(
    "/{event_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_event_endpoint(
    background_tasks: BackgroundTasks,
    event: Event = Depends(get_event_or_404),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    require_owner(event, current_user, "You can only delete your own events.")

    image_url = event.image_url
    folder = event_image_folder(event.id)

    delete_event(db=db, event=event)

    background_tasks.add_task(delete_image, image_url, folder)


@router.post(
    "/{event_id}/image",
    response_model=EventImageResponse,
)
def upload_event_image(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    event: Event = Depends(get_event_or_404),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    require_owner(
        event,
        current_user,
        "You can only upload images for your own events.",
    )

    folder = event_image_folder(event.id)
    old_image_url = event.image_url

    new_image_url = store_image(file=file, folder=folder)

    event.image_url = new_image_url
    db.commit()

    background_tasks.add_task(delete_image, old_image_url, folder)

    return EventImageResponse(image_url=new_image_url)
