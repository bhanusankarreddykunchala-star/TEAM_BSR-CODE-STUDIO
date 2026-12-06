"""Granular endpoint tests for all individual agents, file ops, settings, and URL validation."""

from fastapi.testclient import TestClient

from app.main import app
from app.db.database import init_db


init_db()
client = TestClient(app)


def test_settings_update_and_test_ai():
    upd = client.put("/api/v1/settings", json={"sandbox_timeout_seconds": 25})
    assert upd.status_code == 200
    assert upd.json()["sandbox_timeout_seconds"] == 25

    ai_test = client.post("/api/v1/settings/test-ai")
    assert ai_test.status_code == 200
    assert "connected" in ai_test.json()


def test_github_url_validation_rejects_unsafe_urls():
    for bad_url in ["file:///etc/passwd", "https://github.com/org/repo;rm -rf /", "ftp://example.com/repo"]:
        res = client.post("/api/v1/repositories/import/github", json={"url": bad_url})
        assert res.status_code == 400


def test_individual_agents_and_file_workspace():
    imp = client.post("/api/v1/repositories/import/sample", json={"sample_name": "taskflow_engine"})
    assert imp.status_code == 201
    repo_id = imp.json()["repository"]["id"]

    ana = client.get(f"/api/v1/repositories/{repo_id}/analysis")
    assert ana.status_code == 200
    assert "opportunities" in ana.json()

    reana = client.post(f"/api/v1/repositories/{repo_id}/analyze")
    assert reana.status_code == 200

    read_res = client.get(f"/api/v1/repositories/{repo_id}/file", params={"path": "taskflow/retry.py"})
    assert read_res.status_code == 200
    orig_retry = read_res.json()["content"]

    save_res = client.put(
        f"/api/v1/repositories/{repo_id}/file",
        json={"path": "taskflow/retry.py", "content": orig_retry},
    )
    assert save_res.status_code == 200

    sandbox_run = client.post(f"/api/v1/repositories/{repo_id}/run-tests", json={"override_files": []})
    assert sandbox_run.status_code == 200
    assert sandbox_run.json()["status"] == "passed"

    gen_tasks = client.post(f"/api/v1/repositories/{repo_id}/tasks/generate", json={"count": 2})
    assert gen_tasks.status_code == 200
    task_id = gen_tasks.json()[0]["id"]

    sol = client.post(f"/api/v1/tasks/{task_id}/solution")
    assert sol.status_code == 200
    assert len(sol.json()["modified_files"]) >= 1

    tests = client.post(f"/api/v1/tasks/{task_id}/tests")
    assert tests.status_code == 200
    assert len(tests.json()) >= 1

    val = client.post(f"/api/v1/tasks/{task_id}/validate")
    assert val.status_code == 200
    assert val.json()["validation_report"]["overall_status"] == "passed"

    aud = client.post(f"/api/v1/tasks/{task_id}/audit")
    assert aud.status_code == 200
    assert aud.json()["overall_score"] >= 80.0

    bundle = client.get(f"/api/v1/tasks/{task_id}/bundle")
    assert bundle.status_code == 200
    bundle_json = bundle.json()
    assert bundle_json["task"]["id"] == task_id
    assert bundle_json["validated"] is True
    assert len(bundle_json["reproduction_instructions"]) >= 3

    md_exp = client.post(f"/api/v1/tasks/{task_id}/export", json={"format": "markdown"})
    assert md_exp.status_code == 200
    md_dl = client.get(md_exp.json()["download_url"])
    assert md_dl.status_code == 200
    assert "Reproduction Instructions" in md_dl.text

    assert len(client.get("/api/v1/validations").json()) >= 1
    assert len(client.get("/api/v1/audits").json()) >= 1
    assert len(client.get("/api/v1/exports").json()) >= 1


def test_database_url_normalization_and_gemini_error_redaction():
    from app.core.config import Settings
    from app.services.ai_provider import AIRuntimeConfig, _redact_error, test_gemini_connection

    s1 = Settings(database_url="postgres://user:pass@host:5432/db")
    assert s1.normalized_database_url == "postgresql+psycopg://user:pass@host:5432/db"
    s2 = Settings(database_url="postgresql://user:pass@host:5432/db")
    assert s2.normalized_database_url == "postgresql+psycopg://user:pass@host:5432/db"

    redacted = _redact_error(RuntimeError("Bad key AIzaSySecret1234567890abcdef in request"))
    assert "AIzaSySecret" not in redacted
    assert "AIza***REDACTED***" in redacted

    res = test_gemini_connection(
        AIRuntimeConfig(provider="gemini", effective_mode="demo", api_key="", model="gemini-2.5-flash", has_api_key=False)
    )
    assert res["connected"] is False
    assert "GEMINI_API_KEY is missing" in res["message"]
