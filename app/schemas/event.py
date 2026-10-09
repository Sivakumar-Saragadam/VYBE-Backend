from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field


class EventCreateRequest(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    description: Optional[str] = None
    category: str = Field(min_length=1, max_length=50)
    image_url: Optional[str] = None

    start_time: datetime
    end_time: Optional[datetime] = None

    venue: Optional[str] = Field(
        default=None,
        max_length=200,
    )

    city: Optional[str] = Field(
        default=None,
        max_length=100,
    )

    latitude: float
    longitude: float


class EventResponse(BaseModel):
    id: str
    title: str
    description: Optional[str]
    category: str
    image_url: Optional[str]

    start_time: datetime
    end_time: Optional[datetime]

    venue: Optional[str]
    city: Optional[str]

    latitude: float
    longitude: float

    created_by: str


class EventUpdateRequest(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    description: Optional[str] = None
    category: str = Field(min_length=1, max_length=50)
    image_url: Optional[str] = None

    start_time: datetime
    end_time: Optional[datetime] = None

    venue: Optional[str] = Field(
        default=None,
        max_length=200,
    )

    city: Optional[str] = Field(
        default=None,
        max_length=100,
    )

    latitude: float
    longitude: float


class NearbyEventResponse(EventResponse):
    distance_meters: float


class EventFavoriteResponse(BaseModel):
    event_id: str
    is_favorited: bool