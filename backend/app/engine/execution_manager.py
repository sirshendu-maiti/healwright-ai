from __future__ import annotations

import builtins
import time
import traceback
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from playwright.sync_api import sync_playwright
from sqlalchemy.orm import Session

from app.core.script_validator import ScriptValidationError, validate_playwright_script
from app.core.security import decrypt_secret
from app.core.ssrf import UnsafeURLError, validate_target_url
from app.db.session import SessionLocal
from app.engine.failure_detector import FailureClassification
from app.engine.playwright_wrapper import SelfHealingContext, SelfHealingPage
from app.models import (
    Application,
    Configuration,
    Project,
    Screenshot,
    TestCase,
    TestRun,
    TestRunResult,
    TestSuite,
)

_EXECUTOR = ThreadPoolExecutor(max_workers=3, thread_name_prefix="pw-worker")

SAFE_BUILTINS = {
    "abs": builtins.abs,
    "all": builtins.all,
    "any": builtins.any,
    "bool": builtins.bool,
    "dict": builtins.dict,
    "enumerate": builtins.enumerate,
    "float": builtins.float,
    "int": builtins.int,
    "len": builtins.len,
    "list": builtins.list,
    "max": builtins.max,
    "min": builtins.min,
    "print": builtins.print,
    "range": builtins.range,
    "round": builtins.round,
    "set": builtins.set,
    "sorted": builtins.sorted,
    "str": builtins.str,
    "sum": builtins.sum,
    "tuple": builtins.tuple,
    "zip": builtins.zip,
    "AssertionError": builtins.AssertionError,
    "Exception": builtins.Exception,
    "ValueError": builtins.ValueError,
    "RuntimeError": builtins.RuntimeError,
    "True": True,
    "False": False,
    "None": None,
}


def load_effective_configuration(db: Session, project_id: int) -> Dict[str, Any]:
    cfg = db.query(Configuration).filter(Configuration.project_id == project_id).first()
    if cfg is None:
        cfg = db.query(Configuration).filter(Configuration.project_id.is_(None)).first()

    if cfg is None:
        return {
            "browser": "chromium",
            "headless": True,
            "execution_timeout_ms": 15000,
            "retry_attempts": 2,
            "retry_delay_ms": 500,
            "capture_screenshots": True,
            "baseline_update_policy": "auto_on_heal",
            "enable_semantic_similarity": False,
            "logging_level": "INFO",
            "confidence_threshold": 0.75,
            "ambiguity_margin": 0.05,
            "weights": {
                "weight_text": 0.30,
                "weight_class": 0.20,
                "weight_attribute": 0.15,
                "weight_position": 0.15,
                "weight_parent": 0.10,
                "weight_role": 0.10,
                "weight_semantic": 0.00,
            },
        }

    th = cfg.threshold
    return {
        "browser": cfg.browser,
        "headless": cfg.headless,
        "execution_timeout_ms": cfg.execution_timeout_ms,
        "retry_attempts": cfg.retry_attempts,
        "retry_delay_ms": cfg.retry_delay_ms,
        "capture_screenshots": cfg.capture_screenshots,
        "baseline_update_policy": cfg.baseline_update_policy,
        "enable_semantic_similarity": cfg.enable_semantic_similarity,
        "logging_level": cfg.logging_level,
        "confidence_threshold": th.confidence_threshold if th else 0.75,
        "ambiguity_margin": th.ambiguity_margin if th else 0.05,
        "weights": {
            "weight_text": th.weight_text if th else 0.30,
            "weight_class": th.weight_class if th else 0.20,
            "weight_attribute": th.weight_attribute if th else 0.15,
            "weight_position": th.weight_position if th else 0.15,
            "weight_parent": th.weight_parent if th else 0.10,
            "weight_role": th.weight_role if th else 0.10,
            "weight_semantic": th.weight_semantic if th else 0.00,
        },
    }


def _launch_browser(pw: Any, browser_name: str, headless: bool):
    name = (browser_name or "chromium").lower()
    if name == "firefox":
        return pw.firefox.launch(headless=headless)
    if name == "webkit":
        return pw.webkit.launch(headless=headless)
    try:
        return pw.chromium.launch(headless=headless)
    except Exception:
        return pw.chromium.launch(headless=headless, channel="chromium")


def _execute_run_sync(run_id: int, test_case_ids: List[int]) -> None:
    db = SessionLocal()
    try:
        run = db.get(TestRun, run_id)
        if not run:
            return

        project = db.get(Project, run.project_id)
        if not project:
            run.status = "error"
            run.logs = "Project not found."
            db.commit()
            return

        eff_cfg = load_effective_configuration(db, project.id)
        browser_name = run.browser or eff_cfg["browser"] or project.browser_config or "chromium"

        # Determine base URL & optional app auth
        base_url = project.target_url
        app: Optional[Application] = None
        if run.suite_id:
            suite = db.get(TestSuite, run.suite_id)
            if suite and suite.application_id:
                app = db.get(Application, suite.application_id)
        if app is None:
            app = db.query(Application).filter(Application.project_id == project.id).first()
        if app:
            base_url = app.base_url

        try:
            validate_target_url(base_url)
        except UnsafeURLError as exc:
            run.status = "error"
            run.logs = f"Blocked target URL: {exc}"
            run.completed_at = datetime.now(timezone.utc)
            db.commit()
            return

        extra_headers: Dict[str, str] = {}
        http_credentials: Optional[Dict[str, str]] = None
        if app and app.encrypted_auth_config:
            auth_cfg = decrypt_secret(app.encrypted_auth_config)
            if app.auth_type == "bearer" and auth_cfg.get("token"):
                extra_headers["Authorization"] = f"Bearer {auth_cfg['token']}"
            elif app.auth_type == "basic" and auth_cfg.get("username"):
                http_credentials = {
                    "username": str(auth_cfg.get("username", "")),
                    "password": str(auth_cfg.get("password", "")),
                }
            elif app.auth_type == "headers" and isinstance(auth_cfg.get("headers"), dict):
                extra_headers.update({str(k): str(v) for k, v in auth_cfg["headers"].items()})

        run.status = "running"
        run.started_at = datetime.now(timezone.utc)
        db.commit()

        run_logs: List[str] = [
            f"[RUN {run.run_code}] Starting execution in '{run.mode}' mode using {browser_name} against {base_url}"
        ]
        passed_count = 0
        failed_count = 0
        healed_count = 0
        run_start = time.perf_counter()

        test_cases = (
            db.query(TestCase)
            .filter(TestCase.id.in_(test_case_ids))
            .order_by(TestCase.id.asc())
            .all()
        )

        with sync_playwright() as pw:
            browser = _launch_browser(pw, browser_name, headless=eff_cfg["headless"])
            try:
                for tc in test_cases:
                    if not tc.is_enabled:
                        continue
                    tc_logs: List[str] = []

                    def log_fn(msg: str) -> None:
                        ts = datetime.now(timezone.utc).strftime("%H:%M:%S")
                        line = f"[{ts}] {msg}"
                        tc_logs.append(line)
                        run_logs.append(f"[{tc.name}] {line}")

                    tc_start = time.perf_counter()
                    started_at = datetime.now(timezone.utc)

                    context_kwargs: Dict[str, Any] = {
                        "viewport": {"width": 1280, "height": 720},
                    }
                    if extra_headers:
                        context_kwargs["extra_http_headers"] = extra_headers
                    if http_credentials:
                        context_kwargs["http_credentials"] = http_credentials

                    b_ctx = browser.new_context(**context_kwargs)
                    raw_page = b_ctx.new_page()
                    raw_page.set_default_timeout(eff_cfg["execution_timeout_ms"])

                    healing_ctx = SelfHealingContext(
                        db=db,
                        project_id=project.id,
                        run_id=run.id,
                        test_case_id=tc.id,
                        mode=run.mode,
                        timeout_ms=eff_cfg["execution_timeout_ms"],
                        retry_attempts=eff_cfg["retry_attempts"],
                        retry_delay_ms=eff_cfg["retry_delay_ms"],
                        capture_screenshots=eff_cfg["capture_screenshots"],
                        baseline_update_policy=eff_cfg["baseline_update_policy"],
                        enable_semantic_similarity=eff_cfg["enable_semantic_similarity"],
                        confidence_threshold=eff_cfg["confidence_threshold"],
                        ambiguity_margin=eff_cfg["ambiguity_margin"],
                        weights=eff_cfg["weights"],
                        log_fn=log_fn,
                    )
                    wrapped_page = SelfHealingPage(raw_page, healing_ctx)

                    status = "passed"
                    error_message: Optional[str] = None
                    failure_class: Optional[str] = None

                    try:
                        validate_playwright_script(tc.script_content)
                        namespace: Dict[str, Any] = {
                            "__builtins__": SAFE_BUILTINS,
                            "print": lambda *args: log_fn(" ".join(str(a) for a in args)),
                        }
                        compiled = compile(tc.script_content, f"test_case_{tc.id}.py", "exec")
                        exec(compiled, namespace, namespace)
                        fn = namespace.get("run_test")
                        if not callable(fn):
                            raise ScriptValidationError("Missing callable `run_test(page, base_url)`.")
                        fn(wrapped_page, base_url)

                        if healing_ctx.healed_count > 0:
                            status = "healed"
                            healed_count += 1
                            tc.execution_status = "healed"
                        else:
                            status = "passed"
                            passed_count += 1
                            tc.execution_status = "passed"

                    except Exception as exc:
                        status = "failed"
                        failed_count += 1
                        tc.execution_status = "failed"
                        error_message = f"{type(exc).__name__}: {exc}"
                        failure_class = healing_ctx.failed_classification or (
                            FailureClassification.GENUINE_APPLICATION_ERROR
                            if isinstance(exc, AssertionError)
                            else FailureClassification.NETWORK_OR_EXECUTION_ERROR
                        )
                        log_fn(f"[TEST FAILED] {error_message}")
                        log_fn(traceback.format_exc(limit=4))

                    finally:
                        duration_ms = int((time.perf_counter() - tc_start) * 1000)
                        completed_at = datetime.now(timezone.utc)
                        # Link latest screenshot for this test case in this run if any
                        latest_shot = (
                            db.query(Screenshot)
                            .filter(Screenshot.run_id == run.id, Screenshot.test_case_id == tc.id)
                            .order_by(Screenshot.id.desc())
                            .first()
                        )
                        b_ctx.close()

                        result_row = TestRunResult(
                            run_id=run.id,
                            test_case_id=tc.id,
                            status=status,
                            duration_ms=duration_ms,
                            error_message=error_message,
                            failure_classification=failure_class,
                            logs="\n".join(tc_logs),
                            screenshot_id=latest_shot.id if latest_shot else None,
                            started_at=started_at,
                            completed_at=completed_at,
                        )
                        db.add(result_row)
                        db.flush()
                        for ev in healing_ctx.healing_events:
                            ev.run_result_id = result_row.id
                        db.commit()

            finally:
                browser.close()

        run.total_tests = passed_count + failed_count + healed_count
        run.passed_tests = passed_count
        run.failed_tests = failed_count
        run.healed_tests = healed_count
        run.duration_ms = int((time.perf_counter() - run_start) * 1000)
        run.completed_at = datetime.now(timezone.utc)
        if failed_count > 0:
            run.status = "failed"
        elif healed_count > 0:
            run.status = "healed"
        else:
            run.status = "passed"
        run_logs.append(
            f"[RUN {run.run_code}] Completed: status={run.status} total={run.total_tests} passed={passed_count} healed={healed_count} failed={failed_count}"
        )
        run.logs = "\n".join(run_logs)
        db.commit()
    except Exception as fatal_exc:
        try:
            run = db.get(TestRun, run_id)
            if run:
                run.status = "error"
                run.logs = f"Fatal execution worker error: {fatal_exc}\n{traceback.format_exc()}"
                run.completed_at = datetime.now(timezone.utc)
                db.commit()
        except Exception:
            pass
    finally:
        db.close()


class ExecutionManager:
    """Schedules and executes Playwright test runs safely on background worker threads."""

    @staticmethod
    def start_run_async(run_id: int, test_case_ids: List[int]) -> None:
        _EXECUTOR.submit(_execute_run_sync, run_id, test_case_ids)

    @staticmethod
    def run_blocking(run_id: int, test_case_ids: List[int]) -> None:
        future = _EXECUTOR.submit(_execute_run_sync, run_id, test_case_ids)
        future.result()
