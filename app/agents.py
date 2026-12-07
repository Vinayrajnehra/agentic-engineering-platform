from dataclasses import dataclass,asdict
from pathlib import Path

@dataclass
class Task:
    id:str
    title:str
    owner:str
    depends_on:list
    status:str="planned"
    output:str=""

class RequirementAgent:
    def run(self,text,requested):
        low=text.lower()
        if requested!="auto": scenario=requested
        elif any(x in low for x in ["existing repository","existing code","refactor","bug fix","brownfield"]): scenario="brownfield"
        elif any(x in low for x in ["faster","improve","ambiguous"]): scenario="ambiguous"
        else: scenario="greenfield"
        questions=[]
        if scenario=="ambiguous":
            questions=["Which measurable outcome should improve: p95 latency, throughput, error rate or cost?","What traffic volume and SLO are expected?","Which interfaces and compatibility constraints must remain unchanged?"]
        acceptance = [
            "Create a short URL with an HTTP 201 response",
            "Resolve an active code with an HTTP 307 redirect",
            "Return click analytics for an existing code",
            "Deactivate an existing code",
            "Reject invalid inputs and duplicate custom codes",
        ]
        return {
            "scenario": scenario,
            "normalized_requirement": text.strip(),
            "acceptance_criteria": acceptance,
            "assumptions": [
                "Local prototype uses SQLite; production should use managed PostgreSQL.",
                "Production authentication, abuse controls and retention policy are deployment-specific.",
                "Analytics events are best-effort in the prototype and strong delivery guarantees require a queue.",
            ],
            "clarification_questions": questions,
        }

class PlannerAgent:
    def run(self):
        return [
          Task("T1","Normalize requirements and acceptance criteria","requirement-agent",[]),
          Task("T2","Inspect repository and impacted components","codebase-agent",["T1"]),
          Task("T3","Design architecture and API contract","architecture-agent",["T1"]),
          Task("T4","Generate or update implementation","coding-agent",["T2","T3"]),
          Task("T5","Generate and execute tests","testing-agent",["T4"]),
          Task("T6","Review security and reliability risks","security-agent",["T3","T4"]),
          Task("T7","Generate engineering summary and documentation","documentation-agent",["T5","T6"])]

class ArchitectureAgent:
    def run(self):
        return {"components":["FastAPI","SQLite (local) / PostgreSQL (production)","Redis cache (production option)","Analytics event path"],
        "decisions":["Unique indexed short code","307 redirect for resolved short URL","Decouple analytics from redirect path at production scale"],
        "api_contract":{"POST /api/v1/shorten":"Create URL; 201, 409 duplicate, 422 invalid","GET /{code}":"307 redirect or 404","GET /api/v1/analytics/{code}":"Click count and recent events","DELETE /api/v1/shorten/{code}":"Deactivate URL"},
        "scaling":["Stateless API replicas","Managed relational database","Cache hot redirects","Asynchronous analytics worker"]}

class CodebaseAgent:
    def run(self,scenario,repo_path):
        if scenario!="brownfield": return {"inspection":"Greenfield: no existing repository supplied."}
        if not repo_path: return {"inspection":"Brownfield selected without repo_path; no repository inspection claimed."}
        p=Path(repo_path)
        if not p.is_dir(): return {"inspection":f"Repository path not accessible: {repo_path}"}
        sample=[str(x.relative_to(p)) for x in p.rglob("*") if x.is_file()][:200]
        return {"inspection":"File inventory completed; semantic code analysis is not implemented.","files_sample":sample}

class SecurityAgent:
    def run(self):
        return {"risks":[
        {"risk":"Abusive or malicious destination URLs","mitigation":"Scheme validation, rate limits, abuse detection and domain policy"},
        {"risk":"Short-code enumeration","mitigation":"Rate limit and monitor unusual access"},
        {"risk":"Analytics privacy","mitigation":"Minimize metadata and define retention/access controls"},
        {"risk":"Secret leakage","mitigation":"Environment variables and repository secret scanning"}],
        "guardrails":["No production deployment by agents","Human review before merge or deployment","Generated code remains untrusted until reviewed and tested"]}

class DocumentationAgent:
    def run(self,scenario):
        return f"Engineering summary for {scenario}: review assumptions, generated artifacts, risks and validation before approval."
