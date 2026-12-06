"""End-to-end backend tests for TEAM_BSR CODE STUDIO."""

import io
import zipfile
from pathlib import Path

from fastapi.testclient import TestClient

from app.main import app
from app.db.database import init_db


init_db()
client = TestClient(app)


def test_health_and_settings():
    res = client.get("/api/v1/health")
    assert res.status_code == 200
    data = res.json()
    assert data["status"] == "healthy"
    assert "ai_mode" in data

    s_res = client.get("/api/v1/settings")
    assert s_res.status_code == 200
    assert "gemini_model" in s_res.json()


def test_sample_repo_full_pipeline_and_exports():
    # 1. Import sample repo
    imp = client.post("/api/v1/repositories/import/sample", json={"sample_name": "taskflow_engine"})
    assert imp.status_code == 201
    repo_id = imp.json()["repository"]["id"]
    assert imp.json()["repository"]["primary_language"] == "Python"

    # 2. Check files & path traversal protection
    files_res = client.get(f"/api/v1/repositories/{repo_id}/files")
    assert files_res.status_code == 200
    assert any(f["relative_path"] == "taskflow/scheduler.py" for f in files_res.json())

    bad_file = client.get(f"/api/v1/repositories/{repo_id}/file", params={"path": "../../etc/passwd"})
    assert bad_file.status_code == 400

    # 3. Run full 13-step pipeline
    pipe = client.post(
        f"/api/v1/repositories/{repo_id}/pipeline",
        json={"task_count": 3, "auto_export": True},
    )
    assert pipe.status_code == 200
    pipe_data = pipe.json()
    assert len(pipe_data["tasks"]) == 3
    for t in pipe_data["tasks"]:
        assert t["execution_status"] == "passed"
        assert t["pass_rate"] == 100.0
        assert t["quality_score"] >= 80.0

    # 4. Export ZIP & Markdown for first task
    task_id = pipe_data["tasks"][0]["task_id"]
    zip_exp = client.post(f"/api/v1/tasks/{task_id}/export", json={"format": "zip"})
    assert zip_exp.status_code == 200
    dl_url = zip_exp.json()["download_url"]
    dl = client.get(dl_url)
    assert dl.status_code == 200
    assert len(dl.content) > 100

    md_exp = client.post(f"/api/v1/tasks/{task_id}/export", json={"format": "markdown"})
    assert md_exp.status_code == 200

    # 5. Verify analytics & history
    an = client.get("/api/v1/analytics/overview")
    assert an.status_code == 200
    assert an.json()["counts"]["tasks"] >= 3

    hist = client.get("/api/v1/history")
    assert hist.status_code == 200
    assert len(hist.json()) >= 5


def test_zip_upload_and_zip_slip_rejection():
    # Valid ZIP upload
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("demo_pkg/calc.py", "def add(a: int, b: int) -> int:\n    return a + b\n")
    buf.seek(0)

    res = client.post(
        "/api/v1/repositories/import/zip",
        files={"file": ("demo_pkg.zip", buf.getvalue(), "application/zip")},
    )
    assert res.status_code == 201
    assert res.json()["repository"]["total_files"] >= 1

    # Zip-slip attempt must be rejected
    evil = io.BytesIO()
    with zipfile.ZipFile(evil, "w") as zf:
        zf.writestr("../../evil.txt", "pwned")
    res_evil = client.post(
        "/api/v1/repositories/import/zip",
        files={"file": ("evil.zip", evil.getvalue(), "application/zip")},
    )
    assert res_evil.status_code == 400
