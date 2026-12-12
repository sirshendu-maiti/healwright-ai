from __future__ import annotations

from dataclasses import dataclass
from typing import Any


class FailureClassification:
    LOCATOR_NOT_FOUND = "LOCATOR_NOT_FOUND"
    ELEMENT_NOT_INTERACTABLE = "ELEMENT_NOT_INTERACTABLE"
    ELEMENT_HIDDEN_OR_DISABLED = "ELEMENT_HIDDEN_OR_DISABLED"
    GENUINE_APPLICATION_ERROR = "GENUINE_APPLICATION_ERROR"
    NETWORK_OR_EXECUTION_ERROR = "NETWORK_OR_EXECUTION_ERROR"


ELIGIBLE_HEALING_CLASSES = {
    FailureClassification.LOCATOR_NOT_FOUND,
}


@dataclass
class FailureAnalysis:
    classification: str
    eligible_for_healing: bool
    reason: str
    current_url: str
    exception_summary: str


NETWORK_INDICATORS = (
    "net::err_",
    "ns_error_",
    "econnrefused",
    "err_connection_refused",
    "err_name_not_resolved",
    "connection refused",
    "failed to navigate",
    "target page, context or browser has been closed",
)


class FailureDetector:
    """Real-time failure interceptor that inspects DOM state and classifies Playwright failures."""

    @staticmethod
    def classify(page: Any, selector: str, exc: Exception) -> FailureAnalysis:
        exc_msg = str(exc) or repr(exc)
        exc_lower = exc_msg.lower()
        current_url = ""
        try:
            current_url = page.url
        except Exception:
            current_url = "unknown"

        # 1. Assertion failures or genuine Python script/app logic errors
        if isinstance(exc, AssertionError):
            return FailureAnalysis(
                classification=FailureClassification.GENUINE_APPLICATION_ERROR,
                eligible_for_healing=False,
                reason="Test assertion failed; genuine application defect is not eligible for locator healing.",
                current_url=current_url,
                exception_summary=exc_msg[:500],
            )

        # 2. Network / browser transport errors
        if any(ind in exc_lower for ind in NETWORK_INDICATORS):
            return FailureAnalysis(
                classification=FailureClassification.NETWORK_OR_EXECUTION_ERROR,
                eligible_for_healing=False,
                reason="Network or browser connectivity failure detected.",
                current_url=current_url,
                exception_summary=exc_msg[:500],
            )

        # 3. Genuine server/application error page check (500/502/503/crash)
        try:
            body_text = (page.inner_text("body", timeout=1000) or "").lower()
            title = (page.title() or "").lower()
            if "internal server error" in body_text or "500 internal server error" in title or "application crash" in body_text:
                return FailureAnalysis(
                    classification=FailureClassification.GENUINE_APPLICATION_ERROR,
                    eligible_for_healing=False,
                    reason="Application returned a fatal error page.",
                    current_url=current_url,
                    exception_summary=exc_msg[:500],
                )
        except Exception:
            pass

        # 4. Inspect whether the target locator actually exists in the current DOM
        try:
            loc = page.locator(selector)
            count = loc.count()
            if count > 0:
                first = loc.first
                visible = False
                enabled = False
                try:
                    visible = first.is_visible()
                except Exception:
                    visible = False
                try:
                    enabled = first.is_enabled()
                except Exception:
                    enabled = False

                if not visible or not enabled:
                    state = "disabled" if not enabled else "hidden"
                    return FailureAnalysis(
                        classification=FailureClassification.ELEMENT_HIDDEN_OR_DISABLED,
                        eligible_for_healing=False,
                        reason=f"Element matched '{selector}' in DOM, but it is {state}. Refusing to heal genuine UI state failure.",
                        current_url=current_url,
                        exception_summary=exc_msg[:500],
                    )

                return FailureAnalysis(
                    classification=FailureClassification.ELEMENT_NOT_INTERACTABLE,
                    eligible_for_healing=False,
                    reason=f"Element matched '{selector}' and is visible/enabled, but interaction was intercepted or failed.",
                    current_url=current_url,
                    exception_summary=exc_msg[:500],
                )
        except Exception:
            pass

        # 5. Locator not found in DOM -> eligible for self-healing
        return FailureAnalysis(
            classification=FailureClassification.LOCATOR_NOT_FOUND,
            eligible_for_healing=True,
            reason=f"Locator '{selector}' matched 0 elements in current DOM; eligible for self-healing.",
            current_url=current_url,
            exception_summary=exc_msg[:500],
        )
