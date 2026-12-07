import ast
import os
import re
from dataclasses import dataclass
from pathlib import Path


@dataclass
class Task:
    id: str
    title: str
    owner: str
    depends_on: list[str]
    status: str = "planned"
    output: str = ""


class RequirementAgent:
    def run(
        self,
        text: str,
        requested: str,
        clarification_answers: dict[str, str] | None = None,
    ) -> dict:
        normalized = " ".join(text.split())
        low = normalized.lower()
        if requested != "auto":
            scenario = requested
        elif any(
            term in low
            for term in (
                "existing repository",
                "existing code",
                "existing system",
                "refactor",
                "bug fix",
                "brownfield",
            )
        ):
            scenario = "brownfield"
        elif any(term in low for term in ("faster", "improve", "ambiguous")):
            scenario = "ambiguous"
        else:
            scenario = "greenfield"

        answers = clarification_answers or {}
        questions = []
        if scenario == "ambiguous" and not answers:
            questions = [
                "Which measurable outcome should improve: p95 latency, throughput, error rate or cost?",
                "What traffic volume and service-level objective are expected?",
                "Which interfaces and compatibility constraints must remain unchanged?",
            ]

        is_shortener = any(term in low for term in ("short url", "url shortener", "shorten"))
        acceptance = (
            [
                "Create a short URL with an HTTP 201 response",
                "Resolve an active code with an HTTP 307 redirect",
                "Return click analytics for an existing code",
                "Deactivate an existing code",
                "Reject invalid inputs and duplicate custom codes",
            ]
            if is_shortener
            else [
                "Implement the capability requested in the normalized requirement",
                "Expose and document the required interfaces",
                "Validate success, failure and boundary cases with tests",
            ]
        )
        functional_requirements = []
        if is_shortener:
            functional_requirements.extend(
                [
                    "Create and resolve unique short codes",
                    "Record and query click analytics",
                    "Deactivate short codes",
                ]
            )
        if any(term in low for term in ("api", "endpoint", "http")):
            functional_requirements.append("Expose the requested capability through documented HTTP APIs")
        if any(term in low for term in ("persist", "database", "storage")):
            functional_requirements.append("Persist service data across process restarts")

        non_functional_requirements = []
        if any(term in low for term in ("scalable", "scale", "high traffic")):
            non_functional_requirements.append(
                "Keep request handling stateless so API instances can scale horizontally"
            )
        if any(term in low for term in ("analytics", "click")):
            non_functional_requirements.append(
                "Keep analytics collection from adding unnecessary latency to the redirect path"
            )

        return {
            "scenario": scenario,
            "normalized_requirement": normalized,
            "identified_intent": (
                "Build a URL-shortening service"
                if is_shortener
                else normalized
            ),
            "functional_requirements": functional_requirements,
            "non_functional_requirements": non_functional_requirements,
            "acceptance_criteria": acceptance,
            "assumptions": [
                "Local prototype uses SQLite; production should use managed PostgreSQL.",
                "Production authentication, abuse controls and retention policy are deployment-specific.",
                "Analytics events are best-effort in the prototype; strong delivery guarantees require a queue.",
            ],
            "clarification_questions": questions,
            "clarification_answers": answers,
        }


class PlannerAgent:
    def run(self) -> list[Task]:
        return [
            Task("T1", "Normalize requirements and acceptance criteria", "requirement-agent", []),
            Task("T2", "Inspect repository and impacted components", "codebase-agent", ["T1"]),
            Task("T3", "Design architecture and API contract", "architecture-agent", ["T1"]),
            Task("T4", "Generate or update implementation", "coding-agent", ["T2", "T3"]),
            Task("T5", "Generate and validate tests", "testing-agent", ["T4"]),
            Task("T6", "Review security and reliability risks", "security-agent", ["T3"]),
            Task("T7", "Generate engineering summary and documentation", "documentation-agent", ["T5", "T6"]),
        ]


class ArchitectureAgent:
    def run(self) -> dict:
        return {
            "components": [
                "FastAPI service",
                "SQLite for the local prototype; PostgreSQL for production",
                "Redis cache as an optional production component",
                "Analytics event path",
                "Human approval gate",
            ],
            "execution_model": [
                "Normalize the request before scheduling dependent tasks.",
                "Inspect the repository and design the API independently in parallel.",
                "Generate the implementation only after both analyses complete.",
                "Validate tests and review risks before producing the final summary.",
                "Require a human decision before merge or deployment.",
            ],
            "data_flows": [
                "POST /api/v1/shorten persists a unique code and destination URL.",
                "GET /{code} looks up an active URL, records a click and returns a 307 redirect.",
                "GET /api/v1/analytics/{code} reads URL and recent-click data.",
                "DELETE /api/v1/shorten/{code} deactivates the URL.",
            ],
            "decisions": [
                "Use unique indexed short codes and return HTTP 409 for custom-code conflicts.",
                "Use HTTP 307 to preserve the request method during temporary redirects.",
                "Separate analytics collection from the redirect path when scaling beyond the prototype.",
            ],
            "api_contract": {
                "POST /api/v1/shorten": "Create URL; 201, 409 duplicate, 422 invalid",
                "GET /{code}": "307 redirect or 404",
                "GET /api/v1/analytics/{code}": "Click count and recent events",
                "DELETE /api/v1/shorten/{code}": "Deactivate URL",
            },
            "trade_offs": [
                "SQLite keeps the prototype easy to run but is not a horizontally scalable write store.",
                "Synchronous click recording is simple and observable but can add redirect latency.",
                "A cache and asynchronous analytics queue improve throughput at the cost of operational complexity.",
            ],
            "scaling": [
                "Run stateless API replicas.",
                "Use a managed relational database with indexed short codes.",
                "Cache hot redirects.",
                "Process analytics asynchronously at production scale.",
            ],
        }


class CodebaseAgent:
    ignored_directories = {
        ".git",
        ".venv",
        "venv",
        "__pycache__",
        ".pytest_cache",
        "node_modules",
        "generated",
        "data",
    }
    max_files = 200
    max_file_bytes = 1_000_000

    def run(self, scenario: str, repo_path: str | None, requirement: str = "") -> dict:
        if scenario != "brownfield":
            return {"inspection": "Greenfield: no existing repository supplied.", "files_sample": []}
        if not repo_path:
            return {
                "inspection": "Brownfield selected without repo_path; no repository inspection claimed.",
                "files_sample": [],
                "impacted_components": [],
                "api_routes": [],
                "data_flows": [],
                "analysis_warnings": [],
            }

        root = Path(repo_path).expanduser()
        if not root.is_dir():
            return {
                "inspection": f"Repository path is not accessible: {repo_path}",
                "files_sample": [],
                "impacted_components": [],
                "api_routes": [],
                "data_flows": [],
                "analysis_warnings": [f"Not a readable directory: {repo_path}"],
            }
        root = root.resolve()

        records = []
        warnings = []
        truncated = False
        scanned = 0

        def record_walk_error(error: OSError) -> None:
            warnings.append(f"Could not inspect directory {error.filename}: {type(error).__name__}")

        for directory, subdirectories, filenames in os.walk(
            root,
            followlinks=False,
            onerror=record_walk_error,
        ):
            current = Path(directory)
            subdirectories[:] = sorted(
                name
                for name in subdirectories
                if name not in self.ignored_directories and not (current / name).is_symlink()
            )
            for filename in sorted(filenames):
                path = current / filename
                if path.suffix.lower() != ".py" or path.is_symlink():
                    continue
                if scanned >= self.max_files:
                    truncated = True
                    break
                scanned += 1
                try:
                    if path.stat().st_size > self.max_file_bytes:
                        warnings.append(f"Skipped oversized source file: {path.relative_to(root)}")
                        continue
                    source = path.read_text(encoding="utf-8")
                    tree = ast.parse(source, filename=str(path))
                except (OSError, UnicodeError, SyntaxError) as exc:
                    warnings.append(
                        f"Could not analyze {path.relative_to(root)}: {type(exc).__name__}"
                    )
                    continue
                records.append(self._describe_file(root, path, tree))
            if truncated:
                break

        if truncated:
            warnings.append(f"Analysis stopped after {self.max_files} Python files.")
        search_terms = self._search_terms(requirement)
        impacted = []
        for record in records:
            searchable = " ".join(
                [
                    record["path"],
                    record["module"],
                    " ".join(record["symbols"]),
                    " ".join(record["imports"]),
                    " ".join(route["path"] for route in record["api_routes"]),
                ]
            ).lower()
            score = sum(1 for term in search_terms if term in searchable)
            if score:
                impacted.append((score, record))
        impacted.sort(key=lambda item: (-item[0], item[1]["path"]))

        all_routes = [
            {"module": record["module"], **route}
            for record in records
            for route in record["api_routes"]
        ]
        return {
            "inspection": "Read-only static Python analysis completed; repository code was parsed, never executed.",
            "files_sample": [record["path"] for record in records[:100]],
            "modules": records[:50],
            "impacted_components": [
                {
                    "path": record["path"],
                    "module": record["module"],
                    "symbols": record["symbols"],
                    "api_routes": record["api_routes"],
                    "imports": record["imports"],
                }
                for _, record in impacted[:20]
            ],
            "api_routes": all_routes,
            "data_flows": [
                {
                    "module": record["module"],
                    "function": route["function"],
                    "method": route["method"],
                    "path": route["path"],
                    "data_access_calls": route["data_access_calls"],
                }
                for record in records
                for route in record["api_routes"]
            ],
            "analysis_warnings": warnings,
        }

    @staticmethod
    def _search_terms(requirement: str) -> set[str]:
        terms = set(re.findall(r"[a-z0-9]+", requirement.lower()))
        if terms.intersection({"url", "short", "shorten", "redirect"}):
            terms.update({"url", "short", "shorten", "redirect", "code"})
        if terms.intersection({"analytics", "click", "report"}):
            terms.update({"analytics", "click", "stats", "event"})
        if terms.intersection({"persist", "persistence", "database", "storage"}):
            terms.update({"db", "database", "sqlite", "sql", "connect"})
        if terms.intersection({"api", "endpoint", "http"}):
            terms.update({"api", "route", "endpoint", "http"})
        return terms

    @classmethod
    def _describe_file(cls, root: Path, path: Path, tree: ast.Module) -> dict:
        relative = path.relative_to(root)
        module_parts = list(relative.with_suffix("").parts)
        if module_parts[-1] == "__init__":
            module_parts.pop()
        module = ".".join(module_parts)
        imports = set()
        symbols = []
        routes = []

        for node in tree.body:
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                symbols.append(node.name)
                route = cls._route_for_function(node)
                if route:
                    routes.append(route)
            elif isinstance(node, ast.ClassDef):
                symbols.append(node.name)
            elif isinstance(node, ast.Import):
                imports.update(alias.name for alias in node.names)
            elif isinstance(node, ast.ImportFrom):
                base = node.module or ""
                imports.update(
                    f"{base}.{alias.name}".strip(".")
                    for alias in node.names
                    if alias.name != "*"
                )

        return {
            "path": str(relative),
            "module": module,
            "imports": sorted(imports),
            "symbols": sorted(set(symbols)),
            "api_routes": routes,
        }

    @classmethod
    def _route_for_function(cls, function: ast.FunctionDef | ast.AsyncFunctionDef) -> dict | None:
        methods = {"get", "post", "put", "patch", "delete", "options", "head"}
        for decorator in function.decorator_list:
            if not isinstance(decorator, ast.Call) or not isinstance(decorator.func, ast.Attribute):
                continue
            method = decorator.func.attr.lower()
            if method not in methods or not decorator.args:
                continue
            route_path = decorator.args[0]
            if not isinstance(route_path, ast.Constant) or not isinstance(route_path.value, str):
                continue
            calls = {
                cls._call_name(node.func)
                for node in ast.walk(function)
                if isinstance(node, ast.Call)
            }
            data_access_calls = sorted(
                call
                for call in calls
                if call.startswith("db.") or call.endswith((".execute", ".commit"))
            )
            return {
                "function": function.name,
                "method": method.upper(),
                "path": route_path.value,
                "data_access_calls": data_access_calls,
            }
        return None

    @staticmethod
    def _call_name(node: ast.expr) -> str:
        if isinstance(node, ast.Name):
            return node.id
        if isinstance(node, ast.Attribute):
            return f"{CodebaseAgent._call_name(node.value)}.{node.attr}"
        return ""


class SecurityAgent:
    def run(self) -> dict:
        return {
            "risks": [
                {
                    "risk": "Abusive or malicious destination URLs",
                    "mitigation": "Scheme validation, rate limits, abuse detection and domain policy",
                },
                {
                    "risk": "Short-code enumeration",
                    "mitigation": "Rate limit and monitor unusual access",
                },
                {
                    "risk": "Analytics privacy",
                    "mitigation": "Minimize metadata and define retention/access controls",
                },
                {
                    "risk": "Secret leakage",
                    "mitigation": "Environment variables and repository secret scanning",
                },
                {
                    "risk": "Untrusted repository code",
                    "mitigation": "Use static parsing only; do not execute analyzed code",
                },
            ],
            "guardrails": [
                "No production deployment by agents",
                "Human review before merge or deployment",
                "Generated code remains untrusted until reviewed and tested",
                "Repository analysis is read-only and does not execute source files",
            ],
        }


class DocumentationAgent:
    def run(
        self,
        scenario: str,
        requirement: str,
        functional_requirements: list[str],
        non_functional_requirements: list[str],
        acceptance_criteria: list[str],
        assumptions: list[str],
        architecture: dict,
        security: dict,
        artifact_names: list[str],
    ) -> str:
        return f"""# Engineering Summary

## Problem and scenario
- Requirement: {requirement}
- Scenario: {scenario}

## Requirements breakdown
### Functional
{self._bullets(functional_requirements)}

### Non-functional
{self._bullets(non_functional_requirements)}

## Implementation plan and rationale
1. Normalize the request, record acceptance criteria and surface unresolved questions.
2. Inspect relevant source modules and API/data flows without executing repository code.
3. Design the API, persistence and scaling boundaries before implementation.
4. Generate the URL-shortener reference implementation, contract and test cases.
5. Review risks and require human approval before merge or deployment.

## Acceptance criteria
{self._bullets(acceptance_criteria)}

## Architecture overview
### Components
{self._bullets(architecture.get("components", []))}

### Request data flows
{self._bullets(architecture.get("data_flows", []))}

### Execution model and control flow
{self._bullets(architecture.get("execution_model", []))}

### Key decisions and trade-offs
{self._bullets(architecture.get("decisions", []) + architecture.get("trade_offs", []))}

## Generated artifacts
{self._bullets(artifact_names)}

## Risks and controls
{self._bullets([f"{risk['risk']}: {risk['mitigation']}" for risk in security.get("risks", [])])}
{self._bullets(security.get("guardrails", []))}

## Validation strategy
- Run the repository unit and API integration tests with `pytest -q`.
- Validate create, redirect, analytics, deactivation, invalid input and duplicate-code cases.
- Run operational load, failover, backup/restore and security checks before production.
- Human review is required before merge or deployment.

## Assumptions and limitations
{self._bullets(assumptions)}
- Agents are deterministic; this prototype does not use an LLM or autonomously patch arbitrary repositories.
- Brownfield analysis is read-only static Python analysis, not runtime behavior verification.
- SQLite is suitable for the local demo; production scaling requires managed infrastructure.
"""

    @staticmethod
    def _bullets(items: list[str]) -> str:
        return "\n".join(f"- {item}" for item in items) if items else "- None"
