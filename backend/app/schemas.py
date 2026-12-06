"""Pydantic v2 request and response schemas for TEAM_BSR CODE STUDIO."""

from datetime import datetime
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class GitHubImportRequest(BaseModel):
    url: str = Field(..., min_length=10, max_length=500)
    branch: Optional[str] = Field(default=None, max_length=80)
    name: Optional[str] = Field(default=None, max_length=160)


class SampleImportRequest(BaseModel):
    sample_name: str = Field(default="taskflow_engine", max_length=80)


class FileSaveRequest(BaseModel):
    path: str = Field(..., min_length=1, max_length=500)
    content: str


class GenerateTasksRequest(BaseModel):
    count: int = Field(default=3, ge=1, le=8)


class PipelineRunRequest(BaseModel):
    task_count: int = Field(default=3, ge=1, le=6)
    auto_export: bool = True


class ExportRequest(BaseModel):
    format: str = Field(default="json", pattern="^(json|zip|markdown)$")


class SettingsUpdateRequest(BaseModel):
    ai_provider: Optional[str] = Field(default=None, pattern="^(auto|gemini|demo)$")
    gemini_model: Optional[str] = Field(default=None, min_length=2, max_length=80)
    gemini_api_key: Optional[str] = Field(default=None, max_length=256)
    clear_api_key: bool = False
    sandbox_mode: Optional[str] = Field(default=None, pattern="^(auto|docker|subprocess)$")
    sandbox_timeout_seconds: Optional[int] = Field(default=None, ge=3, le=120)


class SandboxRunRequest(BaseModel):
    override_files: List[Dict[str, str]] = Field(default_factory=list)


class RepositoryOut(BaseModel):
    id: str
    name: str
    source_type: str
    source_url: Optional[str]
    default_branch: str
    commit_hash: Optional[str]
    status: str
    primary_language: Optional[str]
    total_files: int
    total_lines: int
    languages_json: Dict[str, Any]
    frameworks_json: List[str]
    summary: Optional[str]
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}
