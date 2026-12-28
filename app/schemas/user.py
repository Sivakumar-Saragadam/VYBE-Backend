from datetime import date
from typing import Optional

from pydantic import BaseModel, Field

from app.core.text_filter import PublicText
from app.schemas.event import ReportReason


class UserProfileResponse(BaseModel):
    id: str
    email: str
    full_name: str
    username: str
    bio: Optional[str] = None
    profile_image_url: Optional[str] = None
    date_of_birth: Optional[date] = None
    city: Optional[str] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None


class UserProfileUpdateRequest(BaseModel):
    """Optional fields that are left out of the request keep their value."""

    full_name: PublicText = Field(min_length=2, max_length=200)
    username: PublicText = Field(min_length=3, max_length=50)
    bio: Optional[PublicText] = None
    profile_image_url: Optional[str] = Field(default=None, max_length=500)
    date_of_birth: Optional[date] = None
    city: Optional[PublicText] = Field(default=None, max_length=100)
    latitude: Optional[float] = Field(default=None, ge=-90, le=90)
    longitude: Optional[float] = Field(default=None, ge=-180, le=180)


class DeleteAccountRequest(BaseModel):
    password: str = Field(min_length=1, max_length=128)


class BlockedUserResponse(BaseModel):
    id: str
    username: str
    full_name: str
    profile_image_url: Optional[str] = None


class BlockResponse(BaseModel):
    user_id: str
    is_blocked: bool


class UserReportRequest(BaseModel):
    reason: ReportReason
    details: Optional[str] = Field(default=None, max_length=1000)


class UserReportResponse(BaseModel):
    user_id: str
    message: str
