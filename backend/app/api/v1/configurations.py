from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy.orm import Session

from app.api.deps import get_client_ip, get_current_user, require_roles
from app.db.session import get_db
from app.models import Configuration, Project, Threshold, User
from app.schemas.schemas import ConfigurationOut, ConfigurationUpdate
from app.services.audit_service import record_audit_log

router = APIRouter(prefix="/configurations", tags=["Configurations"])


def _get_or_create_config(db: Session, project_id: Optional[int]) -> Configuration:
    if project_id is not None:
        if not db.get(Project, project_id):
            raise HTTPException(status_code=404, detail="Project not found.")
        cfg = db.query(Configuration).filter(Configuration.project_id == project_id).first()
    else:
        cfg = db.query(Configuration).filter(Configuration.project_id.is_(None)).first()

    if cfg is None:
        cfg = Configuration(project_id=project_id)
        db.add(cfg)
        db.flush()
        th = Threshold(configuration_id=cfg.id)
        db.add(th)
        db.commit()
        db.refresh(cfg)
    elif cfg.threshold is None:
        th = Threshold(configuration_id=cfg.id)
        db.add(th)
        db.commit()
        db.refresh(cfg)
    return cfg


@router.get("", response_model=ConfigurationOut)
def get_configuration(
    project_id: Optional[int] = Query(default=None),
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    return _get_or_create_config(db, project_id)


@router.put("", response_model=ConfigurationOut)
def update_configuration(
    payload: ConfigurationUpdate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "qa_engineer")),
):
    cfg = _get_or_create_config(db, payload.project_id)
    cfg.browser = payload.browser
    cfg.headless = payload.headless
    cfg.execution_timeout_ms = payload.execution_timeout_ms
    cfg.retry_attempts = payload.retry_attempts
    cfg.retry_delay_ms = payload.retry_delay_ms
    cfg.capture_screenshots = payload.capture_screenshots
    cfg.baseline_update_policy = payload.baseline_update_policy
    cfg.enable_semantic_similarity = payload.enable_semantic_similarity
    cfg.logging_level = payload.logging_level

    th = cfg.threshold
    if th is None:
        th = Threshold(configuration_id=cfg.id)
        db.add(th)

    th.confidence_threshold = payload.threshold.confidence_threshold
    th.ambiguity_margin = payload.threshold.ambiguity_margin
    th.weight_text = payload.threshold.weight_text
    th.weight_class = payload.threshold.weight_class
    th.weight_attribute = payload.threshold.weight_attribute
    th.weight_position = payload.threshold.weight_position
    th.weight_parent = payload.threshold.weight_parent
    th.weight_role = payload.threshold.weight_role
    th.weight_semantic = payload.threshold.weight_semantic

    db.commit()
    db.refresh(cfg)

    record_audit_log(
        db=db,
        action="configuration.update",
        resource_type="configuration",
        resource_id=cfg.id,
        user_id=current_user.id,
        details={"project_id": payload.project_id, "confidence_threshold": th.confidence_threshold},
        ip_address=get_client_ip(request),
    )
    return cfg


@router.post("/restore-defaults", response_model=ConfigurationOut)
def restore_defaults(
    project_id: Optional[int] = Query(default=None),
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("admin", "qa_engineer")),
):
    cfg = _get_or_create_config(db, project_id)
    cfg.browser = "chromium"
    cfg.headless = True
    cfg.execution_timeout_ms = 15000
    cfg.retry_attempts = 2
    cfg.retry_delay_ms = 500
    cfg.capture_screenshots = True
    cfg.baseline_update_policy = "auto_on_heal"
    cfg.enable_semantic_similarity = False
    cfg.logging_level = "INFO"

    th = cfg.threshold
    if th:
        th.confidence_threshold = 0.75
        th.ambiguity_margin = 0.05
        th.weight_text = 0.30
        th.weight_class = 0.20
        th.weight_attribute = 0.15
        th.weight_position = 0.15
        th.weight_parent = 0.10
        th.weight_role = 0.10
        th.weight_semantic = 0.00

    db.commit()
    db.refresh(cfg)
    return cfg
