from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator


# --- Common ---
class PaginatedResponse(BaseModel):
    items: List[Any]
    total: int
    page: int
    page_size: int


# --- Auth & Users ---
class UserCreate(BaseModel):
    email: EmailStr
    full_name: str = Field(min_length=2, max_length=120)
    password: str = Field(min_length=8, max_length=128)
    role: str = Field(default="qa_engineer", pattern="^(admin|qa_engineer|developer|viewer)$")


class UserLogin(BaseModel):
    email: EmailStr
    password: str


class UserUpdate(BaseModel):
    full_name: Optional[str] = Field(default=None, min_length=2, max_length=120)
    role: Optional[str] = Field(default=None, pattern="^(admin|qa_engineer|developer|viewer)$")
    is_active: Optional[bool] = None


class PasswordChange(BaseModel):
    current_password: str
    new_password: str = Field(min_length=8, max_length=128)


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    email: EmailStr
    full_name: str
    role: str
    is_active: bool
    created_at: datetime
    updated_at: datetime


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


# --- Projects ---
class ProjectCreate(BaseModel):
    name: str = Field(min_length=2, max_length=200)
    description: Optional[str] = None
    target_url: str = Field(min_length=4, max_length=500)
    environment: str = Field(default="development", pattern="^(development|staging|production)$")
    repository_url: Optional[str] = Field(default=None, max_length=500)
    browser_config: str = Field(default="chromium", pattern="^(chromium|firefox|webkit)$")


class ProjectUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=200)
    description: Optional[str] = None
    target_url: Optional[str] = Field(default=None, min_length=4, max_length=500)
    environment: Optional[str] = Field(default=None, pattern="^(development|staging|production)$")
    repository_url: Optional[str] = Field(default=None, max_length=500)
    browser_config: Optional[str] = Field(default=None, pattern="^(chromium|firefox|webkit)$")


class ProjectOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    name: str
    description: Optional[str]
    target_url: str
    environment: str
    repository_url: Optional[str]
    browser_config: str
    owner_id: int
    created_at: datetime
    updated_at: datetime
    suite_count: int = 0
    test_case_count: int = 0
    run_count: int = 0
    healing_count: int = 0


# --- Applications ---
class ApplicationCreate(BaseModel):
    project_id: int
    name: str = Field(min_length=2, max_length=200)
    base_url: str = Field(min_length=4, max_length=500)
    environment: str = Field(default="development", pattern="^(development|staging|production)$")
    browser: str = Field(default="chromium", pattern="^(chromium|firefox|webkit)$")
    auth_type: str = Field(default="none", pattern="^(none|basic|bearer|form|headers)$")
    auth_config: Optional[Dict[str, Any]] = None
    timeout_ms: int = Field(default=15000, ge=1000, le=120000)


class ApplicationUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=200)
    base_url: Optional[str] = Field(default=None, min_length=4, max_length=500)
    environment: Optional[str] = Field(default=None, pattern="^(development|staging|production)$")
    browser: Optional[str] = Field(default=None, pattern="^(chromium|firefox|webkit)$")
    auth_type: Optional[str] = Field(default=None, pattern="^(none|basic|bearer|form|headers)$")
    auth_config: Optional[Dict[str, Any]] = None
    timeout_ms: Optional[int] = Field(default=None, ge=1000, le=120000)


class ApplicationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    project_id: int
    name: str
    base_url: str
    environment: str
    browser: str
    auth_type: str
    masked_auth_config: Dict[str, Any] = Field(default_factory=dict)
    timeout_ms: int
    connection_status: str
    last_checked_at: Optional[datetime]
    last_status_message: Optional[str]
    created_at: datetime
    updated_at: datetime


# --- Test Suites & Test Cases ---
class TestSuiteCreate(BaseModel):
    project_id: int
    application_id: Optional[int] = None
    name: str = Field(min_length=2, max_length=200)
    description: Optional[str] = None
    tags: List[str] = Field(default_factory=list)
    is_active: bool = True


class TestSuiteUpdate(BaseModel):
    application_id: Optional[int] = None
    name: Optional[str] = Field(default=None, min_length=2, max_length=200)
    description: Optional[str] = None
    tags: Optional[List[str]] = None
    is_active: Optional[bool] = None


class TestCaseCreate(BaseModel):
    project_id: int
    suite_id: int
    name: str = Field(min_length=2, max_length=200)
    description: Optional[str] = None
    script_path: Optional[str] = None
    script_content: str = Field(min_length=10)
    expected_result: Optional[str] = None
    is_enabled: bool = True
    timeout_seconds: int = Field(default=60, ge=5, le=300)


class TestCaseUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=200)
    description: Optional[str] = None
    script_content: Optional[str] = Field(default=None, min_length=10)
    expected_result: Optional[str] = None
    is_enabled: Optional[bool] = None
    timeout_seconds: Optional[int] = Field(default=None, ge=5, le=300)


class TestCaseOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    project_id: int
    suite_id: int
    name: str
    description: Optional[str]
    script_path: str
    script_content: str
    expected_result: Optional[str]
    execution_status: str
    is_enabled: bool
    timeout_seconds: int
    created_at: datetime
    updated_at: datetime


class TestSuiteOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    project_id: int
    application_id: Optional[int]
    name: str
    description: Optional[str]
    tags: List[str]
    is_active: bool
    created_at: datetime
    updated_at: datetime
    test_cases: List[TestCaseOut] = Field(default_factory=list)


# --- Executions ---
class ExecutionRequest(BaseModel):
    project_id: int
    suite_id: Optional[int] = None
    test_case_id: Optional[int] = None
    mode: str = Field(default="healing", pattern="^(baseline|healing)$")
    browser: Optional[str] = Field(default=None, pattern="^(chromium|firefox|webkit)$")
    trigger_source: str = Field(default="manual", pattern="^(manual|ci|api|schedule)$")
    commit_sha: Optional[str] = None
    branch: Optional[str] = None


class TestRunResultOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    run_id: int
    test_case_id: int
    test_case_name: Optional[str] = None
    status: str
    duration_ms: int
    error_message: Optional[str]
    failure_classification: Optional[str]
    logs: Optional[str]
    screenshot_id: Optional[int]
    screenshot_url: Optional[str] = None
    started_at: Optional[datetime]
    completed_at: Optional[datetime]
    created_at: datetime


class TestRunOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    run_code: str
    project_id: int
    project_name: Optional[str] = None
    suite_id: Optional[int]
    suite_name: Optional[str] = None
    triggered_by_id: Optional[int]
    trigger_source: str
    mode: str
    browser: str
    status: str
    total_tests: int
    passed_tests: int
    failed_tests: int
    healed_tests: int
    duration_ms: int
    logs: Optional[str]
    commit_sha: Optional[str]
    branch: Optional[str]
    started_at: Optional[datetime]
    completed_at: Optional[datetime]
    created_at: datetime
    results: List[TestRunResultOut] = Field(default_factory=list)


# --- Baselines ---
class ElementFingerprintCreate(BaseModel):
    project_id: int
    test_case_id: Optional[int] = None
    element_name: str = Field(min_length=1, max_length=200)
    tag_name: str = Field(min_length=1, max_length=50)
    element_id: Optional[str] = None
    css_classes: List[str] = Field(default_factory=list)
    inner_text: Optional[str] = None
    xpath: Optional[str] = None
    css_selector: Optional[str] = None
    aria_role: Optional[str] = None
    attributes: Dict[str, Any] = Field(default_factory=dict)
    bbox_x: float = 0.0
    bbox_y: float = 0.0
    bbox_width: float = 0.0
    bbox_height: float = 0.0
    viewport_width: float = 1280.0
    viewport_height: float = 720.0
    parent_tag: Optional[str] = None
    parent_id: Optional[str] = None
    children_count: int = 0
    children_tags: List[str] = Field(default_factory=list)
    page_url: str = Field(min_length=1, max_length=500)


class ElementFingerprintUpdate(BaseModel):
    element_name: Optional[str] = None
    tag_name: Optional[str] = None
    element_id: Optional[str] = None
    css_classes: Optional[List[str]] = None
    inner_text: Optional[str] = None
    xpath: Optional[str] = None
    css_selector: Optional[str] = None
    aria_role: Optional[str] = None
    attributes: Optional[Dict[str, Any]] = None
    parent_tag: Optional[str] = None
    parent_id: Optional[str] = None


class ElementFingerprintOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    project_id: int
    test_case_id: Optional[int]
    element_name: str
    version: int
    is_active: bool
    tag_name: str
    element_id: Optional[str]
    css_classes: List[str]
    inner_text: Optional[str]
    xpath: Optional[str]
    css_selector: Optional[str]
    aria_role: Optional[str]
    attributes: Dict[str, Any]
    bbox_x: float
    bbox_y: float
    bbox_width: float
    bbox_height: float
    viewport_width: float
    viewport_height: float
    parent_tag: Optional[str]
    parent_id: Optional[str]
    children_count: int
    children_tags: List[str]
    page_url: str
    screenshot_path: Optional[str]
    created_at: datetime
    updated_at: datetime


# --- Healing & History ---
class HealingEventOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    run_id: int
    run_result_id: Optional[int]
    project_id: int
    project_name: Optional[str] = None
    test_case_id: int
    test_case_name: Optional[str] = None
    fingerprint_id: Optional[int]
    element_name: str
    original_locator: str
    replacement_locator: Optional[str]
    confidence_score: float
    healing_type: str
    decision: str
    decision_reason: str
    failure_classification: str
    execution_result: str
    similarity_breakdown: Dict[str, Any]
    candidates: List[Dict[str, Any]]
    old_screenshot_path: Optional[str]
    new_screenshot_path: Optional[str]
    page_url: Optional[str]
    created_at: datetime


class ManualHealingAction(BaseModel):
    action: str = Field(pattern="^(approve|reject)$")
    replacement_locator: Optional[str] = None


class LocatorHistoryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    project_id: int
    test_case_id: Optional[int]
    fingerprint_id: Optional[int]
    healing_event_id: Optional[int]
    element_name: str
    previous_locator: str
    new_locator: str
    previous_fingerprint: Dict[str, Any]
    updated_fingerprint: Dict[str, Any]
    confidence_score: float
    change_reason: str
    created_at: datetime


# --- Configurations ---
class ThresholdSchema(BaseModel):
    confidence_threshold: float = Field(default=0.75, ge=0.0, le=1.0)
    ambiguity_margin: float = Field(default=0.05, ge=0.0, le=0.5)
    weight_text: float = Field(default=0.30, ge=0.0, le=1.0)
    weight_class: float = Field(default=0.20, ge=0.0, le=1.0)
    weight_attribute: float = Field(default=0.15, ge=0.0, le=1.0)
    weight_position: float = Field(default=0.15, ge=0.0, le=1.0)
    weight_parent: float = Field(default=0.10, ge=0.0, le=1.0)
    weight_role: float = Field(default=0.10, ge=0.0, le=1.0)
    weight_semantic: float = Field(default=0.00, ge=0.0, le=1.0)

    @field_validator("weight_semantic")
    @classmethod
    def check_weights_positive(cls, v: float, info) -> float:
        data = info.data
        total = (
            data.get("weight_text", 0.0)
            + data.get("weight_class", 0.0)
            + data.get("weight_attribute", 0.0)
            + data.get("weight_position", 0.0)
            + data.get("weight_parent", 0.0)
            + data.get("weight_role", 0.0)
            + v
        )
        if total <= 0:
            raise ValueError("Sum of similarity weights must be greater than 0.")
        return v


class ConfigurationUpdate(BaseModel):
    project_id: Optional[int] = None
    browser: str = Field(default="chromium", pattern="^(chromium|firefox|webkit)$")
    headless: bool = True
    execution_timeout_ms: int = Field(default=15000, ge=1000, le=120000)
    retry_attempts: int = Field(default=2, ge=0, le=5)
    retry_delay_ms: int = Field(default=500, ge=0, le=10000)
    capture_screenshots: bool = True
    baseline_update_policy: str = Field(default="auto_on_heal", pattern="^(auto_on_heal|manual_approval|never)$")
    enable_semantic_similarity: bool = False
    logging_level: str = Field(default="INFO", pattern="^(DEBUG|INFO|WARNING|ERROR)$")
    threshold: ThresholdSchema = Field(default_factory=ThresholdSchema)


class ThresholdOut(ThresholdSchema):
    model_config = ConfigDict(from_attributes=True)
    id: int
    configuration_id: int
    updated_at: datetime


class ConfigurationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    project_id: Optional[int]
    browser: str
    headless: bool
    execution_timeout_ms: int
    retry_attempts: int
    retry_delay_ms: int
    capture_screenshots: bool
    baseline_update_policy: str
    enable_semantic_similarity: bool
    logging_level: str
    threshold: Optional[ThresholdOut]
    created_at: datetime
    updated_at: datetime


# --- Reports ---
class ReportGenerateRequest(BaseModel):
    run_id: int
    format: str = Field(default="html", pattern="^(html|json|pdf)$")
    title: Optional[str] = None


class ReportOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    project_id: int
    run_id: int
    format: str
    title: str
    file_path: str
    summary_json: Dict[str, Any]
    generated_by_id: Optional[int]
    created_at: datetime


# --- Integrations ---
class IntegrationCreate(BaseModel):
    project_id: int
    provider: str = Field(default="github_actions", pattern="^(github_actions)$")
    repository_owner: str = Field(min_length=1, max_length=200)
    repository_name: str = Field(min_length=1, max_length=200)
    default_branch: str = Field(default="main", max_length=100)
    webhook_secret: Optional[str] = None
    api_token: Optional[str] = None
    workflow_path: str = Field(default=".github/workflows/self-healing-ci.yml", max_length=300)
    is_enabled: bool = True


class IntegrationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    project_id: int
    provider: str
    repository_owner: str
    repository_name: str
    default_branch: str
    workflow_path: str
    is_enabled: bool
    has_webhook_secret: bool = False
    has_api_token: bool = False
    last_triggered_at: Optional[datetime]
    last_status: Optional[str]
    created_at: datetime
    updated_at: datetime


class AuditLogOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    user_id: Optional[int]
    action: str
    resource_type: str
    resource_id: Optional[str]
    details: Dict[str, Any]
    ip_address: Optional[str]
    created_at: datetime
