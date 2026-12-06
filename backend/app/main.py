"""FastAPI application entrypoint for TEAM_BSR CODE STUDIO."""

from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import router
from app.core.config import get_settings
from app.core.logging_config import setup_logging
from app.db.database import init_db


logger = setup_logging()
settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Initializing TEAM_BSR CODE STUDIO database and workspaces...")
    init_db()
    yield
    logger.info("Shutting down TEAM_BSR CODE STUDIO backend.")


app = FastAPI(
    title="TEAM_BSR CODE STUDIO API",
    description="AI-powered Coding Task Factory transforming repositories into validated benchmark tasks.",
    version=settings.app_version,
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(router)


@app.get("/", tags=["System"])
def root() -> dict:
    return {
        "name": settings.app_name,
        "version": settings.app_version,
        "docs": "/docs",
        "health": "/api/v1/health",
    }
