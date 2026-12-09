from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.db import Base, engine
from app.errors import ApiError
from app.routers import admin, allocation, approvals, auth, checks, events, foreman, notifications, occupancy, requests, rooms, sport

app = FastAPI(title="Shift Happens API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(ApiError)
def handle_api_error(request: Request, exc: ApiError) -> JSONResponse:
    """Новые эндпоинты (заявки/уведомления/admin) отвечают ошибкой как
    {"code": ..., "message": "..."} без обёртки "detail" — см. app/errors.py."""
    return JSONResponse(status_code=exc.status_code, content=exc.detail)


app.include_router(auth.router)
app.include_router(allocation.router)
app.include_router(approvals.router)
app.include_router(occupancy.router)
app.include_router(sport.router)
app.include_router(requests.router)
app.include_router(notifications.router)
app.include_router(admin.router)
app.include_router(checks.router)
app.include_router(rooms.router)
app.include_router(foreman.router)
app.include_router(events.router)


@app.on_event("startup")
def on_startup() -> None:
    Base.metadata.create_all(bind=engine)


@app.get("/health")
def health():
    return {"status": "ok"}
