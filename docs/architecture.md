# Architecture

FastAPI exposes the URL-shortener and engineering-workflow APIs. Workflow state is held in memory; generated artifacts are persisted under `generated/<workflow_id>/`.

## Components and control flow

1. `RequirementAgent` normalizes the request, records functional and non-functional requirements, acceptance criteria, assumptions and clarification questions.
2. `PlannerAgent` defines a dependency graph. Requirement understanding runs first; repository analysis and architecture design then run concurrently.
3. Implementation generation waits for both analyses. Test-case generation and security review run as independent tasks after implementation/design dependencies are satisfied.
4. `DocumentationAgent` combines the completed outputs into the engineering summary. Each execution wave and recoverable error is written to `execution_trace.json`.
5. Ambiguous workflows pause before implementation. The clarification endpoint records answers and resumes the same workflow. Successful runs require a human approval decision before any future merge or deployment step.

The brownfield analyzer uses Python's AST to report modules, symbols, HTTP routes, imports and database calls. It does not import, execute or modify the inspected repository.

## URL-shortener data flow

- `POST /api/v1/shorten` validates and persists a URL and unique short code.
- `GET /{code}` looks up an active mapping, records a click and returns a 307 redirect.
- `GET /api/v1/analytics/{code}` reads URL and recent-click data.
- `DELETE /api/v1/shorten/{code}` deactivates the mapping.

SQLite provides local persistence. The generated API contract, test cases, example scenarios and risk review are review artifacts; artifact validation does not execute generated code or the repository test suite.

## Production evolution

Use PostgreSQL, a cache for hot redirects, asynchronous analytics, durable workflow checkpoints, LLM-backed structured outputs, isolated code sandboxes, GitHub pull-request integration and telemetry before production use.
