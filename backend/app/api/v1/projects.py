from __future__ import annotations

from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.api.deps import get_client_ip, get_current_user, require_roles
from app.core.ssrf import UnsafeURLError, validate_target_url
from app.db.session import get_db
from app.models import HealingEvent, Project, TestCase, TestRun, TestSuite, User
from app.schemas.schemas import ProjectCreate, ProjectOut, ProjectUpdate
from app.services.audit_service import record_audit_log

router = APIRouter(prefix="/projects", tags=["Projects"])


def _serialize_project(db: Session, p: Project) -> ProjectOut:
    suite_count = db.query(func.count(TestSuite.id)).filter(TestSuite.project_id == p.id).scalar() or 0
    case_count = db.query(func.count(TestCase.id)).filter(TestCase.project_id == p.id).scalar() or 0
    run_count = db.query(func.count(TestRun.id)).filter(TestRun.project_id == p.id).scalar() or 0
    heal_count = db.query(func.count(HealingEvent.id)).filter(HealingEvent.project_id == p.id, HealingEvent.decision == "auto_healed").scalar() or 0
    return ProjectOut(
        id=p.id,
        name=p.name,
        description=p.description,
        target_url=p.target_url,
        environment=p.environment,
        repository_url=p.repository_url,
        browser_config=p.browser_config,
        owner_id=p.owner_id,
        created_at=p.created_at,
        updated_at=p.updated_at,
        suite_count=suite_count,
        test_case_count=case_count,
        run_count=run_count,
        healing_count=heal_count,
    )


@router.get("", response_model=List[ProjectOut])
def list_projects(
    search: Optional[str] = Query(default=None),
    environment: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    query = db.query(Project)
    if search:
        like = f"%{search.strip()}%"
        query = query.filter((Project.name.ilike(like)) | (Project.description.ilike(like)) | (Project.target_url.ilike(like)))
    if environment:
        query = query.filter(Project.environment == environment)
    projects = query.order_by(Project.updated_at.desc()).all()
    return [_serialize_project(db, p) for p in projects]


@router.post("", response_model=ProjectOut, status_code=status.HTTP_201_CREATED)
def create_project(
    payload: ProjectCreate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "qa_engineer", "developer")),
):
    try:
        clean_url = validate_target_url(payload.target_url)
    except UnsafeURLError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    project = Project(
        name=payload.name.strip(),
        description=payload.description,
        target_url=clean_url,
        environment=payload.environment,
        repository_url=payload.repository_url,
        browser_config=payload.browser_config,
        owner_id=current_user.id,
    )
    db.add(project)
    db.commit()
    db.refresh(project)

    record_audit_log(
        db=db,
        action="project.create",
        resource_type="project",
        resource_id=project.id,
        user_id=current_user.id,
        details={"name": project.name, "target_url": project.target_url},
        ip_address=get_client_ip(request),
    )
    return _serialize_project(db, project)


@router.get("/{project_id}", response_model=ProjectOut)
def get_project(
    project_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    project = db.get(Project, project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found.")
    return _serialize_project(db, project)


@router.put("/{project_id}", response_model=ProjectOut)
def update_project(
    project_id: int,
    payload: ProjectUpdate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "qa_engineer", "developer")),
):
    project = db.get(Project, project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found.")

    if payload.target_url is not None:
        try:
            project.target_url = validate_target_url(payload.target_url)
        except UnsafeURLError as exc:
            raise HTTPException(status_code=400, detail=str(exc))
    if payload.name is not None:
        project.name = payload.name.strip()
    if payload.description is not None:
        project.description = payload.description
    if payload.environment is not None:
        project.environment = payload.environment
    if payload.repository_url is not None:
        project.repository_url = payload.repository_url
    if payload.browser_config is not None:
        project.browser_config = payload.browser_config

    db.commit()
    db.refresh(project)

    record_audit_log(
        db=db,
        action="project.update",
        resource_type="project",
        resource_id=project.id,
        user_id=current_user.id,
        details={"name": project.name},
        ip_address=get_client_ip(request),
    )
    return _serialize_project(db, project)


@router.delete("/{project_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_project(
    project_id: int,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "qa_engineer")),
):
    project = db.get(Project, project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found.")

    name = project.name
    db.delete(project)
    db.commit()

    record_audit_log(
        db=db,
        action="project.delete",
        resource_type="project",
        resource_id=project_id,
        user_id=current_user.id,
        details={"name": name},
        ip_address=get_client_ip(request),
    )
    return None
