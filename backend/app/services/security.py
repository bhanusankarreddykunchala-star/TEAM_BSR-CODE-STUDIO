"""Security helpers for path traversal prevention, URL validation, and safe ZIP extraction."""

import io
import re
import zipfile
from pathlib import Path
from typing import Tuple


ALLOWED_GIT_URL_PATTERN = re.compile(
    r"^https?://[A-Za-z0-9.\-]+(?::\d+)?/[A-Za-z0-9._\-/]+(?:\.git)?/?$"
)

IGNORED_DIRS = {
    ".git",
    "node_modules",
    "__pycache__",
    ".venv",
    "venv",
    ".pytest_cache",
    ".mypy_cache",
    "dist",
    "build",
    ".next",
}


class SecurityValidationError(ValueError):
    """Raised when an input fails security validation."""


def safe_resolve(base_dir: Path, relative_path: str) -> Path:
    """Resolve a user-supplied relative path safely within base_dir."""
    if not relative_path or "\x00" in relative_path:
        raise SecurityValidationError("Invalid file path.")
    cleaned = relative_path.replace("\\", "/").lstrip("/")
    base_resolved = base_dir.resolve()
    target = (base_resolved / cleaned).resolve()
    if target != base_resolved and not target.is_relative_to(base_resolved):
        raise SecurityValidationError("Path traversal detected.")
    return target


def validate_git_url(url: str) -> str:
    """Validate an HTTP(S) Git repository URL to prevent local file/command injection."""
    trimmed = (url or "").strip()
    if not trimmed:
        raise SecurityValidationError("Repository URL cannot be empty.")
    if any(ch in trimmed for ch in [";", "&", "|", "`", "$", "\n", "\r", " "]):
        raise SecurityValidationError("Repository URL contains disallowed characters.")
    if not ALLOWED_GIT_URL_PATTERN.match(trimmed):
        raise SecurityValidationError(
            "Only standard HTTP/HTTPS repository URLs (e.g. https://github.com/org/repo) are permitted."
        )
    return trimmed


def mask_secret(value: str) -> str:
    """Mask sensitive credentials for safe display."""
    cleaned = (value or "").strip()
    if not cleaned:
        return ""
    if len(cleaned) <= 8:
        return "*" * len(cleaned)
    return f"{cleaned[:4]}...{cleaned[-4:]}"


def safe_extract_zip(
    zip_bytes: bytes,
    dest_dir: Path,
    max_size_mb: int = 25,
    max_files: int = 1500,
) -> Tuple[int, int]:
    """Safely extract ZIP contents into dest_dir with zip-slip and zip-bomb protections."""
    max_bytes = max_size_mb * 1024 * 1024
    if len(zip_bytes) > max_bytes:
        raise SecurityValidationError(f"ZIP archive exceeds {max_size_mb} MB upload limit.")

    try:
        zf = zipfile.ZipFile(io.BytesIO(zip_bytes))
    except zipfile.BadZipFile as exc:
        raise SecurityValidationError("Uploaded file is not a valid ZIP archive.") from exc

    extracted_files = 0
    total_uncompressed = 0
    dest_resolved = dest_dir.resolve()
    dest_resolved.mkdir(parents=True, exist_ok=True)

    with zf:
        infos = zf.infolist()
        if len(infos) > max_files:
            raise SecurityValidationError(f"ZIP archive contains too many entries (limit: {max_files}).")

        # Detect single top-level wrapper folder (common in GitHub zip downloads)
        non_empty_parts = [
            Path(info.filename).parts
            for info in infos
            if info.filename and not info.filename.startswith("__MACOSX")
        ]
        strip_prefix = ""
        if non_empty_parts and all(len(p) > 1 for p in non_empty_parts):
            first_segments = {p[0] for p in non_empty_parts}
            if len(first_segments) == 1:
                strip_prefix = next(iter(first_segments)) + "/"

        for info in infos:
            raw_name = info.filename.replace("\\", "/")
            if not raw_name or raw_name.startswith("__MACOSX"):
                continue
            if strip_prefix and raw_name.startswith(strip_prefix):
                raw_name = raw_name[len(strip_prefix):]
            if not raw_name or raw_name.endswith("/"):
                continue

            parts = [p for p in raw_name.split("/") if p]
            if any(p in IGNORED_DIRS for p in parts):
                continue

            # Reject symlinks in zip external_attr
            unix_mode = (info.external_attr >> 16) & 0o170000
            if unix_mode == 0o120000:
                continue

            total_uncompressed += info.file_size
            if total_uncompressed > max_bytes * 4:
                raise SecurityValidationError("Uncompressed ZIP size exceeds safety limit.")

            target_path = safe_resolve(dest_resolved, raw_name)
            target_path.parent.mkdir(parents=True, exist_ok=True)
            with zf.open(info, "r") as src, open(target_path, "wb") as dst:
                dst.write(src.read())
            extracted_files += 1

    if extracted_files == 0:
        raise SecurityValidationError("ZIP archive contained no extractable source files.")
    return extracted_files, total_uncompressed
