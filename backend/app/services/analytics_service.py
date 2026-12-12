from __future__ import annotations

from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models import (
    ElementFingerprint,
    HealingEvent,
    Project,
    TestCase,
    TestRun,
    TestRunResult,
    TestSuite,
)


def _apply_run_filters(
    query,
    project_id: Optional[int],
    suite_id: Optional[int],
    status: Optional[str],
    days: Optional[int],
):
    if project_id is not None:
        query = query.filter(TestRun.project_id == project_id)
    if suite_id is not None:
        query = query.filter(TestRun.suite_id == suite_id)
    if status:
        query = query.filter(TestRun.status == status)
    if days is not None and days > 0:
        cutoff = datetime.now(timezone.utc) - timedelta(days=days)
        query = query.filter(TestRun.created_at >= cutoff)
    return query


def get_overview_analytics(
    db: Session,
    project_id: Optional[int] = None,
    days: int = 30,
) -> Dict[str, Any]:
    proj_q = db.query(func.count(Project.id))
    suite_q = db.query(func.count(TestSuite.id))
    case_q = db.query(func.count(TestCase.id))
    if project_id is not None:
        proj_q = proj_q.filter(Project.id == project_id)
        suite_q = suite_q.filter(TestSuite.project_id == project_id)
        case_q = case_q.filter(TestCase.project_id == project_id)

    total_projects = proj_q.scalar() or 0
    total_suites = suite_q.scalar() or 0
    total_cases = case_q.scalar() or 0

    runs_q = _apply_run_filters(db.query(TestRun), project_id, None, None, days)
    runs = runs_q.order_by(TestRun.created_at.asc()).all()

    total_executions = len(runs)
    passed_tests = sum(r.passed_tests for r in runs)
    failed_tests = sum(r.failed_tests for r in runs)
    healed_tests = sum(r.healed_tests for r in runs)

    events_q = db.query(HealingEvent)
    if project_id is not None:
        events_q = events_q.filter(HealingEvent.project_id == project_id)
    if days > 0:
        cutoff = datetime.now(timezone.utc) - timedelta(days=days)
        events_q = events_q.filter(HealingEvent.created_at >= cutoff)
    events = events_q.order_by(HealingEvent.created_at.asc()).all()

    eligible_events = [e for e in events if e.decision != "not_eligible"]
    successful_heals = [e for e in eligible_events if e.decision == "auto_healed" and e.execution_result in ("retry_passed", "approved")]
    healing_success_rate = round((len(successful_heals) / len(eligible_events)) * 100, 1) if eligible_events else 0.0

    # Time-series execution overview by day
    daily_exec: Dict[str, Dict[str, int]] = defaultdict(lambda: {"executions": 0, "passed": 0, "failed": 0, "healed": 0})
    for r in runs:
        day = r.created_at.strftime("%Y-%m-%d")
        daily_exec[day]["executions"] += 1
        daily_exec[day]["passed"] += r.passed_tests
        daily_exec[day]["failed"] += r.failed_tests
        daily_exec[day]["healed"] += r.healed_tests

    execution_series = [{"date": k, **v} for k, v in sorted(daily_exec.items())]

    # Time-series healing performance by day
    daily_heal: Dict[str, Dict[str, int]] = defaultdict(lambda: {"attempts": 0, "succeeded": 0})
    for ev in eligible_events:
        day = ev.created_at.strftime("%Y-%m-%d")
        daily_heal[day]["attempts"] += 1
        if ev.decision == "auto_healed" and ev.execution_result in ("retry_passed", "approved"):
            daily_heal[day]["succeeded"] += 1

    healing_series = [
        {
            "date": k,
            "attempts": v["attempts"],
            "succeeded": v["succeeded"],
            "success_rate": round((v["succeeded"] / v["attempts"]) * 100, 1) if v["attempts"] else 0.0,
        }
        for k, v in sorted(daily_heal.items())
    ]

    # Confidence distribution buckets
    buckets = {"0.0-0.5": 0, "0.5-0.75": 0, "0.75-0.85": 0, "0.85-0.95": 0, "0.95-1.0": 0}
    for ev in eligible_events:
        s = ev.confidence_score
        if s < 0.5:
            buckets["0.0-0.5"] += 1
        elif s < 0.75:
            buckets["0.5-0.75"] += 1
        elif s < 0.85:
            buckets["0.75-0.85"] += 1
        elif s < 0.95:
            buckets["0.85-0.95"] += 1
        else:
            buckets["0.95-1.0"] += 1

    confidence_distribution = [{"range": k, "count": v} for k, v in buckets.items()]

    return {
        "kpis": {
            "total_projects": total_projects,
            "total_suites": total_suites,
            "total_test_cases": total_cases,
            "total_executions": total_executions,
            "passed_tests": passed_tests,
            "failed_tests": failed_tests,
            "healed_tests": healed_tests,
            "healing_success_rate": healing_success_rate,
        },
        "execution_series": execution_series,
        "healing_series": healing_series,
        "confidence_distribution": confidence_distribution,
    }


def get_detailed_healing_analytics(
    db: Session,
    project_id: Optional[int] = None,
    suite_id: Optional[int] = None,
    status: Optional[str] = None,
    days: int = 30,
) -> Dict[str, Any]:
    runs = _apply_run_filters(db.query(TestRun), project_id, suite_id, status, days).order_by(TestRun.created_at.asc()).all()
    run_ids = [r.id for r in runs]

    events_q = db.query(HealingEvent)
    if run_ids:
        events_q = events_q.filter(HealingEvent.run_id.in_(run_ids))
    elif project_id is not None or suite_id is not None or status:
        events_q = events_q.filter(HealingEvent.id == -1)  # empty match
    events = events_q.all()

    eligible = [e for e in events if e.decision != "not_eligible"]
    avg_confidence = round(sum(e.confidence_score for e in eligible) / len(eligible), 3) if eligible else 0.0

    # Most frequently healed elements & failed locator frequency
    element_counter = Counter(e.element_name for e in eligible if e.decision == "auto_healed")
    failed_locator_counter = Counter(e.original_locator for e in events)

    most_healed_elements = [{"element_name": k, "count": v} for k, v in element_counter.most_common(10)]
    failed_locators = [{"locator": k, "count": v} for k, v in failed_locator_counter.most_common(10)]

    # Unhealed failure analysis by decision & failure_classification
    unhealed_reasons = Counter(
        e.failure_classification if e.decision == "not_eligible" else e.decision
        for e in events
        if e.execution_result not in ("retry_passed", "approved")
    )
    unhealed_analysis = [{"reason": k, "count": v} for k, v in unhealed_reasons.items()]

    # False-positive monitoring: healed events where retry failed or manually rejected
    false_positives = sum(1 for e in eligible if e.execution_result in ("retry_failed", "rejected"))
    escalated_ambiguous = sum(1 for e in eligible if e.decision == "escalated_ambiguous")

    # Project-wise healing performance
    projects = db.query(Project).all()
    project_perf = []
    for p in projects:
        p_events = [e for e in eligible if e.project_id == p.id]
        p_ok = sum(1 for e in p_events if e.decision == "auto_healed" and e.execution_result in ("retry_passed", "approved"))
        project_perf.append(
            {
                "project_id": p.id,
                "project_name": p.name,
                "attempts": len(p_events),
                "healed": p_ok,
                "success_rate": round((p_ok / len(p_events)) * 100, 1) if p_events else 0.0,
            }
        )

    # Stability & execution duration trends
    stability_trends = []
    for r in runs:
        total = max(r.total_tests, 1)
        stability_trends.append(
            {
                "run_code": r.run_code,
                "date": r.created_at.strftime("%Y-%m-%d %H:%M"),
                "pass_rate": round(((r.passed_tests + r.healed_tests) / total) * 100, 1),
                "raw_pass_rate": round((r.passed_tests / total) * 100, 1),
                "duration_ms": r.duration_ms,
            }
        )

    return {
        "avg_confidence_score": avg_confidence,
        "total_healing_attempts": len(eligible),
        "false_positives_detected": false_positives,
        "escalated_ambiguous": escalated_ambiguous,
        "most_healed_elements": most_healed_elements,
        "failed_locator_frequency": failed_locators,
        "unhealed_failure_analysis": unhealed_analysis,
        "project_performance": project_perf,
        "stability_trends": stability_trends,
    }
