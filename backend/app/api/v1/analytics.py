from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.db.session import get_db
from app.models import TestRun, User
from app.services.analytics_service import get_detailed_healing_analytics, get_overview_analytics

router = APIRouter(prefix="/analytics", tags=["Analytics"])


@router.get("/overview")
def analytics_overview(
    project_id: Optional[int] = Query(default=None),
    days: int = Query(default=30, ge=1, le=365),
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    return get_overview_analytics(db, project_id=project_id, days=days)


@router.get("/healing")
def analytics_healing(
    project_id: Optional[int] = Query(default=None),
    suite_id: Optional[int] = Query(default=None),
    status: Optional[str] = Query(default=None),
    days: int = Query(default=30, ge=1, le=365),
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    return get_detailed_healing_analytics(
        db, project_id=project_id, suite_id=suite_id, status=status, days=days
    )


@router.get("/executions")
def analytics_executions(
    project_id: Optional[int] = Query(default=None),
    days: int = Query(default=30, ge=1, le=365),
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    data = get_detailed_healing_analytics(db, project_id=project_id, days=days)
    runs = (
        db.query(TestRun)
        .filter(*( [TestRun.project_id == project_id] if project_id is not None else [] ))
        .order_by(TestRun.created_at.desc())
        .limit(20)
        .all()
    )
    return {
        "stability_trends": data["stability_trends"],
        "recent_durations": [
            {"run_code": r.run_code, "duration_ms": r.duration_ms, "status": r.status}
            for r in reversed(runs)
        ],
    }
