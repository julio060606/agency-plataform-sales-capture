from contextlib import asynccontextmanager
import httpx
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import Settings, get_settings
from app.db.database import init_db
from app.routers import api_v1, blueprints, leads


def create_app(
    settings_override: Settings | None = None,
    webhook_transport: httpx.AsyncBaseTransport | None = None,
) -> FastAPI:
    """Create and configure the FastAPI application for Modules 0 and 2."""
    active_settings = settings_override or get_settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        init_db(active_settings.DATABASE_URL)
        yield

    application = FastAPI(
        title="Agency Platform — API v1 y Módulos 0/2",
        version="1.0.0",
        lifespan=lifespan,
    )
    allowed_origins = active_settings.cors_origins_list
    application.add_middleware(
        CORSMiddleware,
        allow_origins=allowed_origins,
        allow_credentials="*" not in allowed_origins,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Content-Type", "Authorization", "X-Requested-With", "Accept"],
    )
    application.state.settings = active_settings
    application.state.webhook_transport = webhook_transport
    application.include_router(api_v1.router)
    application.include_router(leads.router)
    application.include_router(blueprints.router)
    return application


app = create_app()
