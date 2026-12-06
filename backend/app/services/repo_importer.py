"""Repository import services: GitHub clone, ZIP archive upload, and built-in sample repos."""

import logging
import shutil
import subprocess
import uuid
from pathlib import Path
from typing import Optional, Tuple

from app.core.config import get_settings
from app.services.security import SecurityValidationError, safe_extract_zip, validate_git_url


logger = logging.getLogger("team_bsr_studio.importer")


class RepositoryImportError(RuntimeError):
    """Raised when repository import fails."""


def _infer_repo_name_from_url(url: str) -> str:
    slug = url.rstrip("/").split("/")[-1]
    if slug.endswith(".git"):
        slug = slug[:-4]
    return slug or "imported-repo"


def import_from_github(url: str, branch: Optional[str] = None, custom_name: Optional[str] = None) -> Tuple[str, Path, str, Optional[str]]:
    """Shallow-clone a public HTTP(S) Git repository into an isolated workspace directory."""
    settings = get_settings()
    validated_url = validate_git_url(url)
    repo_name = (custom_name or _infer_repo_name_from_url(validated_url)).strip()
    workspace_id = str(uuid.uuid4())[:8]
    dest_dir = settings.workspaces_path / f"{repo_name}_{workspace_id}"

    cmd = ["git", "clone", "--depth", "1"]
    if branch and branch.strip():
        clean_branch = branch.strip()
        if any(ch in clean_branch for ch in [" ", ";", "&", "|", "`", "$"]):
            raise SecurityValidationError("Invalid branch name.")
        cmd.extend(["--branch", clean_branch])
    cmd.extend(["--", validated_url, str(dest_dir)])

    logger.info("Cloning repository %s into %s", validated_url, dest_dir)
    try:
        proc = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=60,
            shell=False,
        )
    except subprocess.TimeoutExpired as exc:
        shutil.rmtree(dest_dir, ignore_errors=True)
        raise RepositoryImportError("Git clone timed out after 60 seconds.") from exc
    except FileNotFoundError as exc:
        raise RepositoryImportError("Git CLI is not installed on the host.") from exc

    if proc.returncode != 0:
        shutil.rmtree(dest_dir, ignore_errors=True)
        err = (proc.stderr or proc.stdout or "Unknown git error").strip()
        raise RepositoryImportError(f"Failed to clone repository: {err[:400]}")

    commit_hash: Optional[str] = None
    active_branch = branch.strip() if branch and branch.strip() else "main"
    try:
        head = subprocess.run(
            ["git", "-C", str(dest_dir), "rev-parse", "HEAD"],
            capture_output=True,
            text=True,
            timeout=10,
            shell=False,
        )
        if head.returncode == 0:
            commit_hash = head.stdout.strip()[:40]
        br = subprocess.run(
            ["git", "-C", str(dest_dir), "rev-parse", "--abbrev-ref", "HEAD"],
            capture_output=True,
            text=True,
            timeout=10,
            shell=False,
        )
        if br.returncode == 0 and br.stdout.strip():
            active_branch = br.stdout.strip()
    except Exception:
        pass

    return repo_name, dest_dir, active_branch, commit_hash


def import_from_zip(filename: str, zip_bytes: bytes, custom_name: Optional[str] = None) -> Tuple[str, Path]:
    """Safely extract an uploaded ZIP repository into an isolated workspace directory."""
    settings = get_settings()
    stem = Path(filename or "uploaded_repo.zip").stem
    repo_name = (custom_name or stem or "uploaded-repo").strip()
    workspace_id = str(uuid.uuid4())[:8]
    dest_dir = settings.workspaces_path / f"{repo_name}_{workspace_id}"

    safe_extract_zip(
        zip_bytes=zip_bytes,
        dest_dir=dest_dir,
        max_size_mb=settings.max_upload_size_mb,
        max_files=settings.max_zip_files,
    )
    return repo_name, dest_dir


def import_sample_repo(sample_name: str = "taskflow_engine") -> Tuple[str, Path]:
    """Copy a built-in sample repository into workspaces for instant offline testing."""
    settings = get_settings()
    sample_root = Path(settings.sample_repos_dir).resolve()
    source_dir = (sample_root / sample_name).resolve()
    if not source_dir.is_relative_to(sample_root) or not source_dir.exists():
        raise RepositoryImportError(f"Sample repository '{sample_name}' not found.")

    workspace_id = str(uuid.uuid4())[:8]
    dest_dir = settings.workspaces_path / f"{sample_name}_{workspace_id}"
    shutil.copytree(source_dir, dest_dir)
    return sample_name, dest_dir
