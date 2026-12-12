from __future__ import annotations

import csv
import io
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_roles
from app.db.session import get_db
from app.engine.fingerprinter import update_baseline_after_heal
from app.models import ElementFingerprint, HealingEvent, LocatorHistory, Project, TestCase, User
from app.schemas.schemas import HealingEventOut, LocatorHistoryOut, ManualHealingAction

router = APIRouter(tags=["Healing & Locator History"])


def _serialize_event(db: Session, ev: HealingEvent) -> HealingEventOut:
    proj = db.get(Project, ev.project_id)
    tc = db.get(TestCase, ev.test_case_id)
    return HealingEventOut(
        id=ev.id,
        run_id=ev.run_id,
        run_result_id=ev.run_result_id,
        project_id=ev.project_id,
        project_name=proj.name if proj else None,
        test_case_id=ev.test_case_id,
        test_case_name=tc.name if tc else None,
        fingerprint_id=ev.fingerprint_id,
        element_name=ev.element_name,
        original_locator=ev.original_locator,
        replacement_locator=ev.replacement_locator,
        confidence_score=ev.confidence_score,
        healing_type=ev.healing_type,
        decision=ev.decision,
        decision_reason=ev.decision_reason,
        failure_classification=ev.failure_classification,
        execution_result=ev.execution_result,
        similarity_breakdown=ev.similarity_breakdown or {},
        candidates=ev.candidates or [],
        old_screenshot_path=ev.old_screenshot_path,
        new_screenshot_path=ev.new_screenshot_path,
        page_url=ev.page_url,
        created_at=ev.created_at,
    )


@router.get("/healing-events", response_model=List[HealingEventOut])
def list_healing_events(
    project_id: Optional[int] = Query(default=None),
    decision: Optional[str] = Query(default=None),
    min_confidence: Optional[float] = Query(default=None, ge=0.0, le=1.0),
    search: Optional[str] = Query(default=None),
    limit: int = Query(default=100, ge=1, le=500),
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    query = db.query(HealingEvent)
    if project_id is not None:
        query = query.filter(HealingEvent.project_id == project_id)
    if decision:
        query = query.filter(HealingEvent.decision == decision)
    if min_confidence is not None:
        query = query.filter(HealingEvent.confidence_score >= min_confidence)
    if search:
        like = f"%{search.strip()}%"
        query = query.filter(
            (HealingEvent.element_name.ilike(like))
            | (HealingEvent.original_locator.ilike(like))
            | (HealingEvent.replacement_locator.ilike(like))
        )
    events = query.order_by(HealingEvent.created_at.desc()).limit(limit).all()
    return [_serialize_event(db, ev) for ev in events]


@router.get("/healing-events/export")
def export_healing_events(
    project_id: Optional[int] = Query(default=None),
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    query = db.query(HealingEvent)
    if project_id is not None:
        query = query.filter(HealingEvent.project_id == project_id)
    events = query.order_by(HealingEvent.created_at.desc()).all()

    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(
        [
            "ID",
            "Run ID",
            "Project ID",
            "Test Case ID",
            "Element Name",
            "Original Locator",
            "Replacement Locator",
            "Confidence Score",
            "Decision",
            "Failure Classification",
            "Execution Result",
            "Timestamp",
        ]
    )
    for ev in events:
        writer.writerow(
            [
                ev.id,
                ev.run_id,
                ev.project_id,
                ev.test_case_id,
                ev.element_name,
                ev.original_locator,
                ev.replacement_locator or "",
                ev.confidence_score,
                ev.decision,
                ev.failure_classification,
                ev.execution_result,
                ev.created_at.isoformat(),
            ]
        )

    buf.seek(0)
    return StreamingResponse(
        iter([buf.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=healing_events.csv"},
    )


@router.get("/healing-events/{event_id}", response_model=HealingEventOut)
def get_healing_event(
    event_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    ev = db.get(HealingEvent, event_id)
    if not ev:
        raise HTTPException(status_code=404, detail="Healing event not found.")
    return _serialize_event(db, ev)


@router.post("/healing-events/{event_id}/resolve", response_model=HealingEventOut)
def resolve_healing_event(
    event_id: int,
    payload: ManualHealingAction,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("admin", "qa_engineer", "developer")),
):
    ev = db.get(HealingEvent, event_id)
    if not ev:
        raise HTTPException(status_code=404, detail="Healing event not found.")

    if payload.action == "reject":
        ev.execution_result = "rejected"
        ev.healing_type = "manual"
        ev.decision_reason = f"{ev.decision_reason} [Manually rejected]"
        db.commit()
        db.refresh(ev)
        return _serialize_event(db, ev)

    chosen_locator = payload.replacement_locator or ev.replacement_locator
    if not chosen_locator:
        raise HTTPException(status_code=400, detail="No replacement locator provided for approval.")

    ev.replacement_locator = chosen_locator
    ev.healing_type = "manual"
    ev.execution_result = "approved"
    ev.decision = "auto_healed"
    ev.decision_reason = f"{ev.decision_reason} [Manually approved: {chosen_locator}]"

    if ev.fingerprint_id:
        old_fp = db.get(ElementFingerprint, ev.fingerprint_id)
        if old_fp:
            matched_cand = next((c for c in (ev.candidates or []) if c.get("locator") == chosen_locator), {})
            update_baseline_after_heal(
                db=db,
                old_fp=old_fp,
                new_attrs=matched_cand,
                replacement_locator=chosen_locator,
                confidence_score=matched_cand.get("confidence_score", ev.confidence_score),
                healing_event_id=ev.id,
                test_case_id=ev.test_case_id,
                new_screenshot_path=ev.new_screenshot_path,
                update_policy="auto_on_heal",
                change_reason="manual_approval",
            )

    db.commit()
    db.refresh(ev)
    return _serialize_event(db, ev)


@router.get("/locator-history", response_model=List[LocatorHistoryOut])
def list_locator_history(
    project_id: Optional[int] = Query(default=None),
    test_case_id: Optional[int] = Query(default=None),
    search: Optional[str] = Query(default=None),
    limit: int = Query(default=100, ge=1, le=500),
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    query = db.query(LocatorHistory)
    if project_id is not None:
        query = query.filter(LocatorHistory.project_id == project_id)
    if test_case_id is not None:
        query = query.filter(LocatorHistory.test_case_id == test_case_id)
    if search:
        like = f"%{search.strip()}%"
        query = query.filter(
            (LocatorHistory.element_name.ilike(like))
            | (LocatorHistory.previous_locator.ilike(like))
            | (LocatorHistory.new_locator.ilike(like))
        )
    return query.order_by(LocatorHistory.created_at.desc()).limit(limit).all()
