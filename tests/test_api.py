from fastapi.testclient import TestClient
import json
from pathlib import Path
from app.main import app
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
