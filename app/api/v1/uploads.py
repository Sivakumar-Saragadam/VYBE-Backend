from fastapi import HTTPException, UploadFile, status

from app.services.storage_service import (
    InvalidImageError,
    StorageNotConfiguredError,
    StorageUploadError,
    upload_image,
)


def store_image(file: UploadFile, folder: str) -> str:
    """Upload an image, turning storage errors into HTTP responses."""
    try:
        return upload_image(file=file.file, folder=folder)

    except InvalidImageError as error:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(error),
        )

    except StorageNotConfiguredError as error:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(error),
        )

    except StorageUploadError as error:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=str(error),
        )
