from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.api.v1 import (
    analytics,
    applications,
    audit_logs,
    auth,
    baselines,
    configurations,
    demo,
    executions,
    healing,
    integrations,
    projects,
    reports,
    test_cases,
    test_suites,
)
from app.core.config import DATA_DIR, get_settings
from app.db.base import Base
from app.db.session import SessionLocal, engine
import app.models  # noqa: F401
from app.services.seed_service import ensure_seed_data


@asynccontextmanager
async def lifespan(_: FastAPI):
    # Ensure tables exist (safe alongside Alembic migrations) and seed initial defaults
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        ensure_seed_data(db)
    finally:
        db.close()
    try:
        yield
    except asyncio.CancelledError:
        pass
    finally:
        engine.dispose()


settings = get_settings()

app = FastAPI(
    title="HealWright AI — Self-Healing UI Automation Platform",
    description="Production REST API for Playwright test orchestration, DOM fingerprinting, weighted similarity healing, analytics, and reporting.",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Serve captured element screenshots & report artifacts safely
DATA_DIR.mkdir(parents=True, exist_ok=True)
app.mount("/artifacts", StaticFiles(directory=str(DATA_DIR)), name="artifacts")

API_PREFIX = "/api"
app.include_router(auth.router, prefix=API_PREFIX)
app.include_router(projects.router, prefix=API_PREFIX)
app.include_router(applications.router, prefix=API_PREFIX)
app.include_router(test_suites.router, prefix=API_PREFIX)
app.include_router(test_cases.router, prefix=API_PREFIX)
app.include_router(executions.router, prefix=API_PREFIX)
app.include_router(baselines.router, prefix=API_PREFIX)
app.include_router(healing.router, prefix=API_PREFIX)
app.include_router(analytics.router, prefix=API_PREFIX)
app.include_router(reports.router, prefix=API_PREFIX)
app.include_router(configurations.router, prefix=API_PREFIX)
app.include_router(integrations.router, prefix=API_PREFIX)
app.include_router(audit_logs.router, prefix=API_PREFIX)
app.include_router(demo.router, prefix=API_PREFIX)


@app.get("/")
def root():
    return {
        "app": settings.APP_NAME,
        "status": "running",
        "docs": "/docs",
        "health": "/api/health",
        "frontend": "http://localhost:3000",
    }


@app.get("/api/health")
def health_check():
    return {"status": "healthy", "app": settings.APP_NAME, "env": settings.APP_ENV}
