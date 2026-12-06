"""REST API endpoints for TEAM_BSR CODE STUDIO."""

import logging
from pathlib import Path
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy import desc, text
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db.database import get_db
from app.db.models import (
    AgentExecution,
    AnalysisReport,
    AppSetting,
    BenchmarkExport,
    GeneratedTask,
    QualityAuditReport,
    ReferenceSolution,
    Repository,
    RepositoryFile,
    TestCase,
    TestExecutionResult,
    ValidationReport,
)
from app.schemas import (
    ExportRequest,
    FileSaveRequest,
    GenerateTasksRequest,
    GitHubImportRequest,
    PipelineRunRequest,
    SampleImportRequest,
    SandboxRunRequest,
    SettingsUpdateRequest,
)
from app.services.agents import (
    run_quality_auditor,
    run_repository_analyst,
    run_solution_engineer,
    run_task_architect,
    run_test_engineer,
    run_validation_engineer,
)
from app.services.ai_provider import get_ai_runtime_config, test_gemini_connection
from app.services.pipeline import (
    build_task_benchmark_bundle,
    create_benchmark_export,
    run_full_pipeline,
)
from app.services.repo_importer import (
    RepositoryImportError,
    import_from_github,
    import_from_zip,
    import_sample_repo,
)
from app.services.sandbox_runner import is_docker_available, run_pytest_sandbox
from app.services.security import SecurityValidationError, mask_secret, safe_resolve


logger = logging.getLogger("team_bsr_studio.api")
router = APIRouter(prefix="/api/v1")


def _serialize_repo(repo: Repository) -> Dict[str, Any]:
    return {
        "id": repo.id,
        "name": repo.name,
        "source_type": repo.source_type,
        "source_url": repo.source_url,
        "default_branch": repo.default_branch,
        "commit_hash": repo.commit_hash,
        "status": repo.status,
        "primary_language": repo.primary_language,
        "total_files": repo.total_files,
        "total_lines": repo.total_lines,
        "languages_json": repo.languages_json or {},
        "frameworks_json": repo.frameworks_json or [],
        "summary": repo.summary,
        "created_at": repo.created_at.isoformat(),
        "updated_at": repo.updated_at.isoformat(),
    }


def _serialize_task(db: Session, task: GeneratedTask, include_children: bool = False) -> Dict[str, Any]:
    latest_sol = (
        db.query(ReferenceSolution)
        .filter_by(task_id=task.id)
        .order_by(desc(ReferenceSolution.created_at))
        .first()
    )
    latest_val = (
        db.query(ValidationReport)
        .filter_by(task_id=task.id)
        .order_by(desc(ValidationReport.created_at))
        .first()
    )
    latest_audit = (
        db.query(QualityAuditReport)
        .filter_by(task_id=task.id)
        .order_by(desc(QualityAuditReport.created_at))
        .first()
    )
    test_count = db.query(TestCase).filter_by(task_id=task.id).count()
    repo = db.query(Repository).filter_by(id=task.repository_id).first()

    payload: Dict[str, Any] = {
        "id": task.id,
        "repository_id": task.repository_id,
        "repository_name": repo.name if repo else "Unknown",
        "title": task.title,
        "slug": task.slug,
        "category": task.category,
        "difficulty": task.difficulty,
        "status": task.status,
        "ai_mode": task.ai_mode,
        "problem_statement": task.problem_statement,
        "expected_behavior": task.expected_behavior,
        "acceptance_criteria": task.acceptance_criteria_json or [],
        "target_files": task.target_files_json or [],
        "tags": task.tags_json or [],
        "estimated_minutes": task.estimated_minutes,
        "quality_score": task.quality_score,
        "test_count": test_count,
        "has_solution": latest_sol is not None,
        "validation_status": latest_val.overall_status if latest_val else None,
        "validation_pass_rate": latest_val.pass_rate if latest_val else None,
        "audit_verdict": latest_audit.verdict if latest_audit else None,
        "created_at": task.created_at.isoformat(),
        "updated_at": task.updated_at.isoformat(),
    }

    if include_children:
        tests = db.query(TestCase).filter_by(task_id=task.id).all()
        executions = (
            db.query(TestExecutionResult)
            .filter_by(task_id=task.id)
            .order_by(desc(TestExecutionResult.created_at))
            .limit(5)
            .all()
        )
        payload["latest_solution"] = (
            {
                "id": latest_sol.id,
                "ai_mode": latest_sol.ai_mode,
                "summary": latest_sol.summary,
                "implementation_notes": latest_sol.implementation_notes,
                "modified_files": latest_sol.modified_files_json,
                "diff_text": latest_sol.diff_text,
                "created_at": latest_sol.created_at.isoformat(),
            }
            if latest_sol
            else None
        )
        payload["test_cases"] = [
            {
                "id": tc.id,
                "name": tc.name,
                "test_type": tc.test_type,
                "file_path": tc.file_path,
                "description": tc.description,
                "code": tc.code,
                "ai_mode": tc.ai_mode,
                "created_at": tc.created_at.isoformat(),
            }
            for tc in tests
        ]
        payload["executions"] = [
            {
                "id": ex.id,
                "sandbox_engine": ex.sandbox_engine,
                "target_mode": ex.target_mode,
                "status": ex.status,
                "exit_code": ex.exit_code,
                "total_tests": ex.total_tests,
                "passed_tests": ex.passed_tests,
                "failed_tests": ex.failed_tests,
                "duration_ms": ex.duration_ms,
                "stdout": ex.stdout,
                "stderr": ex.stderr,
                "test_outcomes": ex.test_outcomes_json,
                "created_at": ex.created_at.isoformat(),
            }
            for ex in executions
        ]
        payload["latest_validation"] = (
            {
                "id": latest_val.id,
                "overall_status": latest_val.overall_status,
                "pass_rate": latest_val.pass_rate,
                "criteria_results": latest_val.criteria_results_json,
                "failures": latest_val.failures_json,
                "regression_status": latest_val.regression_status,
                "summary": latest_val.summary,
                "created_at": latest_val.created_at.isoformat(),
            }
            if latest_val
            else None
        )
        payload["latest_audit"] = (
            {
                "id": latest_audit.id,
                "ai_mode": latest_audit.ai_mode,
                "overall_score": latest_audit.overall_score,
                "realism_score": latest_audit.realism_score,
                "clarity_score": latest_audit.clarity_score,
                "difficulty_calibration_score": latest_audit.difficulty_calibration_score,
                "ambiguity_score": latest_audit.ambiguity_score,
                "reproducibility_score": latest_audit.reproducibility_score,
                "verdict": latest_audit.verdict,
                "findings": latest_audit.findings_json,
                "recommendations": latest_audit.recommendations_json,
                "summary": latest_audit.summary,
                "created_at": latest_audit.created_at.isoformat(),
            }
            if latest_audit
            else None
        )
    return payload


# ==============================================================================
# HEALTH & SYSTEM STATUS
# ==============================================================================
@router.get("/health", tags=["System"])
def health_check(db: Session = Depends(get_db)) -> Dict[str, Any]:
    settings = get_settings()
    ai_cfg = get_ai_runtime_config(db)
    db_connected = False
    try:
        db.execute(text("SELECT 1"))
        db_connected = True
    except Exception as exc:
        logger.error("Database health check failed: %s", exc)
    return {
        "status": "healthy" if db_connected else "degraded",
        "app_name": settings.app_name,
        "version": settings.app_version,
        "ai_mode": ai_cfg.effective_mode,
        "demo_mode": ai_cfg.effective_mode == "demo",
        "gemini_model": ai_cfg.model,
        "has_gemini_key": ai_cfg.has_api_key,
        "docker_available": is_docker_available(),
        "db_connected": db_connected,
        "database_dialect": "sqlite" if settings.normalized_database_url.startswith("sqlite") else "postgresql",
    }


# ==============================================================================
# REPOSITORY IMPORT & MANAGEMENT
# ==============================================================================
@router.get("/repositories", tags=["Repositories"])
def list_repositories(db: Session = Depends(get_db)) -> List[Dict[str, Any]]:
    repos = db.query(Repository).order_by(desc(Repository.created_at)).all()
    return [_serialize_repo(r) for r in repos]


@router.get("/repositories/{repo_id}", tags=["Repositories"])
def get_repository(repo_id: str, db: Session = Depends(get_db)) -> Dict[str, Any]:
    repo = db.query(Repository).filter_by(id=repo_id).first()
    if not repo:
        raise HTTPException(status_code=404, detail="Repository not found.")
    return _serialize_repo(repo)


@router.delete("/repositories/{repo_id}", tags=["Repositories"])
def delete_repository(repo_id: str, db: Session = Depends(get_db)) -> Dict[str, str]:
    repo = db.query(Repository).filter_by(id=repo_id).first()
    if not repo:
        raise HTTPException(status_code=404, detail="Repository not found.")
    db.delete(repo)
    db.commit()
    return {"deleted": repo_id}


@router.post("/repositories/import/github", status_code=status.HTTP_201_CREATED, tags=["Import"])
def import_github_repository(payload: GitHubImportRequest, db: Session = Depends(get_db)) -> Dict[str, Any]:
    try:
        name, dest_dir, branch, commit_hash = import_from_github(
            url=payload.url, branch=payload.branch, custom_name=payload.name
        )
    except SecurityValidationError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except RepositoryImportError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    repo = Repository(
        name=name,
        source_type="github",
        source_url=payload.url,
        default_branch=branch,
        commit_hash=commit_hash,
        local_path=str(dest_dir),
        status="imported",
    )
    db.add(repo)
    db.commit()
    db.refresh(repo)

    # Automatically run Agent 1 (Repository Analyst) right after import
    report = run_repository_analyst(db, repo)
    return {"repository": _serialize_repo(repo), "analysis_report_id": report.id}


@router.post("/repositories/import/zip", status_code=status.HTTP_201_CREATED, tags=["Import"])
async def import_zip_repository(
    file: UploadFile = File(...),
    name: Optional[str] = Form(default=None),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    if not (file.filename or "").lower().endswith(".zip"):
        raise HTTPException(status_code=400, detail="Only .zip files are supported.")
    zip_bytes = await file.read()
    try:
        repo_name, dest_dir = import_from_zip(filename=file.filename or "repo.zip", zip_bytes=zip_bytes, custom_name=name)
    except SecurityValidationError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    repo = Repository(
        name=repo_name,
        source_type="zip",
        source_url=None,
        default_branch="main",
        local_path=str(dest_dir),
        status="imported",
    )
    db.add(repo)
    db.commit()
    db.refresh(repo)

    report = run_repository_analyst(db, repo)
    return {"repository": _serialize_repo(repo), "analysis_report_id": report.id}


@router.post("/repositories/import/sample", status_code=status.HTTP_201_CREATED, tags=["Import"])
def import_sample_repository(payload: SampleImportRequest, db: Session = Depends(get_db)) -> Dict[str, Any]:
    try:
        repo_name, dest_dir = import_sample_repo(sample_name=payload.sample_name)
    except RepositoryImportError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    repo = Repository(
        name=repo_name,
        source_type="sample",
        source_url="builtin://sample_repos/taskflow_engine",
        default_branch="main",
        local_path=str(dest_dir),
        status="imported",
    )
    db.add(repo)
    db.commit()
    db.refresh(repo)

    report = run_repository_analyst(db, repo)
    return {"repository": _serialize_repo(repo), "analysis_report_id": report.id}


# ==============================================================================
# ANALYSIS, FILE EXPLORATION & WORKSPACE
# ==============================================================================
@router.post("/repositories/{repo_id}/analyze", tags=["Analysis"])
def analyze_repository(repo_id: str, db: Session = Depends(get_db)) -> Dict[str, Any]:
    repo = db.query(Repository).filter_by(id=repo_id).first()
    if not repo:
        raise HTTPException(status_code=404, detail="Repository not found.")
    report = run_repository_analyst(db, repo)
    return {
        "id": report.id,
        "repository_id": repo.id,
        "ai_mode": report.ai_mode,
        "architecture_summary": report.architecture_summary,
        "languages": report.languages_json,
        "dependencies": report.dependencies_json,
        "folder_structure": report.folder_structure_json,
        "symbols_summary": report.symbols_summary_json,
        "opportunities": report.opportunities_json,
        "metrics": report.metrics_json,
        "created_at": report.created_at.isoformat(),
    }


@router.get("/repositories/{repo_id}/analysis", tags=["Analysis"])
def get_latest_analysis(repo_id: str, db: Session = Depends(get_db)) -> Dict[str, Any]:
    report = (
        db.query(AnalysisReport)
        .filter_by(repository_id=repo_id)
        .order_by(desc(AnalysisReport.created_at))
        .first()
    )
    if not report:
        raise HTTPException(status_code=404, detail="No analysis report found for this repository.")
    return {
        "id": report.id,
        "repository_id": report.repository_id,
        "ai_mode": report.ai_mode,
        "architecture_summary": report.architecture_summary,
        "languages": report.languages_json,
        "dependencies": report.dependencies_json,
        "folder_structure": report.folder_structure_json,
        "symbols_summary": report.symbols_summary_json,
        "opportunities": report.opportunities_json,
        "metrics": report.metrics_json,
        "created_at": report.created_at.isoformat(),
    }


@router.get("/repositories/{repo_id}/files", tags=["Files"])
def list_repository_files(repo_id: str, db: Session = Depends(get_db)) -> List[Dict[str, Any]]:
    files = (
        db.query(RepositoryFile)
        .filter_by(repository_id=repo_id)
        .order_by(RepositoryFile.relative_path.asc())
        .all()
    )
    return [
        {
            "id": f.id,
            "relative_path": f.relative_path,
            "language": f.language,
            "extension": f.extension,
            "size_bytes": f.size_bytes,
            "line_count": f.line_count,
            "is_test": f.is_test,
            "symbols": f.symbols_json,
            "imports": f.imports_json,
            "complexity_score": f.complexity_score,
        }
        for f in files
    ]


@router.get("/repositories/{repo_id}/file", tags=["Files"])
def read_repository_file(repo_id: str, path: str, db: Session = Depends(get_db)) -> Dict[str, Any]:
    repo = db.query(Repository).filter_by(id=repo_id).first()
    if not repo:
        raise HTTPException(status_code=404, detail="Repository not found.")
    try:
        target = safe_resolve(Path(repo.local_path), path)
    except SecurityValidationError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    if not target.is_file():
        raise HTTPException(status_code=404, detail="File not found in workspace.")
    content = target.read_text(encoding="utf-8", errors="ignore")
    return {"path": path, "content": content, "line_count": len(content.splitlines())}


@router.put("/repositories/{repo_id}/file", tags=["Files"])
def save_repository_file(repo_id: str, payload: FileSaveRequest, db: Session = Depends(get_db)) -> Dict[str, Any]:
    repo = db.query(Repository).filter_by(id=repo_id).first()
    if not repo:
        raise HTTPException(status_code=404, detail="Repository not found.")
    try:
        target = safe_resolve(Path(repo.local_path), payload.path)
    except SecurityValidationError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(payload.content, encoding="utf-8")
    return {"saved": payload.path, "line_count": len(payload.content.splitlines())}


@router.post("/repositories/{repo_id}/run-tests", tags=["Sandbox"])
def run_repo_sandbox_tests(
    repo_id: str,
    payload: Optional[SandboxRunRequest] = None,
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    repo = db.query(Repository).filter_by(id=repo_id).first()
    if not repo:
        raise HTTPException(status_code=404, detail="Repository not found.")
    return run_pytest_sandbox(
        repo_dir=Path(repo.local_path),
        override_files=(payload.override_files if payload else []),
    )


# ==============================================================================
# PIPELINE & AGENTS
# ==============================================================================
@router.post("/repositories/{repo_id}/pipeline", tags=["Pipeline"])
def execute_pipeline(
    repo_id: str,
    payload: Optional[PipelineRunRequest] = None,
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    repo = db.query(Repository).filter_by(id=repo_id).first()
    if not repo:
        raise HTTPException(status_code=404, detail="Repository not found.")
    req = payload or PipelineRunRequest()
    return run_full_pipeline(db, repo, task_count=req.task_count, auto_export=req.auto_export)


@router.post("/repositories/{repo_id}/tasks/generate", tags=["Tasks"])
def generate_tasks(
    repo_id: str,
    payload: Optional[GenerateTasksRequest] = None,
    db: Session = Depends(get_db),
) -> List[Dict[str, Any]]:
    repo = db.query(Repository).filter_by(id=repo_id).first()
    if not repo:
        raise HTTPException(status_code=404, detail="Repository not found.")
    req = payload or GenerateTasksRequest()
    tasks = run_task_architect(db, repo, count=req.count)
    return [_serialize_task(db, t) for t in tasks]


@router.get("/tasks", tags=["Tasks"])
def list_tasks(repository_id: Optional[str] = None, db: Session = Depends(get_db)) -> List[Dict[str, Any]]:
    q = db.query(GeneratedTask)
    if repository_id:
        q = q.filter_by(repository_id=repository_id)
    tasks = q.order_by(desc(GeneratedTask.created_at)).all()
    return [_serialize_task(db, t) for t in tasks]


@router.get("/tasks/{task_id}", tags=["Tasks"])
def get_task_detail(task_id: str, db: Session = Depends(get_db)) -> Dict[str, Any]:
    task = db.query(GeneratedTask).filter_by(id=task_id).first()
    if not task:
        raise HTTPException(status_code=404, detail="Task not found.")
    return _serialize_task(db, task, include_children=True)


@router.post("/tasks/{task_id}/solution", tags=["Agents"])
def generate_solution(task_id: str, db: Session = Depends(get_db)) -> Dict[str, Any]:
    task = db.query(GeneratedTask).filter_by(id=task_id).first()
    if not task:
        raise HTTPException(status_code=404, detail="Task not found.")
    sol = run_solution_engineer(db, task)
    return {
        "id": sol.id,
        "task_id": sol.task_id,
        "ai_mode": sol.ai_mode,
        "summary": sol.summary,
        "implementation_notes": sol.implementation_notes,
        "modified_files": sol.modified_files_json,
        "diff_text": sol.diff_text,
        "created_at": sol.created_at.isoformat(),
    }


@router.post("/tasks/{task_id}/tests", tags=["Agents"])
def generate_tests(task_id: str, db: Session = Depends(get_db)) -> List[Dict[str, Any]]:
    task = db.query(GeneratedTask).filter_by(id=task_id).first()
    if not task:
        raise HTTPException(status_code=404, detail="Task not found.")
    cases = run_test_engineer(db, task)
    return [
        {
            "id": tc.id,
            "task_id": tc.task_id,
            "name": tc.name,
            "test_type": tc.test_type,
            "file_path": tc.file_path,
            "description": tc.description,
            "code": tc.code,
            "ai_mode": tc.ai_mode,
        }
        for tc in cases
    ]


@router.post("/tasks/{task_id}/validate", tags=["Agents"])
def validate_task(task_id: str, db: Session = Depends(get_db)) -> Dict[str, Any]:
    task = db.query(GeneratedTask).filter_by(id=task_id).first()
    if not task:
        raise HTTPException(status_code=404, detail="Task not found.")
    execution, report = run_validation_engineer(db, task)
    return {
        "execution": {
            "id": execution.id,
            "sandbox_engine": execution.sandbox_engine,
            "status": execution.status,
            "total_tests": execution.total_tests,
            "passed_tests": execution.passed_tests,
            "failed_tests": execution.failed_tests,
            "duration_ms": execution.duration_ms,
            "stdout": execution.stdout,
            "stderr": execution.stderr,
        },
        "validation_report": {
            "id": report.id,
            "overall_status": report.overall_status,
            "pass_rate": report.pass_rate,
            "criteria_results": report.criteria_results_json,
            "failures": report.failures_json,
            "regression_status": report.regression_status,
            "summary": report.summary,
        },
    }


@router.post("/tasks/{task_id}/audit", tags=["Agents"])
def audit_task(task_id: str, db: Session = Depends(get_db)) -> Dict[str, Any]:
    task = db.query(GeneratedTask).filter_by(id=task_id).first()
    if not task:
        raise HTTPException(status_code=404, detail="Task not found.")
    audit = run_quality_auditor(db, task)
    return {
        "id": audit.id,
        "task_id": audit.task_id,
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


# ==============================================================================
# BENCHMARK EXPORTS, VALIDATIONS, AUDITS, HISTORY & ANALYTICS
# ==============================================================================
@router.post("/tasks/{task_id}/export", tags=["Exports"])
def export_task_benchmark(
    task_id: str,
    payload: Optional[ExportRequest] = None,
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    task = db.query(GeneratedTask).filter_by(id=task_id).first()
    if not task:
        raise HTTPException(status_code=404, detail="Task not found.")
    fmt = (payload.format if payload else "json")
    export_row = create_benchmark_export(db, task, export_format=fmt)
    return {
        "id": export_row.id,
        "task_id": export_row.task_id,
        "repository_id": export_row.repository_id,
        "export_format": export_row.export_format,
        "file_name": export_row.file_name,
        "size_bytes": export_row.size_bytes,
        "checksum_sha256": export_row.checksum_sha256,
        "reproducibility_manifest": export_row.reproducibility_manifest_json,
        "download_url": f"/api/v1/exports/{export_row.id}/download",
        "created_at": export_row.created_at.isoformat(),
    }


@router.get("/tasks/{task_id}/bundle", tags=["Exports"])
def preview_task_bundle(task_id: str, db: Session = Depends(get_db)) -> Dict[str, Any]:
    task = db.query(GeneratedTask).filter_by(id=task_id).first()
    if not task:
        raise HTTPException(status_code=404, detail="Task not found.")
    return build_task_benchmark_bundle(db, task)


@router.get("/exports", tags=["Exports"])
def list_exports(db: Session = Depends(get_db)) -> List[Dict[str, Any]]:
    rows = db.query(BenchmarkExport).order_by(desc(BenchmarkExport.created_at)).limit(100).all()
    return [
        {
            "id": r.id,
            "repository_id": r.repository_id,
            "task_id": r.task_id,
            "export_format": r.export_format,
            "file_name": r.file_name,
            "size_bytes": r.size_bytes,
            "checksum_sha256": r.checksum_sha256,
            "download_url": f"/api/v1/exports/{r.id}/download",
            "created_at": r.created_at.isoformat(),
        }
        for r in rows
    ]


@router.get("/exports/{export_id}/download", tags=["Exports"])
def download_export(export_id: str, db: Session = Depends(get_db)) -> FileResponse:
    row = db.query(BenchmarkExport).filter_by(id=export_id).first()
    if not row:
        raise HTTPException(status_code=404, detail="Export artifact not found.")
    path = Path(row.file_path)
    if not path.is_file() and row.task_id:
        task = db.query(GeneratedTask).filter_by(id=row.task_id).first()
        if task:
            regenerated = create_benchmark_export(db, task, export_format=row.export_format)
            path = Path(regenerated.file_path)
    if not path.is_file():
        raise HTTPException(status_code=404, detail="Export file missing on disk.")
    return FileResponse(path=str(path), filename=row.file_name, media_type="application/octet-stream")


@router.get("/validations", tags=["Validation"])
def list_validations(db: Session = Depends(get_db)) -> List[Dict[str, Any]]:
    reports = db.query(ValidationReport).order_by(desc(ValidationReport.created_at)).limit(50).all()
    results = []
    for r in reports:
        task = db.query(GeneratedTask).filter_by(id=r.task_id).first()
        ex = db.query(TestExecutionResult).filter_by(id=r.execution_id).first() if r.execution_id else None
        results.append(
            {
                "id": r.id,
                "task_id": r.task_id,
                "task_title": task.title if task else "Unknown Task",
                "overall_status": r.overall_status,
                "pass_rate": r.pass_rate,
                "regression_status": r.regression_status,
                "summary": r.summary,
                "criteria_results": r.criteria_results_json,
                "failures": r.failures_json,
                "sandbox_engine": ex.sandbox_engine if ex else "subprocess",
                "duration_ms": ex.duration_ms if ex else 0,
                "stdout": ex.stdout if ex else "",
                "created_at": r.created_at.isoformat(),
            }
        )
    return results


@router.get("/audits", tags=["Quality Auditor"])
def list_audits(db: Session = Depends(get_db)) -> List[Dict[str, Any]]:
    rows = db.query(QualityAuditReport).order_by(desc(QualityAuditReport.created_at)).limit(50).all()
    out = []
    for a in rows:
        task = db.query(GeneratedTask).filter_by(id=a.task_id).first()
        out.append(
            {
                "id": a.id,
                "task_id": a.task_id,
                "task_title": task.title if task else "Unknown Task",
                "ai_mode": a.ai_mode,
                "overall_score": a.overall_score,
                "realism_score": a.realism_score,
                "clarity_score": a.clarity_score,
                "difficulty_calibration_score": a.difficulty_calibration_score,
                "ambiguity_score": a.ambiguity_score,
                "reproducibility_score": a.reproducibility_score,
                "verdict": a.verdict,
                "findings": a.findings_json,
                "recommendations": a.recommendations_json,
                "summary": a.summary,
                "created_at": a.created_at.isoformat(),
            }
        )
    return out


@router.get("/history", tags=["History"])
def list_execution_history(limit: int = 100, db: Session = Depends(get_db)) -> List[Dict[str, Any]]:
    rows = (
        db.query(AgentExecution)
        .order_by(desc(AgentExecution.created_at))
        .limit(min(limit, 250))
        .all()
    )
    return [
        {
            "id": r.id,
            "repository_id": r.repository_id,
            "task_id": r.task_id,
            "pipeline_run_id": r.pipeline_run_id,
            "agent_name": r.agent_name,
            "stage": r.stage,
            "status": r.status,
            "ai_mode": r.ai_mode,
            "model_used": r.model_used,
            "duration_ms": r.duration_ms,
            "input_payload": r.input_payload_json,
            "output_payload": r.output_payload_json,
            "error_message": r.error_message,
            "created_at": r.created_at.isoformat(),
        }
        for r in rows
    ]


@router.get("/analytics/overview", tags=["Analytics"])
def analytics_overview(db: Session = Depends(get_db)) -> Dict[str, Any]:
    repos = db.query(Repository).all()
    tasks = db.query(GeneratedTask).all()
    validations = db.query(ValidationReport).all()
    audits = db.query(QualityAuditReport).all()
    executions = db.query(AgentExecution).all()
    exports = db.query(BenchmarkExport).all()
    test_cases = db.query(TestCase).count()

    difficulty_counts: Dict[str, int] = {"easy": 0, "medium": 0, "hard": 0}
    status_counts: Dict[str, int] = {}
    for t in tasks:
        difficulty_counts[t.difficulty] = difficulty_counts.get(t.difficulty, 0) + 1
        status_counts[t.status] = status_counts.get(t.status, 0) + 1

    lang_totals: Dict[str, int] = {}
    for r in repos:
        for lang, lines in (r.languages_json or {}).items():
            lang_totals[lang] = lang_totals.get(lang, 0) + int(lines)

    avg_quality = round(sum(a.overall_score for a in audits) / len(audits), 1) if audits else 0.0
    avg_pass_rate = round(sum(v.pass_rate for v in validations) / len(validations), 1) if validations else 0.0

    agent_perf: Dict[str, Dict[str, Any]] = {}
    for ex in executions:
        bucket = agent_perf.setdefault(ex.agent_name, {"agent": ex.agent_name, "runs": 0, "total_ms": 0})
        bucket["runs"] += 1
        bucket["total_ms"] += ex.duration_ms
    agent_metrics = [
        {"agent": k, "runs": v["runs"], "avg_ms": round(v["total_ms"] / v["runs"], 1)}
        for k, v in agent_perf.items()
    ]

    return {
        "counts": {
            "repositories": len(repos),
            "tasks": len(tasks),
            "test_cases": test_cases,
            "validations": len(validations),
            "audits": len(audits),
            "exports": len(exports),
            "agent_executions": len(executions),
        },
        "averages": {
            "quality_score": avg_quality,
            "validation_pass_rate": avg_pass_rate,
        },
        "tasks_by_difficulty": [{"name": k.title(), "count": v} for k, v in difficulty_counts.items()],
        "tasks_by_status": [{"name": k, "count": v} for k, v in status_counts.items()],
        "languages_distribution": [{"name": k, "lines": v} for k, v in lang_totals.items()],
        "agent_performance": agent_metrics,
    }


# ==============================================================================
# SETTINGS & AI CONFIGURATION
# ==============================================================================
@router.get("/settings", tags=["Settings"])
def get_app_settings(db: Session = Depends(get_db)) -> Dict[str, Any]:
    settings = get_settings()
    ai_cfg = get_ai_runtime_config(db)
    rows = {r.key: r.value for r in db.query(AppSetting).all()}

    return {
        "ai_provider": ai_cfg.provider,
        "effective_ai_mode": ai_cfg.effective_mode,
        "demo_mode": ai_cfg.effective_mode == "demo",
        "gemini_model": ai_cfg.model,
        "has_gemini_key": ai_cfg.has_api_key,
        "gemini_key_masked": mask_secret(ai_cfg.api_key),
        "sandbox_mode": rows.get("sandbox_mode", settings.sandbox_mode),
        "sandbox_timeout_seconds": int(rows.get("sandbox_timeout_seconds", str(settings.sandbox_timeout_seconds))),
        "docker_available": is_docker_available(),
        "database_url_masked": "sqlite:///./data/team_bsr_studio.db"
        if settings.database_url.startswith("sqlite")
        else "postgresql://***",
    }


@router.put("/settings", tags=["Settings"])
def update_app_settings(payload: SettingsUpdateRequest, db: Session = Depends(get_db)) -> Dict[str, Any]:
    updates: List[tuple[str, str, bool]] = []
    if payload.ai_provider is not None:
        updates.append(("ai_provider", payload.ai_provider, False))
    if payload.gemini_model is not None:
        updates.append(("gemini_model", payload.gemini_model.strip(), False))
    if payload.clear_api_key:
        updates.append(("gemini_api_key", "", True))
    elif payload.gemini_api_key is not None and payload.gemini_api_key.strip():
        updates.append(("gemini_api_key", payload.gemini_api_key.strip(), True))
    if payload.sandbox_mode is not None:
        updates.append(("sandbox_mode", payload.sandbox_mode, False))
    if payload.sandbox_timeout_seconds is not None:
        updates.append(("sandbox_timeout_seconds", str(payload.sandbox_timeout_seconds), False))

    for key, val, is_secret in updates:
        row = db.query(AppSetting).filter_by(key=key).first()
        if row:
            row.value = val
            row.is_secret = is_secret
        else:
            db.add(AppSetting(key=key, value=val, is_secret=is_secret, description=key))
    db.commit()
    return get_app_settings(db)


@router.post("/settings/test-ai", tags=["Settings"])
def test_ai_provider(db: Session = Depends(get_db)) -> Dict[str, Any]:
    cfg = get_ai_runtime_config(db)
    return test_gemini_connection(cfg)
