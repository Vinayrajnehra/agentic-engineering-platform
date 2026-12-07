# Assignment compliance: Agentic Software Engineering System

## Overall assessment

**This repository is a runnable prototype that demonstrates several core assignment requirements, but it does not fully match the assignment's expectations for realistic, requirement-specific engineering work.** It is strongest as a reviewable URL-shortener demo with a dependency-aware workflow. Its "agents" are deterministic Python components, and several outputs are template-based; it is not a general autonomous coding agent and is not production-ready.

The assessment below distinguishes a working demonstration from a complete implementation. The assignment asks for a prototype, but also evaluates output quality, orchestration depth, validation, risk management, and the clarity of the approach.

## Requirement-by-requirement mapping

| Assignment requirement | What this repository demonstrates | Match |
|---|---|---|
| Transform a software requirement into a reviewable engineering outcome | For successful, unambiguous runs, `POST /workflows` writes requirement, architecture, codebase, security, plan, trace, implementation, API, test, example, and summary artifacts. The artifact set is fixed around the URL-shortener prototype. See [app/main.py](../app/main.py) and [app/orchestrator.py](../app/orchestrator.py). | **Partial** |
| Understand requirements and handle ambiguity | The requirement agent normalizes text, selects a scenario using keyword rules, and produces acceptance criteria. Ambiguous requests trigger clarification questions, and the API requires answers before implementation continues. Answers are saved, but their meaning does not currently change the derived requirements, plan, or generated output. See [app/agents.py](../app/agents.py) and [app/main.py](../app/main.py). | **Partial** |
| Decompose work into structured, actionable tasks with dependencies | The planner defines seven tasks and explicit dependencies. This is a fixed DAG, not a task plan generated from the particular requirement. See [PlannerAgent](../app/agents.py#L116). | **Partial** |
| Reason about an existing codebase (brownfield) | The codebase agent parses Python files with `ast`, inventories modules, imports, symbols, routes, and selected database calls, and ranks likely impacts by keyword overlap. It is read-only, Python-only static analysis; it does not establish runtime behavior, modify the repository, or generate a patch for it. See [CodebaseAgent](../app/agents.py#L177). | **Partial** |
| Orchestrate meaningful multi-step work, coordinate tasks, and recover from errors | The orchestrator runs ready tasks concurrently, enforces dependencies, records task states and execution waves, and records explicit recovery for supported analysis tasks. The workflow is a single-process, in-memory prototype with a fixed task graph; recovery is not available for every task. See [Orchestrator](../app/orchestrator.py#L21) and [task execution](../app/orchestrator.py#L321). | **Demonstrated for the fixed prototype; partial overall** |
| Generate production-quality code or code changes, API contracts, tests, and supporting documentation | The workflow copies the repository's existing URL-shortener module into its artifact folder and writes a fixed OpenAPI contract, fixed unit/integration test-case descriptions, scenarios, and an engineering summary. The repository itself contains a runnable FastAPI/SQLite URL shortener and executable API tests. Generated code is not tailored to arbitrary requirements or applied as a change to the supplied repository. See [implementation generation](../app/orchestrator.py#L434), [app/shortener.py](../app/shortener.py), and [tests/test_api.py](../tests/test_api.py). | **Partial** |
| Validate outputs, identify risks, and define verification steps | Workflow validation checks that expected artifacts are present, task dependencies are consistent, and the API contract contains expected paths. The runtime explicitly reports the repository test suite as `not_run`; it does not execute generated tests or generated code. The security agent emits a fixed risk checklist rather than analyzing the requirement or codebase. GitHub Actions runs `pytest -q` on pushes and pull requests to `main`. See [validation and risk generation](../app/orchestrator.py#L242), [SecurityAgent](../app/agents.py#L400), and [CI](../.github/workflows/ci.yml). | **Partial** |
| Demonstrate controlled autonomy with human oversight and approval | The fixed workflow runs its analysis tasks without step-by-step user direction, blocks implementation while clarification is pending, and requires a human decision before marking a completed run approved. Approval records a decision; it does not merge or deploy. See [workflow approval and clarification](../app/orchestrator.py#L35). | **Demonstrated for the prototype; partial overall** |
| Produce a structured final summary with plan, artifacts, risks, trade-offs, validation, assumptions, and limitations | The summary includes these sections and is persisted with the other artifacts. Its plan and content are template-driven and based on the prototype's predefined architecture. See [DocumentationAgent](../app/agents.py#L434). | **Demonstrated, with scope limits** |

## Mandatory URL-shortener use case

The repository includes a runnable URL-shortener API with:

- `POST /api/v1/shorten` to create a short URL.
- `GET /{code}` to look up a URL, record a click, and return a `307` redirect.
- `GET /api/v1/analytics/{code}` to return click analytics.
- `DELETE /api/v1/shorten/{code}` to deactivate a short URL.
- SQLite persistence and API tests for create, redirect, analytics, duplicate-code, and delete paths. Input validation is implemented, but the current tests do not cover every invalid-input case.

This demonstrates the mandatory use case for a local prototype. It does **not** establish production scalability: the implementation uses SQLite and records click events synchronously. The docs describe options such as managed storage, caching, and asynchronous analytics, but those are not implemented. See [app/shortener.py](../app/shortener.py), [app/db.py](../app/db.py), [architecture.md](architecture.md), and [risk_assessment.md](risk_assessment.md).

## Evaluation criteria snapshot

| Evaluation criterion | Assessment | Why |
|---|---|---|
| End-to-end workflow completeness | **Partial** | A complete fixed demonstration runs from input through artifact generation and human decision; it does not automate requirement-specific changes to an arbitrary repository. |
| System design and architecture | **Partial** | Architecture, API, data flows, and trade-offs are documented, but much of the design is fixed to the URL-shortener example. |
| Task decomposition and orchestration | **Partial** | Dependencies, parallel task execution, status reporting, and selected recovery paths are implemented; the plan is static rather than derived from each request. |
| Quality and realism of engineering outputs | **Partial** | The demo service is runnable and has API tests, but generated code and contracts are reused templates rather than requirement-specific patches. |
| Validation and risk management | **Partial** | Artifact checks, a risk checklist, a test strategy, local tests, and CI exist; workflow runs do not execute the generated code or tests. |
| Clarity and defensibility | **Demonstrated** | Setup, architecture, examples, risks, trade-offs, assumptions, and limitations are documented, including the prototype's boundaries. |

## Required deliverables

| Deliverable | Repository evidence | Match |
|---|---|---|
| Working prototype | FastAPI application, URL-shortener APIs, workflow APIs, and setup instructions in the [README](../README.md). | **Demonstrated** |
| Architecture overview | Component, data-flow, execution, and trade-off descriptions in [architecture.md](architecture.md). | **Demonstrated for the prototype** |
| Greenfield, brownfield, and ambiguous examples | [Greenfield](../examples/greenfield.md), [brownfield](../examples/brownfield.md), and [ambiguous](../examples/ambiguous.md) examples. They illustrate the flow; they are not full end-to-end generated transcripts. | **Partial** |
| Setup instructions | Local run, test, and Docker instructions in the [README](../README.md). | **Demonstrated** |
| Testing approach | Executable API/workflow tests in [tests/test_api.py](../tests/test_api.py) and a generated validation strategy. The workflow itself does not run the suite. | **Partial** |

Local verification during this assessment: `pytest -q` completed with **14 passed** and one Starlette/httpx deprecation warning. This validates the repository's current test suite; it does not mean generated tests are executed by a workflow run.

## What would be needed for a fuller match

1. Make requirement interpretation, clarification answers, and task decomposition affect the actual plan and outputs.
2. Generate requirement-specific code changes and API contracts instead of copying a fixed reference implementation.
3. Add guarded application of patches to a supplied repository, with human review and a clear rollback path.
4. Execute relevant tests in an isolated environment and report observed results separately from generated test descriptions.
5. Make architecture and risk analysis specific to the request and inspected codebase; clearly report unsupported languages and analysis limits.
6. Add durable workflow state and broader recovery behavior if workflows must survive process restarts or task failures.
7. For production-scale URL shortening, replace the demo's synchronous SQLite data path with appropriate scalable storage and asynchronous analytics, then add the necessary security, abuse, availability, and load controls.

These are gaps against the assignment's evaluation goals, not claims that a production deployment is required for the prototype.
