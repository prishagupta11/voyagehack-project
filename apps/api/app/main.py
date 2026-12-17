from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import settings
from app.routes.trips import router as trips_router

app = FastAPI(title="AI Travel Copilot API", version=settings.app_version)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.web_origin],
    allow_credentials=False,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["*"],
)

app.include_router(trips_router)


@app.get("/health")
def health() -> dict[str, str]:
    """Return service health status and version."""
    return {"status": "ok", "version": settings.app_version}
