from contextlib import asynccontextmanager
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field
from app import db
from app.shortener import router
from app.orchestrator import Orchestrator

@asynccontextmanager
async def lifespan(app: FastAPI):
    db.init_db()
    yield


app = FastAPI(title="Agentic Engineering Platform", version="1.0.0", lifespan=lifespan)
orchestrator = Orchestrator()


class WorkflowInput(BaseModel):
    requirement: str = Field(min_length=10, max_length=5000)
    scenario: str = "auto"
    repo_path: str | None = None


class ApprovalInput(BaseModel):
    decision: str = Field(pattern="^(approve|changes_requested|reject)$")
    reviewer: str = Field(min_length=2, max_length=100)
    comments: str = Field(default="", max_length=2000)


class ClarificationInput(BaseModel):
    answers: dict[str, str]


@app.get("/health")
def health():
    return {"status": "healthy"}


@app.post("/workflows")
def create_workflow(body: WorkflowInput):
    if body.scenario not in {"auto", "greenfield", "brownfield", "ambiguous"}:
        raise HTTPException(422, "scenario must be auto, greenfield, brownfield or ambiguous")
    return orchestrator.run(body.requirement, body.scenario, body.repo_path)


@app.get("/workflows/{workflow_id}")
def get_workflow(workflow_id: str):
    workflow = orchestrator.get(workflow_id)
    if not workflow:
        raise HTTPException(404, "Workflow not found")
    return workflow


@app.post("/workflows/{workflow_id}/approval")
def approve_workflow(workflow_id: str, body: ApprovalInput):
    return orchestrator.approve(workflow_id, body.decision, body.reviewer, body.comments)


@app.post("/workflows/{workflow_id}/clarifications")
def clarify_workflow(workflow_id: str, body: ClarificationInput):
    return orchestrator.clarify(workflow_id, body.answers)


app.include_router(router)
