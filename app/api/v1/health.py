from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.db.session import get_db


router = APIRouter()


@router.get("/health")
async def health_check():
    return {
        "status": "ok",
        "service": "vybe-api",
    }


@router.get("/health/db")
async def database_health_check(
    db: Session = Depends(get_db),
):
    result = db.execute(text("SELECT 1"))
    
    return {
        "status": "ok",
        "database": "connected",
        "result": result.scalar(),
    }