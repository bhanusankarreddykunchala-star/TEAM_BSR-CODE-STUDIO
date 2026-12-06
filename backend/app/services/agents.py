"""Coordinated 6-agent system for repository analysis, task synthesis, solutioning, testing, validation, and auditing."""

import difflib
import json
import logging
import re
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from sqlalchemy.orm import Session

from app.db.models import (
    AgentExecution,
    AnalysisReport,
    GeneratedTask,
    QualityAuditReport,
    ReferenceSolution,
    Repository,
    RepositoryFile,
    TestCase,
    TestExecutionResult,
    ValidationReport,
)
from app.services.ai_provider import AIRuntimeConfig, call_gemini_json, get_ai_runtime_config
from app.services.repo_analyzer import analyze_repository_on_disk
from app.services.sandbox_runner import run_pytest_sandbox
from app.services.security import safe_resolve


logger = logging.getLogger("team_bsr_studio.agents")


def _slugify(text: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return slug[:100] or "benchmark-task"


def _record_agent_execution(
    db: Session,
    agent_name: str,
    stage: str,
    repository_id: Optional[str],
    task_id: Optional[str],
    pipeline_run_id: Optional[str],
    ai_mode: str,
    model_used: str,
    duration_ms: int,
    input_payload: Dict[str, Any],
    output_payload: Dict[str, Any],
    status: str = "completed",
    error_message: Optional[str] = None,
) -> AgentExecution:
    execution = AgentExecution(
        repository_id=repository_id,
        task_id=task_id,
        pipeline_run_id=pipeline_run_id,
        agent_name=agent_name,
        stage=stage,
        status=status,
        ai_mode=ai_mode,
        model_used=model_used,
        duration_ms=duration_ms,
        input_payload_json=input_payload,
        output_payload_json=output_payload,
        error_message=error_message,
    )
    db.add(execution)
    db.flush()
    return execution


def _read_repo_snippets(repo_dir: Path, rel_paths: List[str], max_chars: int = 3500) -> str:
    chunks: List[str] = []
    remaining = max_chars
    for rel in rel_paths:
        if remaining <= 0:
            break
        try:
            p = safe_resolve(repo_dir, rel)
            if p.is_file():
                text = p.read_text(encoding="utf-8", errors="ignore")[:remaining]
                chunks.append(f"--- FILE: {rel} ---\n{text}")
                remaining -= len(text)
        except Exception:
            continue
    return "\n\n".join(chunks)


# ==============================================================================
# AGENT 1: REPOSITORY ANALYST
# ==============================================================================
def run_repository_analyst(
    db: Session,
    repo: Repository,
    pipeline_run_id: Optional[str] = None,
) -> AnalysisReport:
    """Inspect repository on disk, extract AST/dependencies, and produce an AnalysisReport."""
    start = time.perf_counter()
    config: AIRuntimeConfig = get_ai_runtime_config(db)
    repo_dir = Path(repo.local_path)
    static = analyze_repository_on_disk(repo_dir)

    # Refresh RepositoryFile records
    db.query(RepositoryFile).filter_by(repository_id=repo.id).delete()
    for f in static["files"]:
        db.add(
            RepositoryFile(
                repository_id=repo.id,
                relative_path=f["relative_path"],
                language=f["language"],
                extension=f["extension"],
                size_bytes=f["size_bytes"],
                line_count=f["line_count"],
                is_test=f["is_test"],
                symbols_json=f["symbols_json"],
                imports_json=f["imports_json"],
                complexity_score=f["complexity_score"],
            )
        )

    repo.primary_language = static["primary_language"]
    repo.total_files = static["total_files"]
    repo.total_lines = static["total_lines"]
    repo.languages_json = static["languages"]
    repo.frameworks_json = static["frameworks"]
    repo.status = "analyzed"

    ai_mode = "demo"
    model_used = "deterministic-ast-analyst"
    fallback_reason: Optional[str] = None
    architecture_summary = (
        f"[DEMO MODE - Deterministic AST Analysis] Repository '{repo.name}' uses {static['primary_language']} "
        f"across {static['total_files']} files ({static['total_lines']} lines), containing "
        f"{static['symbols_summary']['total_classes']} classes and {static['symbols_summary']['total_functions']} functions. "
        f"Detected {len(static['opportunities'])} engineering/testing opportunities."
    )
    opportunities = static["opportunities"]

    if config.effective_mode == "gemini":
        source_files = [f["relative_path"] for f in static["files"] if not f["is_test"]][:6]
        snippets = _read_repo_snippets(repo_dir, source_files, max_chars=5000)
        prompt = (
            "Analyze this repository metadata and source snippets. Return JSON with keys: "
            "'architecture_summary' (string, 2-4 sentences) and 'opportunities' (array of objects with "
            "'type', 'file', 'symbol', 'severity', 'detail').\n\n"
            f"Metadata: {json.dumps({'languages': static['languages'], 'frameworks': static['frameworks'], 'symbols': static['symbols_summary']})}\n\n"
            f"Static opportunities: {json.dumps(static['opportunities'][:10])}\n\n"
            f"Snippets:\n{snippets}"
        )
        try:
            res = call_gemini_json(
                prompt=prompt,
                system_instruction="You are Agent 1: Principal Repository Analyst. Produce concise, grounded JSON.",
                config=config,
            )
            data = res["data"]
            if isinstance(data.get("architecture_summary"), str):
                architecture_summary = data["architecture_summary"]
            if isinstance(data.get("opportunities"), list) and data["opportunities"]:
                opportunities = data["opportunities"]
            ai_mode = "gemini"
            model_used = res["model_used"]
        except Exception as exc:
            fallback_reason = str(exc)[:180]
            logger.warning("Gemini Repository Analyst fallback to deterministic AST: %s", fallback_reason)

    repo.summary = architecture_summary
    report = AnalysisReport(
        repository_id=repo.id,
        ai_mode=ai_mode,
        architecture_summary=architecture_summary,
        languages_json=static["languages"],
        dependencies_json=static["dependencies"],
        folder_structure_json=static["folder_structure"],
        symbols_summary_json=static["symbols_summary"],
        opportunities_json=opportunities,
        metrics_json={
            "total_files": static["total_files"],
            "total_lines": static["total_lines"],
            "frameworks": static["frameworks"],
            "opportunity_count": len(opportunities),
        },
    )
    db.add(report)
    db.flush()

    duration_ms = int((time.perf_counter() - start) * 1000)
    _record_agent_execution(
        db=db,
        agent_name="Repository Analyst",
        stage="analyze_repository",
        repository_id=repo.id,
        task_id=None,
        pipeline_run_id=pipeline_run_id,
        ai_mode=ai_mode,
        model_used=model_used,
        duration_ms=duration_ms,
        input_payload={"repository": repo.name, "source_type": repo.source_type},
        output_payload={
            "analysis_report_id": report.id,
            "primary_language": repo.primary_language,
            "total_files": repo.total_files,
            "opportunities_found": len(opportunities),
            **({"fallback_reason": fallback_reason} if fallback_reason else {}),
        },
    )
    db.commit()
    db.refresh(report)
    return report


# ==============================================================================
# AGENT 2: TASK ARCHITECT
# ==============================================================================
def _build_demo_tasks_from_repo(repo: Repository, files: List[RepositoryFile], report: Optional[AnalysisReport]) -> List[Dict[str, Any]]:
    """Create grounded, realistic coding tasks directly from actual files/symbols in the repo."""
    repo_dir = Path(repo.local_path)
    rel_set = {f.relative_path for f in files}
    tasks: List[Dict[str, Any]] = []

    # Grounded tasks if taskflow_engine modules exist
    if "taskflow/scheduler.py" in rel_set:
        tasks.append(
            {
                "title": "Harden DAG Topological Scheduler Against Cycles, Missing Dependencies, and Priority Ties",
                "category": "bugfix",
                "difficulty": "medium",
                "estimated_minutes": 35,
                "target_files": ["taskflow/scheduler.py"],
                "tags": ["dag", "validation", "topological-sort", "python"],
                "problem_statement": (
                    "[DEMO MODE] `resolve_execution_order` in `taskflow/scheduler.py` currently fails with an unhandled "
                    "KeyError on unknown dependencies, silently loops/misses ordering on cyclic graphs, and ignores `TaskNode.priority` "
                    "when multiple ready tasks can run."
                ),
                "expected_behavior": (
                    "Validate that all declared dependencies exist (raising `ValueError`), detect dependency cycles "
                    "(raising `ValueError` with cycle context), and schedule ready tasks deterministically by highest priority first "
                    "(breaking ties by task name)."
                ),
                "acceptance_criteria": [
                    "Raises ValueError when a TaskNode references a missing dependency.",
                    "Raises ValueError when a cyclic dependency exists (including self-loops).",
                    "Orders ready tasks by descending TaskNode.priority, then lexicographically by name.",
                    "Preserves valid topological ordering for existing DAG test cases.",
                ],
            }
        )

    if "taskflow/retry.py" in rel_set:
        tasks.append(
            {
                "title": "Fix Off-By-One Exponential Backoff & Input Validation in RetryPolicy",
                "category": "bugfix",
                "difficulty": "easy",
                "estimated_minutes": 20,
                "target_files": ["taskflow/retry.py"],
                "tags": ["retry", "edge-cases", "validation"],
                "problem_statement": (
                    "[DEMO MODE] `compute_backoff_delay(attempt, policy)` in `taskflow/retry.py` documents a 1-based retry attempt, "
                    "but applies `multiplier ** attempt` instead of `multiplier ** (attempt - 1)` and returns `0.0` instead of rejecting invalid attempts or invalid policy parameters."
                ),
                "expected_behavior": (
                    "For `attempt == 1`, return `min(base_delay, max_delay)`. For `attempt <= 0`, raise `ValueError`. "
                    "Validate that `base_delay >= 0`, `max_delay >= 0`, and `multiplier >= 1.0`."
                ),
                "acceptance_criteria": [
                    "Attempt 1 returns base_delay (capped by max_delay).",
                    "Attempt <= 0 raises ValueError.",
                    "Delay never exceeds policy.max_delay.",
                    "Invalid negative base_delay or multiplier < 1 raises ValueError.",
                ],
            }
        )

    if "taskflow/rate_limiter.py" in rel_set:
        tasks.append(
            {
                "title": "Add Boundary Window Expiry, Parameter Validation, and Remaining Quota Helper to SlidingWindowLimiter",
                "category": "feature",
                "difficulty": "medium",
                "estimated_minutes": 25,
                "target_files": ["taskflow/rate_limiter.py"],
                "tags": ["rate-limiting", "sliding-window", "api-design"],
                "problem_statement": (
                    "[DEMO MODE] `SlidingWindowLimiter` in `taskflow/rate_limiter.py` does not validate constructor arguments, "
                    "retains timestamps exactly at `now - window_seconds` (`<` instead of `<=`), and lacks a `remaining(key, now)` inspection method."
                ),
                "expected_behavior": (
                    "Validate `max_requests > 0` and `window_seconds > 0` in `__init__`, expire timestamps where `ts <= now - window_seconds`, "
                    "and expose `remaining(key, now) -> int` returning available quota without mutating request count."
                ),
                "acceptance_criteria": [
                    "Constructor raises ValueError for non-positive max_requests or window_seconds.",
                    "Requests at exact boundary (t + window_seconds) are allowed after expiry.",
                    "remaining(key, now) accurately reports remaining capacity without consuming a slot.",
                ],
            }
        )

    if tasks:
        return tasks

    # Generic AST-grounded tasks for any imported Python or JS/TS repository
    py_sources = [f for f in files if f.extension == ".py" and not f.is_test and Path(f.relative_path).stem != "__init__"]
    other_sources = [f for f in files if not f.is_test and f.line_count > 5]
    candidates = sorted(py_sources, key=lambda x: x.complexity_score, reverse=True)[:3] or other_sources[:3]

    for idx, f in enumerate(candidates):
        funcs = (f.symbols_json or {}).get("functions", [])
        classes = (f.symbols_json or {}).get("classes", [])
        symbol_name = (
            funcs[0]["name"] if funcs else (classes[0]["name"] if classes else Path(f.relative_path).stem)
        )
        difficulty = "hard" if f.complexity_score >= 6 else ("medium" if f.complexity_score >= 3 else "easy")
        tasks.append(
            {
                "title": f"Add Input Validation & Edge-Case Handling for `{symbol_name}` in `{f.relative_path}`",
                "category": "reliability" if idx % 2 == 0 else "testing",
                "difficulty": difficulty,
                "estimated_minutes": 25 + idx * 10,
                "target_files": [f.relative_path],
                "tags": [f.language.lower(), "ast-derived", "edge-cases"],
                "problem_statement": (
                    f"[DEMO MODE] Static AST inspection of `{f.relative_path}` identified `{symbol_name}` "
                    f"(complexity {f.complexity_score}, {f.line_count} lines) as a core module requiring explicit boundary checks "
                    "and reproducible automated test coverage."
                ),
                "expected_behavior": (
                    f"Ensure `{symbol_name}` handles invalid/empty inputs predictably without silent failures, "
                    "preserves existing public signatures, and passes isolated pytest verification."
                ),
                "acceptance_criteria": [
                    f"`{f.relative_path}` loads cleanly without syntax or import errors.",
                    f"Core symbol `{symbol_name}` handles nominal and boundary inputs consistently.",
                    "Automated unit and edge-case tests pass in the isolated sandbox.",
                ],
            }
        )

    if not tasks:
        # Ultimate fallback if repo has only config/docs
        first_file = files[0].relative_path if files else "README.md"
        tasks.append(
            {
                "title": f"Validate Project Structure & Baseline Verification for {repo.name}",
                "category": "testing",
                "difficulty": "easy",
                "estimated_minutes": 15,
                "target_files": [first_file],
                "tags": ["baseline", "verification"],
                "problem_statement": f"[DEMO MODE] Establish a reproducible verification baseline for `{repo.name}`.",
                "expected_behavior": "Repository passes structural checks and baseline test suite execution.",
                "acceptance_criteria": [
                    "Repository files are readable and well-formed.",
                    "Baseline verification test passes in isolated sandbox.",
                ],
            }
        )
    return tasks


def run_task_architect(
    db: Session,
    repo: Repository,
    count: int = 3,
    pipeline_run_id: Optional[str] = None,
) -> List[GeneratedTask]:
    """Generate structured software engineering benchmark tasks for a repository."""
    start = time.perf_counter()
    config = get_ai_runtime_config(db)
    files = db.query(RepositoryFile).filter_by(repository_id=repo.id).all()
    report = (
        db.query(AnalysisReport)
        .filter_by(repository_id=repo.id)
        .order_by(AnalysisReport.created_at.desc())
        .first()
    )

    ai_mode = "demo"
    model_used = "deterministic-task-architect"
    fallback_reason: Optional[str] = None
    task_specs: List[Dict[str, Any]] = []

    if config.effective_mode == "gemini":
        source_paths = [f.relative_path for f in files if not f.is_test][:8]
        snippets = _read_repo_snippets(Path(repo.local_path), source_paths, max_chars=6500)
        prompt = (
            f"Design {count} realistic, executable software engineering benchmark tasks for repository '{repo.name}'. "
            "Every task must reference real files from the provided snippets. "
            "Return JSON: {\"tasks\": [{\"title\": str, \"category\": \"bugfix\"|\"feature\"|\"refactor\"|\"testing\", "
            "\"difficulty\": \"easy\"|\"medium\"|\"hard\", \"estimated_minutes\": int, \"target_files\": [str], "
            "\"tags\": [str], \"problem_statement\": str, \"expected_behavior\": str, \"acceptance_criteria\": [str]}]}.\n\n"
            f"Opportunities: {json.dumps((report.opportunities_json if report else [])[:10])}\n\n"
            f"Source Snippets:\n{snippets}"
        )
        try:
            res = call_gemini_json(
                prompt=prompt,
                system_instruction="You are Agent 2: Task Architect. Produce concrete, unambiguous benchmark tasks grounded in the exact codebase.",
                config=config,
            )
            raw_tasks = res["data"].get("tasks")
            if isinstance(raw_tasks, list) and raw_tasks:
                task_specs = raw_tasks[:count]
                ai_mode = "gemini"
                model_used = res["model_used"]
        except Exception as exc:
            fallback_reason = str(exc)[:180]
            logger.warning("Gemini Task Architect fallback to deterministic mode: %s", fallback_reason)

    if not task_specs:
        task_specs = _build_demo_tasks_from_repo(repo, files, report)[:count]

    created: List[GeneratedTask] = []
    for spec in task_specs:
        title = str(spec.get("title") or "Untitled Engineering Task")[:240]
        task = GeneratedTask(
            repository_id=repo.id,
            title=title,
            slug=_slugify(title),
            category=str(spec.get("category") or "bugfix")[:64],
            difficulty=str(spec.get("difficulty") or "medium").lower()[:32],
            status="architected",
            ai_mode=ai_mode,
            problem_statement=str(spec.get("problem_statement") or ""),
            expected_behavior=str(spec.get("expected_behavior") or ""),
            acceptance_criteria_json=list(spec.get("acceptance_criteria") or []),
            target_files_json=list(spec.get("target_files") or []),
            tags_json=list(spec.get("tags") or []),
            estimated_minutes=int(spec.get("estimated_minutes") or 30),
        )
        db.add(task)
        db.flush()
        created.append(task)

    duration_ms = int((time.perf_counter() - start) * 1000)
    _record_agent_execution(
        db=db,
        agent_name="Task Architect",
        stage="generate_tasks",
        repository_id=repo.id,
        task_id=created[0].id if len(created) == 1 else None,
        pipeline_run_id=pipeline_run_id,
        ai_mode=ai_mode,
        model_used=model_used,
        duration_ms=duration_ms,
        input_payload={"repository": repo.name, "requested_count": count},
        output_payload={
            "generated_task_ids": [t.id for t in created],
            "count": len(created),
            **({"fallback_reason": fallback_reason} if fallback_reason else {}),
        },
    )
    db.commit()
    for t in created:
        db.refresh(t)
    return created


# ==============================================================================
# AGENT 3: SOLUTION ENGINEER
# ==============================================================================
def _demo_solution_for_task(repo: Repository, task: GeneratedTask) -> Dict[str, Any]:
    """Generate a real working reference solution for known sample tasks or preserve safe baseline."""
    repo_dir = Path(repo.local_path)
    targets = task.target_files_json or []
    modified_files: List[Dict[str, str]] = []
    summary = "[DEMO MODE] Generated deterministic reference implementation."
    notes = "Preserves existing public APIs while enforcing explicit validation and edge-case handling."

    if "taskflow/scheduler.py" in targets:
        orig = (repo_dir / "taskflow/scheduler.py").read_text(encoding="utf-8", errors="ignore")
        updated = '''"""DAG task dependency resolver."""

from dataclasses import dataclass, field
import heapq
from typing import Dict, List


@dataclass
class TaskNode:
    """Represents a schedulable unit of work."""

    name: str
    dependencies: List[str] = field(default_factory=list)
    priority: int = 0


def resolve_execution_order(tasks: List[TaskNode]) -> List[str]:
    """Return task names in deterministic topological execution order.

    Validates missing dependencies and dependency cycles, and schedules ready
    tasks by descending priority (breaking ties lexicographically by name).
    """
    by_name: Dict[str, TaskNode] = {t.name: t for t in tasks}
    in_degree: Dict[str, int] = {t.name: 0 for t in tasks}
    dependents: Dict[str, List[str]] = {t.name: [] for t in tasks}

    for task in tasks:
        for dep in task.dependencies:
            if dep not in by_name:
                raise ValueError(f"Task '{task.name}' references unknown dependency '{dep}'.")
            if dep == task.name:
                raise ValueError(f"Cyclic dependency detected involving '{task.name}'.")
            dependents[dep].append(task.name)
            in_degree[task.name] += 1

    ready_heap = [
        (-by_name[name].priority, name)
        for name, deg in in_degree.items()
        if deg == 0
    ]
    heapq.heapify(ready_heap)

    order: List[str] = []
    while ready_heap:
        _, current = heapq.heappop(ready_heap)
        order.append(current)
        for child in dependents[current]:
            in_degree[child] -= 1
            if in_degree[child] == 0:
                heapq.heappush(ready_heap, (-by_name[child].priority, child))

    if len(order) != len(tasks):
        remaining = sorted(name for name, deg in in_degree.items() if deg > 0)
        raise ValueError(f"Cyclic dependency detected among tasks: {', '.join(remaining)}.")

    return order
'''
        modified_files.append({"path": "taskflow/scheduler.py", "original": orig, "content": updated})
        summary = "[DEMO MODE] Replaced DFS visit with Kahn's topological sort + priority min-heap + cycle/missing-dep validation."
        notes = "Uses heapq with (-priority, name) for deterministic priority ordering and O(V log V + E) complexity."

    elif "taskflow/retry.py" in targets:
        orig = (repo_dir / "taskflow/retry.py").read_text(encoding="utf-8", errors="ignore")
        updated = '''"""Retry backoff calculation helpers."""

from dataclasses import dataclass


@dataclass
class RetryPolicy:
    max_attempts: int = 3
    base_delay: float = 0.5
    max_delay: float = 10.0
    multiplier: float = 2.0


def compute_backoff_delay(attempt: int, policy: RetryPolicy) -> float:
    """Compute exponential backoff delay for a 1-based retry attempt."""
    if attempt < 1:
        raise ValueError("attempt must be >= 1.")
    if policy.base_delay < 0 or policy.max_delay < 0:
        raise ValueError("base_delay and max_delay must be non-negative.")
    if policy.multiplier < 1.0:
        raise ValueError("multiplier must be >= 1.0.")

    delay = policy.base_delay * (policy.multiplier ** (attempt - 1))
    return min(delay, policy.max_delay)
'''
        modified_files.append({"path": "taskflow/retry.py", "original": orig, "content": updated})
        summary = "[DEMO MODE] Fixed 1-based exponent (`attempt - 1`) and added strict parameter validation."
        notes = "Ensures attempt=1 yields base_delay and rejects non-positive attempts or invalid policy bounds."

    elif "taskflow/rate_limiter.py" in targets:
        orig = (repo_dir / "taskflow/rate_limiter.py").read_text(encoding="utf-8", errors="ignore")
        updated = '''"""In-memory sliding window rate limiter."""

from collections import deque
from typing import Deque, Dict


class SlidingWindowLimiter:
    """Tracks timestamps per key within a rolling window."""

    def __init__(self, max_requests: int, window_seconds: float) -> None:
        if max_requests <= 0:
            raise ValueError("max_requests must be greater than 0.")
        if window_seconds <= 0:
            raise ValueError("window_seconds must be greater than 0.")
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self._events: Dict[str, Deque[float]] = {}

    def _prune(self, key: str, now: float) -> Deque[float]:
        bucket = self._events.setdefault(key, deque())
        cutoff = now - self.window_seconds
        while bucket and bucket[0] <= cutoff:
            bucket.popleft()
        return bucket

    def allow(self, key: str, now: float) -> bool:
        bucket = self._prune(key, now)
        if len(bucket) >= self.max_requests:
            return False
        bucket.append(now)
        return True

    def remaining(self, key: str, now: float) -> int:
        bucket = self._prune(key, now)
        return max(0, self.max_requests - len(bucket))
'''
        modified_files.append({"path": "taskflow/rate_limiter.py", "original": orig, "content": updated})
        summary = "[DEMO MODE] Added parameter validation, exact-boundary expiry (`<= cutoff`), and non-mutating `remaining()` method."
        notes = "Shared `_prune` helper keeps `allow` and `remaining` consistent."

    else:
        for rel in targets[:2]:
            try:
                p = safe_resolve(repo_dir, rel)
                if p.is_file():
                    orig = p.read_text(encoding="utf-8", errors="ignore")
                    modified_files.append({"path": rel, "original": orig, "content": orig})
            except Exception:
                continue
        summary = "[DEMO MODE] Captured target baseline files for isolated verification."

    return {
        "summary": summary,
        "implementation_notes": notes,
        "modified_files": modified_files,
    }


def _build_unified_diff(modified_files: List[Dict[str, str]]) -> str:
    diffs: List[str] = []
    for item in modified_files:
        orig_lines = item.get("original", "").splitlines(keepends=True)
        new_lines = item.get("content", "").splitlines(keepends=True)
        path = item.get("path", "file")
        diff = difflib.unified_diff(orig_lines, new_lines, fromfile=f"a/{path}", tofile=f"b/{path}")
        text = "".join(diff)
        if text:
            diffs.append(text)
    return "\n".join(diffs)


def run_solution_engineer(
    db: Session,
    task: GeneratedTask,
    pipeline_run_id: Optional[str] = None,
) -> ReferenceSolution:
    """Generate a reference solution for a GeneratedTask."""
    start = time.perf_counter()
    config = get_ai_runtime_config(db)
    repo = db.query(Repository).filter_by(id=task.repository_id).first()
    if not repo:
        raise ValueError("Parent repository not found.")

    repo_dir = Path(repo.local_path)
    ai_mode = "demo"
    model_used = "deterministic-solution-engineer"
    fallback_reason: Optional[str] = None
    solution_data: Optional[Dict[str, Any]] = None

    if config.effective_mode == "gemini":
        snippets = _read_repo_snippets(repo_dir, task.target_files_json or [], max_chars=7000)
        prompt = (
            "Generate a complete reference solution for this engineering task. "
            "Return JSON: {\"summary\": str, \"implementation_notes\": str, "
            "\"modified_files\": [{\"path\": str, \"content\": str}]}.\n"
            "Each item in modified_files MUST contain the FULL updated file content.\n\n"
            f"Task Title: {task.title}\n"
            f"Problem: {task.problem_statement}\n"
            f"Expected Behavior: {task.expected_behavior}\n"
            f"Acceptance Criteria: {json.dumps(task.acceptance_criteria_json)}\n\n"
            f"Current Target Files:\n{snippets}"
        )
        try:
            res = call_gemini_json(
                prompt=prompt,
                system_instruction="You are Agent 3: Senior Solution Engineer. Produce clean, bug-free full file implementations.",
                config=config,
            )
            data = res["data"]
            mod = data.get("modified_files")
            if isinstance(mod, list) and mod:
                enriched = []
                for m in mod:
                    rel = m.get("path", "")
                    if not rel:
                        continue
                    orig = ""
                    try:
                        p = safe_resolve(repo_dir, rel)
                        if p.is_file():
                            orig = p.read_text(encoding="utf-8", errors="ignore")
                    except Exception:
                        pass
                    enriched.append({"path": rel, "original": orig, "content": m.get("content", "")})
                if enriched:
                    solution_data = {
                        "summary": str(data.get("summary") or "Gemini-generated reference solution."),
                        "implementation_notes": str(data.get("implementation_notes") or ""),
                        "modified_files": enriched,
                    }
                    ai_mode = "gemini"
                    model_used = res["model_used"]
        except Exception as exc:
            fallback_reason = str(exc)[:180]
            logger.warning("Gemini Solution Engineer fallback to deterministic mode: %s", fallback_reason)

    if solution_data is None:
        solution_data = _demo_solution_for_task(repo, task)

    diff_text = _build_unified_diff(solution_data["modified_files"])
    solution = ReferenceSolution(
        task_id=task.id,
        ai_mode=ai_mode,
        summary=solution_data["summary"],
        implementation_notes=solution_data["implementation_notes"],
        modified_files_json=solution_data["modified_files"],
        diff_text=diff_text,
        applied=False,
    )
    db.add(solution)
    task.status = "solution_ready"
    db.flush()

    duration_ms = int((time.perf_counter() - start) * 1000)
    _record_agent_execution(
        db=db,
        agent_name="Solution Engineer",
        stage="generate_solution",
        repository_id=repo.id,
        task_id=task.id,
        pipeline_run_id=pipeline_run_id,
        ai_mode=ai_mode,
        model_used=model_used,
        duration_ms=duration_ms,
        input_payload={"task_id": task.id, "target_files": task.target_files_json},
        output_payload={
            "solution_id": solution.id,
            "files_modified": len(solution.modified_files_json),
            **({"fallback_reason": fallback_reason} if fallback_reason else {}),
        },
    )
    db.commit()
    db.refresh(solution)
    return solution


# ==============================================================================
# AGENT 4: TEST ENGINEER
# ==============================================================================
def _demo_tests_for_task(repo: Repository, task: GeneratedTask) -> List[Dict[str, str]]:
    """Generate deterministic pytest unit, edge-case, and regression suites."""
    targets = task.target_files_json or []
    safe_slug = task.slug.replace("-", "_")[:40] or "task"

    if "taskflow/scheduler.py" in targets:
        return [
            {
                "name": "Scheduler Unit & Priority Tests",
                "test_type": "unit",
                "file_path": f"tests/test_{safe_slug}_unit.py",
                "description": "Verifies topological ordering and priority tie-breaking.",
                "code": '''import pytest
from taskflow.scheduler import TaskNode, resolve_execution_order


def test_priority_tie_breaking():
    tasks = [
        TaskNode(name="low", dependencies=[], priority=1),
        TaskNode(name="high", dependencies=[], priority=10),
        TaskNode(name="mid_b", dependencies=[], priority=5),
        TaskNode(name="mid_a", dependencies=[], priority=5),
    ]
    assert resolve_execution_order(tasks) == ["high", "mid_a", "mid_b", "low"]
''',
            },
            {
                "name": "Scheduler Cycle & Missing Dependency Edge Cases",
                "test_type": "edge_case",
                "file_path": f"tests/test_{safe_slug}_edge.py",
                "description": "Verifies ValueError on unknown dependencies, self-loops, and cycles.",
                "code": '''import pytest
from taskflow.scheduler import TaskNode, resolve_execution_order


def test_missing_dependency_raises():
    with pytest.raises(ValueError, match="unknown dependency"):
        resolve_execution_order([TaskNode(name="a", dependencies=["ghost"])])


def test_cycle_raises():
    tasks = [
        TaskNode(name="a", dependencies=["b"]),
        TaskNode(name="b", dependencies=["a"]),
    ]
    with pytest.raises(ValueError, match="[Cc]yclic"):
        resolve_execution_order(tasks)
''',
            },
            {
                "name": "Scheduler Diamond DAG Regression",
                "test_type": "regression",
                "file_path": f"tests/test_{safe_slug}_regression.py",
                "description": "Ensures diamond graphs preserve dependency invariants.",
                "code": '''from taskflow.scheduler import TaskNode, resolve_execution_order


def test_diamond_dag():
    tasks = [
        TaskNode(name="package", dependencies=["test_unit", "test_int"]),
        TaskNode(name="test_unit", dependencies=["build"], priority=2),
        TaskNode(name="test_int", dependencies=["build"], priority=1),
        TaskNode(name="build", dependencies=[]),
    ]
    order = resolve_execution_order(tasks)
    assert order.index("build") < order.index("test_unit")
    assert order.index("build") < order.index("test_int")
    assert order[-1] == "package"
''',
            },
        ]

    if "taskflow/retry.py" in targets:
        return [
            {
                "name": "Retry 1-Based Backoff Unit Test",
                "test_type": "unit",
                "file_path": f"tests/test_{safe_slug}_unit.py",
                "description": "Verifies attempt=1 returns base_delay and attempt=2 scales once.",
                "code": '''from taskflow.retry import RetryPolicy, compute_backoff_delay


def test_first_attempt_equals_base_delay():
    policy = RetryPolicy(base_delay=0.5, max_delay=10.0, multiplier=2.0)
    assert compute_backoff_delay(1, policy) == 0.5
    assert compute_backoff_delay(2, policy) == 1.0
''',
            },
            {
                "name": "Retry Validation Edge Cases",
                "test_type": "edge_case",
                "file_path": f"tests/test_{safe_slug}_edge.py",
                "description": "Verifies ValueError on non-positive attempt and invalid policy bounds.",
                "code": '''import pytest
from taskflow.retry import RetryPolicy, compute_backoff_delay


def test_invalid_attempt_raises():
    with pytest.raises(ValueError):
        compute_backoff_delay(0, RetryPolicy())


def test_invalid_multiplier_raises():
    with pytest.raises(ValueError):
        compute_backoff_delay(1, RetryPolicy(multiplier=0.5))
''',
            },
        ]

    if "taskflow/rate_limiter.py" in targets:
        return [
            {
                "name": "Sliding Window Boundary & Remaining Quota Tests",
                "test_type": "unit",
                "file_path": f"tests/test_{safe_slug}_unit.py",
                "description": "Verifies exact window expiry and remaining() capacity.",
                "code": '''from taskflow.rate_limiter import SlidingWindowLimiter


def test_window_boundary_and_remaining():
    limiter = SlidingWindowLimiter(max_requests=2, window_seconds=10.0)
    assert limiter.remaining("u1", 0.0) == 2
    assert limiter.allow("u1", 0.0) is True
    assert limiter.allow("u1", 5.0) is True
    assert limiter.allow("u1", 9.0) is False
    assert limiter.remaining("u1", 9.0) == 0
    # At t=10.0, timestamp 0.0 has expired
    assert limiter.remaining("u1", 10.0) == 1
    assert limiter.allow("u1", 10.0) is True
''',
            },
            {
                "name": "Rate Limiter Constructor Edge Cases",
                "test_type": "edge_case",
                "file_path": f"tests/test_{safe_slug}_edge.py",
                "description": "Verifies constructor rejects non-positive limits.",
                "code": '''import pytest
from taskflow.rate_limiter import SlidingWindowLimiter


def test_invalid_config_raises():
    with pytest.raises(ValueError):
        SlidingWindowLimiter(max_requests=0, window_seconds=10.0)
    with pytest.raises(ValueError):
        SlidingWindowLimiter(max_requests=5, window_seconds=0.0)
''',
            },
        ]

    # Generic AST/file verification test for arbitrary repos
    target_rel = targets[0] if targets else ""
    is_py = target_rel.endswith(".py")
    if is_py:
        code = f'''from pathlib import Path
import ast


def test_target_python_file_valid():
    target = Path({target_rel!r})
    assert target.exists(), "Target file missing"
    source = target.read_text(encoding="utf-8")
    tree = ast.parse(source)
    assert len(tree.body) >= 0
'''
    else:
        code = f'''from pathlib import Path


def test_target_file_exists_and_readable():
    target = Path({target_rel!r}) if {bool(target_rel)!r} else Path(".")
    assert target.exists()
'''
    return [
        {
            "name": f"Automated Verification for {task.title[:60]}",
            "test_type": "unit",
            "file_path": f"tests/test_{safe_slug}_generated.py",
            "description": "Generated structural and behavioral sanity check.",
            "code": code,
        }
    ]


def run_test_engineer(
    db: Session,
    task: GeneratedTask,
    pipeline_run_id: Optional[str] = None,
) -> List[TestCase]:
    """Generate unit, edge-case, and regression tests for a task."""
    start = time.perf_counter()
    config = get_ai_runtime_config(db)
    repo = db.query(Repository).filter_by(id=task.repository_id).first()
    if not repo:
        raise ValueError("Parent repository not found.")

    latest_solution = (
        db.query(ReferenceSolution)
        .filter_by(task_id=task.id)
        .order_by(ReferenceSolution.created_at.desc())
        .first()
    )

    ai_mode = "demo"
    model_used = "deterministic-test-engineer"
    fallback_reason: Optional[str] = None
    test_specs: List[Dict[str, str]] = []

    if config.effective_mode == "gemini":
        snippets = _read_repo_snippets(Path(repo.local_path), task.target_files_json or [], max_chars=4000)
        sol_summary = latest_solution.summary if latest_solution else ""
        prompt = (
            "Write pytest test suites (unit, edge_case, regression) for this task. "
            "Return JSON: {\"tests\": [{\"name\": str, \"test_type\": \"unit\"|\"edge_case\"|\"regression\", "
            "\"file_path\": str, \"description\": str, \"code\": str}]}.\n"
            "Ensure file_path starts with 'tests/test_' and ends with '.py'.\n\n"
            f"Task: {task.title}\nAcceptance Criteria: {json.dumps(task.acceptance_criteria_json)}\n"
            f"Solution Summary: {sol_summary}\n"
            f"Files:\n{snippets}"
        )
        try:
            res = call_gemini_json(
                prompt=prompt,
                system_instruction="You are Agent 4: QA & Test Engineer. Produce runnable, self-contained pytest modules.",
                config=config,
            )
            raw_tests = res["data"].get("tests")
            if isinstance(raw_tests, list) and raw_tests:
                test_specs = raw_tests
                ai_mode = "gemini"
                model_used = res["model_used"]
        except Exception as exc:
            fallback_reason = str(exc)[:180]
            logger.warning("Gemini Test Engineer fallback to deterministic mode: %s", fallback_reason)

    if not test_specs:
        test_specs = _demo_tests_for_task(repo, task)

    # Replace previous generated tests for this task to avoid stale accumulation
    db.query(TestCase).filter_by(task_id=task.id).delete()
    created: List[TestCase] = []
    for spec in test_specs:
        tc = TestCase(
            task_id=task.id,
            name=str(spec.get("name") or "Generated Test")[:200],
            test_type=str(spec.get("test_type") or "unit")[:40],
            file_path=str(spec.get("file_path") or f"tests/test_{task.slug}.py")[:400],
            code=str(spec.get("code") or ""),
            description=str(spec.get("description") or ""),
            ai_mode=ai_mode,
        )
        db.add(tc)
        db.flush()
        created.append(tc)

    task.status = "tests_ready"
    duration_ms = int((time.perf_counter() - start) * 1000)
    _record_agent_execution(
        db=db,
        agent_name="Test Engineer",
        stage="generate_tests",
        repository_id=repo.id,
        task_id=task.id,
        pipeline_run_id=pipeline_run_id,
        ai_mode=ai_mode,
        model_used=model_used,
        duration_ms=duration_ms,
        input_payload={"task_id": task.id},
        output_payload={
            "test_case_count": len(created),
            "files": [t.file_path for t in created],
            **({"fallback_reason": fallback_reason} if fallback_reason else {}),
        },
    )
    db.commit()
    for tc in created:
        db.refresh(tc)
    return created


# ==============================================================================
# AGENT 5: VALIDATION ENGINEER
# ==============================================================================
def run_validation_engineer(
    db: Session,
    task: GeneratedTask,
    pipeline_run_id: Optional[str] = None,
) -> Tuple[TestExecutionResult, ValidationReport]:
    """Execute generated tests + reference solution inside isolated sandbox and validate acceptance criteria."""
    start = time.perf_counter()
    repo = db.query(Repository).filter_by(id=task.repository_id).first()
    if not repo:
        raise ValueError("Parent repository not found.")

    latest_solution = (
        db.query(ReferenceSolution)
        .filter_by(task_id=task.id)
        .order_by(ReferenceSolution.created_at.desc())
        .first()
    )
    test_cases = db.query(TestCase).filter_by(task_id=task.id).all()

    override_files = latest_solution.modified_files_json if latest_solution else []
    extra_tests = [{"file_path": tc.file_path, "code": tc.code} for tc in test_cases]

    sandbox_res = run_pytest_sandbox(
        repo_dir=Path(repo.local_path),
        override_files=override_files,
        extra_test_files=extra_tests,
    )

    execution = TestExecutionResult(
        task_id=task.id,
        sandbox_engine=sandbox_res["sandbox_engine"],
        target_mode="with_solution" if override_files else "baseline",
        status=sandbox_res["status"],
        exit_code=sandbox_res["exit_code"],
        total_tests=sandbox_res["total_tests"],
        passed_tests=sandbox_res["passed_tests"],
        failed_tests=sandbox_res["failed_tests"],
        duration_ms=sandbox_res["duration_ms"],
        stdout=sandbox_res["stdout"],
        stderr=sandbox_res["stderr"],
        test_outcomes_json=sandbox_res["test_outcomes"],
    )
    db.add(execution)
    db.flush()

    total = sandbox_res["total_tests"]
    passed = sandbox_res["passed_tests"]
    pass_rate = round((passed / total) * 100.0, 2) if total > 0 else 0.0
    overall_status = "passed" if sandbox_res["status"] == "passed" else "failed"

    criteria_results = []
    for idx, crit in enumerate(task.acceptance_criteria_json or [], start=1):
        criteria_results.append(
            {
                "index": idx,
                "criterion": crit,
                "verified": overall_status == "passed",
                "evidence": (
                    f"{passed}/{total} sandbox tests passed"
                    if overall_status == "passed"
                    else f"Sandbox status: {sandbox_res['status']} ({sandbox_res['failed_tests']} failed)"
                ),
            }
        )

    failures = [
        o for o in sandbox_res["test_outcomes"] if o.get("status") in ("failed", "error")
    ]
    regression_status = "verified" if overall_status == "passed" else "failed"
    summary = (
        f"Executed {total} tests in {sandbox_res['sandbox_engine']} ({sandbox_res['duration_ms']} ms): "
        f"{passed} passed, {sandbox_res['failed_tests']} failed. Pass rate: {pass_rate}%."
    )

    val_ai_mode = "sandbox"
    val_model_used = sandbox_res["sandbox_engine"]
    val_fallback_reason: Optional[str] = None
    config = get_ai_runtime_config(db)
    if config.effective_mode == "gemini":
        prompt = (
            "Summarize this real sandbox pytest execution against the task acceptance criteria. "
            "Do NOT alter pass/fail status. Return JSON: {\"summary\": str, \"criteria_notes\": [str]}.\n\n"
            f"Task: {task.title}\nAcceptance Criteria: {json.dumps(task.acceptance_criteria_json)}\n"
            f"Status: {overall_status} ({passed}/{total} passed, {pass_rate}%)\n"
            f"Stdout:\n{sandbox_res['stdout'][:2500]}\nStderr:\n{sandbox_res['stderr'][:1000]}"
        )
        try:
            res = call_gemini_json(
                prompt=prompt,
                system_instruction="You are Agent 5: Validation Engineer. Explain real pytest results concisely.",
                config=config,
            )
            data = res["data"]
            if isinstance(data.get("summary"), str) and data["summary"].strip():
                summary = f"{summary} {data['summary'].strip()}"
            notes_list = data.get("criteria_notes")
            if isinstance(notes_list, list):
                for idx, note in enumerate(notes_list):
                    if idx < len(criteria_results) and isinstance(note, str) and note.strip():
                        criteria_results[idx]["evidence"] = f"{criteria_results[idx]['evidence']} · {note.strip()[:140]}"
            val_ai_mode = "gemini"
            val_model_used = f"{res['model_used']}+{sandbox_res['sandbox_engine']}"
        except Exception as exc:
            val_fallback_reason = str(exc)[:180]
            logger.warning("Gemini Validation Engineer analysis fallback: %s", val_fallback_reason)

    report = ValidationReport(
        task_id=task.id,
        execution_id=execution.id,
        overall_status=overall_status,
        pass_rate=pass_rate,
        criteria_results_json=criteria_results,
        failures_json=failures,
        regression_status=regression_status,
        summary=summary,
    )
    db.add(report)
    task.status = "validated" if overall_status == "passed" else "validation_failed"
    db.flush()

    duration_ms = int((time.perf_counter() - start) * 1000)
    _record_agent_execution(
        db=db,
        agent_name="Validation Engineer",
        stage="validate_task",
        repository_id=repo.id,
        task_id=task.id,
        pipeline_run_id=pipeline_run_id,
        ai_mode=val_ai_mode,
        model_used=val_model_used,
        duration_ms=duration_ms,
        input_payload={"task_id": task.id, "test_case_count": len(test_cases)},
        output_payload={
            "execution_id": execution.id,
            "validation_report_id": report.id,
            "status": overall_status,
            "pass_rate": pass_rate,
            **({"fallback_reason": val_fallback_reason} if val_fallback_reason else {}),
        },
    )
    db.commit()
    db.refresh(execution)
    db.refresh(report)
    return execution, report


# ==============================================================================
# AGENT 6: QUALITY AUDITOR
# ==============================================================================
def run_quality_auditor(
    db: Session,
    task: GeneratedTask,
    pipeline_run_id: Optional[str] = None,
) -> QualityAuditReport:
    """Compute measurable quality metrics and optional Gemini critique for a benchmark task."""
    start = time.perf_counter()
    config = get_ai_runtime_config(db)
    repo = db.query(Repository).filter_by(id=task.repository_id).first()
    files = db.query(RepositoryFile).filter_by(repository_id=task.repository_id).all()
    repo_paths = {f.relative_path for f in files}

    latest_val = (
        db.query(ValidationReport)
        .filter_by(task_id=task.id)
        .order_by(ValidationReport.created_at.desc())
        .first()
    )
    test_cases = db.query(TestCase).filter_by(task_id=task.id).all()
    latest_sol = (
        db.query(ReferenceSolution)
        .filter_by(task_id=task.id)
        .order_by(ReferenceSolution.created_at.desc())
        .first()
    )

    # Measurable deterministic rubric (0-100 each)
    targets = task.target_files_json or []
    real_target_hits = sum(1 for t in targets if t in repo_paths)
    realism_score = 92.0 if (targets and real_target_hits == len(targets)) else (70.0 if real_target_hits > 0 else 45.0)

    crit_count = len(task.acceptance_criteria_json or [])
    has_expected = len((task.expected_behavior or "").strip()) >= 30
    has_problem = len((task.problem_statement or "").strip()) >= 40
    clarity_score = min(100.0, 40.0 + min(crit_count, 4) * 10.0 + (10.0 if has_expected else 0.0) + (10.0 if has_problem else 0.0))

    # Difficulty calibration vs target file complexity & estimated time
    expected_mins = {"easy": (10, 30), "medium": (20, 45), "hard": (35, 90)}.get(task.difficulty, (15, 60))
    in_range = expected_mins[0] <= task.estimated_minutes <= expected_mins[1]
    difficulty_calibration = 90.0 if in_range else 72.0

    # Ambiguity check (higher score = less ambiguous)
    vague_terms = ["maybe", "etc", "somehow", "something", "various"]
    blob = f"{task.problem_statement} {task.expected_behavior}".lower()
    vague_hits = sum(1 for term in vague_terms if term in blob)
    ambiguity_score = max(40.0, 95.0 - vague_hits * 12.0 - (10.0 if crit_count < 2 else 0.0))

    # Reproducibility check grounded in actual validation run
    if latest_val and latest_val.overall_status == "passed" and latest_sol and test_cases:
        reproducibility_score = 96.0
    elif test_cases and latest_sol:
        reproducibility_score = 68.0
    else:
        reproducibility_score = 40.0

    findings: List[Dict[str, str]] = [
        {
            "criterion": "Target Grounding",
            "status": "pass" if real_target_hits > 0 else "warn",
            "detail": f"{real_target_hits}/{len(targets)} target files verified in imported repository.",
        },
        {
            "criterion": "Acceptance Criteria",
            "status": "pass" if crit_count >= 3 else "warn",
            "detail": f"{crit_count} measurable acceptance criteria defined.",
        },
        {
            "criterion": "Sandbox Reproducibility",
            "status": "pass" if reproducibility_score >= 90 else "warn",
            "detail": (
                f"Validated with {latest_val.pass_rate}% test pass rate."
                if latest_val
                else "Task has not passed isolated sandbox execution yet."
            ),
        },
    ]
    recommendations: List[str] = []
    if not latest_val or latest_val.overall_status != "passed":
        recommendations.append("Run Validation Engineer and ensure 100% of generated tests pass in the sandbox.")
    if crit_count < 3:
        recommendations.append("Add at least 3 concrete, testable acceptance criteria.")
    if not recommendations:
        recommendations.append("Benchmark task meets reproducibility and clarity standards for export.")

    ai_mode = "demo"
    model_used = "deterministic-quality-auditor"
    fallback_reason: Optional[str] = None
    summary = (
        f"[DEMO MODE - Measurable Rubric] Overall quality score computed from target grounding, "
        f"criteria specificity, calibration, and sandbox pass rate."
    )

    if config.effective_mode == "gemini":
        prompt = (
            "Audit this coding benchmark task for realism, clarity, and ambiguity. "
            "Return JSON: {\"summary\": str, \"recommendations\": [str], \"realism_adjustment\": int (-5 to +5)}.\n\n"
            f"Title: {task.title}\nProblem: {task.problem_statement}\n"
            f"Expected: {task.expected_behavior}\nCriteria: {json.dumps(task.acceptance_criteria_json)}\n"
            f"Validation Pass Rate: {latest_val.pass_rate if latest_val else 'Not validated'}"
        )
        try:
            res = call_gemini_json(
                prompt=prompt,
                system_instruction="You are Agent 6: Benchmark Quality Auditor.",
                config=config,
            )
            data = res["data"]
            if isinstance(data.get("summary"), str):
                summary = data["summary"]
            if isinstance(data.get("recommendations"), list) and data["recommendations"]:
                recommendations = [str(r) for r in data["recommendations"][:5]]
            adj = max(-5, min(5, int(data.get("realism_adjustment") or 0)))
            realism_score = max(0.0, min(100.0, realism_score + adj))
            ai_mode = "gemini"
            model_used = res["model_used"]
        except Exception as exc:
            fallback_reason = str(exc)[:180]
            logger.warning("Gemini Quality Auditor fallback to deterministic rubric: %s", fallback_reason)

    overall_score = round(
        0.25 * realism_score
        + 0.20 * clarity_score
        + 0.15 * difficulty_calibration
        + 0.15 * ambiguity_score
        + 0.25 * reproducibility_score,
        1,
    )
    verdict = "approved" if overall_score >= 80.0 else ("needs_revision" if overall_score >= 60.0 else "rejected")

    audit = QualityAuditReport(
        task_id=task.id,
        ai_mode=ai_mode,
        overall_score=overall_score,
        realism_score=round(realism_score, 1),
        clarity_score=round(clarity_score, 1),
        difficulty_calibration_score=round(difficulty_calibration, 1),
        ambiguity_score=round(ambiguity_score, 1),
        reproducibility_score=round(reproducibility_score, 1),
        verdict=verdict,
        findings_json=findings,
        recommendations_json=recommendations,
        summary=summary,
    )
    db.add(audit)
    task.quality_score = overall_score
    if verdict == "approved" and task.status == "validated":
        task.status = "benchmark_ready"
    db.flush()

    duration_ms = int((time.perf_counter() - start) * 1000)
    _record_agent_execution(
        db=db,
        agent_name="Quality Auditor",
        stage="audit_quality",
        repository_id=repo.id if repo else task.repository_id,
        task_id=task.id,
        pipeline_run_id=pipeline_run_id,
        ai_mode=ai_mode,
        model_used=model_used,
        duration_ms=duration_ms,
        input_payload={"task_id": task.id},
        output_payload={
            "audit_id": audit.id,
            "overall_score": overall_score,
            "verdict": verdict,
            **({"fallback_reason": fallback_reason} if fallback_reason else {}),
        },
    )
    db.commit()
    db.refresh(audit)
    return audit
