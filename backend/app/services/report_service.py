from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, Optional

from jinja2 import Environment, FileSystemLoader
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from sqlalchemy.orm import Session

from app.core.config import REPORTS_DIR
from app.models import HealingEvent, Project, Report, TestCase, TestRun, TestRunResult

TEMPLATES_DIR = Path(__file__).resolve().parents[1] / "templates"


def build_run_summary(db: Session, run: TestRun) -> Dict[str, Any]:
    project = db.get(Project, run.project_id)
    results = db.query(TestRunResult).filter(TestRunResult.run_id == run.id).all()
    events = db.query(HealingEvent).filter(HealingEvent.run_id == run.id).all()

    tc_rows = []
    for r in results:
        tc = db.get(TestCase, r.test_case_id)
        tc_rows.append(
            {
                "test_case_id": r.test_case_id,
                "name": tc.name if tc else f"Case #{r.test_case_id}",
                "status": r.status,
                "duration_ms": r.duration_ms,
                "failure_classification": r.failure_classification,
                "error_message": r.error_message,
            }
        )

    ev_rows = [
        {
            "id": ev.id,
            "element_name": ev.element_name,
            "original_locator": ev.original_locator,
            "replacement_locator": ev.replacement_locator,
            "confidence_score": ev.confidence_score,
            "decision": ev.decision,
            "execution_result": ev.execution_result,
            "decision_reason": ev.decision_reason,
            "failure_classification": ev.failure_classification,
            "timestamp": ev.created_at.isoformat(),
        }
        for ev in events
    ]

    total = max(run.total_tests, 1)
    healing_pct = round((run.healed_tests / total) * 100, 1) if run.total_tests else 0.0

    return {
        "run_id": run.id,
        "run_code": run.run_code,
        "project_id": run.project_id,
        "project_name": project.name if project else f"Project #{run.project_id}",
        "mode": run.mode,
        "browser": run.browser,
        "status": run.status,
        "total_tests": run.total_tests,
        "passed_tests": run.passed_tests,
        "failed_tests": run.failed_tests,
        "healed_tests": run.healed_tests,
        "healing_percentage": healing_pct,
        "duration_ms": run.duration_ms,
        "started_at": run.started_at.isoformat() if run.started_at else None,
        "completed_at": run.completed_at.isoformat() if run.completed_at else None,
        "created_at": run.created_at.isoformat(),
        "test_cases": tc_rows,
        "healing_events": ev_rows,
    }


def generate_report_file(
    db: Session,
    run: TestRun,
    fmt: str,
    title: Optional[str] = None,
    user_id: Optional[int] = None,
) -> Report:
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    summary = build_run_summary(db, run)
    report_title = title or f"Execution Report - {run.run_code}"
    filename = f"report_{run.run_code}_{fmt}.{fmt}"
    full_path = REPORTS_DIR / filename

    if fmt == "json":
        full_path.write_text(json.dumps({"title": report_title, **summary}, indent=2), encoding="utf-8")

    elif fmt == "html":
        env = Environment(loader=FileSystemLoader(str(TEMPLATES_DIR)))
        template = env.get_template("report.html.j2")
        rendered = template.render(title=report_title, summary=summary)
        full_path.write_text(rendered, encoding="utf-8")

    elif fmt == "pdf":
        doc = SimpleDocTemplate(str(full_path), pagesize=letter)
        styles = getSampleStyleSheet()
        elements = [
            Paragraph(report_title, styles["Title"]),
            Paragraph(
                f"Project: {summary['project_name']} | Run: {summary['run_code']} | "
                f"Mode: {summary['mode']} | Status: {summary['status'].upper()}",
                styles["Normal"],
            ),
            Spacer(1, 14),
        ]

        kpi_table = Table(
            [
                ["Total Tests", "Passed", "Healed", "Failed", "Healing %"],
                [
                    str(summary["total_tests"]),
                    str(summary["passed_tests"]),
                    str(summary["healed_tests"]),
                    str(summary["failed_tests"]),
                    f"{summary['healing_percentage']}%",
                ],
            ],
            colWidths=[95, 95, 95, 95, 95],
        )
        kpi_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1e293b")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ]
            )
        )
        elements.extend([kpi_table, Spacer(1, 18), Paragraph("Test Case Results", styles["Heading2"])])

        tc_data = [["Test Case", "Status", "Duration (ms)", "Details"]]
        for tc in summary["test_cases"]:
            tc_data.append(
                [
                    tc["name"][:35],
                    tc["status"].upper(),
                    str(tc["duration_ms"]),
                    (tc["error_message"] or "Passed")[:55],
                ]
            )
        tc_table = Table(tc_data, colWidths=[150, 75, 80, 175])
        tc_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#334155")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.lightgrey),
                    ("FONTSIZE", (0, 0), (-1, -1), 8),
                ]
            )
        )
        elements.extend([tc_table, Spacer(1, 18), Paragraph("Healing Events", styles["Heading2"])])

        if summary["healing_events"]:
            ev_data = [["Element", "Original", "Replacement", "Conf", "Decision"]]
            for ev in summary["healing_events"]:
                ev_data.append(
                    [
                        ev["element_name"][:22],
                        ev["original_locator"][:28],
                        (ev["replacement_locator"] or "-")[:28],
                        f"{ev['confidence_score']:.2f}",
                        ev["decision"],
                    ]
                )
            ev_table = Table(ev_data, colWidths=[95, 110, 110, 45, 120])
            ev_table.setStyle(
                TableStyle(
                    [
                        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1e40af")),
                        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                        ("GRID", (0, 0), (-1, -1), 0.5, colors.lightgrey),
                        ("FONTSIZE", (0, 0), (-1, -1), 8),
                    ]
                )
            )
            elements.append(ev_table)
        else:
            elements.append(Paragraph("No healing events recorded in this run.", styles["Normal"]))

        doc.build(elements)

    report = Report(
        project_id=run.project_id,
        run_id=run.id,
        format=fmt,
        title=report_title,
        file_path=f"reports/{filename}",
        summary_json=summary,
        generated_by_id=user_id,
    )
    db.add(report)
    db.commit()
    db.refresh(report)
    return report
