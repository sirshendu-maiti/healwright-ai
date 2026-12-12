from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import List, Optional

from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_roles
from app.core.security import decrypt_secret, encrypt_secret
from app.db.session import get_db
from app.engine.execution_manager import ExecutionManager
from app.models import Integration, Project, TestCase, TestRun, TestSuite, User
from app.schemas.schemas import IntegrationCreate, IntegrationOut
from app.services.report_service import build_run_summary, generate_report_file

router = APIRouter(prefix="/integrations", tags=["Integrations"])


def _serialize(item: Integration) -> IntegrationOut:
    return IntegrationOut(
        id=item.id,
        project_id=item.project_id,
        provider=item.provider,
        repository_owner=item.repository_owner,
        repository_name=item.repository_name,
        default_branch=item.default_branch,
        workflow_path=item.workflow_path,
        is_enabled=item.is_enabled,
        has_webhook_secret=bool(item.encrypted_webhook_secret),
        has_api_token=bool(item.encrypted_api_token),
        last_triggered_at=item.last_triggered_at,
        last_status=item.last_status,
        created_at=item.created_at,
        updated_at=item.updated_at,
    )


@router.get("", response_model=List[IntegrationOut])
def list_integrations(
    project_id: Optional[int] = Query(default=None),
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    query = db.query(Integration)
    if project_id is not None:
        query = query.filter(Integration.project_id == project_id)
    return [_serialize(i) for i in query.order_by(Integration.updated_at.desc()).all()]


@router.post("", response_model=IntegrationOut, status_code=status.HTTP_201_CREATED)
def upsert_integration(
    payload: IntegrationCreate,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("admin", "qa_engineer", "developer")),
):
    if not db.get(Project, payload.project_id):
        raise HTTPException(status_code=404, detail="Project not found.")

    existing = (
        db.query(Integration)
        .filter(
            Integration.project_id == payload.project_id,
            Integration.provider == payload.provider,
        )
        .first()
    )
    if existing:
        existing.repository_owner = payload.repository_owner
        existing.repository_name = payload.repository_name
        existing.default_branch = payload.default_branch
        existing.workflow_path = payload.workflow_path
        existing.is_enabled = payload.is_enabled
        if payload.webhook_secret:
            existing.encrypted_webhook_secret = encrypt_secret({"secret": payload.webhook_secret})
        if payload.api_token:
            existing.encrypted_api_token = encrypt_secret({"token": payload.api_token})
        db.commit()
        db.refresh(existing)
        return _serialize(existing)

    item = Integration(
        project_id=payload.project_id,
        provider=payload.provider,
        repository_owner=payload.repository_owner,
        repository_name=payload.repository_name,
        default_branch=payload.default_branch,
        encrypted_webhook_secret=encrypt_secret({"secret": payload.webhook_secret}) if payload.webhook_secret else None,
        encrypted_api_token=encrypt_secret({"token": payload.api_token}) if payload.api_token else None,
        workflow_path=payload.workflow_path,
        is_enabled=payload.is_enabled,
    )
    db.add(item)
    db.commit()
    db.refresh(item)
    return _serialize(item)


@router.get("/{integration_id}/workflow-yaml")
def get_workflow_yaml(
    integration_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    item = db.get(Integration, integration_id)
    if not item:
        raise HTTPException(status_code=404, detail="Integration not found.")

    yaml_content = f"""name: Self-Healing UI Automation CI

on:
  push:
    branches: [ "{item.default_branch}" ]
  pull_request:
    branches: [ "{item.default_branch}" ]
  workflow_dispatch:

jobs:
  self-healing-e2e:
    runs-on: ubuntu-latest
    steps:
      - name: Checkout repository
        uses: actions/checkout@v4

      - name: Set up Python 3.12
        uses: actions/setup-python@v5
        with:
          python-version: "3.12"

      - name: Install backend & Playwright
        run: |
          pip install -r backend/requirements.txt
          playwright install chromium --with-deps

      - name: Run Self-Healing Automation Suite
        env:
          HEALWRIGHT_PROJECT_ID: "{item.project_id}"
          HEALWRIGHT_CI_SECRET: ${{{{ secrets.HEALWRIGHT_CI_SECRET }}}}
        run: |
          python backend/scripts/ci_runner.py --project-id {item.project_id} --mode healing --report-dir ./ci-reports

      - name: Upload Execution Reports
        if: always()
        uses: actions/upload-artifact@v4
        with:
          name: self-healing-reports
          path: ci-reports/
"""
    return {"workflow_path": item.workflow_path, "yaml": yaml_content}


@router.post("/{integration_id}/ci-trigger")
def trigger_ci_execution(
    integration_id: int,
    branch: Optional[str] = Query(default=None),
    commit_sha: Optional[str] = Query(default=None),
    x_ci_secret: Optional[str] = Header(default=None),
    db: Session = Depends(get_db),
):
    """Trigger synchronous CI test execution for GitHub Actions and return structured exit status + report."""
    item = db.get(Integration, integration_id)
    if not item or not item.is_enabled:
        raise HTTPException(status_code=404, detail="Enabled integration not found.")

    if item.encrypted_webhook_secret:
        stored = decrypt_secret(item.encrypted_webhook_secret).get("secret")
        if stored and x_ci_secret != stored:
            raise HTTPException(status_code=401, detail="Invalid CI webhook secret.")

    cases = (
        db.query(TestCase)
        .filter(TestCase.project_id == item.project_id, TestCase.is_enabled.is_(True))
        .order_by(TestCase.id.asc())
        .all()
    )
    if not cases:
        raise HTTPException(status_code=400, detail="No enabled test cases in project.")

    run_code = f"CI-{datetime.now(timezone.utc).strftime('%Y%m%d-%H%M%S')}-{uuid.uuid4().hex[:4].upper()}"
    run = TestRun(
        run_code=run_code,
        project_id=item.project_id,
        trigger_source="ci",
        mode="healing",
        browser="chromium",
        status="queued",
        total_tests=len(cases),
        branch=branch or item.default_branch,
        commit_sha=commit_sha,
    )
    db.add(run)
    db.commit()
    db.refresh(run)

    ExecutionManager.run_blocking(run.id, [c.id for c in cases])
    db.refresh(run)

    report = generate_report_file(db=db, run=run, fmt="json", title=f"CI Report - {run.run_code}")
    summary = build_run_summary(db, run)

    item.last_triggered_at = datetime.now(timezone.utc)
    item.last_status = run.status
    db.commit()

    return {
        "run_id": run.id,
        "run_code": run.run_code,
        "status": run.status,
        "genuine_failure": run.failed_tests > 0,
        "exit_code": 1 if run.failed_tests > 0 else 0,
        "report_id": report.id,
        "summary": summary,
    }


@router.delete("/{integration_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_integration(
    integration_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("admin", "qa_engineer")),
):
    item = db.get(Integration, integration_id)
    if not item:
        raise HTTPException(status_code=404, detail="Integration not found.")
    db.delete(item)
    db.commit()
    return None
