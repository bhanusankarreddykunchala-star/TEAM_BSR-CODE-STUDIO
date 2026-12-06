# TEAM_BSR CODE STUDIO

**Innodata AI Hackathon — Coding Task Factory: Automated Generation and Validation of Realistic Software Engineering Tasks**

TEAM_BSR CODE STUDIO is an AI-native software engineering intelligence platform that transforms real software repositories into realistic, executable, sandbox-validated, and reproducible coding benchmark tasks.

---

## Problem Statement

Evaluating coding agents and training LLM software engineers requires high-quality, repository-grounded benchmark tasks (similar in spirit to SWE-bench). Creating those benchmarks manually is slow and fragile: engineers must inspect unfamiliar codebases, identify realistic bugs or missing edge cases, author unambiguous specifications, write reference patches, build automated regression suites, and verify reproducibility.

## Proposed Solution & Innovation

**TEAM_BSR CODE STUDIO** automates the entire Coding Task Factory lifecycle using a **coordinated 6-agent pipeline**:
1. Imports real repositories via GitHub HTTPS or ZIP upload (plus an offline starter repo `taskflow_engine`).
2. Performs static AST, dependency, complexity, and symbol analysis on the actual source files.
3. Converts real code opportunities into structured task specifications, reference patches/diffs, and automated `pytest` suites.
4. Executes tests inside an isolated sandbox (Docker container when available, or scrubbed-environment temporary-directory subprocess fallback) — never inside the main backend process.
5. Grades every task on a measurable 100-point quality rubric and exports reproducible **JSON, ZIP, and Markdown** benchmark packages with SHA-256 manifests.

---

## System Architecture

See [ARCHITECTURE.md](ARCHITECTURE.md) for full component and agent-interaction diagrams.

- **Frontend (`frontend/`)**: React 18, TypeScript, Vite, Tailwind CSS, Framer Motion, Lucide React, Monaco Editor, Recharts, React Router (14 integrated modules).
- **Backend (`backend/`)**: FastAPI, Pydantic v2, SQLAlchemy 2.x, Python `ast` analyzer, isolated `pytest` runner, and structured 6-agent orchestrator.
- **Database**: SQLite (`backend/data/team_bsr_studio.db`) for zero-config local persistence, with SQLAlchemy ORM models ready for PostgreSQL via `DATABASE_URL`.
- **AI Engine**: Google Gemini API (`google-genai`) when `GEMINI_API_KEY` is configured, with an explicit **Demo Mode** (`deterministic-ast`) fallback when credentials are unavailable.

---

## Six-Agent Workflow

| Agent | Responsibility | Structured Output |
| :--- | :--- | :--- |
| **1. Repository Analyst** | Scans files, languages, frameworks, AST classes/functions, complexity, and code opportunities | `AnalysisReport`, `RepositoryFile` |
| **2. Task Architect** | Generates grounded engineering tasks with problem statements and acceptance criteria | `GeneratedTask` |
| **3. Solution Engineer** | Produces reference source implementations, unified diffs, and implementation notes | `ReferenceSolution` |
| **4. Test Engineer** | Synthesizes unit, edge-case, and regression `pytest` suites | `TestCase` |
| **5. Validation Engineer** | Runs `pytest` in an isolated sandbox and verifies acceptance criteria | `TestExecutionResult`, `ValidationReport` |
| **6. Quality Auditor** | Scores Realism, Clarity, Calibration, Non-Ambiguity, and Reproducibility (0–100) | `QualityAuditReport` |

---

## Technology Stack

- **Frontend**: React 18, TypeScript, Vite 6, Tailwind CSS 3, Framer Motion, Lucide React, `@monaco-editor/react`, Recharts, React Router 6.
- **Backend**: Python 3.12+/3.14, FastAPI, Uvicorn, Pydantic v2, SQLAlchemy 2.x, `google-genai`, `pytest`, `httpx`.
- **Deployment**: Dockerfiles (`backend/Dockerfile`, `frontend/Dockerfile`), `docker-compose.yml`, and Windows `.bat` launchers.

---

## Installation & Windows Startup

### 1. Automated Setup (Windows)
```bat
setup.bat
```
This creates `backend/.env` and `frontend/.env` from `.env.example`, installs Python packages into `backend/.venv`, initializes the SQLite database, and runs `npm install` in `frontend/`.

### 2. Launch Locally
```bat
start-app.bat
```
Or launch individually:
- Backend: `start-backend.bat` → `http://127.0.0.1:8000` (Swagger UI: `http://127.0.0.1:8000/docs`)
- Frontend: `start-frontend.bat` → `http://127.0.0.1:5173`

### 3. Containerized Deployment (Optional)
```bash
docker compose up --build
```

---

## Gemini API Configuration & Demo Mode

### Live Gemini Mode
Set `GEMINI_API_KEY` in `backend/.env` (or enter it in **Settings & API** at `http://127.0.0.1:5173/settings`):
```env
AI_PROVIDER=auto
GEMINI_API_KEY=your_gemini_api_key_here
GEMINI_MODEL=gemini-2.5-flash
```
API keys are stored server-side only, masked in responses (`AIza...****`), and never exposed to the browser or committed to Git.

### Explicit Demo Mode
When `GEMINI_API_KEY` is not set (or `AI_PROVIDER=demo`), the platform runs transparently in **DEMO MODE**:
- All UI badges, reports, and exports explicitly show `DEMO MODE` (`deterministic-ast`), never claiming live Gemini generation occurred.
- Real Python AST analysis, real `pytest` sandbox execution, validation reports, quality rubric scoring, SQLite persistence, and JSON/ZIP/Markdown exports all operate with real data.

---

## Testing

### Backend Automated Tests
```bat
cd backend
.venv\Scripts\python.exe -m pytest -v
```

### Frontend Typecheck & Production Build
```bat
cd frontend
npm run build
```

---

## Live Demo & Screenshot Checklist

See [HACKATHON_DEMO.md](HACKATHON_DEMO.md) for the step-by-step live pitch script.

Screenshot checklist for submission:
- [ ] **Command Center** (`/`) showing KPIs, 10-Step Workflow bar, and Mode badge
- [ ] **Repository Import** (`/import`) showing GitHub URL + ZIP upload + Sample Repo
- [ ] **Repository Intelligence** (`/intelligence`) showing AST metrics, folder tree, and opportunities
- [ ] **Task Details** (`/tasks/:taskId`) showing Lifecycle Stepper, color-coded Diff Viewer, Validation stdout, and Quality Audit
- [ ] **Code Workspace** (`/workspace`) showing Monaco Editor and Sandbox Execution Console
- [ ] **Benchmark Arena** (`/benchmark`) showing Export Matrix and SHA-256 downloadable artifacts
- [ ] **Analytics Dashboard** (`/analytics`) showing Recharts difficulty, latency, and language charts
- [ ] **Swagger UI** (`http://127.0.0.1:8000/docs`)

---

## Known Limitations & Future Improvements

- **Sandbox Engine on Hosts Without Docker**: When Docker is unavailable, `SANDBOX_MODE=auto` falls back to a temporary-directory subprocess (`subprocess-isolated`) with scrubbed environment variables and strict timeouts. Subprocess fallback provides process and workspace isolation, not full OS/container virtualization.
- **Demo Mode Patch Synthesis on Arbitrary Repos**: Outside the built-in `taskflow_engine` reference solutions, Demo Mode preserves baseline target files rather than synthesizing arbitrary patches; enabling `GEMINI_API_KEY` unlocks LLM patch generation across arbitrary repositories.
- **Future Improvements**:
  - Multi-language test runner adapters (`vitest`/`jest` for JS/TS, `cargo test` for Rust, `go test` for Go).
  - Pre-patch vs. post-patch fail-to-pass differential verification for every generated benchmark task.
  - PostgreSQL + Redis worker queue for asynchronous large-repository ingestion.
