"""CLI runner for GitHub Actions CI/CD execution."""
from __future__ import annotations

import argparse
import json
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path

# Add backend root to sys.path when invoked from repository root
BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.db.base import Base
from app.db.session import SessionLocal, engine
from app.engine.execution_manager import ExecutionManager
from app.models import Project, TestCase, TestRun
from app.services.report_service import generate_report_file
from app.services.seed_service import ensure_seed_data


def main() -> int:
    parser = argparse.ArgumentParser(description="HealWright AI CI Test Runner")
    parser.add_argument("--project-id", type=int, default=1, help="Target Project ID")
    parser.add_argument("--mode", choices=["baseline", "healing"], default="healing")
    parser.add_argument("--report-dir", type=str, default="./ci-reports")
    parser.add_argument("--branch", type=str, default=None)
    parser.add_argument("--commit-sha", type=str, default=None)
    args = parser.parse_args()

    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        ensure_seed_data(db)
        project = db.get(Project, args.project_id)
        if not project:
            print(f"Error: Project {args.project_id} not found.", file=sys.stderr)
            return 2

        cases = (
            db.query(TestCase)
            .filter(TestCase.project_id == project.id, TestCase.is_enabled.is_(True))
            .order_by(TestCase.id.asc())
            .all()
        )
        if not cases:
            print(f"Error: No enabled test cases in project {project.id}.", file=sys.stderr)
            return 2

        run_code = f"CI-{datetime.now(timezone.utc).strftime('%Y%m%d-%H%M%S')}-{uuid.uuid4().hex[:4].upper()}"
        run = TestRun(
            run_code=run_code,
            project_id=project.id,
            trigger_source="ci",
            mode=args.mode,
            browser=project.browser_config,
            status="queued",
            total_tests=len(cases),
            branch=args.branch,
            commit_sha=args.commit_sha,
        )
        db.add(run)
        db.commit()
        db.refresh(run)

        ExecutionManager.run_blocking(run.id, [c.id for c in cases])
        db.refresh(run)

        out_dir = Path(args.report_dir)
        out_dir.mkdir(parents=True, exist_ok=True)
        for fmt in ("json", "html", "pdf"):
            rep = generate_report_file(db=db, run=run, fmt=fmt, title=f"CI Report - {run.run_code}")
            src = BACKEND_DIR / "data" / rep.file_path
            if src.exists():
                (out_dir / src.name).write_bytes(src.read_bytes())

        summary = {
            "run_code": run.run_code,
            "status": run.status,
            "total": run.total_tests,
            "passed": run.passed_tests,
            "healed": run.healed_tests,
            "failed": run.failed_tests,
        }
        print(json.dumps(summary, indent=2))

        # Genuine test failures yield non-zero exit code; healed tests succeed cleanly
        return 1 if run.failed_tests > 0 else 0
    finally:
        db.close()


if __name__ == "__main__":
    raise SystemExit(main())
