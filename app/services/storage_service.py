import logging
from typing import BinaryIO, Optional, Tuple
from urllib.parse import quote, unquote
from uuid import uuid4

import httpx

from app.core.config import (
    SUPABASE_EVENT_IMAGES_BUCKET,
    SUPABASE_SERVICE_ROLE_KEY,
    SUPABASE_URL,
)


logger = logging.getLogger(__name__)

MAX_IMAGE_BYTES = 5 * 1024 * 1024


class InvalidImageError(Exception):
    """The uploaded file is not an image we accept."""


class StorageNotConfiguredError(Exception):
    """Supabase settings are missing on the server."""


class StorageUploadError(Exception):
    """Supabase rejected the upload or could not be reached."""


def event_image_folder(event_id) -> str:
    return str(event_id)


def profile_image_folder(user_id) -> str:
    return f"profiles/{user_id}"


def _detect_image_type(contents: bytes) -> Optional[Tuple[str, str]]:
    # Trust the bytes, not the content type sent by the client.
    if contents.startswith(b"\xff\xd8\xff"):
        return "image/jpeg", "jpg"

    if contents.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png", "png"

    if contents[:4] == b"RIFF" and contents[8:12] == b"WEBP":
        return "image/webp", "webp"

    return None


def _headers() -> dict:
    return {
        "Authorization": f"Bearer {SUPABASE_SERVICE_ROLE_KEY}",
        "apikey": SUPABASE_SERVICE_ROLE_KEY,
    }


def _object_url(path: str, public: bool = False) -> str:
    base = SUPABASE_URL.rstrip("/")
    bucket = quote(SUPABASE_EVENT_IMAGES_BUCKET, safe="")
    visibility = "public/" if public else ""

    return (
        f"{base}/storage/v1/object/{visibility}"
        f"{bucket}/{quote(path, safe='/')}"
    )


def upload_image(file: BinaryIO, folder: str) -> str:
    """Upload an image into a folder and return its public URL."""
    contents = file.read(MAX_IMAGE_BYTES + 1)

    if not contents or len(contents) > MAX_IMAGE_BYTES:
        raise InvalidImageError(
            "Image must be non-empty and no larger than 5 MB."
        )

    image_type = _detect_image_type(contents)

    if image_type is None:
        raise InvalidImageError(
            "Only JPEG, PNG, and WebP images are allowed."
        )

    if not SUPABASE_URL or not SUPABASE_SERVICE_ROLE_KEY:
        raise StorageNotConfiguredError("Image storage is not configured.")

    content_type, extension = image_type
    path = f"{folder}/{uuid4().hex}.{extension}"

    try:
        response = httpx.post(
            _object_url(path),
            content=contents,
            headers={
                **_headers(),
                "Content-Type": content_type,
                "x-upsert": "false",
            },
            timeout=30.0,
        )
        response.raise_for_status()

    except httpx.HTTPStatusError as error:
        logger.error(
            "Supabase image upload failed: %s %s",
            error.response.status_code,
            error.response.text,
        )
        raise StorageUploadError("Could not upload the image.") from error

    except httpx.RequestError as error:
        logger.error("Supabase image upload failed: %s", error)
        raise StorageUploadError(
            "Could not connect to image storage."
        ) from error

    return _object_url(path, public=True)


def delete_image(image_url: Optional[str], folder: str) -> None:
    """Best-effort removal of an image we stored in the given folder.

    Image URLs can be set by clients, so anything outside the owner's folder
    is ignored. Otherwise a user could delete somebody else's image.
    """
    if not image_url or not SUPABASE_URL or not SUPABASE_SERVICE_ROLE_KEY:
        return

    prefix = _object_url(f"{folder}/", public=True)

    if not image_url.startswith(prefix):
        return

    filename = unquote(image_url[len(prefix):])

    if not filename or "/" in filename or "?" in filename or ".." in filename:
        return

    try:
        response = httpx.delete(
            _object_url(f"{folder}/{filename}"),
            headers=_headers(),
            timeout=15.0,
        )
        response.raise_for_status()
    except httpx.HTTPError as error:
        logger.warning("Could not delete stored image: %s", error)
