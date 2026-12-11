from contextlib import asynccontextmanager
import httpx
from fastapi import FastAPI

from app.config import Settings, get_settings, sqlite_path_from_url
from app.db.database import init_db
from app.routers import blueprints, leads


def create_app(
    settings_override: Settings | None = None,
    webhook_transport: httpx.AsyncBaseTransport | None = None,
) -> FastAPI:
    """Create and configure the FastAPI application for Module 0 + Module 2."""
    active_settings = settings_override or get_settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        init_db(sqlite_path_from_url(active_settings.DATABASE_URL))
        yield

    application = FastAPI(
        title="Agency Platform — Módulos 0 y 2",
        version="0.2.0",
        lifespan=lifespan,
    )
    application.state.settings = active_settings
    application.state.webhook_transport = webhook_transport
    application.include_router(leads.router)
    application.include_router(blueprints.router)
    return application


app = create_app()
