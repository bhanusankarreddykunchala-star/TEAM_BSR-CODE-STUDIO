"""Isolated sandbox test runner using Docker (when available) or hardened temp-dir subprocess."""

import logging
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

from app.core.config import get_settings
from app.services.security import safe_resolve


logger = logging.getLogger("team_bsr_studio.sandbox")


def is_docker_available() -> bool:
    """Check whether Docker CLI and daemon are accessible."""
    try:
        proc = subprocess.run(
            ["docker", "info"],
            capture_output=True,
            text=True,
            timeout=3,
            shell=False,
        )
        return proc.returncode == 0
    except Exception:
        return False


def _parse_pytest_output(stdout: str, stderr: str, exit_code: int) -> Dict[str, Any]:
    """Parse pytest -v output into structured counts and individual test outcomes."""
    outcomes: List[Dict[str, str]] = []
    combined = f"{stdout}\n{stderr}"

    # Match lines like: tests/test_x.py::test_fn PASSED
    pattern = re.compile(r"^([^\s]+::[^\s]+)\s+(PASSED|FAILED|ERROR|SKIPPED)\b", re.MULTILINE)
    for match in pattern.finditer(combined):
        outcomes.append({"nodeid": match.group(1), "status": match.group(2).lower()})

    passed = sum(1 for o in outcomes if o["status"] == "passed")
    failed = sum(1 for o in outcomes if o["status"] in ("failed", "error"))
    skipped = sum(1 for o in outcomes if o["status"] == "skipped")

    # Fallback summary parsing if -v lines weren't captured
    if not outcomes:
        m_pass = re.search(r"(\d+)\s+passed", combined)
        m_fail = re.search(r"(\d+)\s+failed", combined)
        m_err = re.search(r"(\d+)\s+error", combined)
        passed = int(m_pass.group(1)) if m_pass else 0
        failed = (int(m_fail.group(1)) if m_fail else 0) + (int(m_err.group(1)) if m_err else 0)

    total = passed + failed + skipped
    if exit_code == 0 and total > 0:
        overall = "passed"
    elif exit_code == 5:
        overall = "no_tests"
    elif exit_code == -1:
        overall = "timeout"
    else:
        overall = "failed"

    return {
        "status": overall,
        "total_tests": total,
        "passed_tests": passed,
        "failed_tests": failed,
        "test_outcomes": outcomes,
    }


def run_pytest_sandbox(
    repo_dir: Path,
    override_files: Optional[List[Dict[str, str]]] = None,
    extra_test_files: Optional[List[Dict[str, str]]] = None,
    timeout_seconds: Optional[int] = None,
    preferred_mode: Optional[str] = None,
) -> Dict[str, Any]:
    """Execute pytest against an isolated temporary copy of the repository.

    Never mutates the stored repository workspace or executes code inside the FastAPI process.
    """
    settings = get_settings()
    timeout = timeout_seconds or settings.sandbox_timeout_seconds
    mode = (preferred_mode or settings.sandbox_mode or "auto").lower()

    if not repo_dir.exists():
        return {
            "sandbox_engine": "subprocess",
            "status": "error",
            "exit_code": 1,
            "total_tests": 0,
            "passed_tests": 0,
            "failed_tests": 0,
            "duration_ms": 0,
            "stdout": "",
            "stderr": f"Repository workspace not found: {repo_dir}",
            "test_outcomes": [],
        }

    with tempfile.TemporaryDirectory(prefix="bsr_sandbox_") as tmp_dir:
        sandbox_repo = Path(tmp_dir) / "repo"
        shutil.copytree(
            repo_dir,
            sandbox_repo,
            ignore=shutil.ignore_patterns(".git", "__pycache__", ".pytest_cache", "node_modules", ".venv", "venv"),
        )

        # Apply reference solution overrides inside sandbox copy only
        for item in override_files or []:
            rel = item.get("path", "")
            content = item.get("content", "")
            if rel:
                target = safe_resolve(sandbox_repo, rel)
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text(content, encoding="utf-8")

        # Write generated test files inside sandbox copy only
        test_targets: List[str] = []
        for test_item in extra_test_files or []:
            rel = test_item.get("file_path", "")
            code = test_item.get("code", "")
            if rel and code:
                target = safe_resolve(sandbox_repo, rel)
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text(code, encoding="utf-8")
                test_targets.append(rel)

        use_docker = False
        if mode == "docker":
            use_docker = is_docker_available()
        elif mode == "auto":
            use_docker = is_docker_available()

        start = time.perf_counter()
        engine_used = "docker" if use_docker else "subprocess-isolated"

        if use_docker:
            cmd = [
                "docker",
                "run",
                "--rm",
                "--network=none",
                "--memory=256m",
                "--cpus=1",
                "-v",
                f"{sandbox_repo}:/workspace:rw",
                "-w",
                "/workspace",
                "python:3.12-slim",
                "sh",
                "-c",
                "python -m pytest -v --tb=short",
            ]
            env = None
        else:
            # Scrub sensitive environment variables before spawning child process
            safe_env = {
                "PATH": os.environ.get("PATH", ""),
                "SYSTEMROOT": os.environ.get("SYSTEMROOT", ""),
                "TEMP": tmp_dir,
                "TMP": tmp_dir,
                "PYTHONPATH": str(sandbox_repo),
                "PYTHONDONTWRITEBYTECODE": "1",
                "PYTHONNOUSERSITE": "0",
            }
            cmd = [sys.executable, "-m", "pytest", "-v", "--tb=short"]
            env = safe_env

        try:
            proc = subprocess.run(
                cmd,
                cwd=str(sandbox_repo),
                env=env,
                capture_output=True,
                text=True,
                timeout=timeout,
                shell=False,
            )
            exit_code = proc.returncode
            stdout = (proc.stdout or "")[:20000]
            stderr = (proc.stderr or "")[:10000]
        except subprocess.TimeoutExpired as exc:
            exit_code = -1
            stdout = ((exc.stdout or b"").decode("utf-8", errors="ignore") if isinstance(exc.stdout, bytes) else (exc.stdout or ""))[:10000]
            stderr = f"Sandbox execution timed out after {timeout} seconds."

        duration_ms = int((time.perf_counter() - start) * 1000)
        parsed = _parse_pytest_output(stdout, stderr, exit_code)

        return {
            "sandbox_engine": engine_used,
            "status": parsed["status"],
            "exit_code": exit_code,
            "total_tests": parsed["total_tests"],
            "passed_tests": parsed["passed_tests"],
            "failed_tests": parsed["failed_tests"],
            "duration_ms": duration_ms,
            "stdout": stdout,
            "stderr": stderr,
            "test_outcomes": parsed["test_outcomes"],
        }
