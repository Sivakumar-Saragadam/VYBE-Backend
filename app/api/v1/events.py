from typing import List

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user
from app.db.session import get_db
from app.models.event import Event
from app.models.user import User
from app.schemas.event import EventCreateRequest, EventFavoriteResponse, EventResponse, EventUpdateRequest, NearbyEventResponse
from app.services.event_favorites import get_user_event_favorites, remove_event_favorite, add_event_favorite, is_event_favorited
from app.services.event_service import (
    create_event,
    get_event_by_id,
    get_event_coordinates,
    get_events,
    update_event,
    delete_event,
    get_nearby_events_with_distance,
)

from geoalchemy2.elements import WKTElement
from geoalchemy2.functions import ST_Distance
from sqlalchemy import select
from fastapi import Query
from app.services.event_service import get_events_in_viewport
import os
from uuid import uuid4
from urllib.parse import quote

import httpx
from fastapi import File, UploadFile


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
    "/favorites",
    response_model=list[EventResponse],
)
def get_favorite_events_endpoint(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    events = get_user_event_favorites(
        db=db,
        user_id=current_user.id,
    )

    response = []

    for event in events:
        latitude, longitude = get_event_coordinates(
            db=db,
            event=event,
        )

        response.append(
            EventResponse(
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
        )

    return response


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
    db: Session = Depends(get_db),
):
    if min_lat >= max_lat:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="min_lat must be less than max_lat.",
        )

    if min_lon >= max_lon:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="min_lon must be less than max_lon.",
        )

    results = get_events_in_viewport(
        db=db,
        min_lat=min_lat,
        min_lon=min_lon,
        max_lat=max_lat,
        max_lon=max_lon,
        limit=limit,
    )

    return [
        EventResponse(
            id=str(event.id),
            title=event.title,
            description=event.description,
            category=event.category,
            image_url=event.image_url,
            start_time=event.start_time,
            end_time=event.end_time,
            venue=event.venue,
            city=event.city,
            latitude=float(latitude),
            longitude=float(longitude),
            created_by=str(event.created_by),
        )
        for event, latitude, longitude in results
    ]




@router.post(
    "/{event_id}/favorite",
    response_model=EventFavoriteResponse,
)
def favorite_event_endpoint(
    event_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        event = get_event_by_id(
            db=db,
            event_id=event_id,
        )

        add_event_favorite(
            db=db,
            user_id=current_user.id,
            event_id=event.id,
        )

        return EventFavoriteResponse(
            event_id=str(event.id),
            is_favorited=True,
        )

    except ValueError as error:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(error),
        )


@router.delete(
    "/{event_id}/favorite",
    response_model=EventFavoriteResponse,
)
def unfavorite_event_endpoint(
    event_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        event = get_event_by_id(
            db=db,
            event_id=event_id,
        )

        remove_event_favorite(
            db=db,
            user_id=current_user.id,
            event_id=event.id,
        )

        return EventFavoriteResponse(
            event_id=str(event.id),
            is_favorited=False,
        )

    except ValueError as error:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(error),
        )


@router.get(
    "/{event_id}/favorite",
    response_model=EventFavoriteResponse,
)
def get_event_favorite_endpoint(
    event_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        event = get_event_by_id(
            db=db,
            event_id=event_id,
        )

        is_favorited = is_event_favorited(
            db=db,
            user_id=current_user.id,
            event_id=event.id,
        )

        return EventFavoriteResponse(
            event_id=str(event.id),
            is_favorited=is_favorited,
        )
    
    except ValueError as error:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(error),
        )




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



@router.post("/{event_id}/image")
async def upload_event_image(
    event_id: str,
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    # Validate the image type.
    allowed_types = {
        "image/jpeg": "jpg",
        "image/png": "png",
        "image/webp": "webp",
    }

    if file.content_type not in allowed_types:
        raise HTTPException(
            status_code=400,
            detail="Only JPEG, PNG, and WebP images are allowed.",
        )

    # Enforce a 5 MB maximum.
    contents = await file.read(5 * 1024 * 1024 + 1)

    if not contents or len(contents) > 5 * 1024 * 1024:
        raise HTTPException(
            status_code=400,
            detail="Image must be non-empty and no larger than 5 MB.",
        )

    # Verify that the event exists and belongs to this user.
    try:
        event = get_event_by_id(db=db, event_id=event_id)
    except ValueError:
        raise HTTPException(
            status_code=404,
            detail="Event not found.",
        )

    if str(event.created_by) != str(current_user.id):
        raise HTTPException(
            status_code=403,
            detail="You can only upload images for your own events.",
        )

    # Read credentials from the server environment.
    supabase_url = os.getenv("SUPABASE_URL")
    supabase_key = os.getenv("SUPABASE_SERVICE_ROLE_KEY")
    bucket = os.getenv(
        "SUPABASE_EVENT_IMAGES_BUCKET",
        "event-images",
    )

    if not supabase_url or not supabase_key:
        raise HTTPException(
            status_code=500,
            detail="Image storage is not configured.",
        )

    # Use a unique path to avoid filename collisions.
    extension = allowed_types[file.content_type]
    object_path = f"{event.id}/{uuid4().hex}.{extension}"

    encoded_path = quote(object_path, safe="/")
    encoded_bucket = quote(bucket, safe="")

    upload_url = (
        f"{supabase_url.rstrip('/')}"
        f"/storage/v1/object/{encoded_bucket}/{encoded_path}"
    )

    headers = {
        "Authorization": f"Bearer {supabase_key}",
        "apikey": supabase_key,
        "Content-Type": file.content_type,
        "x-upsert": "false",
    }

    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.post(
                upload_url,
                content=contents,
                headers=headers,
            )
            response.raise_for_status()

    except httpx.HTTPStatusError as exc:
        # Log the response on the server, not the secret key.
        print(
            "Supabase image upload failed:",
            exc.response.status_code,
            exc.response.text,
        )
        raise HTTPException(
            status_code=502,
            detail="Could not upload the event image.",
        ) from exc

    except httpx.RequestError as exc:
        raise HTTPException(
            status_code=502,
            detail="Could not connect to image storage.",
        ) from exc

    # Save the public image URL to the existing event record.
    public_url = (
        f"{supabase_url.rstrip('/')}"
        f"/storage/v1/object/public/{encoded_bucket}/{encoded_path}"
    )

    try:
        event.image_url = public_url
        db.commit()
        db.refresh(event)
    except Exception:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Image uploaded, but the event could not be updated.",
        )

    return {"image_url": public_url}




