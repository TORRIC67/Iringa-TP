"""Iringa TP backend entry point.
Run from the backend/ folder:   uvicorn app.main:app --reload
Then open http://127.0.0.1:8000/docs
"""
import asyncio
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app import models  # noqa: F401  (registers all tables)
from app.core.config import settings
from app.db.base import Base
from app.db.migrate import ensure_columns, ensure_default_provider, ensure_super_admin
from app.db.session import SessionLocal, engine
from app.payments.service import reconcile_pending
from app.routers import admin, agent, auth, billing, brand, complaints, payments, providers_public, receipts, routes, sensors
from app.routers import announcements

log = logging.getLogger("smarttaka")


def _reconcile_once() -> None:
    with SessionLocal() as db:
        reconcile_pending(db)


async def _reconcile_loop() -> None:
    """Safety net for lost webhooks: re-check pending payments every 90 seconds."""
    while True:
        await asyncio.sleep(90)
        try:
            await asyncio.to_thread(_reconcile_once)
        except Exception:
            log.exception("Payment reconcile failed")


@asynccontextmanager
async def lifespan(_: FastAPI):
    # Development convenience: create tables if missing. For production use Alembic migrations.
    Base.metadata.create_all(engine)
    try:
        ensure_columns(engine)  # add any column a newer version needs to tables that already exist
        with SessionLocal() as db:
            ensure_default_provider(db)
            ensure_super_admin(db)
    except Exception:  # never stop the app from booting because of the migration
        log.exception("Startup migration failed")
    if settings.PAYMENT_PROVIDER == "mock":
        log.warning("PAYMENT_PROVIDER=mock: payments are FAKE. Development only, never in production.")
    use_reconcile = settings.PAYMENT_PROVIDER == "mock" or bool(settings.HARAKAPAY_API_KEY or settings.SNIPPE_API_KEY)
    task = asyncio.create_task(_reconcile_loop()) if use_reconcile else None
    yield
    if task:
        task.cancel()


app = FastAPI(title=settings.APP_NAME, lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_origin_regex=settings.CORS_ORIGIN_REGEX or None,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(providers_public.router)
app.include_router(admin.router)
app.include_router(agent.router)
app.include_router(payments.router)
app.include_router(receipts.router)
app.include_router(brand.router)
app.include_router(announcements.router)
app.include_router(complaints.router)
app.include_router(billing.router)
app.include_router(billing.cron_router)
app.include_router(sensors.router)
app.include_router(routes.admin_router)
app.include_router(routes.driver_router)


@app.get("/")
def root():
    return {"app": settings.APP_NAME, "status": "ok", "health": "/health", "docs": "/docs"}


@app.get("/health")
def health():
    return {"status": "ok"}


@app.exception_handler(Exception)
async def unhandled_error_handler(request: Request, exc: Exception):
    """Last safety net: the full stack goes to the server log for developers, while the
    client only ever sees a plain 500 (the frontend turns it into a friendly coded message)."""
    log.exception("Unhandled error on %s %s", request.method, request.url.path)
    return JSONResponse(status_code=500, content={"detail": "Internal server error"})
