# HealWright AI — Self-Healing UI Automation Framework

A full-stack, production-structured web platform that automatically detects broken Playwright UI locators when a target application's DOM mutates, scans interactive candidates, scores multi-dimensional similarity, heals eligible locators safely, resumes test execution, and generates HTML/JSON/PDF execution reports.

---

## Architecture Overview

```
┌──────────────────────────────┐        REST / JSON (JWT)        ┌─────────────────────────────────────┐
│   Next.js 15 + TypeScript    │ ──────────────────────────────► │         FastAPI Backend API         │
│  Tailwind CSS + Recharts UI  │                                 │  Auth · Projects · Suites · Reports │
└──────────────────────────────┘                                 └──────────────────┬──────────────────┘
                                                                                    │
                                                                 ┌──────────────────▼──────────────────┐
                                                                 │     Playwright Self-Healing Engine  │
                                                                 │  Wrapper -> FailureDetector         │
                                                                 │  -> DOMScanner (page.evaluate)      │
                                                                 │  -> SimilarityEngine -> Decision    │
                                                                 │  -> ExecutionManager & Retry        │
                                                                 └──────────────────┬──────────────────┘
                                                                                    │
┌──────────────────────────────┐        Playwright Browser       ┌──────────────────▼──────────────────┐
│  ShopPulse Demo Target App   │ ◄────────────────────────────── │    SQLite + SQLAlchemy + Alembic    │
│   (Toggleable UI Mutations)  │                                 │  16 Normalized Relational Entities  │
└──────────────────────────────┘                                 └─────────────────────────────────────┘
```

### Folder Structure

- `backend/`: FastAPI application, SQLAlchemy models, Alembic migrations, Playwright self-healing engine, Jinja2/ReportLab report generator, and pytest test suite.
- `frontend/`: Next.js (App Router, TypeScript, Tailwind CSS, Recharts, React Hook Form, Zod) responsive SaaS dashboard with all 13 modules.
- `demo-app/`: Interactive target web application (`ShopPulse`) supporting 11 DOM mutation modes (`baseline`, `mutated_id`, `mutated_classes`, `mutated_xpath`, `mutated_text`, `mutated_position`, `mutated_parent`, `all_healed`, `removed`, `disabled`, `ambiguous`).
- `.github/workflows/self-healing-ci.yml`: GitHub Actions CI workflow running migrations, pytest suite, and the CI runner.
- `docker-compose.yml`: Multi-container orchestration for `frontend`, `backend`, and `demo-app`.

### Weighted Similarity Algorithm

Default weights (configurable globally or per project via `/configurations`):

| Dimension | Weight | Method |
|---|---:|---|
| Text Similarity | 30% | Jaro-Winkler (`rapidfuzz`) |
| Class Similarity | 20% | Jaccard set similarity |
| Attribute Similarity | 15% | Attribute key/value match + tag |
| Position Similarity | 15% | Normalized Euclidean viewport distance |
| Parent Similarity | 10% | Parent tag & ID match |
| Role Similarity | 10% | ARIA role comparison |
| Semantic Similarity | Optional | `all-MiniLM-L6-v2` (optional `requirements-ml.txt`) or token fallback |

Default confidence threshold: `0.75` (`ambiguity_margin = 0.05`). Disabled/hidden elements, network failures, and assertion failures are classified and **never** falsely healed.

---

## Local Development Setup

### 1. Environment Variables
Copy `.env.example` to `.env` if you want custom settings:
```bash
cp .env.example .env
```

### 2. Backend (Python 3.11+)
```bash
cd backend
python -m venv .venv
# Windows: .venv\Scripts\activate
# Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
playwright install chromium
alembic upgrade head
uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload --reload-dir app
```

> Optional semantic embeddings (`sentence-transformers` + `all-MiniLM-L6-v2`):
> `pip install -r requirements-ml.txt` and enable Semantic Similarity in Configurations.

### 3. Demo Target Application
```bash
cd demo-app
uvicorn server:app --host 127.0.0.1 --port 3001 --reload
```

### 4. Frontend (Next.js)
```bash
cd frontend
npm install
npm run dev
```
Open **http://localhost:3000** and sign in with the seeded local admin account:
- Email: `admin@healwright.ai`
- Password: `Admin@123456!`

---

## Live 16-Step Demo Walkthrough

1. Sign in at `http://localhost:3000/login`.
2. Open **Overview** or **Projects → ShopPulse Demo Portal** (pre-seeded).
3. Ensure Demo App is in `baseline` mode and click **Run Baseline** to record real Playwright DOM fingerprints into SQLite.
4. Inspect captured elements in **Baseline Repository**.
5. Switch the Demo App mode using the top bar selector (e.g., `all_healed`, `mutated_id`, `mutated_text`, `disabled`, `removed`, or `ambiguous`).
6. Click **Run Healing Mode** to execute the real Playwright suite against the mutated UI.
7. Review the run in **Test Executions**, inspect candidate rankings and similarity breakdowns in **Healing Events**, check **Locator History**, and export HTML/JSON/PDF reports in **Reports**.

---

## Running Tests

### Backend + Real Playwright Self-Healing E2E Suite
```bash
cd backend
pytest -v
```

### Frontend Unit & Component Tests + Production Build
```bash
cd frontend
npm test
npm run build
```

---

## Docker Deployment

```bash
docker compose up --build
```
- Frontend: `http://localhost:3000`
- Backend API & Swagger Docs: `http://localhost:8000/docs`
- Demo Target App: `http://localhost:3001`
