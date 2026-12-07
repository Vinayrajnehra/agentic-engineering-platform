from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict
import json
from pathlib import Path
from uuid import uuid4

from fastapi import HTTPException

from app.agents import (
    ArchitectureAgent,
    CodebaseAgent,
    DocumentationAgent,
    PlannerAgent,
    RequirementAgent,
    SecurityAgent,
    Task,
)
from app.config import ARTIFACTS


class Orchestrator:
    def __init__(self):
        self.req = RequirementAgent()
        self.plan = PlannerAgent()
        self.arch = ArchitectureAgent()
        self.code = CodebaseAgent()
        self.security = SecurityAgent()
        self.docs = DocumentationAgent()
        self.workflows = {}
        self.workflow_inputs = {}

    def get(self, workflow_id: str):
        return self.workflows.get(workflow_id)

    def approve(self, workflow_id: str, decision: str, reviewer: str, comments: str):
        workflow = self.workflows.get(workflow_id)
        if not workflow:
            raise HTTPException(404, "Workflow not found")
        if workflow["status"] in {"approved", "rejected"}:
            raise HTTPException(409, f"Workflow is already {workflow['status']}")
        if workflow["status"] != "awaiting_human_review":
            raise HTTPException(409, "Workflow must complete successfully before approval")
        workflow["status"] = (
            "approved"
            if decision == "approve"
            else "changes_requested"
            if decision == "changes_requested"
            else "rejected"
        )
        workflow["approval"] = {
            "decision": decision,
            "reviewer": reviewer,
            "comments": comments,
        }
        workflow["message"] = "Human decision recorded. No merge or deployment was performed."
        return workflow

    def clarify(self, workflow_id: str, answers: dict[str, str]):
        workflow = self.workflows.get(workflow_id)
        if not workflow:
            raise HTTPException(404, "Workflow not found")
        if workflow["status"] != "needs_clarification":
            raise HTTPException(409, "Workflow is not waiting for clarification")

        questions = set(workflow["clarification_questions"])
        if set(answers) != questions:
            raise HTTPException(
                422,
                "Provide one answer for every clarification question and no others",
            )
        normalized_answers = {question: answer.strip() for question, answer in answers.items()}
        if any(not answer for answer in normalized_answers.values()):
            raise HTTPException(422, "Clarification answers cannot be empty")

        original = self.workflow_inputs[workflow_id]
        return self.run(
            original["requirement"],
            original["scenario"],
            original["repo_path"],
            clarification_answers=normalized_answers,
            workflow_id=workflow_id,
        )

    def run(
        self,
        requirement: str,
        scenario: str = "auto",
        repo_path: str | None = None,
        clarification_answers: dict[str, str] | None = None,
        workflow_id: str | None = None,
    ):
        wid = workflow_id or str(uuid4())
        out = ARTIFACTS / wid
        out.mkdir(parents=True, exist_ok=True)
        self.workflow_inputs[wid] = {
            "requirement": requirement,
            "scenario": scenario,
            "repo_path": repo_path,
        }

        understood = self.req.run(requirement, scenario, clarification_answers)
        tasks = self.plan.run()
        task_by_id = {task.id: task for task in tasks}
        results = {"T1": understood}
        execution_errors = []
        execution_waves = [
            {"wave": 1, "tasks": ["T1"], "status": "completed"},
        ]
        task_by_id["T1"].status = "completed"
        task_by_id["T1"].output = "Requirement normalized and acceptance criteria recorded"
        self._write_json(out / "requirement.json", understood)

        needs_clarification = bool(understood["clarification_questions"])
        if needs_clarification:
            for task_id in ("T4", "T5", "T7"):
                task_by_id[task_id].status = "blocked"
                task_by_id[task_id].output = "Waiting for human clarification before implementation"

        handlers = {
            "T2": lambda context: self.code.run(
                understood["scenario"], repo_path, understood["normalized_requirement"]
            ),
            "T3": lambda context: self.arch.run(),
            "T4": lambda context: self._generate_implementation(out, context["T3"]),
            "T5": lambda context: self._generate_validation_artifacts(out),
            "T6": lambda context: self.security.run(),
            "T7": lambda context: self._generate_summary(
                out,
                understood,
                context["T3"],
                context["T6"],
            ),
        }
        recoveries = {
            "T2": lambda exc: {
                "inspection": "Static repository analysis failed; no impact claims are made.",
                "files_sample": [],
                "impacted_components": [],
                "api_routes": [],
                "data_flows": [],
                "analysis_warnings": [f"{type(exc).__name__}: {exc}"],
                "recovered": True,
            },
            "T3": lambda exc: {
                "components": [],
                "execution_model": [],
                "data_flows": [],
                "decisions": [],
                "api_contract": {},
                "trade_offs": [],
                "scaling": [],
                "error": f"{type(exc).__name__}: {exc}",
                "recovered": True,
            },
            "T6": lambda exc: {
                "risks": [],
                "guardrails": [
                    "Security analysis failed; human security review is required before approval."
                ],
                "error": f"{type(exc).__name__}: {exc}",
                "recovered": True,
            },
        }

        results, execution_waves, execution_errors = self._execute_plan(
            tasks,
            results,
            handlers,
            recoveries,
            execution_waves,
        )
        for task_id, filename in (
            ("T2", "codebase_analysis.json"),
            ("T3", "architecture.json"),
            ("T6", "security_review.json"),
        ):
            if task_id in results:
                self._write_json(out / filename, results[task_id])

        self._write_json(out / "task_plan.json", [asdict(task) for task in tasks])
        self._write_json(
            out / "execution_trace.json",
            {
                "waves": execution_waves,
                "errors": execution_errors,
                "human_approval_required": True,
                "generated_code_executed": False,
            },
        )

        artifact_files = {
            "requirement.json": out / "requirement.json",
            "codebase_analysis.json": out / "codebase_analysis.json",
            "architecture.json": out / "architecture.json",
            "security_review.json": out / "security_review.json",
            "task_plan.json": out / "task_plan.json",
            "execution_trace.json": out / "execution_trace.json",
            "implementation/shortener.py": out / "implementation" / "shortener.py",
            "api_contract.yaml": out / "api_contract.yaml",
            "test_cases.json": out / "test_cases.json",
            "test_strategy.md": out / "test_strategy.md",
            "example_scenarios.json": out / "example_scenarios.json",
            "engineering_summary.md": out / "engineering_summary.md",
        }
        if needs_clarification:
            required_names = [
                "requirement.json",
                "codebase_analysis.json",
                "architecture.json",
                "security_review.json",
                "task_plan.json",
                "execution_trace.json",
            ]
        else:
            required_names = list(artifact_files)
        missing_artifacts = [
            name
            for name in required_names
            if not artifact_files[name].is_file() or artifact_files[name].stat().st_size == 0
        ]
        contract = out / "api_contract.yaml"
        contract_markers = (
            "/api/v1/shorten:",
            "/{code}:",
            "/api/v1/analytics/{code}:",
            "/api/v1/shorten/{code}:",
        )
        contract_covered = contract.is_file() and all(
            marker in contract.read_text(encoding="utf-8") for marker in contract_markers
        )
        task_integrity = all(
            task.status in {"completed", "completed_with_recovery"}
            or not any(
                dependency in task_by_id
                and task_by_id[dependency].status in {"completed", "completed_with_recovery"}
                for dependency in task.depends_on
            )
            or task.status == "blocked"
            for task in tasks
        )
        task_failures = [task.id for task in tasks if task.status == "failed"]
        validation_checks = [
            {
                "name": "Required artifacts",
                "status": "passed" if not missing_artifacts else "failed",
                "missing": missing_artifacts,
            },
            {
                "name": "Task dependency integrity",
                "status": "passed" if task_integrity else "failed",
            },
            {
                "name": "API contract coverage",
                "status": (
                    "not_applicable"
                    if needs_clarification
                    else "passed"
                    if contract_covered
                    else "failed"
                ),
            },
            {
                "name": "Agent error handling",
                "status": "passed_with_recovery" if execution_errors else "passed",
                "errors": execution_errors,
            },
            {
                "name": "Repository test suite",
                "status": "not_run",
                "instructions": "Run pytest -q; artifact checks do not replace the test suite.",
            },
        ]
        if needs_clarification:
            validation_status = "needs_clarification"
        elif missing_artifacts or not task_integrity or not contract_covered or task_failures:
            validation_status = "failed"
        elif execution_errors:
            validation_status = "passed_with_recovery"
        else:
            validation_status = "passed"
        validation = {
            "status": validation_status,
            "checks": validation_checks,
            "human_review_required": True,
        }

        workflow_status = (
            "needs_clarification"
            if needs_clarification
            else "execution_failed"
            if validation_status == "failed"
            else "awaiting_human_review"
        )
        artifacts = [
            str(path)
            for path in artifact_files.values()
            if path.is_file() and path.stat().st_size > 0
        ]
        result = {
            "workflow_id": wid,
            "status": workflow_status,
            "scenario": understood["scenario"],
            "clarification_questions": understood["clarification_questions"],
            "clarification_answers": understood["clarification_answers"],
            "tasks": [asdict(task) for task in tasks],
            "execution_trace": execution_waves,
            "artifacts": artifacts,
            "validation": validation,
            "approval_required": True,
            "message": (
                "Clarification is required before implementation."
                if needs_clarification
                else "Artifacts generated. Human review is required before merge or deployment."
                if workflow_status == "awaiting_human_review"
                else "Workflow execution failed; inspect task status and validation errors."
            ),
        }
        self.workflows[wid] = result
        return result

    def _execute_plan(
        self,
        tasks: list[Task],
        results: dict,
        handlers: dict,
        recoveries: dict,
        initial_waves: list[dict],
    ):
        task_by_id = {task.id: task for task in tasks}
        pending = {task.id for task in tasks if task.status == "planned"}
        waves = list(initial_waves)
        errors = []

        while pending:
            for task_id in list(pending):
                task = task_by_id[task_id]
                failed_dependencies = [
                    dependency
                    for dependency in task.depends_on
                    if dependency not in task_by_id
                    or task_by_id[dependency].status in {"failed", "blocked"}
                ]
                if failed_dependencies:
                    task.status = "blocked"
                    task.output = f"Blocked by unfinished dependencies: {', '.join(failed_dependencies)}"
                    pending.remove(task_id)

            ready = [
                task_by_id[task_id]
                for task_id in sorted(pending)
                if all(
                    dependency in task_by_id
                    and task_by_id[dependency].status in {"completed", "completed_with_recovery"}
                    for dependency in task_by_id[task_id].depends_on
                )
            ]
            if not ready:
                for task_id in pending:
                    task_by_id[task_id].status = "blocked"
                    task_by_id[task_id].output = "Blocked because the dependency graph could not make progress"
                break

            for task in ready:
                task.status = "running"
            with ThreadPoolExecutor(max_workers=min(3, len(ready))) as pool:
                futures = {
                    task.id: pool.submit(handlers[task.id], dict(results))
                    for task in ready
                }
                wave_statuses = []
                for task in ready:
                    try:
                        value = futures[task.id].result()
                    except Exception as exc:
                        error = {
                            "task_id": task.id,
                            "error_type": type(exc).__name__,
                            "error": str(exc),
                        }
                        recovery = recoveries.get(task.id)
                        if recovery:
                            value = recovery(exc)
                            results[task.id] = value
                            task.status = "completed_with_recovery"
                            task.output = (
                                f"Recovered from {type(exc).__name__}; human review is required"
                            )
                            error["recovery"] = "Explicit limitation recorded; downstream work continued"
                            wave_statuses.append("recovered")
                        else:
                            task.status = "failed"
                            task.output = f"Failed with {type(exc).__name__}: {exc}"
                            wave_statuses.append("failed")
                        errors.append(error)
                    else:
                        results[task.id] = value
                        task.status = "completed"
                        task.output = self._task_output(task.id)
                        wave_statuses.append("completed")
                    pending.remove(task.id)
            wave_status = (
                "failed"
                if "failed" in wave_statuses
                else "completed_with_recovery"
                if "recovered" in wave_statuses
                else "completed"
            )
            waves.append(
                {
                    "wave": len(waves) + 1,
                    "tasks": [task.id for task in ready],
                    "status": wave_status,
                }
            )
        return results, waves, errors

    @staticmethod
    def _task_output(task_id: str) -> str:
        outputs = {
            "T2": "Static repository analysis recorded",
            "T3": "Architecture, API and data-flow design recorded",
            "T4": "Runnable reference implementation and API contract generated",
            "T5": "Unit/integration cases, validation strategy and scenarios generated",
            "T6": "Security and reliability risks reviewed",
            "T7": "Structured engineering summary generated",
        }
        return outputs[task_id]

    @staticmethod
    def _write_json(path: Path, value) -> None:
        path.write_text(json.dumps(value, indent=2), encoding="utf-8")

    @staticmethod
    def _generate_implementation(out: Path, architecture: dict) -> dict:
        implementation_dir = out / "implementation"
        implementation_dir.mkdir(parents=True, exist_ok=True)
        source = (Path(__file__).resolve().parent / "shortener.py").read_text(encoding="utf-8")
        implementation_path = implementation_dir / "shortener.py"
        implementation_path.write_text(source, encoding="utf-8")
        contract_path = out / "api_contract.yaml"
        contract_path.write_text(
            """openapi: 3.0.3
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
      summary: Redirect to original URL and record a click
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
""",
            encoding="utf-8",
        )
        return {
            "implementation": str(implementation_path),
            "api_contract": str(contract_path),
            "architecture_components": architecture.get("components", []),
        }

    @staticmethod
    def _generate_validation_artifacts(out: Path) -> dict:
        test_cases_path = out / "test_cases.json"
        test_cases = {
            "unit_tests": [
                {
                    "name": "validate_custom_short_code",
                    "input": {"custom_code": "bad code"},
                    "expected": "HTTP 422; invalid characters are rejected",
                },
                {
                    "name": "generate_unique_short_code",
                    "input": {"url": "https://example.com"},
                    "expected": "A unique short code is returned",
                },
                {
                    "name": "reject_duplicate_custom_code",
                    "input": {"custom_code": "abcd"},
                    "expected": "HTTP 409; the existing mapping is unchanged",
                },
            ],
            "integration_tests": [
                {
                    "name": "create_redirect_and_record_analytics",
                    "steps": [
                        "POST /api/v1/shorten",
                        "GET /{code} without following redirects",
                        "GET /api/v1/analytics/{code}",
                    ],
                    "expected": "201, then 307, then analytics includes the recorded click",
                },
                {
                    "name": "deactivate_short_url",
                    "steps": ["DELETE /api/v1/shorten/{code}", "GET /{code}"],
                    "expected": "204, then 404",
                },
            ],
        }
        Orchestrator._write_json(test_cases_path, test_cases)
        strategy_path = out / "test_strategy.md"
        strategy_path.write_text(
            """# Validation strategy

- Unit tests cover URL/code validation, unique-code allocation and duplicate custom-code conflicts.
- API integration tests cover create, redirect, click analytics and deactivation across the HTTP boundary.
- Negative cases cover invalid input, missing codes and duplicate codes.
- Run the repository suite with `pytest -q`; generated case descriptions are not a substitute for executing tests.
- Before production, add load, rate-limit, database failover, backup/restore and security tests.
- Human review is required before merge or deployment.
""",
            encoding="utf-8",
        )
        examples_path = out / "example_scenarios.json"
        Orchestrator._write_json(
            examples_path,
            {
                "greenfield": {
                    "input": "Build a scalable URL shortener service with APIs, persistence, and analytics.",
                    "output": {
                        "scenario": "greenfield",
                        "status": "awaiting_human_review",
                        "artifact_groups": [
                            "implementation",
                            "API contract",
                            "unit and integration test cases",
                            "architecture and risk review",
                        ],
                    },
                },
                "brownfield": {
                    "input": "Add click analytics to the existing URL shortener service.",
                    "scenario": "brownfield",
                    "repo_path": "<path-to-existing-repository>",
                    "illustrative_output_for_this_repository": {
                        "scenario": "brownfield",
                        "status": "awaiting_human_review",
                        "analysis": "Read-only static Python analysis",
                        "impacted_components": [
                            "app/shortener.py",
                            "app/db.py",
                            "tests/test_api.py",
                        ],
                        "data_flows": [
                            "GET /{code} -> db.lookup -> db.click",
                            "GET /api/v1/analytics/{code} -> db.stats",
                        ],
                        "approval_required": True,
                    },
                },
            },
        )
        return {
            "test_cases": str(test_cases_path),
            "test_strategy": str(strategy_path),
            "example_scenarios": str(examples_path),
        }

    def _generate_summary(
        self,
        out: Path,
        requirement: dict,
        architecture: dict,
        security: dict,
    ) -> dict:
        artifact_names = [
            "requirement.json",
            "codebase_analysis.json",
            "architecture.json",
            "security_review.json",
            "task_plan.json",
            "execution_trace.json",
            "implementation/shortener.py",
            "api_contract.yaml",
            "test_cases.json",
            "test_strategy.md",
            "example_scenarios.json",
            "engineering_summary.md",
        ]
        summary = self.docs.run(
            requirement["scenario"],
            requirement["normalized_requirement"],
            requirement["functional_requirements"],
            requirement["non_functional_requirements"],
            requirement["acceptance_criteria"],
            requirement["assumptions"],
            architecture,
            security,
            artifact_names,
        )
        summary_path = out / "engineering_summary.md"
        summary_path.write_text(summary, encoding="utf-8")
        return {"engineering_summary": str(summary_path)}
