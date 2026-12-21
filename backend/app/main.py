import logging
import time
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, status
from fastapi.responses import JSONResponse

from app.api.routes.agent import router as agent_router
from app.api.routes.auth import router as auth_router
from app.api.routes.interactions import router as interactions_router
from app.core.config import settings
from app.core.logging import setup_logging

setup_logging(settings.LOG_LEVEL)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    """Log application startup and shutdown lifecycle events."""
    logger.info(
        "Starting %s (debug=%s, log_level=%s, api_prefix=%s)",
        settings.APP_NAME,
        settings.DEBUG,
        settings.LOG_LEVEL,
        settings.API_V1_PREFIX,
    )
    yield
    logger.info("Shutting down %s", settings.APP_NAME)


app = FastAPI(title=settings.APP_NAME, debug=settings.DEBUG, lifespan=lifespan)


@app.middleware("http")
async def log_requests(request: Request, call_next):
    """Log request method, path, status code, duration, and any unhandled exceptions."""
    start_time = time.perf_counter()
    try:
        response = await call_next(request)
    except Exception:
        duration_ms = (time.perf_counter() - start_time) * 1000
        logger.exception(
            "Unhandled exception during %s %s (%.2f ms)",
            request.method,
            request.url.path,
            duration_ms,
        )
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={"detail": "Internal server error."},
        )

    duration_ms = (time.perf_counter() - start_time) * 1000
    # Keep frequent health-check logs quiet unless DEBUG logging is enabled.
    log_fn = logger.debug if request.url.path == "/health" else logger.info
    log_fn(
        "%s %s -> %d (%.2f ms)",
        request.method,
        request.url.path,
        response.status_code,
        duration_ms,
    )
    return response


# Register versioned auth, REST, and AI agent routers.
app.include_router(auth_router, prefix=settings.API_V1_PREFIX)
app.include_router(interactions_router, prefix=settings.API_V1_PREFIX)
app.include_router(agent_router, prefix=settings.API_V1_PREFIX)


@app.get("/health", tags=["health"])
async def health_check() -> dict[str, str]:
    """Simple async liveness probe endpoint."""
    return {"status": "ok"}
