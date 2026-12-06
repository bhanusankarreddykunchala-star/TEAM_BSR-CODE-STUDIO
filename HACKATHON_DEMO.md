# HACKATHON DEMO SCRIPT — TEAM_BSR CODE STUDIO

**Target Duration:** 3–5 Minutes  
**Live URLs:**
- Frontend: `http://127.0.0.1:5173`
- Backend Swagger UI: `http://127.0.0.1:8000/docs`

---

## Step-by-Step Live Demonstration Sequence

### 1. Command Center Overview (`/`)
- Point out the top **AI Mode Indicator** (`DEMO MODE` or `Gemini Live`) and **Sandbox Status** (`Subprocess Fallback` or `Docker Container`).
- Highlight the **4 KPI Cards** and the **10-Step Coding Task Factory Workflow** bar.
- Mention the core innovation: *turning real repositories into executable, verified, reproducible benchmark tasks rather than static prompt snippets.*

### 2. Import a Real Repository (`/import`)
- Show both **GitHub HTTPS Clone** (e.g., `https://github.com/octocat/Hello-World`) and **ZIP Archive Upload** (protected against zip-slip and path traversal).
- Click **Import TaskFlow Engine** (or upload a Python ZIP) to demonstrate immediate automated ingestion and AST analysis.

### 3. Inspect AST & Code Opportunities (`/intelligence`)
- Show the **Architecture Summary**, **Folder Tree**, **Language & Symbol Counts**, and **Detected Engineering Opportunities** (cyclomatic complexity, missing docstrings, annotated edge cases, missing test coverage).

### 4. Orchestrate the 6-Agent Pipeline (`/agents` or `/tasks`)
- Navigate to **AI Agent Control Center** (`/agents`) to explain the 6 specialized agents (`Repository Analyst`, `Task Architect`, `Solution Engineer`, `Test Engineer`, `Validation Engineer`, `Quality Auditor`).
- Or go to **Task Factory** (`/tasks`) and click **Generate Tasks**.

### 5. Walk Through a Task Lifecycle (`/tasks/:taskId`)
- Open a generated task (e.g., `Harden DAG Topological Scheduler Against Cycles, Missing Dependencies, and Priority Ties`).
- Show the **Benchmark Readiness Pipeline** stepper and **Next Step** indicator.
- Click through (or inspect):
  1. **Generate Solution** → view color-coded unified diff (`+`/`-` lines) and implementation notes.
  2. **Generate Tests** → inspect unit, edge-case, and regression suites in **Test Intelligence** (`/tests`).
  3. **Run Sandbox Validation** → show real `pytest` execution output, pass rate (`100%`), and verified acceptance criteria.
  4. **Run Quality Audit** → show the 5-axis measurable rubric (Realism, Clarity, Calibration, Non-Ambiguity, Reproducibility) and verdict (`approved`).

### 6. Live Code Workspace (`/workspace`)
- Open a source file in **Monaco Editor** and click **Run Sandbox Pytest** to prove tests execute in an isolated temporary directory without modifying stored baselines unless saved.

### 7. Export Reproducible Benchmark Package (`/benchmark`)
- Preview the `team-bsr-benchmark-v1` JSON bundle.
- Download **JSON**, **ZIP**, or **Markdown** packages (with SHA-256 checksums and reproduction instructions).

### 8. Telemetry, History & API Docs (`/analytics`, `/history`, `/settings`, `/docs`)
- Show Recharts visualizations in **Analytics Dashboard**, structured agent I/O payloads in **Execution History**, secure server-side API key management in **Settings & API**, and the 33 OpenAPI endpoints in **Swagger UI**.
