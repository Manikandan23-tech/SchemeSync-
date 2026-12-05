"""SchemeSync FastAPI application."""

import uvicorn
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import get_settings
from app.routers import (
    admin,
    admin_discovery,
    chat,
    health,
    notifications,
    opportunities,
    profiles,
    recommendations,
    tracking,
)

settings = get_settings()

app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    docs_url="/docs",
    redoc_url="/redoc",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(health.router)
app.include_router(opportunities.router)
app.include_router(profiles.router)
app.include_router(recommendations.router)
app.include_router(chat.router)
app.include_router(admin.router)
app.include_router(admin_discovery.router)
app.include_router(tracking.router)
app.include_router(notifications.router)


if __name__ == "__main__":
    uvicorn.run("app.main:app", host="0.0.0.0", port=8000, reload=True)