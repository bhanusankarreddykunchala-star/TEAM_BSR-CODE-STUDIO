# API Documentation — TEAM_BSR CODE STUDIO

**Base URL:** `http://127.0.0.1:8000/api/v1`  
**Interactive Docs:** `http://127.0.0.1:8000/docs` (Swagger UI) | `http://127.0.0.1:8000/redoc`

---

## System & Health
- `GET /health` — Returns backend status, active AI mode (`gemini` or `demo`), `demo_mode` boolean, configured model, Docker availability, and database dialect.

## Repository Import & Files
- `GET /repositories` — List all imported repositories.
- `GET /repositories/{repo_id}` — Fetch repository metadata.
- `DELETE /repositories/{repo_id}` — Remove repository and cascade related records.
- `POST /repositories/import/github` — Shallow-clone public HTTP(S) GitHub repo and run Repository Analyst (`{ "url", "branch?", "name?" }`).
- `POST /repositories/import/zip` — Multipart `.zip` upload with zip-slip protection + automatic AST analysis.
- `POST /repositories/import/sample` — Load built-in `taskflow_engine` sample repository (`{ "sample_name": "taskflow_engine" }`).
- `POST /repositories/{repo_id}/analyze` — Re-run AST & dependency analysis (`Repository Analyst`).
- `GET /repositories/{repo_id}/analysis` — Fetch latest `AnalysisReport`.
- `GET /repositories/{repo_id}/files` — List analyzed files, symbols, imports, and complexity scores.
- `GET /repositories/{repo_id}/file?path=...` — Read a workspace file (protected against path traversal).
- `PUT /repositories/{repo_id}/file` — Save edits to a workspace file (`{ "path", "content" }`).
- `POST /repositories/{repo_id}/run-tests` — Execute `pytest` in isolated sandbox with optional file overrides.

## Pipeline & Multi-Agent Operations
- `POST /repositories/{repo_id}/pipeline` — Run the full 6-agent Benchmark Factory pipeline (`{ "task_count": 3, "auto_export": true }`).
- `POST /repositories/{repo_id}/tasks/generate` — Run `Task Architect` (`{ "count": 3 }`).
- `GET /tasks` — List generated benchmark tasks (optional `?repository_id=...`).
- `GET /tasks/{task_id}` — Detailed task dossier including solution, test cases, executions, validation report, and quality audit.
- `POST /tasks/{task_id}/solution` — Run `Solution Engineer`.
- `POST /tasks/{task_id}/tests` — Run `Test Engineer`.
- `POST /tasks/{task_id}/validate` — Run `Validation Engineer` (sandbox `pytest` + acceptance criteria check).
- `POST /tasks/{task_id}/audit` — Run `Quality Auditor` (100-point rubric).

## Benchmark Exports, Telemetry & Configuration
- `GET /tasks/{task_id}/bundle` — Preview full `team-bsr-benchmark-v1` JSON bundle.
- `POST /tasks/{task_id}/export` — Create downloadable export (`{ "format": "json" | "zip" | "markdown" }`).
- `GET /exports` — List all exported benchmark artifacts and SHA-256 checksums.
- `GET /exports/{export_id}/download` — Download exported benchmark artifact.
- `GET /validations` — List validation reports.
- `GET /audits` — List quality audit reports.
- `GET /history?limit=100` — Chronological agent execution log with structured input/output JSON payloads.
- `GET /analytics/overview` — Aggregated KPI counts, difficulty breakdown, language distribution, and agent latency metrics.
- `GET /settings` — Read runtime configuration (API key masked).
- `PUT /settings` — Update AI provider, Gemini model, API key, sandbox mode, or timeout.
- `POST /settings/test-ai` — Verify live Gemini connectivity or report Demo Mode status.
