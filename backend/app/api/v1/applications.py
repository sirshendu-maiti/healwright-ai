from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

import httpx
from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from playwright.sync_api import sync_playwright
from sqlalchemy.orm import Session

from app.api.deps import get_client_ip, get_current_user, require_roles
from app.core.security import decrypt_secret, encrypt_secret, mask_secret_dict
from app.core.ssrf import UnsafeURLError, validate_target_url
from app.db.session import get_db
from app.models import Application, Project, User
from app.schemas.schemas import ApplicationCreate, ApplicationOut, ApplicationUpdate
from app.services.audit_service import record_audit_log

router = APIRouter(prefix="/applications", tags=["Applications"])
_SESSION_EXECUTOR = ThreadPoolExecutor(max_workers=2)


def _serialize_app(app: Application) -> ApplicationOut:
    raw_auth = decrypt_secret(app.encrypted_auth_config) if app.encrypted_auth_config else {}
    return ApplicationOut(
        id=app.id,
        project_id=app.project_id,
        name=app.name,
        base_url=app.base_url,
        environment=app.environment,
        browser=app.browser,
        auth_type=app.auth_type,
        masked_auth_config=mask_secret_dict(raw_auth),
        timeout_ms=app.timeout_ms,
        connection_status=app.connection_status,
        last_checked_at=app.last_checked_at,
        last_status_message=app.last_status_message,
        created_at=app.created_at,
        updated_at=app.updated_at,
    )


@router.get("", response_model=List[ApplicationOut])
def list_applications(
    project_id: Optional[int] = Query(default=None),
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    query = db.query(Application)
    if project_id is not None:
        query = query.filter(Application.project_id == project_id)
    apps = query.order_by(Application.updated_at.desc()).all()
    return [_serialize_app(a) for a in apps]


@router.post("", response_model=ApplicationOut, status_code=status.HTTP_201_CREATED)
def create_application(
    payload: ApplicationCreate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "qa_engineer", "developer")),
):
    if not db.get(Project, payload.project_id):
        raise HTTPException(status_code=404, detail="Project not found.")

    try:
        clean_url = validate_target_url(payload.base_url)
    except UnsafeURLError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    encrypted_auth = encrypt_secret(payload.auth_config) if payload.auth_config else None

    app = Application(
        project_id=payload.project_id,
        name=payload.name.strip(),
        base_url=clean_url,
        environment=payload.environment,
        browser=payload.browser,
        auth_type=payload.auth_type,
        encrypted_auth_config=encrypted_auth,
        timeout_ms=payload.timeout_ms,
        connection_status="unknown",
    )
    db.add(app)
    db.commit()
    db.refresh(app)

    record_audit_log(
        db=db,
        action="application.create",
        resource_type="application",
        resource_id=app.id,
        user_id=current_user.id,
        details={"name": app.name, "base_url": app.base_url},
        ip_address=get_client_ip(request),
    )
    return _serialize_app(app)


@router.get("/{app_id}", response_model=ApplicationOut)
def get_application(
    app_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    app = db.get(Application, app_id)
    if not app:
        raise HTTPException(status_code=404, detail="Application not found.")
    return _serialize_app(app)


@router.put("/{app_id}", response_model=ApplicationOut)
def update_application(
    app_id: int,
    payload: ApplicationUpdate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "qa_engineer", "developer")),
):
    app = db.get(Application, app_id)
    if not app:
        raise HTTPException(status_code=404, detail="Application not found.")

    if payload.base_url is not None:
        try:
            app.base_url = validate_target_url(payload.base_url)
        except UnsafeURLError as exc:
            raise HTTPException(status_code=400, detail=str(exc))
    if payload.name is not None:
        app.name = payload.name.strip()
    if payload.environment is not None:
        app.environment = payload.environment
    if payload.browser is not None:
        app.browser = payload.browser
    if payload.auth_type is not None:
        app.auth_type = payload.auth_type
    if payload.auth_config is not None:
        app.encrypted_auth_config = encrypt_secret(payload.auth_config)
    if payload.timeout_ms is not None:
        app.timeout_ms = payload.timeout_ms

    db.commit()
    db.refresh(app)
    record_audit_log(
        db=db,
        action="application.update",
        resource_type="application",
        resource_id=app.id,
        user_id=current_user.id,
        ip_address=get_client_ip(request),
    )
    return _serialize_app(app)


@router.delete("/{app_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_application(
    app_id: int,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "qa_engineer")),
):
    app = db.get(Application, app_id)
    if not app:
        raise HTTPException(status_code=404, detail="Application not found.")
    db.delete(app)
    db.commit()
    record_audit_log(
        db=db,
        action="application.delete",
        resource_type="application",
        resource_id=app_id,
        user_id=current_user.id,
        ip_address=get_client_ip(request),
    )
    return None


@router.post("/{app_id}/validate", response_model=ApplicationOut)
def validate_connectivity(
    app_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    app = db.get(Application, app_id)
    if not app:
        raise HTTPException(status_code=404, detail="Application not found.")

    try:
        clean_url = validate_target_url(app.base_url)
    except UnsafeURLError as exc:
        app.connection_status = "error"
        app.last_status_message = str(exc)
        app.last_checked_at = datetime.now(timezone.utc)
        db.commit()
        db.refresh(app)
        return _serialize_app(app)

    headers: Dict[str, str] = {}
    auth_cfg = decrypt_secret(app.encrypted_auth_config) if app.encrypted_auth_config else {}
    if app.auth_type == "bearer" and auth_cfg.get("token"):
        headers["Authorization"] = f"Bearer {auth_cfg['token']}"

    try:
        with httpx.Client(timeout=max(3.0, app.timeout_ms / 1000.0), follow_redirects=True) as client:
            resp = client.get(clean_url, headers=headers)
        app.last_checked_at = datetime.now(timezone.utc)
        if resp.status_code < 500:
            app.connection_status = "connected"
            app.last_status_message = f"HTTP {resp.status_code} OK"
        else:
            app.connection_status = "error"
            app.last_status_message = f"HTTP {resp.status_code} Server Error"
    except Exception as exc:
        app.last_checked_at = datetime.now(timezone.utc)
        app.connection_status = "unreachable"
        app.last_status_message = str(exc)[:300]

    db.commit()
    db.refresh(app)
    return _serialize_app(app)


def _probe_playwright_session(url: str, browser_name: str, timeout_ms: int) -> Dict[str, Any]:
    with sync_playwright() as pw:
        launcher = getattr(pw, browser_name, pw.chromium)
        try:
            browser = launcher.launch(headless=True)
        except Exception:
            if browser_name == "chromium":
                browser = launcher.launch(headless=True, channel="chromium")
            else:
                raise
        try:
            page = browser.new_page(viewport={"width": 1280, "height": 720})
            page.goto(url, timeout=timeout_ms, wait_until="domcontentloaded")
            title = page.title()
            interactive_count = page.locator("button, input, a, select, textarea, [role]").count()
            return {"reachable": True, "title": title, "interactive_elements": interactive_count, "url": page.url}
        finally:
            browser.close()


@router.post("/{app_id}/session")
def launch_test_session(
    app_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "qa_engineer", "developer")),
):
    app = db.get(Application, app_id)
    if not app:
        raise HTTPException(status_code=404, detail="Application not found.")

    try:
        clean_url = validate_target_url(app.base_url)
    except UnsafeURLError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    try:
        future = _SESSION_EXECUTOR.submit(_probe_playwright_session, clean_url, app.browser, app.timeout_ms)
        info = future.result(timeout=max(10, int(app.timeout_ms / 1000) + 5))
        app.connection_status = "connected"
        app.last_checked_at = datetime.now(timezone.utc)
        app.last_status_message = f"Playwright ({app.browser}) loaded '{info['title']}' ({info['interactive_elements']} interactive elements)"
        db.commit()
        return {"status": "ok", "browser": app.browser, **info}
    except Exception as exc:
        app.connection_status = "unreachable"
        app.last_checked_at = datetime.now(timezone.utc)
        app.last_status_message = str(exc)[:300]
        db.commit()
        raise HTTPException(status_code=502, detail=f"Playwright test session failed: {exc}")
