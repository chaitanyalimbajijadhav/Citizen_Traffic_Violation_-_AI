import logging

from fastapi import APIRouter, Depends, HTTPException, status
import redis
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.database import get_db

logger = logging.getLogger(__name__)
router = APIRouter()


@router.get("/health")
def health(db: Session = Depends(get_db)):
    try:
        db.execute(text("SELECT 1"))
    except SQLAlchemyError as error:
        logger.warning("Database health check failed", exc_info=error)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database unavailable",
        ) from None

    redis_status = "not_configured"
    if settings.redis_url:
        try:
            redis.Redis.from_url(settings.redis_url).ping()
            redis_status = "connected"
        except (redis.RedisError, OSError, ValueError):
            redis_status = "unavailable"
    return {"status": "healthy", "database": "connected", "redis": redis_status}
