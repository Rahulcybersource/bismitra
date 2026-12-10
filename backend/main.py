"""
BIS Mitra - FastAPI Application Entry Point
"""
import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
import structlog

from backend.config import settings
from backend.api import chat, compliance, labs, health, manas, voice
from backend.observability.logging import setup_logging
from backend.structured_db.database import init_db, close_db


# Setup structured logging
setup_logging()
logger = structlog.get_logger()


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan manager."""
    logger.info("Starting BIS Mitra API", version="1.0.0")

    # Initialize database
    await init_db()
    logger.info("Database initialized")

    # Initialize Qdrant collections (if needed)
    # This will be done in the ingestion script

    yield

    # Cleanup
    await close_db()
    logger.info("Application shutdown complete")


def create_app() -> FastAPI:
    """Create and configure FastAPI application."""
    app = FastAPI(
        title="BIS Mitra API",
        description="AI-Powered Intelligent Assistant for Indian Standards and BIS Services",
        version="1.0.0",
        docs_url="/docs" if settings.is_development else None,
        redoc_url="/redoc" if settings.is_development else None,
        lifespan=lifespan,
    )

    # CORS middleware - use ALLOWED_ORIGINS from env
    allowed_origins = settings.allowed_origins_list if hasattr(settings, 'allowed_origins_list') else [settings.frontend_url, "http://localhost:3000"]
    app.add_middleware(
        CORSMiddleware,
        allow_origins=allowed_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # Request logging middleware
    @app.middleware("http")
    async def log_requests(request: Request, call_next):
        import time
        start_time = time.time()

        response = await call_next(request)

        process_time = time.time() - start_time
        logger.info(
            "HTTP request",
            method=request.method,
            url=str(request.url),
            status_code=response.status_code,
            duration_ms=round(process_time * 1000, 2),
        )
        return response

    # Exception handler
    @app.exception_handler(Exception)
    async def global_exception_handler(request: Request, exc: Exception):
        logger.error("Unhandled exception", exc_info=exc, path=request.url.path)
        return JSONResponse(
            status_code=500,
            content={"detail": "Internal server error", "error": str(exc) if settings.is_development else "Internal server error"},
        )

    # Include routers
    app.include_router(health.router, prefix="/api", tags=["Health"])
    app.include_router(chat.router, prefix="/api", tags=["Chat"])
    app.include_router(compliance.router, prefix="/api", tags=["Compliance"])
    app.include_router(labs.router, prefix="/api", tags=["Labs"])
    app.include_router(manas.router, prefix="/api", tags=["MANAS"])
    app.include_router(voice.router, prefix="/api", tags=["Voice"])

    return app


app = create_app()


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "backend.main:app",
        host=settings.api_host,
        port=settings.api_port,
        reload=settings.is_development,
    )