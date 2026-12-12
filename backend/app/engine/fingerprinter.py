from __future__ import annotations

import uuid
from pathlib import Path
from typing import Any, Dict, Optional

from sqlalchemy.orm import Session

from app.core.config import SCREENSHOTS_DIR
from app.engine.dom_scanner import DOMScanner
from app.models import ElementFingerprint, LocatorHistory, Screenshot


def capture_screenshot(
    page: Any,
    db: Optional[Session],
    project_id: int,
    run_id: Optional[int],
    test_case_id: Optional[int],
    kind: str,
    caption: str,
    locator: Any = None,
) -> Optional[str]:
    try:
        SCREENSHOTS_DIR.mkdir(parents=True, exist_ok=True)
        filename = f"{kind}_{project_id}_{uuid.uuid4().hex[:12]}.png"
        full_path = SCREENSHOTS_DIR / filename
        if locator is not None:
            try:
                locator.first.screenshot(path=str(full_path), timeout=3000)
            except Exception:
                page.screenshot(path=str(full_path), full_page=False)
        else:
            page.screenshot(path=str(full_path), full_page=False)

        rel_path = f"screenshots/{filename}"
        if db is not None:
            shot = Screenshot(
                project_id=project_id,
                run_id=run_id,
                test_case_id=test_case_id,
                kind=kind,
                file_path=rel_path,
                caption=caption[:300],
            )
            db.add(shot)
            db.flush()
        return rel_path
    except Exception:
        return None


def fingerprint_to_dict(fp: ElementFingerprint) -> Dict[str, Any]:
    return {
        "id": fp.id,
        "element_name": fp.element_name,
        "version": fp.version,
        "tag_name": fp.tag_name,
        "element_id": fp.element_id,
        "css_classes": fp.css_classes or [],
        "inner_text": fp.inner_text or "",
        "xpath": fp.xpath or "",
        "css_selector": fp.css_selector or "",
        "aria_role": fp.aria_role or "",
        "attributes": fp.attributes or {},
        "bbox_x": fp.bbox_x,
        "bbox_y": fp.bbox_y,
        "bbox_width": fp.bbox_width,
        "bbox_height": fp.bbox_height,
        "viewport_width": fp.viewport_width,
        "viewport_height": fp.viewport_height,
        "parent_tag": fp.parent_tag,
        "parent_id": fp.parent_id,
        "children_count": fp.children_count,
        "children_tags": fp.children_tags or [],
        "page_url": fp.page_url,
    }


def get_active_baseline(
    db: Session,
    project_id: int,
    test_case_id: Optional[int],
    element_name: str,
    original_locator: str,
) -> Optional[ElementFingerprint]:
    # 1. Exact match by project + test_case + element_name
    if test_case_id is not None:
        fp = (
            db.query(ElementFingerprint)
            .filter(
                ElementFingerprint.project_id == project_id,
                ElementFingerprint.test_case_id == test_case_id,
                ElementFingerprint.element_name == element_name,
                ElementFingerprint.is_active.is_(True),
            )
            .order_by(ElementFingerprint.version.desc())
            .first()
        )
        if fp:
            return fp

    # 2. Match by project + element_name
    fp = (
        db.query(ElementFingerprint)
        .filter(
            ElementFingerprint.project_id == project_id,
            ElementFingerprint.element_name == element_name,
            ElementFingerprint.is_active.is_(True),
        )
        .order_by(ElementFingerprint.version.desc())
        .first()
    )
    if fp:
        return fp

    # 3. Fallback match by css_selector or xpath equal to original_locator
    fp = (
        db.query(ElementFingerprint)
        .filter(
            ElementFingerprint.project_id == project_id,
            ElementFingerprint.is_active.is_(True),
            (
                (ElementFingerprint.css_selector == original_locator)
                | (ElementFingerprint.xpath == original_locator)
            ),
        )
        .order_by(ElementFingerprint.version.desc())
        .first()
    )
    return fp


def record_baseline_fingerprint(
    db: Session,
    project_id: int,
    test_case_id: Optional[int],
    element_name: str,
    original_locator: str,
    page: Any,
    locator: Any,
    capture_screenshots: bool = True,
    run_id: Optional[int] = None,
) -> Optional[ElementFingerprint]:
    attrs = DOMScanner.inspect_locator(locator)
    if not attrs:
        return None

    screenshot_path = None
    if capture_screenshots:
        screenshot_path = capture_screenshot(
            page=page,
            db=db,
            project_id=project_id,
            run_id=run_id,
            test_case_id=test_case_id,
            kind="baseline",
            caption=f"Baseline: {element_name} ({original_locator})",
            locator=locator,
        )

    existing_active = get_active_baseline(db, project_id, test_case_id, element_name, original_locator)
    next_version = 1
    if existing_active:
        next_version = existing_active.version + 1
        existing_active.is_active = False

    # Preserve original locator in css_selector or xpath if explicit
    css_sel = attrs.get("css_selector") or original_locator
    if original_locator and not original_locator.startswith(("//", "xpath=")):
        # Keep the generated selector if original wasn't a simple CSS selector, or store original when valid
        pass

    fp = ElementFingerprint(
        project_id=project_id,
        test_case_id=test_case_id,
        element_name=element_name,
        version=next_version,
        is_active=True,
        tag_name=attrs["tag_name"],
        element_id=attrs.get("element_id"),
        css_classes=attrs.get("css_classes", []),
        inner_text=attrs.get("inner_text"),
        xpath=attrs.get("xpath"),
        css_selector=css_sel,
        aria_role=attrs.get("aria_role"),
        attributes={**(attrs.get("attributes") or {}), "_recorded_locator": original_locator},
        bbox_x=attrs.get("bbox_x", 0.0),
        bbox_y=attrs.get("bbox_y", 0.0),
        bbox_width=attrs.get("bbox_width", 0.0),
        bbox_height=attrs.get("bbox_height", 0.0),
        viewport_width=attrs.get("viewport_width", 1280.0),
        viewport_height=attrs.get("viewport_height", 720.0),
        parent_tag=attrs.get("parent_tag"),
        parent_id=attrs.get("parent_id"),
        children_count=attrs.get("children_count", 0),
        children_tags=attrs.get("children_tags", []),
        page_url=attrs.get("page_url", page.url),
        screenshot_path=screenshot_path,
    )
    db.add(fp)
    db.flush()
    return fp


def update_baseline_after_heal(
    db: Session,
    old_fp: ElementFingerprint,
    new_attrs: Dict[str, Any],
    replacement_locator: str,
    confidence_score: float,
    healing_event_id: int,
    test_case_id: int,
    new_screenshot_path: Optional[str],
    update_policy: str,
    change_reason: str = "auto_healing",
) -> ElementFingerprint:
    prev_snapshot = fingerprint_to_dict(old_fp)

    new_fp = old_fp
    if update_policy == "auto_on_heal":
        old_fp.is_active = False
        new_fp = ElementFingerprint(
            project_id=old_fp.project_id,
            test_case_id=test_case_id or old_fp.test_case_id,
            element_name=old_fp.element_name,
            version=old_fp.version + 1,
            is_active=True,
            tag_name=new_attrs.get("tag_name", old_fp.tag_name),
            element_id=new_attrs.get("element_id"),
            css_classes=new_attrs.get("css_classes", []),
            inner_text=new_attrs.get("inner_text"),
            xpath=new_attrs.get("xpath"),
            css_selector=replacement_locator,
            aria_role=new_attrs.get("aria_role"),
            attributes=new_attrs.get("attributes", {}),
            bbox_x=new_attrs.get("bbox_x", 0.0),
            bbox_y=new_attrs.get("bbox_y", 0.0),
            bbox_width=new_attrs.get("bbox_width", 0.0),
            bbox_height=new_attrs.get("bbox_height", 0.0),
            viewport_width=new_attrs.get("viewport_width", 1280.0),
            viewport_height=new_attrs.get("viewport_height", 720.0),
            parent_tag=new_attrs.get("parent_tag"),
            parent_id=new_attrs.get("parent_id"),
            children_count=new_attrs.get("children_count", 0),
            children_tags=new_attrs.get("children_tags", []),
            page_url=new_attrs.get("page_url", old_fp.page_url),
            screenshot_path=new_screenshot_path or old_fp.screenshot_path,
        )
        db.add(new_fp)
        db.flush()

    history = LocatorHistory(
        project_id=old_fp.project_id,
        test_case_id=test_case_id,
        fingerprint_id=new_fp.id,
        healing_event_id=healing_event_id,
        element_name=old_fp.element_name,
        previous_locator=(old_fp.attributes or {}).get("_recorded_locator") or old_fp.css_selector or old_fp.xpath or "",
        new_locator=replacement_locator,
        previous_fingerprint=prev_snapshot,
        updated_fingerprint=fingerprint_to_dict(new_fp) if update_policy == "auto_on_heal" else new_attrs,
        confidence_score=confidence_score,
        change_reason=change_reason,
    )
    db.add(history)
    db.flush()
    return new_fp
