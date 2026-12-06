"""FastAPI application entrypoint for TEAM_BSR CODE STUDIO."""

from contextlib import asynccontextmanager
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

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
    allow_origin_regex=settings.cors_origin_regex or None,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    logger.exception("Unhandled error on %s %s", request.method, request.url.path)
    detail = "Internal server error." if settings.app_env == "production" else f"Internal server error: {str(exc)[:180]}"
    return JSONResponse(status_code=500, content={"detail": detail})


app.include_router(router)


@app.get("/", tags=["System"])
def root() -> dict:
    return {
        "name": settings.app_name,
        "version": settings.app_version,
        "docs": "/docs",
        "health": "/api/v1/health",
    }
