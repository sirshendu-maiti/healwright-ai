from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    JSON,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True, nullable=False)
    full_name: Mapped[str] = mapped_column(String(255), nullable=False)
    hashed_password: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[str] = mapped_column(String(50), default="qa_engineer", nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    projects: Mapped[List["Project"]] = relationship(back_populates="owner")
    audit_logs: Mapped[List["AuditLog"]] = relationship(back_populates="user")


class Project(Base):
    __tablename__ = "projects"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False, index=True)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    target_url: Mapped[str] = mapped_column(String(500), nullable=False)
    environment: Mapped[str] = mapped_column(String(50), default="development", nullable=False)
    repository_url: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    browser_config: Mapped[str] = mapped_column(String(50), default="chromium", nullable=False)
    owner_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    owner: Mapped["User"] = relationship(back_populates="projects")
    applications: Mapped[List["Application"]] = relationship(back_populates="project", cascade="all, delete-orphan")
    test_suites: Mapped[List["TestSuite"]] = relationship(back_populates="project", cascade="all, delete-orphan")
    test_cases: Mapped[List["TestCase"]] = relationship(back_populates="project", cascade="all, delete-orphan")
    test_runs: Mapped[List["TestRun"]] = relationship(back_populates="project", cascade="all, delete-orphan")
    fingerprints: Mapped[List["ElementFingerprint"]] = relationship(back_populates="project", cascade="all, delete-orphan")
    healing_events: Mapped[List["HealingEvent"]] = relationship(back_populates="project", cascade="all, delete-orphan")
    locator_history: Mapped[List["LocatorHistory"]] = relationship(back_populates="project", cascade="all, delete-orphan")
    screenshots: Mapped[List["Screenshot"]] = relationship(back_populates="project", cascade="all, delete-orphan")
    reports: Mapped[List["Report"]] = relationship(back_populates="project", cascade="all, delete-orphan")
    configurations: Mapped[List["Configuration"]] = relationship(back_populates="project", cascade="all, delete-orphan")
    integrations: Mapped[List["Integration"]] = relationship(back_populates="project", cascade="all, delete-orphan")


class Application(Base):
    __tablename__ = "applications"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    base_url: Mapped[str] = mapped_column(String(500), nullable=False)
    environment: Mapped[str] = mapped_column(String(50), default="development", nullable=False)
    browser: Mapped[str] = mapped_column(String(50), default="chromium", nullable=False)
    auth_type: Mapped[str] = mapped_column(String(50), default="none", nullable=False)
    encrypted_auth_config: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    timeout_ms: Mapped[int] = mapped_column(Integer, default=15000, nullable=False)
    connection_status: Mapped[str] = mapped_column(String(50), default="unknown", nullable=False)
    last_checked_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    last_status_message: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    project: Mapped["Project"] = relationship(back_populates="applications")
    test_suites: Mapped[List["TestSuite"]] = relationship(back_populates="application")


class TestSuite(Base):
    __tablename__ = "test_suites"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True)
    application_id: Mapped[Optional[int]] = mapped_column(ForeignKey("applications.id", ondelete="SET NULL"), nullable=True, index=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    tags: Mapped[List[str]] = mapped_column(JSON, default=list, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    project: Mapped["Project"] = relationship(back_populates="test_suites")
    application: Mapped[Optional["Application"]] = relationship(back_populates="test_suites")
    test_cases: Mapped[List["TestCase"]] = relationship(back_populates="suite", cascade="all, delete-orphan")
    test_runs: Mapped[List["TestRun"]] = relationship(back_populates="suite")


class TestCase(Base):
    __tablename__ = "test_cases"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True)
    suite_id: Mapped[int] = mapped_column(ForeignKey("test_suites.id", ondelete="CASCADE"), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    script_path: Mapped[str] = mapped_column(String(500), nullable=False)
    script_content: Mapped[str] = mapped_column(Text, nullable=False)
    expected_result: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    execution_status: Mapped[str] = mapped_column(String(50), default="idle", nullable=False)
    is_enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    timeout_seconds: Mapped[int] = mapped_column(Integer, default=60, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    project: Mapped["Project"] = relationship(back_populates="test_cases")
    suite: Mapped["TestSuite"] = relationship(back_populates="test_cases")
    run_results: Mapped[List["TestRunResult"]] = relationship(back_populates="test_case", cascade="all, delete-orphan")
    fingerprints: Mapped[List["ElementFingerprint"]] = relationship(back_populates="test_case")


class TestRun(Base):
    __tablename__ = "test_runs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    run_code: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True)
    suite_id: Mapped[Optional[int]] = mapped_column(ForeignKey("test_suites.id", ondelete="SET NULL"), nullable=True, index=True)
    triggered_by_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    trigger_source: Mapped[str] = mapped_column(String(50), default="manual", nullable=False)
    mode: Mapped[str] = mapped_column(String(50), default="healing", nullable=False)  # baseline | healing
    browser: Mapped[str] = mapped_column(String(50), default="chromium", nullable=False)
    status: Mapped[str] = mapped_column(String(50), default="queued", nullable=False, index=True)
    total_tests: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    passed_tests: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    failed_tests: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    healed_tests: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    duration_ms: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    logs: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    commit_sha: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    branch: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    started_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False, index=True)

    project: Mapped["Project"] = relationship(back_populates="test_runs")
    suite: Mapped[Optional["TestSuite"]] = relationship(back_populates="test_runs")
    results: Mapped[List["TestRunResult"]] = relationship(back_populates="run", cascade="all, delete-orphan")
    healing_events: Mapped[List["HealingEvent"]] = relationship(back_populates="run", cascade="all, delete-orphan")
    reports: Mapped[List["Report"]] = relationship(back_populates="run", cascade="all, delete-orphan")


class Screenshot(Base):
    __tablename__ = "screenshots"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True)
    run_id: Mapped[Optional[int]] = mapped_column(ForeignKey("test_runs.id", ondelete="CASCADE"), nullable=True, index=True)
    test_case_id: Mapped[Optional[int]] = mapped_column(ForeignKey("test_cases.id", ondelete="SET NULL"), nullable=True)
    kind: Mapped[str] = mapped_column(String(50), default="baseline", nullable=False)  # baseline | failure | healed | step
    file_path: Mapped[str] = mapped_column(String(500), nullable=False)
    caption: Mapped[Optional[str]] = mapped_column(String(300), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    project: Mapped["Project"] = relationship(back_populates="screenshots")


class TestRunResult(Base):
    __tablename__ = "test_run_results"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    run_id: Mapped[int] = mapped_column(ForeignKey("test_runs.id", ondelete="CASCADE"), nullable=False, index=True)
    test_case_id: Mapped[int] = mapped_column(ForeignKey("test_cases.id", ondelete="CASCADE"), nullable=False, index=True)
    status: Mapped[str] = mapped_column(String(50), default="queued", nullable=False)
    duration_ms: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    failure_classification: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    logs: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    screenshot_id: Mapped[Optional[int]] = mapped_column(ForeignKey("screenshots.id", ondelete="SET NULL"), nullable=True)
    started_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    run: Mapped["TestRun"] = relationship(back_populates="results")
    test_case: Mapped["TestCase"] = relationship(back_populates="run_results")
    screenshot: Mapped[Optional["Screenshot"]] = relationship()


class ElementFingerprint(Base):
    __tablename__ = "element_fingerprints"
    __table_args__ = (
        Index("ix_fingerprint_lookup", "project_id", "test_case_id", "element_name", "is_active"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True)
    test_case_id: Mapped[Optional[int]] = mapped_column(ForeignKey("test_cases.id", ondelete="SET NULL"), nullable=True, index=True)
    element_name: Mapped[str] = mapped_column(String(200), nullable=False, index=True)
    version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    tag_name: Mapped[str] = mapped_column(String(50), nullable=False)
    element_id: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    css_classes: Mapped[List[str]] = mapped_column(JSON, default=list, nullable=False)
    inner_text: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    xpath: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    css_selector: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    aria_role: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    attributes: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)

    bbox_x: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    bbox_y: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    bbox_width: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    bbox_height: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    viewport_width: Mapped[float] = mapped_column(Float, default=1280.0, nullable=False)
    viewport_height: Mapped[float] = mapped_column(Float, default=720.0, nullable=False)

    parent_tag: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    parent_id: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    children_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    children_tags: Mapped[List[str]] = mapped_column(JSON, default=list, nullable=False)

    page_url: Mapped[str] = mapped_column(String(500), nullable=False)
    screenshot_path: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    project: Mapped["Project"] = relationship(back_populates="fingerprints")
    test_case: Mapped[Optional["TestCase"]] = relationship(back_populates="fingerprints")


class HealingEvent(Base):
    __tablename__ = "healing_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    run_id: Mapped[int] = mapped_column(ForeignKey("test_runs.id", ondelete="CASCADE"), nullable=False, index=True)
    run_result_id: Mapped[Optional[int]] = mapped_column(ForeignKey("test_run_results.id", ondelete="SET NULL"), nullable=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True)
    test_case_id: Mapped[int] = mapped_column(ForeignKey("test_cases.id", ondelete="CASCADE"), nullable=False, index=True)
    fingerprint_id: Mapped[Optional[int]] = mapped_column(ForeignKey("element_fingerprints.id", ondelete="SET NULL"), nullable=True)

    element_name: Mapped[str] = mapped_column(String(200), nullable=False)
    original_locator: Mapped[str] = mapped_column(Text, nullable=False)
    replacement_locator: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    confidence_score: Mapped[float] = mapped_column(Float, default=0.0, nullable=False, index=True)
    healing_type: Mapped[str] = mapped_column(String(50), default="auto", nullable=False)  # auto | manual | none
    decision: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    decision_reason: Mapped[str] = mapped_column(Text, nullable=False)
    failure_classification: Mapped[str] = mapped_column(String(64), nullable=False)
    execution_result: Mapped[str] = mapped_column(String(64), default="pending", nullable=False)

    similarity_breakdown: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    candidates: Mapped[List[Dict[str, Any]]] = mapped_column(JSON, default=list, nullable=False)
    old_screenshot_path: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    new_screenshot_path: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    page_url: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False, index=True)

    run: Mapped["TestRun"] = relationship(back_populates="healing_events")
    project: Mapped["Project"] = relationship(back_populates="healing_events")


class LocatorHistory(Base):
    __tablename__ = "locator_history"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True)
    test_case_id: Mapped[Optional[int]] = mapped_column(ForeignKey("test_cases.id", ondelete="SET NULL"), nullable=True, index=True)
    fingerprint_id: Mapped[Optional[int]] = mapped_column(ForeignKey("element_fingerprints.id", ondelete="SET NULL"), nullable=True)
    healing_event_id: Mapped[Optional[int]] = mapped_column(ForeignKey("healing_events.id", ondelete="SET NULL"), nullable=True)

    element_name: Mapped[str] = mapped_column(String(200), nullable=False, index=True)
    previous_locator: Mapped[str] = mapped_column(Text, nullable=False)
    new_locator: Mapped[str] = mapped_column(Text, nullable=False)
    previous_fingerprint: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    updated_fingerprint: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    confidence_score: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    change_reason: Mapped[str] = mapped_column(String(255), default="auto_healing", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False, index=True)

    project: Mapped["Project"] = relationship(back_populates="locator_history")


class Report(Base):
    __tablename__ = "reports"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True)
    run_id: Mapped[int] = mapped_column(ForeignKey("test_runs.id", ondelete="CASCADE"), nullable=False, index=True)
    format: Mapped[str] = mapped_column(String(20), nullable=False)  # html | json | pdf
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    file_path: Mapped[str] = mapped_column(String(500), nullable=False)
    summary_json: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    generated_by_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False, index=True)

    project: Mapped["Project"] = relationship(back_populates="reports")
    run: Mapped["TestRun"] = relationship(back_populates="reports")


class Configuration(Base):
    __tablename__ = "configurations"
    __table_args__ = (UniqueConstraint("project_id", name="uq_config_project"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    project_id: Mapped[Optional[int]] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), nullable=True, index=True)
    browser: Mapped[str] = mapped_column(String(50), default="chromium", nullable=False)
    headless: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    execution_timeout_ms: Mapped[int] = mapped_column(Integer, default=15000, nullable=False)
    retry_attempts: Mapped[int] = mapped_column(Integer, default=2, nullable=False)
    retry_delay_ms: Mapped[int] = mapped_column(Integer, default=500, nullable=False)
    capture_screenshots: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    baseline_update_policy: Mapped[str] = mapped_column(String(50), default="auto_on_heal", nullable=False)
    enable_semantic_similarity: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    logging_level: Mapped[str] = mapped_column(String(20), default="INFO", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    project: Mapped[Optional["Project"]] = relationship(back_populates="configurations")
    threshold: Mapped[Optional["Threshold"]] = relationship(back_populates="configuration", uselist=False, cascade="all, delete-orphan")


class Threshold(Base):
    __tablename__ = "thresholds"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    configuration_id: Mapped[int] = mapped_column(ForeignKey("configurations.id", ondelete="CASCADE"), unique=True, nullable=False)
    confidence_threshold: Mapped[float] = mapped_column(Float, default=0.75, nullable=False)
    ambiguity_margin: Mapped[float] = mapped_column(Float, default=0.05, nullable=False)
    weight_text: Mapped[float] = mapped_column(Float, default=0.30, nullable=False)
    weight_class: Mapped[float] = mapped_column(Float, default=0.20, nullable=False)
    weight_attribute: Mapped[float] = mapped_column(Float, default=0.15, nullable=False)
    weight_position: Mapped[float] = mapped_column(Float, default=0.15, nullable=False)
    weight_parent: Mapped[float] = mapped_column(Float, default=0.10, nullable=False)
    weight_role: Mapped[float] = mapped_column(Float, default=0.10, nullable=False)
    weight_semantic: Mapped[float] = mapped_column(Float, default=0.00, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    configuration: Mapped["Configuration"] = relationship(back_populates="threshold")


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    user_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    action: Mapped[str] = mapped_column(String(120), nullable=False, index=True)
    resource_type: Mapped[str] = mapped_column(String(100), nullable=False)
    resource_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    details: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    ip_address: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False, index=True)

    user: Mapped[Optional["User"]] = relationship(back_populates="audit_logs")


class Integration(Base):
    __tablename__ = "integrations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True)
    provider: Mapped[str] = mapped_column(String(50), default="github_actions", nullable=False)
    repository_owner: Mapped[str] = mapped_column(String(200), nullable=False)
    repository_name: Mapped[str] = mapped_column(String(200), nullable=False)
    default_branch: Mapped[str] = mapped_column(String(100), default="main", nullable=False)
    encrypted_webhook_secret: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    encrypted_api_token: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    workflow_path: Mapped[str] = mapped_column(String(300), default=".github/workflows/self-healing-ci.yml", nullable=False)
    is_enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    last_triggered_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    last_status: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    project: Mapped["Project"] = relationship(back_populates="integrations")
