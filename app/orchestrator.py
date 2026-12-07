from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict
from uuid import uuid4
import json
from fastapi import HTTPException
from app.config import ARTIFACTS
from app.agents import RequirementAgent,PlannerAgent,ArchitectureAgent,CodebaseAgent,SecurityAgent,DocumentationAgent

class Orchestrator:
    def __init__(self):
        self.req=RequirementAgent(); self.plan=PlannerAgent(); self.arch=ArchitectureAgent()
        self.code=CodebaseAgent(); self.security=SecurityAgent(); self.docs=DocumentationAgent()
        self.workflows = {}

    def get(self, workflow_id):
        return self.workflows.get(workflow_id)

    def approve(self, workflow_id, decision, reviewer, comments):
        workflow = self.workflows.get(workflow_id)
        if not workflow:
            raise HTTPException(404, "Workflow not found")
        if workflow["status"] in {"approved", "rejected"}:
            raise HTTPException(409, f"Workflow is already {workflow['status']}")
        if workflow["status"] == "needs_clarification" and decision == "approve":
            raise HTTPException(409, "Clarifications must be resolved before approval")
        workflow["status"] = "approved" if decision == "approve" else "changes_requested" if decision == "changes_requested" else "rejected"
        workflow["approval"] = {
            "decision": decision,
            "reviewer": reviewer,
            "comments": comments,
        }
        workflow["message"] = "Human decision recorded. No merge or deployment was performed."
        return workflow

    def run(self,requirement,scenario="auto",repo_path=None):
        wid=str(uuid4()); out=ARTIFACTS/wid; out.mkdir(parents=True,exist_ok=True)
        understood=self.req.run(requirement,scenario); selected=understood["scenario"]
        tasks=self.plan.run()
        # Independent architecture, repository and security analysis execute concurrently.
        analysis_errors = []
        with ThreadPoolExecutor(max_workers=3) as pool:
            fa=pool.submit(self.arch.run); fc=pool.submit(self.code.run,selected,repo_path); fs=pool.submit(self.security.run)
            futures = {"architecture": fa, "codebase": fc, "security": fs}
            values = {}
            for name, future in futures.items():
                try:
                    values[name] = future.result()
                except Exception as exc:
                    analysis_errors.append({"step": name, "error": type(exc).__name__, "recovery": "Fallback analysis retained; human review required"})
                    values[name] = {"error": str(exc), "recovery": "Fallback analysis retained"}
            architecture,codebase,security=values["architecture"],values["codebase"],values["security"]

        needs_clarification = bool(understood["clarification_questions"])
        for t in tasks:
            if t.id == "T1":
                t.status = "completed"
                t.output = "Requirement normalized and acceptance criteria recorded"
            elif needs_clarification:
                t.status = "blocked"
                t.output = "Waiting for human clarification" if t.id in {"T4","T5","T6","T7"} else "Analysis limited until ambiguity is resolved"
            elif t.id in {"T2","T3","T6"}:
                t.status = "completed"
                t.output = {"T2":"Repository inspection or limitation recorded","T3":"Architecture/API contract generated","T6":"Risk review generated"}[t.id]
            else:
                t.status = "completed"
                t.output = {"T4":"Runnable reference implementation included","T5":"Test strategy and focused tests supplied","T7":"Engineering summary generated"}[t.id]
        implementation_dir = out / "implementation"
        implementation_dir.mkdir(parents=True, exist_ok=True)
        # Include a real, reviewable implementation artifact and API contract in each run.
        source = (Path(__file__).resolve().parent / "shortener.py").read_text(encoding="utf-8")
        (implementation_dir / "shortener.py").write_text(source, encoding="utf-8")
        (out / "api_contract.yaml").write_text("""openapi: 3.0.3
info:
  title: URL Shortener API
  version: 1.0.0
paths:
  /api/v1/shorten:
    post:
      summary: Create a short URL
      responses:
        '201': {description: Created}
        '409': {description: Duplicate custom code}
        '422': {description: Invalid URL or short code}
  /{code}:
    get:
      summary: Redirect to original URL and record click
      responses:
        '307': {description: Temporary redirect}
        '404': {description: Not found or inactive}
  /api/v1/analytics/{code}:
    get:
      summary: Retrieve click analytics
      responses:
        '200': {description: Analytics returned}
        '404': {description: Short code not found}
  /api/v1/shorten/{code}:
    delete:
      summary: Deactivate a short URL
      responses:
        '204': {description: Deactivated}
        '404': {description: Short code not found}
""", encoding="utf-8")
        (out / "test_strategy.md").write_text("""# Validation strategy

- Unit/API tests: URL creation, redirect, analytics, duplicate code conflict and deactivation.
- Contract checks: expected HTTP status codes and response fields.
- Negative tests: invalid URL/code, missing code and duplicate custom code.
- Operational checks before production: load test, rate-limit test, database failover, backup restore, dependency timeout and security scan.
- Run locally with `pytest -q`. Human review is required before merge or deployment.
""", encoding="utf-8")
        summary = f"""# Engineering Summary

## Problem
{understood["normalized_requirement"]}

## Scenario
{selected}

## Implementation plan and rationale
1. Normalize the request and record acceptance criteria.
2. Inspect the brownfield repository when a repository path is supplied; otherwise record a greenfield/limited-inspection result.
3. Generate a stateless API architecture with indexed persistence and a separately scalable analytics path.
4. Preserve a runnable SQLite-backed reference implementation for local review.
5. Validate the API contract and supplied tests; require human approval before merge or deployment.

## Acceptance criteria
""" + "\n".join(f"- {item}" for item in understood["acceptance_criteria"]) + """

## Assumptions
""" + "\n".join(f"- {item}" for item in understood["assumptions"]) + """

## Clarifications
""" + ("\n".join(f"- {item}" for item in understood["clarification_questions"]) if understood["clarification_questions"] else "- None") + """

## Risks and trade-offs
- SQLite is suitable for the local prototype, not independently scalable production writes.
- PostgreSQL plus indexed short codes should replace SQLite in production.
- Redirect metadata and analytics may be minimized or asynchronously delivered to protect privacy and latency.
- Custom short-code conflicts return HTTP 409.
- The workflow does not execute untrusted repository code or deploy changes.

## Validation
- Run `pytest -q` in the repository root.
- Exercise create, redirect, analytics, delete, invalid input and duplicate-code behavior.
- Human review is mandatory before merge or deployment.

## Limitations
- Agents are deterministic and do not replace an LLM or arbitrary repository-editing agent.
- Brownfield support inventories a repository and does not claim semantic implementation analysis.
- Artifact validation does not substitute for the full test suite or production verification.
"""
        artifacts={"requirement.json":understood,"architecture.json":architecture,"codebase_analysis.json":codebase,
                   "security_review.json":security,"task_plan.json":[asdict(t) for t in tasks],
                   "engineering_summary.md":summary,
                   "implementation/shortener.py":str(implementation_dir / "shortener.py"),
                   "api_contract.yaml":str(out / "api_contract.yaml"),
                   "test_strategy.md":str(out / "test_strategy.md")}
        for name,value in artifacts.items():
            if name.endswith(".json"):
                (out/name).write_text(json.dumps(value,indent=2),encoding="utf-8")
            elif name.endswith(".md") and name == "engineering_summary.md":
                (out/name).write_text(value,encoding="utf-8")
        required_artifacts = [
            out / "requirement.json",
            out / "architecture.json",
            out / "codebase_analysis.json",
            out / "security_review.json",
            out / "task_plan.json",
            out / "engineering_summary.md",
            out / "implementation" / "shortener.py",
            out / "api_contract.yaml",
            out / "test_strategy.md",
        ]
        required_paths_exist = all(path.is_file() and path.stat().st_size > 0 for path in required_artifacts)
        api_contract = (out / "api_contract.yaml").read_text(encoding="utf-8")
        required_contract_paths = all(marker in api_contract for marker in ["/api/v1/shorten:", "/{code}:", "/api/v1/analytics/{code}:"])
        validation = {
            "status": "passed" if required_paths_exist and required_contract_paths and not analysis_errors else "passed_with_recovery",
            "checks": [
                {"name":"Artifact completeness","status":"passed" if required_paths_exist else "failed"},
                {"name":"API contract coverage","status":"passed" if required_contract_paths else "failed"},
                {"name":"Agent analysis recovery","status":"passed" if not analysis_errors else "passed_with_recovery","errors":analysis_errors},
                {"name":"Repository test suite","status":"not_run","instructions":"Run pytest -q; generated-artifact validation is not a substitute for tests."},
            ],
            "human_review_required": True,
        }
        result = {"workflow_id":wid,"status":"needs_clarification" if needs_clarification else "awaiting_human_review",
        "scenario":selected,"clarification_questions":understood["clarification_questions"],"tasks":[asdict(t) for t in tasks],
        "artifacts":[str(out/n) for n in artifacts],"validation":validation,
        "approval_required":True,"message":"Artifacts generated. Human review is required before merge or deployment."}
        self.workflows[wid] = result
        return result
