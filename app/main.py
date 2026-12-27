from fastapi import FastAPI

from app.api.v1.health import router as health_router
from app.api.v1.auth import router as auth_router
from app.api.v1.users import router as users_router
from app.api.v1.events import router as events_router


app = FastAPI(
    title="VYBE API",
    description="Backend API for VYBE",
    version="1.0.0",
)


app.include_router(
    health_router,
    prefix="/api/v1",
)
app.include_router(
    auth_router,
    prefix="/api/v1",
)

app.include_router(
    users_router,
    prefix="/api/v1",
)

app.include_router(
    events_router,
    prefix="/api/v1",
)
