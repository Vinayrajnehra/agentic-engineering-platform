# Agentic Engineering Platform

A runnable prototype that transforms a software requirement into reviewable engineering outputs. It demonstrates requirement understanding, dependency-aware task execution, parallel analysis, brownfield codebase reasoning, artifact generation, validation and a human approval gate.

## Assignment fit
This repository implements a working prototype for the interview assignment, including the mandatory URL-shortener use case. It is a **partial match, not a fully autonomous or production-ready engineering system**: planning and several outputs are deterministic templates, brownfield analysis is read-only and Python-only, and the workflow does not execute generated code or tests. See [docs/assignment_compliance.md](docs/assignment_compliance.md) for a criterion-by-criterion assessment, code evidence, and remaining gaps.

## Stack
Python 3.11+, FastAPI, SQLite, Pydantic, pytest, Docker and GitHub Actions. Agents are deterministic, so the demo runs without an API key.

## Run locally
```bash
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\\Scripts\\activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```
Open http://127.0.0.1:8000/docs.

## Test
```bash
pytest -q
```

## URL shortener
```bash
curl -X POST http://127.0.0.1:8000/api/v1/shorten -H 'Content-Type: application/json' -d '{"url":"https://example.com"}'
curl -i http://127.0.0.1:8000/<short_code>
curl http://127.0.0.1:8000/api/v1/analytics/<short_code>
```

## Agent workflow
```bash
curl -X POST http://127.0.0.1:8000/workflows -H 'Content-Type: application/json' -d '{"requirement":"Build a scalable URL shortener service with APIs, persistence and analytics","scenario":"greenfield"}'
curl -X POST http://127.0.0.1:8000/workflows/<workflow_id>/approval -H 'Content-Type: application/json' -d '{"decision":"approve","reviewer":"Engineering Lead","comments":"Approved"}'
```
Tasks execute as a dependency graph: repository inspection and architecture design run in parallel, implementation follows both, and tests and risk review run before the final summary. The execution trace records each wave and any recovery.

Artifacts are written to `generated/<workflow_id>/`. Each completed run includes requirement analysis, architecture and data flows, repository analysis, a runnable URL-shortener implementation, an OpenAPI contract, unit/integration test cases, example scenarios, a validation strategy and an engineering summary.

For brownfield analysis, supply the repository path:
```bash
curl -X POST http://127.0.0.1:8000/workflows -H 'Content-Type: application/json' -d '{"requirement":"Add click analytics to the existing URL shortener service","scenario":"brownfield","repo_path":"C:/path/to/repository"}'
```
The analyzer parses Python source without executing it and reports impacted modules, API routes, and database calls. For this repository, a representative flow is `GET /{code}` → `db.lookup` → `db.click`, while the analytics API calls `db.stats`.

Use `scenario=ambiguous` to pause implementation and receive clarification questions. Submit one non-empty answer per question to resume the same workflow:
```bash
curl -X POST http://127.0.0.1:8000/workflows/<workflow_id>/clarifications -H 'Content-Type: application/json' -d '{"answers":{"<question 1>":"<answer>","<question 2>":"<answer>","<question 3>":"<answer>"}}'
```
Approval is only available after successful generation and validation. Approval records a human decision; it does not merge or deploy changes.

## Docker
```bash
docker build -t agentic-engineering-platform .
docker run --rm -p 8000:8000 agentic-engineering-platform
```

## Public GitHub submission
Create a public repository, inspect the files for secrets, then:
```bash
git init
git add .
git commit -m "Initial agentic engineering platform prototype"
git branch -M main
git remote add origin https://github.com/<YOUR_USERNAME>/agentic-engineering-platform.git
git push -u origin main
```
Do not commit credentials or confidential data.

## Scope and limitations
This is a runnable, review-oriented prototype, not an unrestricted autonomous coding agent. Agents use deterministic logic rather than an LLM. Brownfield analysis is read-only static analysis of Python files; it does not execute repository code or patch arbitrary repositories. The workflow does not execute generated code, run the test suite automatically, merge changes or deploy. Workflow state is in memory; generated artifacts are persisted on disk. SQLite is for local demonstration, not production-scale writes. Review [docs/architecture.md](docs/architecture.md) and [docs/risk_assessment.md](docs/risk_assessment.md) before presenting or extending the prototype.
