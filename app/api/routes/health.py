from __future__ import annotations

from fastapi import APIRouter, Depends, Response, status
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.session import get_db
from app.services.cache import cache

router = APIRouter(prefix="/health", tags=["health"])


@router.get("/live", summary="Liveness probe: the process is up")
def live() -> dict:
    return {"status": "ok", "version": settings.version}


@router.get("/ready", summary="Readiness probe: dependencies reachable")
def ready(response: Response, db: Session = Depends(get_db)) -> dict:
    checks = {}
    try:
        db.execute(text("select 1"))
        checks["database"] = "ok"
    except Exception:  # noqa: BLE001 - report any DB failure as not ready
        checks["database"] = "unavailable"

    # Cache is optional: report it, but don't fail readiness on it.
    checks["cache"] = "ok" if cache.ping() else ("disabled" if not cache.enabled else "unavailable")

    ok = checks["database"] == "ok"
    if not ok:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    return {"status": "ok" if ok else "degraded", "checks": checks}
