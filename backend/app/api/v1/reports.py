from __future__ import annotations

from pathlib import Path
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_roles
from app.core.config import DATA_DIR
from app.db.session import get_db
from app.models import Report, TestRun, User
from app.schemas.schemas import ReportGenerateRequest, ReportOut
from app.services.report_service import generate_report_file

router = APIRouter(prefix="/reports", tags=["Reports"])


@router.get("", response_model=List[ReportOut])
def list_reports(
    project_id: Optional[int] = Query(default=None),
    run_id: Optional[int] = Query(default=None),
    fmt: Optional[str] = Query(default=None, alias="format"),
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    query = db.query(Report)
    if project_id is not None:
        query = query.filter(Report.project_id == project_id)
    if run_id is not None:
        query = query.filter(Report.run_id == run_id)
    if fmt:
        query = query.filter(Report.format == fmt)
    return query.order_by(Report.created_at.desc()).all()


@router.post("/generate", response_model=ReportOut, status_code=status.HTTP_201_CREATED)
def create_report(
    payload: ReportGenerateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "qa_engineer", "developer")),
):
    run = db.get(TestRun, payload.run_id)
    if not run:
        raise HTTPException(status_code=404, detail="Test run not found.")
    return generate_report_file(
        db=db,
        run=run,
        fmt=payload.format,
        title=payload.title,
        user_id=current_user.id,
    )


@router.get("/{report_id}", response_model=ReportOut)
def get_report(
    report_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    report = db.get(Report, report_id)
    if not report:
        raise HTTPException(status_code=404, detail="Report not found.")
    return report


@router.get("/{report_id}/preview")
def preview_report(
    report_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    report = db.get(Report, report_id)
    if not report:
        raise HTTPException(status_code=404, detail="Report not found.")
    full_path = (DATA_DIR / report.file_path).resolve()
    if not full_path.exists():
        raise HTTPException(status_code=404, detail="Report file not found on disk.")
    if report.format in ("html", "json"):
        return {"format": report.format, "content": full_path.read_text(encoding="utf-8")}
    return {"format": report.format, "summary": report.summary_json}


@router.get("/{report_id}/download")
def download_report(
    report_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    report = db.get(Report, report_id)
    if not report:
        raise HTTPException(status_code=404, detail="Report not found.")
    full_path = (DATA_DIR / report.file_path).resolve()
    if not full_path.exists():
        raise HTTPException(status_code=404, detail="Report file missing.")

    media_types = {
        "html": "text/html",
        "json": "application/json",
        "pdf": "application/pdf",
    }
    return FileResponse(
        path=str(full_path),
        media_type=media_types.get(report.format, "application/octet-stream"),
        filename=Path(report.file_path).name,
    )


@router.delete("/{report_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_report(
    report_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("admin", "qa_engineer")),
):
    report = db.get(Report, report_id)
    if not report:
        raise HTTPException(status_code=404, detail="Report not found.")
    full_path = (DATA_DIR / report.file_path).resolve()
    if full_path.exists():
        full_path.unlink(missing_ok=True)
    db.delete(report)
    db.commit()
    return None
