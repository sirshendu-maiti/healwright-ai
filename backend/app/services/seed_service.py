from __future__ import annotations

from pathlib import Path

from sqlalchemy.orm import Session

from app.core.config import SCRIPTS_DIR, get_settings
from app.core.security import hash_password
from app.models import (
    Application,
    Configuration,
    Integration,
    Project,
    TestCase,
    TestSuite,
    Threshold,
    User,
)

DEMO_LOGIN_SCRIPT = '''def run_test(page, base_url):
    """Verify user authentication flow against ShopPulse Demo App."""
    page.goto(base_url, wait_until="domcontentloaded")
    page.fill("#username-input", "qa_lead", element_name="Username Input")
    page.fill("#password-input", "SecurePass123", element_name="Password Input")
    page.click("#login-btn", element_name="Sign In Button")
    banner_text = page.inner_text("#status-banner", element_name="Status Banner")
    assert "Authenticated successfully" in banner_text, f"Expected auth banner, got: {banner_text}"
'''

DEMO_SETTINGS_SCRIPT = '''def run_test(page, base_url):
    """Verify workspace settings save flow (also tests healing & ambiguity)."""
    page.goto(base_url, wait_until="domcontentloaded")
    page.fill("#org-name-input", "HealWright Enterprise QA", element_name="Workspace Name Input")
    page.click("#save-settings-btn", element_name="Save Settings Button")
    banner_text = page.inner_text("#status-banner", element_name="Status Banner")
    assert "Preferences updated" in banner_text, f"Unexpected banner text: {banner_text}"
'''

DEMO_ORDER_SCRIPT = '''def run_test(page, base_url):
    """Verify order submission action (detects disabled state without false healing)."""
    page.goto(base_url, wait_until="domcontentloaded")
    page.click("#submit-order-btn", element_name="Submit Order Button")
    banner_text = page.inner_text("#status-banner", element_name="Status Banner")
    assert "submitted successfully" in banner_text, f"Order confirmation missing: {banner_text}"
'''

DEMO_DELETE_SCRIPT = '''def run_test(page, base_url):
    """Verify account deletion button (detects genuine element removal without healing)."""
    page.goto(base_url, wait_until="domcontentloaded")
    page.click("#delete-account-btn", element_name="Delete Account Button")
    banner_text = page.inner_text("#status-banner", element_name="Status Banner")
    assert "deletion confirmation" in banner_text.lower()
'''


def ensure_seed_data(db: Session) -> None:
    settings = get_settings()

    # 1. Default admin user
    admin = db.query(User).filter(User.email == settings.ADMIN_EMAIL.lower()).first()
    if admin is None:
        admin = User(
            email=settings.ADMIN_EMAIL.lower(),
            full_name="Principal QA Architect",
            hashed_password=hash_password(settings.ADMIN_PASSWORD),
            role="admin",
            is_active=True,
        )
        db.add(admin)
        db.flush()

    # 2. Global default configuration + threshold
    global_cfg = db.query(Configuration).filter(Configuration.project_id.is_(None)).first()
    if global_cfg is None:
        global_cfg = Configuration(
            project_id=None,
            browser="chromium",
            headless=True,
            execution_timeout_ms=15000,
            retry_attempts=2,
            retry_delay_ms=500,
            capture_screenshots=True,
            baseline_update_policy="auto_on_heal",
            enable_semantic_similarity=settings.ENABLE_SEMANTIC_SIMILARITY,
            logging_level="INFO",
        )
        db.add(global_cfg)
        db.flush()
        db.add(Threshold(configuration_id=global_cfg.id))

    # 3. Preconfigured Demo Project (only created when no projects exist yet)
    if db.query(Project).count() == 0:
        project = Project(
            name="ShopPulse Demo Portal",
            description=(
                "Preconfigured demonstration project targeting the ShopPulse Demo Web Application. "
                "Run in Baseline mode first, then toggle UI mutations in the Demo App and re-run in Healing mode."
            ),
            target_url=settings.DEMO_APP_URL,
            environment="development",
            repository_url="https://github.com/healwright-demo/shoppulse-web",
            browser_config="chromium",
            owner_id=admin.id,
        )
        db.add(project)
        db.flush()

        app = Application(
            project_id=project.id,
            name="ShopPulse Web Frontend",
            base_url=settings.DEMO_APP_URL,
            environment="development",
            browser="chromium",
            auth_type="none",
            timeout_ms=15000,
            connection_status="unknown",
        )
        db.add(app)
        db.flush()

        suite = TestSuite(
            project_id=project.id,
            application_id=app.id,
            name="ShopPulse Self-Healing Validation Suite",
            description="End-to-end Playwright suite exercising login, settings, order submission, and deletion flows.",
            tags=["smoke", "self-healing", "demo"],
            is_active=True,
        )
        db.add(suite)
        db.flush()

        SCRIPTS_DIR.mkdir(parents=True, exist_ok=True)
        demo_cases = [
            (
                "User Authentication Flow",
                "Logs into ShopPulse and verifies the authentication status banner.",
                "demo_login_flow.py",
                DEMO_LOGIN_SCRIPT,
                "Welcome banner displays 'Authenticated successfully'",
            ),
            (
                "Workspace Settings Update",
                "Updates workspace name and clicks Save Settings.",
                "demo_settings_flow.py",
                DEMO_SETTINGS_SCRIPT,
                "Banner confirms 'Preferences updated'",
            ),
            (
                "Order Submission Guard",
                "Submits an order; used to verify disabled elements are NOT falsely healed.",
                "demo_order_flow.py",
                DEMO_ORDER_SCRIPT,
                "Banner confirms 'Order #ORD-4092 submitted successfully'",
            ),
            (
                "Account Deletion Flow",
                "Clicks Delete Account; used to verify removed elements fail genuinely.",
                "demo_delete_flow.py",
                DEMO_DELETE_SCRIPT,
                "Banner confirms deletion modal opened",
            ),
        ]

        for name, desc, filename, content, expected in demo_cases:
            (SCRIPTS_DIR / filename).write_text(content, encoding="utf-8")
            db.add(
                TestCase(
                    project_id=project.id,
                    suite_id=suite.id,
                    name=name,
                    description=desc,
                    script_path=f"scripts/{filename}",
                    script_content=content,
                    expected_result=expected,
                    execution_status="idle",
                    is_enabled=True,
                    timeout_seconds=60,
                )
            )

        db.add(
            Integration(
                project_id=project.id,
                provider="github_actions",
                repository_owner="healwright-demo",
                repository_name="shoppulse-web",
                default_branch="main",
                workflow_path=".github/workflows/self-healing-ci.yml",
                is_enabled=True,
            )
        )

    db.commit()
