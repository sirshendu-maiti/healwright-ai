from __future__ import annotations

from fastapi.testclient import TestClient

from app.core.script_validator import ScriptValidationError, validate_playwright_script
from app.core.security import decrypt_secret, encrypt_secret, mask_secret_dict
from app.core.ssrf import UnsafeURLError, validate_target_url
from app.engine.decision_engine import HealingDecisionEngine, HealingDecisionType
from app.engine.similarity_engine import SimilarityEngine


def test_health_and_auth_flow(client: TestClient):
    res = client.get("/api/health")
    assert res.status_code == 200
    assert res.json()["status"] == "healthy"

    # Protected route rejects anonymous access
    unauth = client.get("/api/projects")
    assert unauth.status_code == 401

    # Register a new QA user
    reg = client.post(
        "/api/auth/register",
        json={
            "email": "qa.tester@example.com",
            "full_name": "QA Tester",
            "password": "Password123!",
            "role": "qa_engineer",
        },
    )
    assert reg.status_code == 201
    token = reg.json()["access_token"]

    me = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 200
    assert me.json()["email"] == "qa.tester@example.com"


def test_project_application_suite_crud_and_secret_masking(client: TestClient, auth_headers: dict):
    # Create project
    p_res = client.post(
        "/api/projects",
        headers=auth_headers,
        json={
            "name": "Billing Portal QA",
            "description": "E2E billing checks",
            "target_url": "https://example.com",
            "environment": "staging",
            "browser_config": "chromium",
        },
    )
    assert p_res.status_code == 201
    proj_id = p_res.json()["id"]

    # Register app with secret token; verify secret is NEVER returned raw
    a_res = client.post(
        "/api/applications",
        headers=auth_headers,
        json={
            "project_id": proj_id,
            "name": "Billing API UI",
            "base_url": "https://example.com",
            "environment": "staging",
            "browser": "chromium",
            "auth_type": "bearer",
            "auth_config": {"token": "super-secret-jwt-999"},
            "timeout_ms": 12000,
        },
    )
    assert a_res.status_code == 201
    app_data = a_res.json()
    assert "super-secret-jwt-999" not in str(app_data)
    assert app_data["masked_auth_config"]["token"] == "••••••••"

    # Create suite & test case
    s_res = client.post(
        "/api/test-suites",
        headers=auth_headers,
        json={"project_id": proj_id, "application_id": app_data["id"], "name": "Smoke Suite"},
    )
    assert s_res.status_code == 201
    suite_id = s_res.json()["id"]

    tc_res = client.post(
        "/api/test-cases",
        headers=auth_headers,
        json={
            "project_id": proj_id,
            "suite_id": suite_id,
            "name": "Open Home",
            "script_content": "def run_test(page, base_url):\n    page.goto(base_url)\n",
        },
    )
    assert tc_res.status_code == 201

    # Cleanup
    assert client.delete(f"/api/projects/{proj_id}", headers=auth_headers).status_code == 204


def test_ssrf_and_script_security_validators():
    # Block metadata IP and file scheme
    try:
        validate_target_url("http://169.254.169.254/latest/meta-data/")
        assert False, "Metadata URL should be blocked"
    except UnsafeURLError:
        pass

    try:
        validate_target_url("file:///etc/passwd")
        assert False, "file:// URL should be blocked"
    except UnsafeURLError:
        pass

    # Block dangerous Python imports & calls
    for bad_script in [
        "import subprocess\ndef run_test(page, base_url): pass",
        "import os\ndef run_test(page, base_url): pass",
        "def run_test(page, base_url):\n    eval('1+1')",
        "def something_else(): pass",
    ]:
        try:
            validate_playwright_script(bad_script)
            assert False, f"Script should be rejected: {bad_script}"
        except ScriptValidationError:
            pass

    # Secret encryption round-trip & masking
    token = encrypt_secret({"password": "my-secret-password", "user": "qa"})
    assert "my-secret-password" not in token
    plain = decrypt_secret(token)
    assert plain["password"] == "my-secret-password"
    masked = mask_secret_dict(plain)
    assert masked["password"] == "••••••••"
    assert masked["user"] == "qa"


def test_similarity_weights_and_decision_engine():
    baseline = {
        "tag_name": "button",
        "element_id": "login-btn",
        "css_classes": ["btn", "btn-primary"],
        "inner_text": "Sign In",
        "aria_role": "button",
        "attributes": {"type": "submit", "name": "login"},
        "bbox_x": 100.0,
        "bbox_y": 200.0,
        "bbox_width": 120.0,
        "bbox_height": 40.0,
        "viewport_width": 1280.0,
        "viewport_height": 720.0,
        "parent_tag": "form",
        "parent_id": "login-form",
    }

    good_candidate = {
        "tag_name": "button",
        "element_id": "signin-submit-btn",
        "css_classes": ["btn", "btn-primary"],
        "inner_text": "Sign In",
        "css_selector": "#signin-submit-btn",
        "xpath": "//*[@id='signin-submit-btn']",
        "aria_role": "button",
        "attributes": {"type": "submit", "name": "login"},
        "bbox_x": 105.0,
        "bbox_y": 205.0,
        "bbox_width": 120.0,
        "bbox_height": 40.0,
        "viewport_width": 1280.0,
        "viewport_height": 720.0,
        "parent_tag": "form",
        "parent_id": "login-form",
        "is_visible": True,
        "is_enabled": True,
    }

    weak_candidate = {
        **good_candidate,
        "element_id": "unrelated-cancel",
        "css_classes": ["link-muted"],
        "inner_text": "Cancel Order",
        "css_selector": "#unrelated-cancel",
        "attributes": {"type": "button"},
        "bbox_x": 900.0,
        "bbox_y": 600.0,
        "parent_tag": "footer",
        "parent_id": "page-footer",
    }

    weights = {
        "weight_text": 0.30,
        "weight_class": 0.20,
        "weight_attribute": 0.15,
        "weight_position": 0.15,
        "weight_parent": 0.10,
        "weight_role": 0.10,
        "weight_semantic": 0.00,
    }
    ranked = SimilarityEngine.rank_candidates(baseline, [weak_candidate, good_candidate], weights)
    assert len(ranked) == 2
    assert ranked[0]["locator"] == "#signin-submit-btn"
    assert 0.75 <= ranked[0]["confidence_score"] <= 1.0

    dec = HealingDecisionEngine.evaluate(ranked, confidence_threshold=0.75, ambiguity_margin=0.05)
    assert dec.decision == HealingDecisionType.AUTO_HEALED
    assert dec.should_retry is True

    # Ambiguous candidates escalation
    dup_a = {**good_candidate, "css_selector": "#dup-1"}
    dup_b = {**good_candidate, "css_selector": "#dup-2", "bbox_x": 115.0}
    ranked_amb = SimilarityEngine.rank_candidates(baseline, [dup_a, dup_b], weights)
    dec_amb = HealingDecisionEngine.evaluate(ranked_amb, confidence_threshold=0.75, ambiguity_margin=0.05)
    assert dec_amb.decision == HealingDecisionType.ESCALATED_AMBIGUOUS
    assert dec_amb.should_retry is False

    # Low confidence rejection
    ranked_low = SimilarityEngine.rank_candidates(baseline, [weak_candidate], weights)
    dec_low = HealingDecisionEngine.evaluate(ranked_low, confidence_threshold=0.75, ambiguity_margin=0.05)
    assert dec_low.decision == HealingDecisionType.REJECTED_LOW_CONFIDENCE
    assert dec_low.should_retry is False

    # Empty candidates
    dec_empty = HealingDecisionEngine.evaluate([], confidence_threshold=0.75, ambiguity_margin=0.05)
    assert dec_empty.decision == HealingDecisionType.UNHEALED_NO_CANDIDATES


def test_configuration_update_and_restore(client: TestClient, auth_headers: dict):
    res = client.get("/api/configurations", headers=auth_headers)
    assert res.status_code == 200
    assert res.json()["threshold"]["confidence_threshold"] == 0.75

    upd = client.put(
        "/api/configurations",
        headers=auth_headers,
        json={
            "browser": "chromium",
            "headless": True,
            "execution_timeout_ms": 10000,
            "retry_attempts": 3,
            "retry_delay_ms": 250,
            "capture_screenshots": True,
            "baseline_update_policy": "auto_on_heal",
            "enable_semantic_similarity": False,
            "logging_level": "DEBUG",
            "threshold": {
                "confidence_threshold": 0.80,
                "ambiguity_margin": 0.05,
                "weight_text": 0.35,
                "weight_class": 0.15,
                "weight_attribute": 0.15,
                "weight_position": 0.15,
                "weight_parent": 0.10,
                "weight_role": 0.10,
                "weight_semantic": 0.00,
            },
        },
    )
    assert upd.status_code == 200
    assert upd.json()["threshold"]["confidence_threshold"] == 0.80

    restored = client.post("/api/configurations/restore-defaults", headers=auth_headers)
    assert restored.status_code == 200
    assert restored.json()["threshold"]["confidence_threshold"] == 0.75
