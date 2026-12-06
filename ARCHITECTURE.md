# System Architecture — TEAM_BSR CODE STUDIO

## High-Level Architecture

```
+-------------------------------------------------------------------+
|                   React 18 + TypeScript Frontend                  |
|  Command Center | Repo Import | Repo Intel | Agent Control        |
|  Task Factory | Task Details | Monaco Workspace | Test Intel      |
|  Validation Center | Benchmark Arena | Quality Auditor | Settings |
+---------------------------------+---------------------------------+
                                  | HTTP / JSON (REST API v1)
                                  v
+-------------------------------------------------------------------+
|                     FastAPI Backend (:8000)                       |
|  CORS | Pydantic v2 Validation | Security Guards | Swagger /docs  |
+--------+------------------+-------------------+-------------------+
         |                  |                   |
         v                  v                   v
+----------------+  +----------------+  +---------------------------+
| Repo Importer  |  | 6-Agent Engine |  | Isolated Sandbox Runner   |
| - GitHub Clone |  | - Gemini API   |  | - Docker (when available) |
| - Safe ZIP     |  | - Demo AST     |  | - Subprocess Fallback     |
| - AST Analyzer |  |   Fallback     |  |   (temp dir, timeout)     |
+--------+-------+  +-------+--------+  +-------------+-------------+
         |                  |                         |
         +------------------+-------------------------+
                            |
                            v
+-------------------------------------------------------------------+
|                SQLAlchemy 2.x Persistence Layer                   |
|        SQLite (dev: backend/data/team_bsr_studio.db)              |
|        PostgreSQL-ready via DATABASE_URL environment setting      |
+-------------------------------------------------------------------+
```

---

## Six-Agent Interaction Flow

1. **Repository Analyst (`run_repository_analyst`)**
   - Input: Workspace directory on disk.
   - Process: Walks files (skipping `.git`, `node_modules`, `.venv`), parses Python AST (`ast.parse`) for classes, methods, functions, docstrings, imports, and cyclomatic complexity, parses dependency manifests (`requirements.txt`, `pyproject.toml`, `package.json`), and optionally summarizes via Gemini.
   - Output: `RepositoryFile` rows + `AnalysisReport` (`opportunities_json`, `symbols_summary_json`).

2. **Task Architect (`run_task_architect`)**
   - Input: `AnalysisReport`, `RepositoryFile` metadata, and source snippets.
   - Process: Produces grounded task specifications (or uses Gemini JSON generation when live) tied to actual file paths in the repository.
   - Output: `GeneratedTask` rows (`problem_statement`, `expected_behavior`, `acceptance_criteria_json`, `target_files_json`).

3. **Solution Engineer (`run_solution_engineer`)**
   - Input: `GeneratedTask` + target source files from disk.
   - Process: Generates updated file contents and computes a unified diff (`difflib.unified_diff`).
   - Output: `ReferenceSolution` (`modified_files_json`, `diff_text`).

4. **Test Engineer (`run_test_engineer`)**
   - Input: `GeneratedTask` + `ReferenceSolution` + target files.
   - Process: Generates `unit`, `edge_case`, and `regression` `pytest` modules.
   - Output: `TestCase` rows.

5. **Validation Engineer (`run_validation_engineer`)**
   - Input: Repository workspace + `ReferenceSolution` overrides + `TestCase` files.
   - Process: Copies workspace to an isolated temporary directory (`tempfile.TemporaryDirectory`), applies solution overrides and generated tests inside the copy only, and executes `pytest -v --tb=short` via Docker or scrubbed-environment `subprocess`.
   - Output: `TestExecutionResult` + `ValidationReport`.

6. **Quality Auditor (`run_quality_auditor`)**
   - Input: `GeneratedTask`, `RepositoryFile` paths, `ValidationReport`, `ReferenceSolution`, `TestCase` rows.
   - Process: Evaluates a weighted 100-point rubric:
     - Realism (`25%`): Target files verified in repository
     - Clarity (`20%`): Acceptance criteria count + spec completeness
     - Difficulty Calibration (`15%`): Complexity/estimated-time alignment
     - Non-Ambiguity (`15%`): Absence of vague phrasing + concrete criteria
     - Reproducibility (`25%`): Verified sandbox execution pass status
   - Output: `QualityAuditReport` (`overall_score`, `verdict`).

---

## Security & Isolation Boundaries

- **Path Traversal Guard (`safe_resolve`)**: Canonicalizes paths and verifies `target.is_relative_to(base_dir)` on all file reads, writes, ZIP extraction entries, and sandbox overrides.
- **ZIP Slip & Bomb Protection (`safe_extract_zip`)**: Rejects symlinks, tracks uncompressed byte totals, caps entry counts and file sizes.
- **Git URL Validation (`validate_git_url`)**: Permits only standard `http://` or `https://` URLs with no shell metacharacters, executed with `shell=False` and `--` argument separation.
- **Secret Isolation**: `GEMINI_API_KEY` is never returned to the frontend; `/api/v1/settings` returns only `has_gemini_key` and `gemini_key_masked`.
