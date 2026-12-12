from __future__ import annotations

import re
import time
from typing import Any, Callable, Dict, List, Optional

from sqlalchemy.orm import Session

from app.engine.decision_engine import HealingDecisionEngine, HealingDecisionType
from app.engine.dom_scanner import DOMScanner
from app.engine.failure_detector import FailureClassification, FailureDetector
from app.engine.fingerprinter import (
    capture_screenshot,
    fingerprint_to_dict,
    get_active_baseline,
    record_baseline_fingerprint,
    update_baseline_after_heal,
)
from app.engine.similarity_engine import SimilarityEngine
from app.models import HealingEvent


def derive_element_name(selector: str, explicit_name: Optional[str] = None) -> str:
    if explicit_name and explicit_name.strip():
        return explicit_name.strip()
    cleaned = selector.strip()
    cleaned = re.sub(r"^(xpath=|css=|text=)", "", cleaned)
    return cleaned[:180]


class SelfHealingContext:
    def __init__(
        self,
        db: Session,
        project_id: int,
        run_id: int,
        test_case_id: int,
        mode: str,
        timeout_ms: int,
        retry_attempts: int,
        retry_delay_ms: int,
        capture_screenshots: bool,
        baseline_update_policy: str,
        enable_semantic_similarity: bool,
        confidence_threshold: float,
        ambiguity_margin: float,
        weights: Dict[str, float],
        log_fn: Callable[[str], None],
    ):
        self.db = db
        self.project_id = project_id
        self.run_id = run_id
        self.test_case_id = test_case_id
        self.mode = mode  # "baseline" | "healing"
        self.timeout_ms = timeout_ms
        self.retry_attempts = retry_attempts
        self.retry_delay_ms = retry_delay_ms
        self.capture_screenshots = capture_screenshots
        self.baseline_update_policy = baseline_update_policy
        self.enable_semantic_similarity = enable_semantic_similarity
        self.confidence_threshold = confidence_threshold
        self.ambiguity_margin = ambiguity_margin
        self.weights = weights
        self.log = log_fn

        self.healed_count = 0
        self.failed_classification: Optional[str] = None
        self.recorded_elements: set[str] = set()
        self.session_healed_map: Dict[str, str] = {}
        self.healing_events: List[HealingEvent] = []


class SelfHealingLocator:
    def __init__(
        self,
        healing_page: "SelfHealingPage",
        selector: str,
        element_name: Optional[str] = None,
    ):
        self._hp = healing_page
        self._selector = selector
        self._element_name = derive_element_name(selector, element_name)
        self._raw = healing_page._page.locator(selector)

    def _run_action(
        self,
        action_name: str,
        fn: Callable[[Any, int], Any],
        needs_actionable: bool = True,
    ) -> Any:
        ctx = self._hp._ctx
        page = self._hp._page

        active_selector = ctx.session_healed_map.get(self._selector, self._selector)
        loc = page.locator(active_selector)

        # In baseline mode, capture element fingerprint before executing the interaction
        if ctx.mode == "baseline":
            try:
                loc.first.wait_for(state="attached", timeout=ctx.timeout_ms)
                if self._element_name not in ctx.recorded_elements:
                    fp = record_baseline_fingerprint(
                        db=ctx.db,
                        project_id=ctx.project_id,
                        test_case_id=ctx.test_case_id,
                        element_name=self._element_name,
                        original_locator=self._selector,
                        page=page,
                        locator=loc,
                        capture_screenshots=ctx.capture_screenshots,
                        run_id=ctx.run_id,
                    )
                    if fp:
                        ctx.recorded_elements.add(self._element_name)
                        ctx.log(f"[BASELINE] Recorded fingerprint v{fp.version} for '{self._element_name}' ({self._selector})")
            except Exception:
                # Let the actual action raise the real Playwright error if element truly doesn't exist
                pass
            return fn(loc, ctx.timeout_ms)

        # In healing mode, probe with shorter timeout first when a baseline exists so healing reacts swiftly
        baseline = get_active_baseline(
            ctx.db,
            project_id=ctx.project_id,
            test_case_id=ctx.test_case_id,
            element_name=self._element_name,
            original_locator=self._selector,
        )
        probe_timeout = min(ctx.timeout_ms, 3000) if baseline else ctx.timeout_ms

        try:
            result = fn(loc, probe_timeout)
            # Optionally capture baseline if none existed yet during a passing run
            if baseline is None and self._element_name not in ctx.recorded_elements:
                fp = record_baseline_fingerprint(
                    db=ctx.db,
                    project_id=ctx.project_id,
                    test_case_id=ctx.test_case_id,
                    element_name=self._element_name,
                    original_locator=self._selector,
                    page=page,
                    locator=loc,
                    capture_screenshots=ctx.capture_screenshots,
                    run_id=ctx.run_id,
                )
                if fp:
                    ctx.recorded_elements.add(self._element_name)
                    ctx.log(f"[BASELINE] Auto-captured initial fingerprint for '{self._element_name}'")
            return result

        except Exception as exc:
            ctx.log(f"[FAILURE DETECTED] Action '{action_name}' failed on '{active_selector}': {str(exc).splitlines()[0]}")
            analysis = FailureDetector.classify(page, active_selector, exc)
            ctx.failed_classification = analysis.classification
            ctx.log(f"[FAILURE CLASSIFIER] Classification={analysis.classification} | Eligible={analysis.eligible_for_healing} | {analysis.reason}")

            old_shot = (
                capture_screenshot(
                    page=page,
                    db=ctx.db,
                    project_id=ctx.project_id,
                    run_id=ctx.run_id,
                    test_case_id=ctx.test_case_id,
                    kind="failure",
                    caption=f"Failure on {active_selector}",
                )
                if ctx.capture_screenshots
                else None
            )

            if not analysis.eligible_for_healing:
                # Record non-eligible failure event for observability if baseline existed
                if baseline is not None:
                    ev = HealingEvent(
                        run_id=ctx.run_id,
                        project_id=ctx.project_id,
                        test_case_id=ctx.test_case_id,
                        fingerprint_id=baseline.id,
                        element_name=self._element_name,
                        original_locator=active_selector,
                        replacement_locator=None,
                        confidence_score=0.0,
                        healing_type="none",
                        decision=HealingDecisionType.NOT_ELIGIBLE,
                        decision_reason=analysis.reason,
                        failure_classification=analysis.classification,
                        execution_result="not_retried",
                        similarity_breakdown={},
                        candidates=[],
                        old_screenshot_path=old_shot,
                        page_url=analysis.current_url,
                    )
                    ctx.db.add(ev)
                    ctx.db.flush()
                    ctx.healing_events.append(ev)
                raise

            if baseline is None:
                ctx.log(f"[HEALING SKIPPED] No baseline fingerprint found for '{self._element_name}'. Run test in baseline mode first.")
                raise

            # Scan current DOM & score candidates
            ctx.log(f"[DOM SCANNER] Scanning interactive elements on {analysis.current_url}...")
            scanned = DOMScanner.scan(page)
            ctx.log(f"[DOM SCANNER] Found {len(scanned)} interactive candidate elements.")

            base_dict = fingerprint_to_dict(baseline)
            ranked = SimilarityEngine.rank_candidates(
                baseline=base_dict,
                candidates=scanned,
                weights=ctx.weights,
                enable_semantic=ctx.enable_semantic_similarity,
                top_k=5,
            )

            decision = HealingDecisionEngine.evaluate(
                ranked_candidates=ranked,
                confidence_threshold=ctx.confidence_threshold,
                ambiguity_margin=ctx.ambiguity_margin,
            )
            ctx.log(
                f"[DECISION ENGINE] Decision={decision.decision} | TopScore={decision.confidence_score:.4f} | {decision.reason}"
            )

            # Strip raw DOM payload before persisting candidate list JSON
            stored_candidates = [
                {k: v for k, v in c.items() if k != "raw"}
                for c in ranked
            ]

            event = HealingEvent(
                run_id=ctx.run_id,
                project_id=ctx.project_id,
                test_case_id=ctx.test_case_id,
                fingerprint_id=baseline.id,
                element_name=self._element_name,
                original_locator=active_selector,
                replacement_locator=decision.replacement_locator,
                confidence_score=decision.confidence_score,
                healing_type="auto" if decision.should_retry else "none",
                decision=decision.decision,
                decision_reason=decision.reason,
                failure_classification=analysis.classification,
                execution_result="pending" if decision.should_retry else "not_retried",
                similarity_breakdown=decision.similarity_breakdown,
                candidates=stored_candidates,
                old_screenshot_path=old_shot,
                page_url=analysis.current_url,
            )
            ctx.db.add(event)
            ctx.db.flush()
            ctx.healing_events.append(event)

            if not decision.should_retry or not decision.replacement_locator:
                raise

            # Execution Manager: substitute replacement locator and retry
            replacement = decision.replacement_locator
            retry_exc: Optional[Exception] = None
            attempts = max(1, ctx.retry_attempts)

            for attempt in range(1, attempts + 1):
                try:
                    ctx.log(f"[EXECUTION MANAGER] Retry attempt {attempt}/{attempts} using healed locator '{replacement}'...")
                    healed_loc = page.locator(replacement)
                    res = fn(healed_loc, ctx.timeout_ms)

                    new_shot = (
                        capture_screenshot(
                            page=page,
                            db=ctx.db,
                            project_id=ctx.project_id,
                            run_id=ctx.run_id,
                            test_case_id=ctx.test_case_id,
                            kind="healed",
                            caption=f"Healed: {self._element_name} -> {replacement}",
                            locator=healed_loc,
                        )
                        if ctx.capture_screenshots
                        else None
                    )
                    event.execution_result = "retry_passed"
                    event.new_screenshot_path = new_shot
                    ctx.healed_count += 1
                    ctx.session_healed_map[self._selector] = replacement

                    new_attrs = (decision.top_candidate or {}).get("raw") or DOMScanner.inspect_locator(healed_loc) or {}
                    update_baseline_after_heal(
                        db=ctx.db,
                        old_fp=baseline,
                        new_attrs=new_attrs,
                        replacement_locator=replacement,
                        confidence_score=decision.confidence_score,
                        healing_event_id=event.id,
                        test_case_id=ctx.test_case_id,
                        new_screenshot_path=new_shot,
                        update_policy=ctx.baseline_update_policy,
                        change_reason="auto_healing",
                    )
                    ctx.log(f"[HEALING SUCCEEDED] '{self._selector}' healed -> '{replacement}' (confidence={decision.confidence_score:.3f}). Resuming test execution.")
                    return res
                except Exception as r_exc:
                    retry_exc = r_exc
                    if attempt < attempts and ctx.retry_delay_ms > 0:
                        time.sleep(ctx.retry_delay_ms / 1000.0)

            event.execution_result = "retry_failed"
            ctx.log(f"[HEALING RETRY FAILED] Replacement locator '{replacement}' also failed: {retry_exc}")
            raise retry_exc  # type: ignore[misc]

    # Wrapped Playwright Locator actions
    def click(self, **kwargs) -> Any:
        return self._run_action("click", lambda loc, t: loc.first.click(timeout=kwargs.pop("timeout", t), **kwargs))

    def fill(self, value: str, **kwargs) -> Any:
        return self._run_action("fill", lambda loc, t: loc.first.fill(value, timeout=kwargs.pop("timeout", t), **kwargs))

    def type(self, text: str, **kwargs) -> Any:
        return self._run_action("type", lambda loc, t: loc.first.type(text, timeout=kwargs.pop("timeout", t), **kwargs))

    def press(self, key: str, **kwargs) -> Any:
        return self._run_action("press", lambda loc, t: loc.first.press(key, timeout=kwargs.pop("timeout", t), **kwargs))

    def select_option(self, value: Any = None, **kwargs) -> Any:
        return self._run_action("select_option", lambda loc, t: loc.first.select_option(value, timeout=kwargs.pop("timeout", t), **kwargs))

    def check(self, **kwargs) -> Any:
        return self._run_action("check", lambda loc, t: loc.first.check(timeout=kwargs.pop("timeout", t), **kwargs))

    def uncheck(self, **kwargs) -> Any:
        return self._run_action("uncheck", lambda loc, t: loc.first.uncheck(timeout=kwargs.pop("timeout", t), **kwargs))

    def hover(self, **kwargs) -> Any:
        return self._run_action("hover", lambda loc, t: loc.first.hover(timeout=kwargs.pop("timeout", t), **kwargs))

    def inner_text(self, **kwargs) -> str:
        return self._run_action("inner_text", lambda loc, t: loc.first.inner_text(timeout=kwargs.pop("timeout", t), **kwargs))

    def text_content(self, **kwargs) -> Optional[str]:
        return self._run_action("text_content", lambda loc, t: loc.first.text_content(timeout=kwargs.pop("timeout", t), **kwargs))

    def input_value(self, **kwargs) -> str:
        return self._run_action("input_value", lambda loc, t: loc.first.input_value(timeout=kwargs.pop("timeout", t), **kwargs))

    def wait_for(self, **kwargs) -> Any:
        return self._run_action("wait_for", lambda loc, t: loc.first.wait_for(timeout=kwargs.pop("timeout", t), **kwargs))

    def is_visible(self, **kwargs) -> bool:
        return self._raw.first.is_visible(**kwargs)

    def is_enabled(self, **kwargs) -> bool:
        return self._raw.first.is_enabled(**kwargs)

    def count(self) -> int:
        return self._raw.count()

    @property
    def first(self) -> "SelfHealingLocator":
        return self

    def __getattr__(self, item: str) -> Any:
        return getattr(self._raw, item)


class SelfHealingPage:
    """Playwright Page wrapper that intercepts locator actions for baseline capture and self-healing."""

    def __init__(self, page: Any, ctx: SelfHealingContext):
        self._page = page
        self._ctx = ctx

    def locator(self, selector: str, element_name: Optional[str] = None, **kwargs) -> SelfHealingLocator:
        return SelfHealingLocator(self, selector, element_name=element_name)

    def click(self, selector: str, element_name: Optional[str] = None, **kwargs) -> Any:
        return self.locator(selector, element_name=element_name).click(**kwargs)

    def fill(self, selector: str, value: str, element_name: Optional[str] = None, **kwargs) -> Any:
        return self.locator(selector, element_name=element_name).fill(value, **kwargs)

    def type(self, selector: str, text: str, element_name: Optional[str] = None, **kwargs) -> Any:
        return self.locator(selector, element_name=element_name).type(text, **kwargs)

    def press(self, selector: str, key: str, element_name: Optional[str] = None, **kwargs) -> Any:
        return self.locator(selector, element_name=element_name).press(key, **kwargs)

    def select_option(self, selector: str, value: Any = None, element_name: Optional[str] = None, **kwargs) -> Any:
        return self.locator(selector, element_name=element_name).select_option(value, **kwargs)

    def check(self, selector: str, element_name: Optional[str] = None, **kwargs) -> Any:
        return self.locator(selector, element_name=element_name).check(**kwargs)

    def uncheck(self, selector: str, element_name: Optional[str] = None, **kwargs) -> Any:
        return self.locator(selector, element_name=element_name).uncheck(**kwargs)

    def hover(self, selector: str, element_name: Optional[str] = None, **kwargs) -> Any:
        return self.locator(selector, element_name=element_name).hover(**kwargs)

    def inner_text(self, selector: str, element_name: Optional[str] = None, **kwargs) -> str:
        return self.locator(selector, element_name=element_name).inner_text(**kwargs)

    def text_content(self, selector: str, element_name: Optional[str] = None, **kwargs) -> Optional[str]:
        return self.locator(selector, element_name=element_name).text_content(**kwargs)

    def input_value(self, selector: str, element_name: Optional[str] = None, **kwargs) -> str:
        return self.locator(selector, element_name=element_name).input_value(**kwargs)

    def wait_for_selector(self, selector: str, element_name: Optional[str] = None, **kwargs) -> Any:
        return self.locator(selector, element_name=element_name).wait_for(**kwargs)

    def goto(self, url: str, **kwargs) -> Any:
        self._ctx.log(f"[NAVIGATE] Opening {url}")
        return self._page.goto(url, **kwargs)

    def __getattr__(self, item: str) -> Any:
        return getattr(self._page, item)
