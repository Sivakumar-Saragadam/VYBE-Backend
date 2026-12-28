from datetime import datetime, timezone
from typing import Literal, Optional

from pydantic import BaseModel, Field, field_validator, model_validator

from app.core.text_filter import PublicText


class EventWriteRequest(BaseModel):
    title: PublicText = Field(min_length=1, max_length=200)
    description: Optional[PublicText] = None
    category: str = Field(min_length=1, max_length=50)
    image_url: Optional[str] = Field(default=None, max_length=500)

    start_time: datetime
    end_time: Optional[datetime] = None

    venue: Optional[PublicText] = Field(
        default=None,
        max_length=200,
    )

    city: Optional[PublicText] = Field(
        default=None,
        max_length=100,
    )

    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)

    @field_validator("start_time", "end_time")
    @classmethod
    def assume_utc(cls, value: Optional[datetime]) -> Optional[datetime]:
        # Clients should send an offset. Times without one are read as UTC.
        if value is not None and value.tzinfo is None:
            return value.replace(tzinfo=timezone.utc)

        return value

    @model_validator(mode="after")
    def end_after_start(self):
        if self.end_time is not None and self.end_time <= self.start_time:
            raise ValueError("End time must be after the start time.")

        return self


class EventCreateRequest(EventWriteRequest):
    pass


class EventUpdateRequest(EventWriteRequest):
    pass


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


class NearbyEventResponse(EventResponse):
    distance_meters: float


class EventFavoriteResponse(BaseModel):
    event_id: str
    is_favorited: bool


class EventImageResponse(BaseModel):
    image_url: str


# Also used when reporting a user.
ReportReason = Literal[
    "spam",
    "inappropriate",
    "harassment_or_hate",
    "violence",
    "scam",
    "other",
]


class EventReportRequest(BaseModel):
    reason: ReportReason
    details: Optional[str] = Field(default=None, max_length=1000)


class EventReportResponse(BaseModel):
    event_id: str
    message: str
