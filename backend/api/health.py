"""
BIS Mitra - Health Check API
"""
from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from backend.config import settings
from backend.structured_db.database import async_session_maker
from backend.observability.logging import get_logger

router = APIRouter()
logger = get_logger(__name__)


async def check_postgres() -> bool:
    """Check PostgreSQL connectivity."""
    try:
        async with async_session_maker() as session:
            await session.execute(text("SELECT 1"))
        return True
    except Exception as e:
        logger.error("PostgreSQL health check failed", error=str(e))
        return False


async def check_qdrant() -> bool:
    """Check Qdrant connectivity."""
    try:
        from qdrant_client import QdrantClient
        client = QdrantClient(url=settings.qdrant_url)
        client.get_collections()
        return True
    except Exception as e:
        logger.error("Qdrant health check failed", error=str(e))
        return False


async def check_redis() -> bool:
    """Check Redis connectivity."""
    try:
        import redis.asyncio as redis
        client = redis.from_url(settings.redis_url)
        await client.ping()
        await client.close()
        return True
    except Exception as e:
        logger.error("Redis health check failed", error=str(e))
        return False


@router.get("/health")
async def health_check():
    """Health check endpoint."""
    postgres_ok = await check_postgres()
    qdrant_ok = await check_qdrant()
    redis_ok = await check_redis()

    all_healthy = postgres_ok and qdrant_ok and redis_ok

    return {
        "status": "healthy" if all_healthy else "degraded",
        "version": "1.0.0",
        "services": {
            "postgres": "connected" if postgres_ok else "disconnected",
            "qdrant": "connected" if qdrant_ok else "disconnected",
            "redis": "connected" if redis_ok else "disconnected",
        },
        "checks": {
            "postgres": postgres_ok,
            "qdrant": qdrant_ok,
            "redis": redis_ok,
        },
    }


@router.get("/health/ready")
async def readiness_check():
    """Kubernetes readiness probe."""
    postgres_ok = await check_postgres()
    qdrant_ok = await check_qdrant()

    if postgres_ok and qdrant_ok:
        return {"status": "ready"}

    from fastapi import HTTPException
    raise HTTPException(status_code=503, detail="Service not ready")


@router.get("/health/live")
async def liveness_check():
    """Kubernetes liveness probe."""
    return {"status": "alive"}