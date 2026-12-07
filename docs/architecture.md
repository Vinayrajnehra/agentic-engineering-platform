# Architecture
FastAPI exposes the URL shortener and workflow API. RequirementAgent normalizes intent; PlannerAgent defines a dependency graph; ArchitectureAgent, CodebaseAgent and SecurityAgent run concurrently; DocumentationAgent writes a summary. Workflow artifacts are persisted under generated/<workflow_id>/.
The URL shortener uses SQLite for local persistence. Production evolution: PostgreSQL, Redis, asynchronous analytics, durable workflow checkpoints, LLM-backed structured outputs, isolated code sandboxes, GitHub PR integration and OpenTelemetry telemetry.
