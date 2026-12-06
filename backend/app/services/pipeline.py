"""End-to-end 13-step Benchmark Factory pipeline orchestrator and exporter."""

import hashlib
import io
import json
import uuid
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db.models import (
    AnalysisReport,
    BenchmarkExport,
    GeneratedTask,
    QualityAuditReport,
    ReferenceSolution,
    Repository,
    TestCase,
    TestExecutionResult,
    ValidationReport,
)
from app.services.agents import (
    run_quality_auditor,
    run_repository_analyst,
    run_solution_engineer,
    run_task_architect,
    run_test_engineer,
    run_validation_engineer,
)


def build_task_benchmark_bundle(db: Session, task: GeneratedTask) -> Dict[str, Any]:
    """Assemble a complete reproducible JSON benchmark bundle for a task."""
    repo = db.query(Repository).filter_by(id=task.repository_id).first()
    analysis = (
        db.query(AnalysisReport)
        .filter_by(repository_id=task.repository_id)
        .order_by(AnalysisReport.created_at.desc())
        .first()
    )
    solution = (
        db.query(ReferenceSolution)
        .filter_by(task_id=task.id)
        .order_by(ReferenceSolution.created_at.desc())
        .first()
    )
    tests = db.query(TestCase).filter_by(task_id=task.id).all()
    execution = (
        db.query(TestExecutionResult)
        .filter_by(task_id=task.id)
        .order_by(TestExecutionResult.created_at.desc())
        .first()
    )
    validation = (
        db.query(ValidationReport)
        .filter_by(task_id=task.id)
        .order_by(ValidationReport.created_at.desc())
        .first()
    )
    audit = (
        db.query(QualityAuditReport)
        .filter_by(task_id=task.id)
        .order_by(QualityAuditReport.created_at.desc())
        .first()
    )

    is_validated = bool(validation and validation.overall_status == "passed")
    repro_steps = [
        "1. Extract the exported ZIP package (or clone the source repository at the recorded commit).",
        "2. Create a clean Python virtual environment and install pytest + repository dependencies.",
        "3. (Optional baseline check) Run `pytest -v` before applying `solution.diff` to observe baseline test behavior.",
        "4. Apply `solution.diff` (or copy `solution_files/` over target files) and copy `tests/` into the repository.",
        "5. Execute `pytest -v --tb=short` to verify all unit, edge-case, and regression assertions pass.",
    ]

    return {
        "schema_version": "team-bsr-benchmark-v1",
        "exported_at": datetime.now(timezone.utc).isoformat(),
        "validated": is_validated,
        "reproduction_instructions": repro_steps,
        "repository": {
            "id": repo.id if repo else task.repository_id,
            "name": repo.name if repo else "unknown",
            "source_type": repo.source_type if repo else "unknown",
            "source_url": repo.source_url if repo else None,
            "default_branch": repo.default_branch if repo else "main",
            "commit_hash": repo.commit_hash if repo else None,
            "primary_language": repo.primary_language if repo else None,
            "frameworks": repo.frameworks_json if repo else [],
            "architecture_summary": analysis.architecture_summary if analysis else "",
        },
        "task": {
            "id": task.id,
            "title": task.title,
            "slug": task.slug,
            "category": task.category,
            "difficulty": task.difficulty,
            "status": task.status,
            "ai_mode": task.ai_mode,
            "estimated_minutes": task.estimated_minutes,
            "problem_statement": task.problem_statement,
            "expected_behavior": task.expected_behavior,
            "acceptance_criteria": task.acceptance_criteria_json,
            "target_files": task.target_files_json,
            "tags": task.tags_json,
        },
        "reference_solution": (
            {
                "id": solution.id,
                "ai_mode": solution.ai_mode,
                "summary": solution.summary,
                "implementation_notes": solution.implementation_notes,
                "modified_files": solution.modified_files_json,
                "diff": solution.diff_text,
            }
            if solution
            else None
        ),
        "test_cases": [
            {
                "id": tc.id,
                "name": tc.name,
                "test_type": tc.test_type,
                "file_path": tc.file_path,
                "description": tc.description,
                "code": tc.code,
            }
            for tc in tests
        ],
        "execution_result": (
            {
                "id": execution.id,
                "sandbox_engine": execution.sandbox_engine,
                "status": execution.status,
                "exit_code": execution.exit_code,
                "total_tests": execution.total_tests,
                "passed_tests": execution.passed_tests,
                "failed_tests": execution.failed_tests,
                "duration_ms": execution.duration_ms,
                "test_outcomes": execution.test_outcomes_json,
            }
            if execution
            else None
        ),
        "validation_report": (
            {
                "id": validation.id,
                "overall_status": validation.overall_status,
                "pass_rate": validation.pass_rate,
                "regression_status": validation.regression_status,
                "criteria_results": validation.criteria_results_json,
                "summary": validation.summary,
            }
            if validation
            else None
        ),
        "quality_audit": (
            {
                "id": audit.id,
                "ai_mode": audit.ai_mode,
                "overall_score": audit.overall_score,
                "realism_score": audit.realism_score,
                "clarity_score": audit.clarity_score,
                "difficulty_calibration_score": audit.difficulty_calibration_score,
                "ambiguity_score": audit.ambiguity_score,
                "reproducibility_score": audit.reproducibility_score,
                "verdict": audit.verdict,
                "findings": audit.findings_json,
                "recommendations": audit.recommendations_json,
                "summary": audit.summary,
            }
            if audit
            else None
        ),
    }


def render_benchmark_markdown(bundle: Dict[str, Any]) -> str:
    """Render a reproducible Markdown benchmark dossier from a bundle."""
    repo = bundle["repository"]
    task = bundle["task"]
    sol = bundle.get("reference_solution")
    val = bundle.get("validation_report")
    aud = bundle.get("quality_audit")

    criteria_md = "\n".join(f"- [ ] {c}" for c in task.get("acceptance_criteria", []))
    tests_md = "\n\n".join(
        f"#### `{tc['file_path']}` ({tc['test_type']})\n```python\n{tc['code'].strip()}\n```"
        for tc in bundle.get("test_cases", [])
    )
    diff_block = f"```diff\n{sol['diff']}\n```" if (sol and sol.get("diff")) else "_No diff recorded._"
    repro_md = "\n".join(bundle.get("reproduction_instructions", []))
    val_status = val["overall_status"] if val else "not_validated"

    return f"""# Benchmark Task: {task['title']}

**Task ID:** `{task['id']}`  
**Repository:** `{repo['name']}` ({repo.get('primary_language') or 'Unknown'})  
**Difficulty:** `{task['difficulty']}` | **Category:** `{task['category']}` | **Generation Mode:** `{task['ai_mode'].upper()}` | **Validated:** `{bundle.get('validated', False)}`  

## Problem Statement
{task['problem_statement']}

## Expected Behavior
{task['expected_behavior']}

## Acceptance Criteria
{criteria_md}

## Target Files
{chr(10).join(f'- `{f}`' for f in task.get('target_files', []))}

## Reference Solution
{sol['summary'] if sol else '_Not generated_'}

{diff_block}

## Automated Test Cases
{tests_md or '_No tests generated_'}

## Validation Results
- **Status:** `{val_status}`
- **Pass Rate:** `{val['pass_rate'] if val else 0}%`
- **Regression Check:** `{val['regression_status'] if val else 'pending'}`
- **Summary:** {val['summary'] if val else 'Not validated — tests have not been executed yet.'}

## Quality Audit
- **Overall Score:** `{aud['overall_score'] if aud else 'N/A'}/100`
- **Verdict:** `{aud['verdict'] if aud else 'pending'}`
- **Summary:** {aud['summary'] if aud else 'Not audited'}

## Reproduction Instructions
{repro_md}
"""


def create_benchmark_export(
    db: Session,
    task: GeneratedTask,
    export_format: str = "json",
) -> BenchmarkExport:
    """Persist a reproducible benchmark export artifact (json | zip | markdown) on disk and in DB."""
    settings = get_settings()
    fmt = export_format.lower().strip()
    if fmt not in {"json", "zip", "markdown"}:
        raise ValueError("Unsupported export format. Choose json, zip, or markdown.")

    bundle = build_task_benchmark_bundle(db, task)
    md_doc = render_benchmark_markdown(bundle)
    short_id = task.id[:8]
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")

    if fmt == "json":
        filename = f"{task.slug}_{short_id}_{stamp}.json"
        raw_bytes = json.dumps(bundle, indent=2).encode("utf-8")
    elif fmt == "markdown":
        filename = f"{task.slug}_{short_id}_{stamp}.md"
        raw_bytes = md_doc.encode("utf-8")
    else:
        filename = f"{task.slug}_{short_id}_{stamp}.zip"
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
            zf.writestr("benchmark.json", json.dumps(bundle, indent=2))
            zf.writestr("README.md", md_doc)
            if bundle.get("reference_solution"):
                zf.writestr("solution.diff", bundle["reference_solution"].get("diff") or "")
                for mf in bundle["reference_solution"].get("modified_files", []):
                    zf.writestr(f"solution_files/{mf['path']}", mf.get("content", ""))
            for tc in bundle.get("test_cases", []):
                zf.writestr(tc["file_path"], tc.get("code", ""))
        raw_bytes = buf.getvalue()

    out_path = settings.exports_path / filename
    out_path.write_bytes(raw_bytes)
    checksum = hashlib.sha256(raw_bytes).hexdigest()

    export_row = BenchmarkExport(
        repository_id=task.repository_id,
        task_id=task.id,
        export_format=fmt,
        file_name=filename,
        file_path=str(out_path),
        size_bytes=len(raw_bytes),
        checksum_sha256=checksum,
        reproducibility_manifest_json={
            "schema_version": bundle["schema_version"],
            "task_id": task.id,
            "sha256": checksum,
            "has_solution": bundle["reference_solution"] is not None,
            "test_count": len(bundle["test_cases"]),
            "validated": bool(bundle.get("validated", False)),
        },
    )
    db.add(export_row)
    db.commit()
    db.refresh(export_row)
    return export_row


def run_full_pipeline(
    db: Session,
    repo: Repository,
    task_count: int = 3,
    auto_export: bool = True,
) -> Dict[str, Any]:
    """Execute the full coordinated multi-agent benchmark factory pipeline for a repository."""
    pipeline_run_id = str(uuid.uuid4())
    steps_completed: List[str] = []

    analysis = run_repository_analyst(db, repo, pipeline_run_id=pipeline_run_id)
    steps_completed.extend(["scan_structure", "detect_languages", "ast_analysis", "identify_opportunities"])

    tasks = run_task_architect(db, repo, count=task_count, pipeline_run_id=pipeline_run_id)
    steps_completed.append("generate_tasks")

    processed_tasks: List[Dict[str, Any]] = []
    for task in tasks:
        solution = run_solution_engineer(db, task, pipeline_run_id=pipeline_run_id)
        tests = run_test_engineer(db, task, pipeline_run_id=pipeline_run_id)
        execution, validation = run_validation_engineer(db, task, pipeline_run_id=pipeline_run_id)
        audit = run_quality_auditor(db, task, pipeline_run_id=pipeline_run_id)
        export_row = create_benchmark_export(db, task, export_format="json") if auto_export else None

        processed_tasks.append(
            {
                "task_id": task.id,
                "title": task.title,
                "status": task.status,
                "solution_id": solution.id,
                "test_count": len(tests),
                "execution_status": execution.status,
                "pass_rate": validation.pass_rate,
                "quality_score": audit.overall_score,
                "verdict": audit.verdict,
                "export_id": export_row.id if export_row else None,
            }
        )

    steps_completed.extend(
        [
            "generate_solutions",
            "generate_tests",
            "sandbox_execution",
            "validation_reports",
            "quality_audits",
        ]
    )
    if auto_export:
        steps_completed.append("export_benchmark")

    return {
        "pipeline_run_id": pipeline_run_id,
        "repository_id": repo.id,
        "analysis_report_id": analysis.id,
        "steps_completed": steps_completed,
        "tasks": processed_tasks,
    }
