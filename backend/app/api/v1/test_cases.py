from __future__ import annotations

import re
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import List, Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Request, UploadFile, status
from sqlalchemy.orm import Session

from app.api.deps import get_client_ip, get_current_user, require_roles
from app.core.config import SCRIPTS_DIR
from app.core.script_validator import ScriptValidationError, validate_playwright_script
from app.db.session import get_db
from app.engine.execution_manager import ExecutionManager
from app.models import Project, TestCase, TestRun, TestSuite, User
from app.schemas.schemas import TestCaseCreate, TestCaseOut, TestCaseUpdate, TestRunOut
from app.services.audit_service import record_audit_log

router = APIRouter(prefix="/test-cases", tags=["Test Cases"])


def _safe_script_filename(project_id: int, name: str) -> Path:
    slug = re.sub(r"[^a-zA-Z0-9_-]+", "_", name.strip().lower()).strip("_") or "test"
    SCRIPTS_DIR.mkdir(parents=True, exist_ok=True)
    return SCRIPTS_DIR / f"p{project_id}_{slug}_{uuid.uuid4().hex[:6]}.py"


@router.get("", response_model=List[TestCaseOut])
def list_test_cases(
    project_id: Optional[int] = Query(default=None),
    suite_id: Optional[int] = Query(default=None),
    search: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    query = db.query(TestCase)
    if project_id is not None:
        query = query.filter(TestCase.project_id == project_id)
    if suite_id is not None:
        query = query.filter(TestCase.suite_id == suite_id)
    if search:
        like = f"%{search.strip()}%"
        query = query.filter((TestCase.name.ilike(like)) | (TestCase.description.ilike(like)))
    return query.order_by(TestCase.id.asc()).all()


@router.post("", response_model=TestCaseOut, status_code=status.HTTP_201_CREATED)
def create_test_case(
    payload: TestCaseCreate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "qa_engineer", "developer")),
):
    if not db.get(Project, payload.project_id):
        raise HTTPException(status_code=404, detail="Project not found.")
    suite = db.get(TestSuite, payload.suite_id)
    if not suite or suite.project_id != payload.project_id:
        raise HTTPException(status_code=404, detail="Test suite not found in project.")

    try:
        validate_playwright_script(payload.script_content)
    except ScriptValidationError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    file_path = _safe_script_filename(payload.project_id, payload.name)
    file_path.write_text(payload.script_content, encoding="utf-8")

    tc = TestCase(
        project_id=payload.project_id,
        suite_id=payload.suite_id,
        name=payload.name.strip(),
        description=payload.description,
        script_path=payload.script_path or f"scripts/{file_path.name}",
        script_content=payload.script_content,
        expected_result=payload.expected_result,
        is_enabled=payload.is_enabled,
        timeout_seconds=payload.timeout_seconds,
    )
    db.add(tc)
    db.commit()
    db.refresh(tc)

    record_audit_log(
        db=db,
        action="test_case.create",
        resource_type="test_case",
        resource_id=tc.id,
        user_id=current_user.id,
        details={"name": tc.name, "suite_id": tc.suite_id},
        ip_address=get_client_ip(request),
    )
    return tc


@router.post("/upload", response_model=TestCaseOut, status_code=status.HTTP_201_CREATED)
async def upload_test_case_script(
    project_id: int = Form(...),
    suite_id: int = Form(...),
    name: str = Form(...),
    description: Optional[str] = Form(default=None),
    expected_result: Optional[str] = Form(default=None),
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "qa_engineer", "developer")),
):
    if not file.filename or not file.filename.endswith(".py"):
        raise HTTPException(status_code=400, detail="Only .py Playwright test scripts are accepted.")

    raw = await file.read()
    if len(raw) > 100_000:
        raise HTTPException(status_code=400, detail="Uploaded script exceeds 100 KB limit.")

    try:
        content = raw.decode("utf-8")
        validate_playwright_script(content)
    except UnicodeDecodeError:
        raise HTTPException(status_code=400, detail="Uploaded file must be UTF-8 encoded Python.")
    except ScriptValidationError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    file_path = _safe_script_filename(project_id, name)
    file_path.write_text(content, encoding="utf-8")

    tc = TestCase(
        project_id=project_id,
        suite_id=suite_id,
        name=name.strip(),
        description=description,
        script_path=f"scripts/{file_path.name}",
        script_content=content,
        expected_result=expected_result,
        is_enabled=True,
    )
    db.add(tc)
    db.commit()
    db.refresh(tc)
    return tc


@router.get("/{case_id}", response_model=TestCaseOut)
def get_test_case(
    case_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    tc = db.get(TestCase, case_id)
    if not tc:
        raise HTTPException(status_code=404, detail="Test case not found.")
    return tc


@router.put("/{case_id}", response_model=TestCaseOut)
def update_test_case(
    case_id: int,
    payload: TestCaseUpdate,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("admin", "qa_engineer", "developer")),
):
    tc = db.get(TestCase, case_id)
    if not tc:
        raise HTTPException(status_code=404, detail="Test case not found.")

    if payload.script_content is not None:
        try:
            validate_playwright_script(payload.script_content)
        except ScriptValidationError as exc:
            raise HTTPException(status_code=400, detail=str(exc))
        tc.script_content = payload.script_content
        # Persist updated copy on disk
        target_disk = Path(__file__).resolve().parents[3] / tc.script_path
        target_disk.parent.mkdir(parents=True, exist_ok=True)
        target_disk.write_text(payload.script_content, encoding="utf-8")

    if payload.name is not None:
        tc.name = payload.name.strip()
    if payload.description is not None:
        tc.description = payload.description
    if payload.expected_result is not None:
        tc.expected_result = payload.expected_result
    if payload.is_enabled is not None:
        tc.is_enabled = payload.is_enabled
    if payload.timeout_seconds is not None:
        tc.timeout_seconds = payload.timeout_seconds

    db.commit()
    db.refresh(tc)
    return tc


@router.delete("/{case_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_test_case(
    case_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("admin", "qa_engineer")),
):
    tc = db.get(TestCase, case_id)
    if not tc:
        raise HTTPException(status_code=404, detail="Test case not found.")
    db.delete(tc)
    db.commit()
    return None


@router.post("/{case_id}/execute", response_model=TestRunOut, status_code=status.HTTP_202_ACCEPTED)
def execute_single_test_case(
    case_id: int,
    mode: str = Query(default="healing", pattern="^(baseline|healing)$"),
    browser: Optional[str] = Query(default=None, pattern="^(chromium|firefox|webkit)$"),
    sync: bool = Query(default=False),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "qa_engineer", "developer")),
):
    tc = db.get(TestCase, case_id)
    if not tc:
        raise HTTPException(status_code=404, detail="Test case not found.")
    if not tc.is_enabled:
        raise HTTPException(status_code=400, detail="Test case is disabled. Enable it before executing.")

    project = db.get(Project, tc.project_id)
    run_code = f"RUN-{datetime.now(timezone.utc).strftime('%Y%m%d-%H%M%S')}-{uuid.uuid4().hex[:4].upper()}"
    run = TestRun(
        run_code=run_code,
        project_id=tc.project_id,
        suite_id=tc.suite_id,
        triggered_by_id=current_user.id,
        trigger_source="manual",
        mode=mode,
        browser=browser or (project.browser_config if project else "chromium"),
        status="queued",
        total_tests=1,
    )
    db.add(run)
    db.commit()
    db.refresh(run)

    if sync:
        ExecutionManager.run_blocking(run.id, [tc.id])
        db.refresh(run)
    else:
        ExecutionManager.start_run_async(run.id, [tc.id])

    return run
