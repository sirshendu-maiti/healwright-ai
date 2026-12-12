from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy.orm import Session

from app.api.deps import get_client_ip, get_current_user, require_roles
from app.db.session import get_db
from app.engine.execution_manager import ExecutionManager
from app.models import Application, Project, TestCase, TestRun, TestSuite, User
from app.schemas.schemas import TestRunOut, TestSuiteCreate, TestSuiteOut, TestSuiteUpdate
from app.services.audit_service import record_audit_log

router = APIRouter(prefix="/test-suites", tags=["Test Suites"])


def _generate_run_code() -> str:
    return f"RUN-{datetime.now(timezone.utc).strftime('%Y%m%d-%H%M%S')}-{uuid.uuid4().hex[:4].upper()}"


@router.get("", response_model=List[TestSuiteOut])
def list_test_suites(
    project_id: Optional[int] = Query(default=None),
    search: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    query = db.query(TestSuite)
    if project_id is not None:
        query = query.filter(TestSuite.project_id == project_id)
    if search:
        like = f"%{search.strip()}%"
        query = query.filter((TestSuite.name.ilike(like)) | (TestSuite.description.ilike(like)))
    return query.order_by(TestSuite.updated_at.desc()).all()


@router.post("", response_model=TestSuiteOut, status_code=status.HTTP_201_CREATED)
def create_test_suite(
    payload: TestSuiteCreate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "qa_engineer", "developer")),
):
    if not db.get(Project, payload.project_id):
        raise HTTPException(status_code=404, detail="Project not found.")
    if payload.application_id is not None and not db.get(Application, payload.application_id):
        raise HTTPException(status_code=404, detail="Application not found.")

    suite = TestSuite(
        project_id=payload.project_id,
        application_id=payload.application_id,
        name=payload.name.strip(),
        description=payload.description,
        tags=payload.tags,
        is_active=payload.is_active,
    )
    db.add(suite)
    db.commit()
    db.refresh(suite)
    record_audit_log(
        db=db,
        action="test_suite.create",
        resource_type="test_suite",
        resource_id=suite.id,
        user_id=current_user.id,
        details={"name": suite.name},
        ip_address=get_client_ip(request),
    )
    return suite


@router.get("/{suite_id}", response_model=TestSuiteOut)
def get_test_suite(
    suite_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    suite = db.get(TestSuite, suite_id)
    if not suite:
        raise HTTPException(status_code=404, detail="Test suite not found.")
    return suite


@router.put("/{suite_id}", response_model=TestSuiteOut)
def update_test_suite(
    suite_id: int,
    payload: TestSuiteUpdate,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("admin", "qa_engineer", "developer")),
):
    suite = db.get(TestSuite, suite_id)
    if not suite:
        raise HTTPException(status_code=404, detail="Test suite not found.")
    if payload.application_id is not None:
        suite.application_id = payload.application_id
    if payload.name is not None:
        suite.name = payload.name.strip()
    if payload.description is not None:
        suite.description = payload.description
    if payload.tags is not None:
        suite.tags = payload.tags
    if payload.is_active is not None:
        suite.is_active = payload.is_active
    db.commit()
    db.refresh(suite)
    return suite


@router.delete("/{suite_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_test_suite(
    suite_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("admin", "qa_engineer")),
):
    suite = db.get(TestSuite, suite_id)
    if not suite:
        raise HTTPException(status_code=404, detail="Test suite not found.")
    db.delete(suite)
    db.commit()
    return None


@router.post("/{suite_id}/execute", response_model=TestRunOut, status_code=status.HTTP_202_ACCEPTED)
def execute_test_suite(
    suite_id: int,
    mode: str = Query(default="healing", pattern="^(baseline|healing)$"),
    browser: Optional[str] = Query(default=None, pattern="^(chromium|firefox|webkit)$"),
    sync: bool = Query(default=False),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "qa_engineer", "developer")),
):
    suite = db.get(TestSuite, suite_id)
    if not suite:
        raise HTTPException(status_code=404, detail="Test suite not found.")

    enabled_cases = (
        db.query(TestCase)
        .filter(TestCase.suite_id == suite_id, TestCase.is_enabled.is_(True))
        .order_by(TestCase.id.asc())
        .all()
    )
    if not enabled_cases:
        raise HTTPException(status_code=400, detail="Test suite has no enabled test cases.")

    project = db.get(Project, suite.project_id)
    run = TestRun(
        run_code=_generate_run_code(),
        project_id=suite.project_id,
        suite_id=suite.id,
        triggered_by_id=current_user.id,
        trigger_source="manual",
        mode=mode,
        browser=browser or (project.browser_config if project else "chromium"),
        status="queued",
        total_tests=len(enabled_cases),
    )
    db.add(run)
    db.commit()
    db.refresh(run)

    case_ids = [c.id for c in enabled_cases]
    if sync:
        ExecutionManager.run_blocking(run.id, case_ids)
        db.refresh(run)
    else:
        ExecutionManager.start_run_async(run.id, case_ids)

    return run
