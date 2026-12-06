"""Relational ORM models for TEAM_BSR CODE STUDIO."""

import uuid
from datetime import datetime, timezone
from typing import List, Optional
from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    JSON,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.database import Base


def _uuid() -> str:
    return str(uuid.uuid4())


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class TimestampMixin:
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False
    )


class UserProfile(Base, TimestampMixin):
    __tablename__ = "user_profiles"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    username: Mapped[str] = mapped_column(String(80), unique=True, nullable=False)
    display_name: Mapped[str] = mapped_column(String(120), nullable=False)
    email: Mapped[Optional[str]] = mapped_column(String(180), nullable=True)
    role: Mapped[str] = mapped_column(String(80), default="Benchmark Engineer", nullable=False)

    repositories: Mapped[List["Repository"]] = relationship(back_populates="owner")


class Repository(Base, TimestampMixin):
    __tablename__ = "repositories"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    owner_id: Mapped[Optional[str]] = mapped_column(ForeignKey("user_profiles.id", ondelete="SET NULL"))
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    source_type: Mapped[str] = mapped_column(String(32), nullable=False)  # github | zip | sample
    source_url: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    default_branch: Mapped[str] = mapped_column(String(80), default="main", nullable=False)
    commit_hash: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    local_path: Mapped[str] = mapped_column(String(600), nullable=False)
    status: Mapped[str] = mapped_column(String(40), default="imported", nullable=False)
    primary_language: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    total_files: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    total_lines: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    languages_json: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    frameworks_json: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    summary: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    owner: Mapped[Optional["UserProfile"]] = relationship(back_populates="repositories")
    files: Mapped[List["RepositoryFile"]] = relationship(back_populates="repository", cascade="all, delete-orphan")
    analysis_reports: Mapped[List["AnalysisReport"]] = relationship(
        back_populates="repository", cascade="all, delete-orphan"
    )
    tasks: Mapped[List["GeneratedTask"]] = relationship(back_populates="repository", cascade="all, delete-orphan")
    agent_executions: Mapped[List["AgentExecution"]] = relationship(
        back_populates="repository", cascade="all, delete-orphan"
    )
    exports: Mapped[List["BenchmarkExport"]] = relationship(
        back_populates="repository", cascade="all, delete-orphan"
    )


class RepositoryFile(Base, TimestampMixin):
    __tablename__ = "repository_files"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    repository_id: Mapped[str] = mapped_column(ForeignKey("repositories.id", ondelete="CASCADE"), index=True)
    relative_path: Mapped[str] = mapped_column(String(600), nullable=False)
    language: Mapped[str] = mapped_column(String(64), default="Unknown", nullable=False)
    extension: Mapped[str] = mapped_column(String(32), default="", nullable=False)
    size_bytes: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    line_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    is_test: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    symbols_json: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    imports_json: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    complexity_score: Mapped[float] = mapped_column(Float, default=1.0, nullable=False)

    repository: Mapped["Repository"] = relationship(back_populates="files")


class AnalysisReport(Base, TimestampMixin):
    __tablename__ = "analysis_reports"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    repository_id: Mapped[str] = mapped_column(ForeignKey("repositories.id", ondelete="CASCADE"), index=True)
    ai_mode: Mapped[str] = mapped_column(String(32), default="demo", nullable=False)
    architecture_summary: Mapped[str] = mapped_column(Text, default="", nullable=False)
    languages_json: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    dependencies_json: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    folder_structure_json: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    symbols_summary_json: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    opportunities_json: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    metrics_json: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)

    repository: Mapped["Repository"] = relationship(back_populates="analysis_reports")


class GeneratedTask(Base, TimestampMixin):
    __tablename__ = "generated_tasks"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    repository_id: Mapped[str] = mapped_column(ForeignKey("repositories.id", ondelete="CASCADE"), index=True)
    title: Mapped[str] = mapped_column(String(240), nullable=False)
    slug: Mapped[str] = mapped_column(String(160), nullable=False)
    category: Mapped[str] = mapped_column(String(64), default="bugfix", nullable=False)
    difficulty: Mapped[str] = mapped_column(String(32), default="medium", nullable=False)  # easy | medium | hard
    status: Mapped[str] = mapped_column(String(40), default="draft", nullable=False)
    ai_mode: Mapped[str] = mapped_column(String(32), default="demo", nullable=False)
    problem_statement: Mapped[str] = mapped_column(Text, nullable=False)
    expected_behavior: Mapped[str] = mapped_column(Text, default="", nullable=False)
    acceptance_criteria_json: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    target_files_json: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    tags_json: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    estimated_minutes: Mapped[int] = mapped_column(Integer, default=30, nullable=False)
    quality_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)

    repository: Mapped["Repository"] = relationship(back_populates="tasks")
    solutions: Mapped[List["ReferenceSolution"]] = relationship(
        back_populates="task", cascade="all, delete-orphan"
    )
    test_cases: Mapped[List["TestCase"]] = relationship(back_populates="task", cascade="all, delete-orphan")
    executions: Mapped[List["TestExecutionResult"]] = relationship(
        back_populates="task", cascade="all, delete-orphan"
    )
    validation_reports: Mapped[List["ValidationReport"]] = relationship(
        back_populates="task", cascade="all, delete-orphan"
    )
    quality_audits: Mapped[List["QualityAuditReport"]] = relationship(
        back_populates="task", cascade="all, delete-orphan"
    )
    exports: Mapped[List["BenchmarkExport"]] = relationship(back_populates="task", cascade="all, delete-orphan")


class ReferenceSolution(Base, TimestampMixin):
    __tablename__ = "reference_solutions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    task_id: Mapped[str] = mapped_column(ForeignKey("generated_tasks.id", ondelete="CASCADE"), index=True)
    ai_mode: Mapped[str] = mapped_column(String(32), default="demo", nullable=False)
    summary: Mapped[str] = mapped_column(Text, default="", nullable=False)
    implementation_notes: Mapped[str] = mapped_column(Text, default="", nullable=False)
    modified_files_json: Mapped[list] = mapped_column(JSON, default=list, nullable=False)  # [{path, content, original}]
    diff_text: Mapped[str] = mapped_column(Text, default="", nullable=False)
    applied: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    task: Mapped["GeneratedTask"] = relationship(back_populates="solutions")


class TestCase(Base, TimestampMixin):
    __tablename__ = "test_cases"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    task_id: Mapped[str] = mapped_column(ForeignKey("generated_tasks.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    test_type: Mapped[str] = mapped_column(String(40), default="unit", nullable=False)  # unit | edge_case | regression
    file_path: Mapped[str] = mapped_column(String(400), nullable=False)
    code: Mapped[str] = mapped_column(Text, nullable=False)
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    ai_mode: Mapped[str] = mapped_column(String(32), default="demo", nullable=False)

    task: Mapped["GeneratedTask"] = relationship(back_populates="test_cases")


class TestExecutionResult(Base, TimestampMixin):
    __tablename__ = "test_execution_results"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    task_id: Mapped[str] = mapped_column(ForeignKey("generated_tasks.id", ondelete="CASCADE"), index=True)
    sandbox_engine: Mapped[str] = mapped_column(String(40), default="subprocess", nullable=False)
    target_mode: Mapped[str] = mapped_column(String(40), default="with_solution", nullable=False)  # baseline | with_solution
    status: Mapped[str] = mapped_column(String(32), default="passed", nullable=False)  # passed | failed | error | timeout
    exit_code: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    total_tests: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    passed_tests: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    failed_tests: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    duration_ms: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    stdout: Mapped[str] = mapped_column(Text, default="", nullable=False)
    stderr: Mapped[str] = mapped_column(Text, default="", nullable=False)
    test_outcomes_json: Mapped[list] = mapped_column(JSON, default=list, nullable=False)

    task: Mapped["GeneratedTask"] = relationship(back_populates="executions")


class ValidationReport(Base, TimestampMixin):
    __tablename__ = "validation_reports"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    task_id: Mapped[str] = mapped_column(ForeignKey("generated_tasks.id", ondelete="CASCADE"), index=True)
    execution_id: Mapped[Optional[str]] = mapped_column(
        ForeignKey("test_execution_results.id", ondelete="SET NULL"), nullable=True
    )
    overall_status: Mapped[str] = mapped_column(String(32), default="passed", nullable=False)
    pass_rate: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    criteria_results_json: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    failures_json: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    regression_status: Mapped[str] = mapped_column(String(32), default="verified", nullable=False)
    summary: Mapped[str] = mapped_column(Text, default="", nullable=False)

    task: Mapped["GeneratedTask"] = relationship(back_populates="validation_reports")


class QualityAuditReport(Base, TimestampMixin):
    __tablename__ = "quality_audit_reports"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    task_id: Mapped[str] = mapped_column(ForeignKey("generated_tasks.id", ondelete="CASCADE"), index=True)
    ai_mode: Mapped[str] = mapped_column(String(32), default="demo", nullable=False)
    overall_score: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    realism_score: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    clarity_score: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    difficulty_calibration_score: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    ambiguity_score: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    reproducibility_score: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    verdict: Mapped[str] = mapped_column(String(32), default="approved", nullable=False)  # approved | needs_revision | rejected
    findings_json: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    recommendations_json: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    summary: Mapped[str] = mapped_column(Text, default="", nullable=False)

    task: Mapped["GeneratedTask"] = relationship(back_populates="quality_audits")


class AgentExecution(Base, TimestampMixin):
    __tablename__ = "agent_executions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    repository_id: Mapped[Optional[str]] = mapped_column(
        ForeignKey("repositories.id", ondelete="CASCADE"), nullable=True, index=True
    )
    task_id: Mapped[Optional[str]] = mapped_column(
        ForeignKey("generated_tasks.id", ondelete="SET NULL"), nullable=True, index=True
    )
    pipeline_run_id: Mapped[Optional[str]] = mapped_column(String(36), nullable=True, index=True)
    agent_name: Mapped[str] = mapped_column(String(80), nullable=False)
    stage: Mapped[str] = mapped_column(String(80), nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="completed", nullable=False)
    ai_mode: Mapped[str] = mapped_column(String(32), default="demo", nullable=False)
    model_used: Mapped[str] = mapped_column(String(80), default="deterministic-ast", nullable=False)
    duration_ms: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    input_payload_json: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    output_payload_json: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    repository: Mapped[Optional["Repository"]] = relationship(back_populates="agent_executions")


class BenchmarkExport(Base, TimestampMixin):
    __tablename__ = "benchmark_exports"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    repository_id: Mapped[str] = mapped_column(ForeignKey("repositories.id", ondelete="CASCADE"), index=True)
    task_id: Mapped[Optional[str]] = mapped_column(
        ForeignKey("generated_tasks.id", ondelete="SET NULL"), nullable=True, index=True
    )
    export_format: Mapped[str] = mapped_column(String(24), nullable=False)  # json | zip | markdown
    file_name: Mapped[str] = mapped_column(String(240), nullable=False)
    file_path: Mapped[str] = mapped_column(String(600), nullable=False)
    size_bytes: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    checksum_sha256: Mapped[str] = mapped_column(String(64), default="", nullable=False)
    reproducibility_manifest_json: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)

    repository: Mapped["Repository"] = relationship(back_populates="exports")
    task: Mapped[Optional["GeneratedTask"]] = relationship(back_populates="exports")


class AppSetting(Base, TimestampMixin):
    __tablename__ = "app_settings"

    key: Mapped[str] = mapped_column(String(120), primary_key=True)
    value: Mapped[str] = mapped_column(Text, default="", nullable=False)
    description: Mapped[str] = mapped_column(String(300), default="", nullable=False)
    is_secret: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
