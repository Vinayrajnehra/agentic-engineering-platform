# Risks and controls
- Hallucinated requirements: ask clarifying questions and record assumptions.
- Unsafe code: static analysis, tests, review and human approval.
- Secret leakage: environment variables and secret scanning.
- Malicious URL abuse: scheme validation, rate limiting and abuse monitoring.
- Analytics privacy: minimize metadata and define retention.
- Agent/tool failure: persist workflow artifacts.
Limitations: deterministic agents (no LLM by default); brownfield file inventory only; no arbitrary code execution or patching; SQLite is local-demo storage; authentication and production hardening are not included.
