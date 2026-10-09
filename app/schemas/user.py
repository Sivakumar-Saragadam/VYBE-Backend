from datetime import date
from typing import Optional

from pydantic import BaseModel, Field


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

from typing import Optional

class UserProfileUpdateRequest(BaseModel):
    full_name: str = Field(min_length=2, max_length=200)
    username: str = Field(min_length=3, max_length=50)
    bio: Optional[str] = None
    profile_image_url: Optional[str] = None
    date_of_birth: Optional[date] = None
    city: Optional[str] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None