"""FastAPI application entry point.

Uses an application-factory (``create_app``) rather than a bare module-level
app so tests can build a fresh, isolated instance.

Run locally from the ``backend/`` directory::

    uvicorn app.main:app --reload
"""

import time
import uuid

from fastapi import Depends, FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from app.api.v1.router import api_router
from app.core.config import settings
from app.core.logging import logger
from app.db.session import check_database_ready, get_db


def create_app() -> FastAPI:
    """Build and configure the FastAPI application."""
    app = FastAPI(
        title=settings.app_name,
        version="1.0.0",
        description=(
            "Seller-centric multi-platform e-commerce profitability "
            "comparison system."
        ),
    )

    # Allow configured frontend origin(s) to call the API from the browser.
    # Token is sent in the Authorization header (not a cookie), so credentials
    # are not required. Origins are configurable via CORS_ORIGINS.
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins_list,
        allow_credentials=False,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type", "Accept"],
    )

    @app.middleware("http")
    async def request_logging_middleware(request: Request, call_next):
        request_id = request.headers.get("X-Request-ID") or uuid.uuid4().hex[:12]
        start = time.perf_counter()
        response = await call_next(request)
        elapsed_ms = (time.perf_counter() - start) * 1000
        response.headers["X-Request-ID"] = request_id
        logger.info(
            "request_id=%s method=%s path=%s status=%s duration_ms=%.1f",
            request_id,
            request.method,
            request.url.path,
            response.status_code,
            elapsed_ms,
        )
        return response

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(request: Request, exc: Exception):
        logger.exception(
            "Unhandled error on %s %s", request.method, request.url.path, exc_info=exc
        )
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={"detail": "Internal server error"},
        )

    @app.get("/health", tags=["system"])
    def health() -> dict[str, str]:
        """Liveness probe — confirms the app booted and config loaded."""
        return {"status": "ok", "environment": settings.environment}

    @app.get("/health/ready", tags=["system"])
    def readiness(db: Session = Depends(get_db)):
        """Readiness probe — verifies live database connectivity."""
        try:
            check_database_ready(db)
            return {
                "status": "ready",
                "environment": settings.environment,
                "database": "ok",
            }
        except Exception as exc:
            logger.error("Readiness check failed: %s", exc)
            return JSONResponse(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                content={
                    "status": "unavailable",
                    "environment": settings.environment,
                    "database": "error",
                },
            )

    app.include_router(api_router)
    return app


app = create_app()
