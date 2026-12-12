from __future__ import annotations

import importlib.util
import threading
import time
from pathlib import Path

import httpx
import pytest
import uvicorn
from fastapi.testclient import TestClient

# Load demo-app/server.py as an in-process uvicorn server on an ephemeral local port
DEMO_SERVER_PATH = Path(__file__).resolve().parents[2] / "demo-app" / "server.py"
spec = importlib.util.spec_from_file_location("demo_server", DEMO_SERVER_PATH)
demo_mod = importlib.util.module_from_spec(spec)
assert spec and spec.loader
spec.loader.exec_module(demo_mod)


@pytest.fixture(scope="module")
def demo_app_url():
    config = uvicorn.Config(demo_mod.app, host="127.0.0.1", port=3901, log_level="error")
    server = uvicorn.Server(config)
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()

    url = "http://127.0.0.1:3901"
    for _ in range(30):
        try:
            r = httpx.get(f"{url}/health", timeout=1.0)
            if r.status_code == 200:
                break
        except Exception:
            time.sleep(0.2)

    yield url
    server.should_exit = True
    thread.join(timeout=3)


def _set_demo_mode(demo_url: str, mode: str) -> None:
    r = httpx.post(f"{demo_url}/api/mode", json={"mode": mode}, timeout=3.0)
    assert r.status_code == 200
    assert r.json()["mode"] == mode


def _create_project_with_case(client: TestClient, auth_headers: dict, demo_url: str, name: str, script: str):
    p = client.post(
        "/api/projects",
        headers=auth_headers,
        json={"name": name, "target_url": demo_url, "environment": "development", "browser_config": "chromium"},
    )
    assert p.status_code == 201
    proj_id = p.json()["id"]

    s = client.post(
        "/api/test-suites",
        headers=auth_headers,
        json={"project_id": proj_id, "name": f"{name} Suite"},
    )
    assert s.status_code == 201
    suite_id = s.json()["id"]

    tc = client.post(
        "/api/test-cases",
        headers=auth_headers,
        json={"project_id": proj_id, "suite_id": suite_id, "name": f"{name} Case", "script_content": script},
    )
    assert tc.status_code == 201
    return proj_id, suite_id, tc.json()["id"]


LOGIN_SCRIPT = """def run_test(page, base_url):
    page.goto(base_url, wait_until="domcontentloaded")
    page.fill("#username-input", "qa_lead", element_name="Username Input")
    page.fill("#password-input", "Secret123", element_name="Password Input")
    page.click("#login-btn", element_name="Sign In Button")
    banner = page.inner_text("#status-banner", element_name="Status Banner")
    assert "Authenticated successfully" in banner
"""

SETTINGS_SCRIPT = """def run_test(page, base_url):
    page.goto(base_url, wait_until="domcontentloaded")
    page.click("#save-settings-btn", element_name="Save Settings Button")
    banner = page.inner_text("#status-banner", element_name="Status Banner")
    assert "Preferences updated" in banner
"""

ORDER_SCRIPT = """def run_test(page, base_url):
    page.goto(base_url, wait_until="domcontentloaded")
    page.click("#submit-order-btn", element_name="Submit Order Button")
    banner = page.inner_text("#status-banner", element_name="Status Banner")
    assert "submitted successfully" in banner
"""

DELETE_SCRIPT = """def run_test(page, base_url):
    page.goto(base_url, wait_until="domcontentloaded")
    page.click("#delete-account-btn", element_name="Delete Account Button")
    banner = page.inner_text("#status-banner", element_name="Status Banner")
    assert "deletion confirmation" in banner.lower()
"""


@pytest.mark.parametrize(
    "mutation_mode",
    [
        "mutated_id",
        "mutated_classes",
        "mutated_xpath",
        "mutated_text",
        "mutated_position",
        "mutated_parent",
    ],
)
def test_e2e_self_healing_across_dom_mutations(
    client: TestClient, auth_headers: dict, demo_app_url: str, mutation_mode: str
):
    """Verify real Playwright baseline recording & self-healing for Scenarios 1-6."""
    _set_demo_mode(demo_app_url, "baseline")

    # Use XPath in mutated_xpath test so XPath change genuinely breaks original locator
    script = (
        """def run_test(page, base_url):
    page.goto(base_url, wait_until="domcontentloaded")
    page.fill("#username-input", "qa_lead", element_name="Username Input")
    page.click("xpath=//form[@id='login-form']/div[3]/button", element_name="Sign In Button")
    banner = page.inner_text("#status-banner", element_name="Status Banner")
    assert "Authenticated successfully" in banner
"""
        if mutation_mode == "mutated_xpath"
        else (
            """def run_test(page, base_url):
    page.goto(base_url, wait_until="domcontentloaded")
    page.click("button.btn-primary", element_name="Sign In Button")
    banner = page.inner_text("#status-banner", element_name="Status Banner")
    assert "Authenticated successfully" in banner
"""
            if mutation_mode == "mutated_classes"
            else (
                """def run_test(page, base_url):
    page.goto(base_url, wait_until="domcontentloaded")
    page.click("button:has-text('Sign In')", element_name="Sign In Button")
    banner = page.inner_text("#status-banner", element_name="Status Banner")
    assert "Authenticated successfully" in banner
"""
                if mutation_mode == "mutated_text"
                else (
                    """def run_test(page, base_url):
    page.goto(base_url, wait_until="domcontentloaded")
    page.click("form#login-form button[type='submit']", element_name="Sign In Button")
    banner = page.inner_text("#status-banner", element_name="Status Banner")
    assert "Authenticated successfully" in banner
"""
                    if mutation_mode == "mutated_parent"
                    else LOGIN_SCRIPT
                )
            )
        )
    )

    proj_id, suite_id, case_id = _create_project_with_case(
        client, auth_headers, demo_app_url, f"Proj_{mutation_mode}", script
    )

    # 1. Baseline execution
    b_run = client.post(
        "/api/executions?sync=true",
        headers=auth_headers,
        json={"project_id": proj_id, "suite_id": suite_id, "mode": "baseline"},
    )
    assert b_run.status_code == 202
    assert b_run.json()["status"] == "passed"

    # Verify baselines were persisted
    fps = client.get(f"/api/baselines?project_id={proj_id}", headers=auth_headers).json()
    assert len(fps) >= 1

    # 2. Mutate UI and execute in healing mode
    _set_demo_mode(demo_app_url, mutation_mode)
    h_run = client.post(
        "/api/executions?sync=true",
        headers=auth_headers,
        json={"project_id": proj_id, "suite_id": suite_id, "mode": "healing"},
    )
    assert h_run.status_code == 202
    h_data = h_run.json()

    if mutation_mode == "mutated_position":
        # Original ID still matches when only CSS position shifts; test passes cleanly
        assert h_data["status"] in ("passed", "healed")
    else:
        assert h_data["status"] == "healed"
        assert h_data["healed_tests"] == 1
        assert h_data["failed_tests"] == 0

        # Verify healing event & locator history were saved
        evs = client.get(f"/api/healing-events?project_id={proj_id}", headers=auth_headers).json()
        assert len(evs) >= 1
        assert evs[0]["decision"] == "auto_healed"
        assert evs[0]["execution_result"] == "retry_passed"

        hist = client.get(f"/api/locator-history?project_id={proj_id}", headers=auth_headers).json()
        assert len(hist) >= 1

        # Verify HTML, JSON, and PDF reports generate cleanly for the healed run
        for fmt in ("html", "json", "pdf"):
            rep = client.post(
                "/api/reports/generate",
                headers=auth_headers,
                json={"run_id": h_data["id"], "format": fmt},
            )
            assert rep.status_code == 201
            dl = client.get(f"/api/reports/{rep.json()['id']}/download", headers=auth_headers)
            assert dl.status_code == 200
            assert len(dl.content) > 100

    client.delete(f"/api/projects/{proj_id}", headers=auth_headers)


def test_e2e_removed_element_fails_genuinely(client: TestClient, auth_headers: dict, demo_app_url: str):
    """Scenario 7: When an element is genuinely removed, healing must NOT fabricate a false pass."""
    _set_demo_mode(demo_app_url, "baseline")
    proj_id, suite_id, _ = _create_project_with_case(
        client, auth_headers, demo_app_url, "RemovedElementProj", DELETE_SCRIPT
    )

    b_run = client.post(
        "/api/executions?sync=true",
        headers=auth_headers,
        json={"project_id": proj_id, "suite_id": suite_id, "mode": "baseline"},
    )
    assert b_run.json()["status"] == "passed"

    _set_demo_mode(demo_app_url, "removed")
    h_run = client.post(
        "/api/executions?sync=true",
        headers=auth_headers,
        json={"project_id": proj_id, "suite_id": suite_id, "mode": "healing"},
    )
    assert h_run.json()["status"] == "failed"
    assert h_run.json()["failed_tests"] == 1
    assert h_run.json()["healed_tests"] == 0

    client.delete(f"/api/projects/{proj_id}", headers=auth_headers)


def test_e2e_disabled_element_classified_not_healed(client: TestClient, auth_headers: dict, demo_app_url: str):
    """Scenario 8: When an element becomes disabled, FailureDetector classifies ELEMENT_HIDDEN_OR_DISABLED and refuses healing."""
    _set_demo_mode(demo_app_url, "baseline")
    proj_id, suite_id, _ = _create_project_with_case(
        client, auth_headers, demo_app_url, "DisabledElementProj", ORDER_SCRIPT
    )

    b_run = client.post(
        "/api/executions?sync=true",
        headers=auth_headers,
        json={"project_id": proj_id, "suite_id": suite_id, "mode": "baseline"},
    )
    assert b_run.json()["status"] == "passed"

    _set_demo_mode(demo_app_url, "disabled")
    h_run = client.post(
        "/api/executions?sync=true",
        headers=auth_headers,
        json={"project_id": proj_id, "suite_id": suite_id, "mode": "healing"},
    )
    data = h_run.json()
    assert data["status"] == "failed"
    assert data["results"][0]["failure_classification"] == "ELEMENT_HIDDEN_OR_DISABLED"

    evs = client.get(f"/api/healing-events?project_id={proj_id}", headers=auth_headers).json()
    assert len(evs) == 1
    assert evs[0]["decision"] == "not_eligible"

    client.delete(f"/api/projects/{proj_id}", headers=auth_headers)


def test_e2e_ambiguous_candidates_escalated(client: TestClient, auth_headers: dict, demo_app_url: str):
    """Scenario 9: Multiple nearly identical candidates trigger ambiguity escalation instead of silent replacement."""
    _set_demo_mode(demo_app_url, "baseline")
    proj_id, suite_id, _ = _create_project_with_case(
        client, auth_headers, demo_app_url, "AmbiguousProj", SETTINGS_SCRIPT
    )

    b_run = client.post(
        "/api/executions?sync=true",
        headers=auth_headers,
        json={"project_id": proj_id, "suite_id": suite_id, "mode": "baseline"},
    )
    assert b_run.json()["status"] == "passed"

    _set_demo_mode(demo_app_url, "ambiguous")
    h_run = client.post(
        "/api/executions?sync=true",
        headers=auth_headers,
        json={"project_id": proj_id, "suite_id": suite_id, "mode": "healing"},
    )
    data = h_run.json()
    assert data["status"] == "failed"

    evs = client.get(f"/api/healing-events?project_id={proj_id}", headers=auth_headers).json()
    assert len(evs) == 1
    assert evs[0]["decision"] == "escalated_ambiguous"
    assert len(evs[0]["candidates"]) >= 2

    client.delete(f"/api/projects/{proj_id}", headers=auth_headers)
