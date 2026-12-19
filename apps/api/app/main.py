from uuid import uuid4

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware

from app.config import settings
from app.logging_utils import configure_logging, request_id_var
from app.routes.actions import router as actions_router
from app.routes.bookings import router as bookings_router
from app.routes.chat import router as chat_router
from app.routes.dev import router as dev_router
from app.routes.profile import router as profile_router
from app.routes.trip_manage import router as trip_manage_router
from app.routes.trips import router as trips_router

configure_logging()
app = FastAPI(title="AI Travel Copilot API", version=settings.app_version)


@app.middleware("http")
async def attach_request_id(request: Request, call_next):
    req_id = request.headers.get("x-request-id") or str(uuid4())
    tok = request_id_var.set(req_id)
    try:
        response = await call_next(request)
        response.headers["X-Request-Id"] = req_id
        return response
    finally:
        request_id_var.reset(tok)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.web_origin],
    allow_credentials=False,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["*"],
)

app.include_router(trips_router)
app.include_router(trip_manage_router)
app.include_router(bookings_router)
app.include_router(chat_router)
app.include_router(actions_router)
app.include_router(dev_router)
app.include_router(profile_router)


@app.get("/health")
def health() -> dict[str, str]:
    """Return service health status and version."""
    return {"status": "ok", "version": settings.app_version}
