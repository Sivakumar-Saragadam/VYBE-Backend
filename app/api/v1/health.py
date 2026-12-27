from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.db.session import get_db


router = APIRouter()


# Uptime monitors send HEAD requests, which FastAPI does not add for GET routes.
@router.get("/health")
@router.head("/health", include_in_schema=False)
async def health_check():
    return {
        "status": "ok",
        "service": "vybe-api",
    }


@router.get("/health/db")
@router.head("/health/db", include_in_schema=False)
async def database_health_check(
    db: Session = Depends(get_db),
):
    result = db.execute(text("SELECT 1"))
    
    return {
        "status": "ok",
        "database": "connected",
        "result": result.scalar(),
    }
