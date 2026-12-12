from __future__ import annotations

import httpx
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from app.api.deps import get_current_user
from app.core.config import get_settings
from app.models import User

router = APIRouter(prefix="/demo", tags=["Demo"])


class DemoModeUpdate(BaseModel):
    mode: str


@router.get("/mode")
def get_demo_mode(_: User = Depends(get_current_user)):
    settings = get_settings()
    try:
        with httpx.Client(timeout=4.0) as client:
            resp = client.get(f"{settings.DEMO_APP_URL}/api/mode")
            resp.raise_for_status()
            return {"reachable": True, "demo_url": settings.DEMO_APP_URL, **resp.json()}
    except Exception as exc:
        return {
            "reachable": False,
            "demo_url": settings.DEMO_APP_URL,
            "mode": "unknown",
            "available_modes": [],
            "error": str(exc),
        }


@router.post("/mode")
def set_demo_mode(payload: DemoModeUpdate, _: User = Depends(get_current_user)):
    settings = get_settings()
    try:
        with httpx.Client(timeout=4.0) as client:
            resp = client.post(f"{settings.DEMO_APP_URL}/api/mode", json={"mode": payload.mode})
            resp.raise_for_status()
            return {"reachable": True, "demo_url": settings.DEMO_APP_URL, **resp.json()}
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Demo app unreachable at {settings.DEMO_APP_URL}: {exc}")
