from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_roles
from app.db.session import get_db
from app.engine.execution_manager import ExecutionManager
from app.models import Project, Screenshot, TestCase, TestRun, TestRunResult, TestSuite, User
from app.schemas.schemas import ExecutionRequest, TestRunOut, TestRunResultOut

router = APIRouter(prefix="/executions", tags=["Executions"])


def _serialize_run(db: Session, run: TestRun, include_results: bool = False) -> TestRunOut:
    project = db.get(Project, run.project_id)
    suite = db.get(TestSuite, run.suite_id) if run.suite_id else None
    results_out: List[TestRunResultOut] = []

    if include_results:
        rows = (
            db.query(TestRunResult)
            .filter(TestRunResult.run_id == run.id)
            .order_by(TestRunResult.id.asc())
            .all()
        )
        for r in rows:
            tc = db.get(TestCase, r.test_case_id)
            shot = db.get(Screenshot, r.screenshot_id) if r.screenshot_id else None
            results_out.append(
                TestRunResultOut(
                    id=r.id,
                    run_id=r.run_id,
                    test_case_id=r.test_case_id,
                    test_case_name=tc.name if tc else None,
                    status=r.status,
                    duration_ms=r.duration_ms,
                    error_message=r.error_message,
                    failure_classification=r.failure_classification,
                    logs=r.logs,
                    screenshot_id=r.screenshot_id,
                    screenshot_url=f"/artifacts/{shot.file_path}" if shot else None,
                    started_at=r.started_at,
                    completed_at=r.completed_at,
                    created_at=r.created_at,
                )
            )

    return TestRunOut(
        id=run.id,
        run_code=run.run_code,
        project_id=run.project_id,
        project_name=project.name if project else None,
        suite_id=run.suite_id,
        suite_name=suite.name if suite else None,
        triggered_by_id=run.triggered_by_id,
        trigger_source=run.trigger_source,
        mode=run.mode,
        browser=run.browser,
        status=run.status,
        total_tests=run.total_tests,
        passed_tests=run.passed_tests,
        failed_tests=run.failed_tests,
        healed_tests=run.healed_tests,
        duration_ms=run.duration_ms,
        logs=run.logs,
        commit_sha=run.commit_sha,
        branch=run.branch,
        started_at=run.started_at,
        completed_at=run.completed_at,
        created_at=run.created_at,
        results=results_out,
    )


@router.get("", response_model=List[TestRunOut])
def list_executions(
    project_id: Optional[int] = Query(default=None),
    suite_id: Optional[int] = Query(default=None),
    status_filter: Optional[str] = Query(default=None, alias="status"),
    mode: Optional[str] = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    query = db.query(TestRun)
    if project_id is not None:
        query = query.filter(TestRun.project_id == project_id)
    if suite_id is not None:
        query = query.filter(TestRun.suite_id == suite_id)
    if status_filter:
        query = query.filter(TestRun.status == status_filter)
    if mode:
        query = query.filter(TestRun.mode == mode)
    runs = query.order_by(TestRun.created_at.desc()).limit(limit).all()
    return [_serialize_run(db, r, include_results=False) for r in runs]


@router.post("", response_model=TestRunOut, status_code=status.HTTP_202_ACCEPTED)
def create_execution(
    payload: ExecutionRequest,
    sync: bool = Query(default=False),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "qa_engineer", "developer")),
):
    project = db.get(Project, payload.project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found.")

    if payload.test_case_id is not None:
        tc = db.get(TestCase, payload.test_case_id)
        if not tc or tc.project_id != payload.project_id:
            raise HTTPException(status_code=404, detail="Test case not found in project.")
        cases = [tc] if tc.is_enabled else []
        suite_id = tc.suite_id
    elif payload.suite_id is not None:
        suite = db.get(TestSuite, payload.suite_id)
        if not suite or suite.project_id != payload.project_id:
            raise HTTPException(status_code=404, detail="Test suite not found in project.")
        cases = (
            db.query(TestCase)
            .filter(TestCase.suite_id == payload.suite_id, TestCase.is_enabled.is_(True))
            .order_by(TestCase.id.asc())
            .all()
        )
        suite_id = payload.suite_id
    else:
        cases = (
            db.query(TestCase)
            .filter(TestCase.project_id == payload.project_id, TestCase.is_enabled.is_(True))
            .order_by(TestCase.id.asc())
            .all()
        )
        suite_id = None

    if not cases:
        raise HTTPException(status_code=400, detail="No enabled test cases found to execute.")

    run_code = f"RUN-{datetime.now(timezone.utc).strftime('%Y%m%d-%H%M%S')}-{uuid.uuid4().hex[:4].upper()}"
    run = TestRun(
        run_code=run_code,
        project_id=payload.project_id,
        suite_id=suite_id,
        triggered_by_id=current_user.id,
        trigger_source=payload.trigger_source,
        mode=payload.mode,
        browser=payload.browser or project.browser_config,
        status="queued",
        total_tests=len(cases),
        commit_sha=payload.commit_sha,
        branch=payload.branch,
    )
    db.add(run)
    db.commit()
    db.refresh(run)

    case_ids = [c.id for c in cases]
    if sync:
        ExecutionManager.run_blocking(run.id, case_ids)
        db.refresh(run)
    else:
        ExecutionManager.start_run_async(run.id, case_ids)

    return _serialize_run(db, run, include_results=sync)


@router.get("/{run_id}", response_model=TestRunOut)
def get_execution(
    run_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    run = db.get(TestRun, run_id)
    if not run:
        raise HTTPException(status_code=404, detail="Test run not found.")
    return _serialize_run(db, run, include_results=True)


@router.get("/{run_id}/logs")
def get_execution_logs(
    run_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    run = db.get(TestRun, run_id)
    if not run:
        raise HTTPException(status_code=404, detail="Test run not found.")
    results = db.query(TestRunResult).filter(TestRunResult.run_id == run_id).all()
    return {
        "run_id": run.id,
        "run_code": run.run_code,
        "status": run.status,
        "logs": run.logs or "",
        "case_logs": [
            {"test_case_id": r.test_case_id, "status": r.status, "logs": r.logs or ""}
            for r in results
        ],
    }
