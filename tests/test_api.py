from fastapi.testclient import TestClient
import json
from pathlib import Path
from app.agents import CodebaseAgent
from app.main import app, orchestrator
from app import db
client=TestClient(app)

def setup_function():
    db.init_db()
    with db.connect() as c:
        c.execute("DELETE FROM clicks"); c.execute("DELETE FROM urls")

def test_health():
    assert client.get("/health").json()=={"status":"healthy"}

def test_create_redirect_analytics():
    r=client.post("/api/v1/shorten",json={"url":"https://example.com/path"})
    assert r.status_code==201
    code=r.json()["short_code"]
    red=client.get(f"/{code}",follow_redirects=False)
    assert red.status_code==307 and red.headers["location"]=="https://example.com/path"
    assert client.get(f"/api/v1/analytics/{code}").json()["url"]["clicks"]==1

def test_duplicate_custom_code():
    p={"url":"https://example.com","custom_code":"abcd"}
    assert client.post("/api/v1/shorten",json=p).status_code==201
    assert client.post("/api/v1/shorten",json=p).status_code==409

def test_delete():
    code=client.post("/api/v1/shorten",json={"url":"https://example.com"}).json()["short_code"]
    assert client.delete(f"/api/v1/shorten/{code}").status_code==204
    assert client.get(f"/{code}").status_code==404

def test_greenfield_workflow():
    r=client.post("/workflows",json={"requirement":"Build a scalable URL shortener with APIs, persistence and analytics","scenario":"greenfield"})
    assert r.status_code==200 and r.json()["approval_required"] is True
    assert len(r.json()["tasks"])==7

def test_ambiguous_workflow_asks_questions():
    r=client.post("/workflows",json={"requirement":"Make URL shortening faster","scenario":"ambiguous"})
    assert r.json()["status"]=="needs_clarification"
    assert len(r.json()["clarification_questions"])>=2


def test_clarifications_resume_workflow():
    created = client.post("/workflows",json={
        "requirement":"Make URL shortening faster",
        "scenario":"ambiguous",
    }).json()
    approval = client.post(
        f"/workflows/{created['workflow_id']}/approval",
        json={"decision":"approve","reviewer":"Reviewer","comments":"Approve"},
    )
    assert approval.status_code == 409
    answers = {question:"Use p95 latency below 100 ms at 1,000 requests per second" for question in created["clarification_questions"]}
    resolved = client.post(
        f"/workflows/{created['workflow_id']}/clarifications",
        json={"answers":answers},
    )
    assert resolved.status_code == 200
    assert resolved.json()["workflow_id"] == created["workflow_id"]
    assert resolved.json()["status"] == "awaiting_human_review"
    assert resolved.json()["clarification_questions"] == []
    assert resolved.json()["clarification_answers"] == answers
    assert all(task["status"] == "completed" for task in resolved.json()["tasks"])


def test_clarifications_require_every_answer():
    created = client.post("/workflows",json={
        "requirement":"Make URL shortening faster",
        "scenario":"ambiguous",
    }).json()
    response = client.post(
        f"/workflows/{created['workflow_id']}/clarifications",
        json={"answers":{}},
    )
    assert response.status_code == 422


def test_workflow_validation_and_human_approval():
    created = client.post("/workflows",json={"requirement":"Build a URL shortener with persistence and analytics","scenario":"greenfield"})
    wid = created.json()["workflow_id"]
    fetched = client.get(f"/workflows/{wid}")
    assert fetched.status_code == 200
    assert fetched.json()["status"] == "awaiting_human_review"
    assert fetched.json()["validation"]["status"] == "passed"
    approved = client.post(f"/workflows/{wid}/approval",json={"decision":"approve","reviewer":"Platform Reviewer","comments":"Looks correct"})
    assert approved.status_code == 200
    assert approved.json()["status"] == "approved"
    assert approved.json()["approval"]["reviewer"] == "Platform Reviewer"


def test_workflow_generates_reviewable_engineering_outputs():
    created = client.post("/workflows",json={
        "requirement":"Build a scalable URL shortener service with APIs, persistence, and analytics.",
        "scenario":"greenfield",
    }).json()
    artifacts = {Path(path).name:Path(path) for path in created["artifacts"]}
    assert created["status"] == "awaiting_human_review"
    assert created["validation"]["status"] == "passed"
    assert {"test_cases.json","example_scenarios.json","execution_trace.json"} <= set(artifacts)

    architecture = json.loads(artifacts["architecture.json"].read_text(encoding="utf-8"))
    assert architecture["execution_model"]
    assert architecture["data_flows"]
    cases = json.loads(artifacts["test_cases.json"].read_text(encoding="utf-8"))
    assert cases["unit_tests"] and cases["integration_tests"]
    examples = json.loads(artifacts["example_scenarios.json"].read_text(encoding="utf-8"))
    assert examples["greenfield"]["input"] and examples["greenfield"]["output"]
    assert examples["brownfield"]["illustrative_output_for_this_repository"]["data_flows"]
    summary = artifacts["engineering_summary.md"].read_text(encoding="utf-8")
    assert "Architecture overview" in summary
    assert "Risks and controls" in summary
    assert "Assumptions and limitations" in summary

    waves = created["execution_trace"]
    assert {"T2","T3"} <= set(waves[1]["tasks"])
    assert {"T4","T6"} <= set(waves[2]["tasks"])
    assert all(task["status"] == "completed" for task in created["tasks"])


def test_unknown_workflow():
    assert client.get("/workflows/not-a-workflow").status_code == 404

def test_brownfield_workflow_inventory(tmp_path):
    (tmp_path/"service.py").write_text("def legacy_redirect(): pass",encoding="utf-8")
    r=client.post("/workflows",json={
        "requirement":"Add expiration support to the existing URL shortener",
        "scenario":"brownfield",
        "repo_path":str(tmp_path),
    })
    assert r.status_code == 200
    assert r.json()["scenario"] == "brownfield"
    codebase_artifact = next(path for path in r.json()["artifacts"] if path.endswith("codebase_analysis.json"))
    codebase = json.loads(Path(codebase_artifact).read_text(encoding="utf-8"))
    assert "service.py" in codebase["files_sample"][0]


def test_codebase_agent_maps_routes_and_data_flows(tmp_path):
    (tmp_path/"shortener.py").write_text(
        "from app import db\n"
        "from fastapi import APIRouter\n"
        "router = APIRouter()\n"
        "@router.get('/{code}')\n"
        "def redirect(code):\n"
        "    row = db.lookup(code)\n"
        "    db.click(code, None, None)\n"
        "    return row\n",
        encoding="utf-8",
    )
    result = CodebaseAgent().run(
        "brownfield",
        str(tmp_path),
        "Add click analytics to the existing URL shortener",
    )
    assert result["inspection"].startswith("Read-only static Python analysis")
    assert result["api_routes"][0]["path"] == "/{code}"
    assert result["data_flows"][0]["data_access_calls"] == ["db.click","db.lookup"]


def test_codebase_agent_failure_is_recovered_and_reported(monkeypatch):
    def fail_analysis(*args, **kwargs):
        raise RuntimeError("analysis unavailable")

    monkeypatch.setattr(orchestrator.code, "run", fail_analysis)
    created = client.post("/workflows",json={
        "requirement":"Add click analytics to an existing URL shortener",
        "scenario":"brownfield",
        "repo_path":"C:/missing-repository",
    }).json()
    task = next(item for item in created["tasks"] if item["id"] == "T2")
    assert task["status"] == "completed_with_recovery"
    assert created["validation"]["status"] == "passed_with_recovery"
    assert created["execution_trace"][1]["status"] == "completed_with_recovery"
    assert created["execution_trace"][1]["tasks"] == ["T2","T3"]
