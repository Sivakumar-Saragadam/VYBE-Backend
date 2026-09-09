from datetime import date
from typing import Optional

from pydantic import BaseModel


class UserProfileResponse(BaseModel):
    id: str
    email: str
    is_verified: bool

    first_name: str
    last_name: Optional[str] = None
    username: str
    bio: Optional[str] = None
    profile_image_url: Optional[str] = None
    date_of_birth: Optional[date] = None
    city: Optional[str] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None

class UserProfileUpdateRequest(BaseModel):
    first_name: str
    last_name: Optional[str] = None
    username: str
    bio: Optional[str] = None
    profile_image_url: Optional[str] = None
    date_of_birth: Optional[date] = None
    city: Optional[str] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None