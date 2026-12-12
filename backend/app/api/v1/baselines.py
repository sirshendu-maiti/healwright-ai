from __future__ import annotations

from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_roles
from app.db.session import get_db
from app.models import ElementFingerprint, Project, User
from app.schemas.schemas import ElementFingerprintCreate, ElementFingerprintOut, ElementFingerprintUpdate

router = APIRouter(prefix="/baselines", tags=["Baselines"])


@router.get("", response_model=List[ElementFingerprintOut])
def list_baselines(
    project_id: Optional[int] = Query(default=None),
    test_case_id: Optional[int] = Query(default=None),
    active_only: bool = Query(default=True),
    search: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    query = db.query(ElementFingerprint)
    if project_id is not None:
        query = query.filter(ElementFingerprint.project_id == project_id)
    if test_case_id is not None:
        query = query.filter(ElementFingerprint.test_case_id == test_case_id)
    if active_only:
        query = query.filter(ElementFingerprint.is_active.is_(True))
    if search:
        like = f"%{search.strip()}%"
        query = query.filter(
            (ElementFingerprint.element_name.ilike(like))
            | (ElementFingerprint.element_id.ilike(like))
            | (ElementFingerprint.inner_text.ilike(like))
            | (ElementFingerprint.css_selector.ilike(like))
        )
    return query.order_by(ElementFingerprint.updated_at.desc()).all()


@router.post("", response_model=ElementFingerprintOut, status_code=status.HTTP_201_CREATED)
def create_baseline(
    payload: ElementFingerprintCreate,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("admin", "qa_engineer", "developer")),
):
    if not db.get(Project, payload.project_id):
        raise HTTPException(status_code=404, detail="Project not found.")

    existing = (
        db.query(ElementFingerprint)
        .filter(
            ElementFingerprint.project_id == payload.project_id,
            ElementFingerprint.test_case_id == payload.test_case_id,
            ElementFingerprint.element_name == payload.element_name,
            ElementFingerprint.is_active.is_(True),
        )
        .first()
    )
    version = 1
    if existing:
        version = existing.version + 1
        existing.is_active = False

    fp = ElementFingerprint(
        project_id=payload.project_id,
        test_case_id=payload.test_case_id,
        element_name=payload.element_name,
        version=version,
        is_active=True,
        tag_name=payload.tag_name,
        element_id=payload.element_id,
        css_classes=payload.css_classes,
        inner_text=payload.inner_text,
        xpath=payload.xpath,
        css_selector=payload.css_selector,
        aria_role=payload.aria_role,
        attributes=payload.attributes,
        bbox_x=payload.bbox_x,
        bbox_y=payload.bbox_y,
        bbox_width=payload.bbox_width,
        bbox_height=payload.bbox_height,
        viewport_width=payload.viewport_width,
        viewport_height=payload.viewport_height,
        parent_tag=payload.parent_tag,
        parent_id=payload.parent_id,
        children_count=payload.children_count,
        children_tags=payload.children_tags,
        page_url=payload.page_url,
    )
    db.add(fp)
    db.commit()
    db.refresh(fp)
    return fp


@router.get("/compare")
def compare_baselines(
    baseline_a: int = Query(...),
    baseline_b: int = Query(...),
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    fp_a = db.get(ElementFingerprint, baseline_a)
    fp_b = db.get(ElementFingerprint, baseline_b)
    if not fp_a or not fp_b:
        raise HTTPException(status_code=404, detail="Baseline version not found.")

    fields = [
        "tag_name",
        "element_id",
        "css_classes",
        "inner_text",
        "xpath",
        "css_selector",
        "aria_role",
        "attributes",
        "parent_tag",
        "parent_id",
        "bbox_x",
        "bbox_y",
    ]
    diffs = []
    for f in fields:
        va = getattr(fp_a, f)
        vb = getattr(fp_b, f)
        if va != vb:
            diffs.append({"field": f, "version_a": va, "version_b": vb})

    return {
        "a": ElementFingerprintOut.model_validate(fp_a),
        "b": ElementFingerprintOut.model_validate(fp_b),
        "differences": diffs,
    }


@router.get("/{baseline_id}", response_model=ElementFingerprintOut)
def get_baseline(
    baseline_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    fp = db.get(ElementFingerprint, baseline_id)
    if not fp:
        raise HTTPException(status_code=404, detail="Baseline not found.")
    return fp


@router.get("/{baseline_id}/versions", response_model=List[ElementFingerprintOut])
def get_baseline_versions(
    baseline_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    fp = db.get(ElementFingerprint, baseline_id)
    if not fp:
        raise HTTPException(status_code=404, detail="Baseline not found.")
    return (
        db.query(ElementFingerprint)
        .filter(
            ElementFingerprint.project_id == fp.project_id,
            ElementFingerprint.element_name == fp.element_name,
        )
        .order_by(ElementFingerprint.version.desc())
        .all()
    )


@router.put("/{baseline_id}", response_model=ElementFingerprintOut)
def update_baseline(
    baseline_id: int,
    payload: ElementFingerprintUpdate,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("admin", "qa_engineer", "developer")),
):
    fp = db.get(ElementFingerprint, baseline_id)
    if not fp:
        raise HTTPException(status_code=404, detail="Baseline not found.")

    for field, val in payload.model_dump(exclude_unset=True).items():
        setattr(fp, field, val)
    db.commit()
    db.refresh(fp)
    return fp


@router.delete("/{baseline_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_baseline(
    baseline_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("admin", "qa_engineer")),
):
    fp = db.get(ElementFingerprint, baseline_id)
    if not fp:
        raise HTTPException(status_code=404, detail="Baseline not found.")
    db.delete(fp)
    db.commit()
    return None
