from fastapi import APIRouter, HTTPException
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from backend.app.core.config import settings
from backend.app.students.database import get_engine

router = APIRouter(tags=["health"])


@router.get("/health")
async def health():
    # Liveness only: confirms that the API process is running.
    return {"status": "ok", "service": "deniska-learning-agent", "version": "0.1.0"}


@router.get("/health/ready")
async def readiness():
    # Readiness: confirms that this Render instance can reach its configured DB.
    if settings.database_url is None:
        raise HTTPException(status_code=503, detail="database_not_configured")
    try:
        with get_engine().connect() as connection:
            connection.execute(text("SELECT 1"))
    except SQLAlchemyError:
        raise HTTPException(status_code=503, detail="database_unavailable") from None
    return {"status": "ready", "database": "connected"}
