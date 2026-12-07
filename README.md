# Agentic Engineering Platform — Python prototype

A runnable prototype that turns a software requirement into reviewable engineering artifacts. It demonstrates requirement understanding, task decomposition, concurrent agent analysis, artifact generation, validation guidance and human approval.

## Stack
Python 3.11+, FastAPI, SQLite, Pydantic, pytest, Docker and GitHub Actions. Agents are deterministic so the demo runs without an API key; the architecture is ready for an LLM-backed agent implementation.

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
Artifacts are written to generated/<workflow_id>/. Use scenario=ambiguous to see clarification questions. For brownfield, provide repo_path.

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

## Honest scope
This is a complete runnable prototype, not a production autonomous coding agent. The agents use deterministic logic rather than an LLM; brownfield analysis inventories files but does not perform semantic reasoning or patch arbitrary repositories; the workflow does not execute generated code or deploy. Review docs/architecture.md and docs/risk_assessment.md before presenting it.
