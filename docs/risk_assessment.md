# Risks and controls

- **Ambiguous requirements:** pause implementation, ask targeted questions, validate that every question has an answer, and resume the same workflow.
- **Incorrect brownfield impact analysis:** use read-only AST parsing, report parse/read warnings, and require human review; static analysis cannot prove runtime behavior.
- **Agent or tool failure:** record the failed task and error; supported analysis steps may recover with explicit limitations, and validation remains visible in the execution trace.
- **Unsafe code execution:** repository source is never executed, generated code is not run by the workflow, and human review is required before merge or deployment.
- **Malicious destination URLs:** validate schemes, then add rate limits, abuse detection and domain policy before production.
- **Analytics privacy:** minimize collected metadata and define retention and access controls.
- **Secret leakage:** use environment variables and repository secret scanning.
- **Availability and scale:** SQLite and synchronous click recording are demo choices; use managed persistence, caching and asynchronous analytics for production.

The prototype has deterministic agents, in-memory workflow state, static Python-only brownfield analysis, and no arbitrary repository patching, generated-code execution, automatic test execution, merge or deployment. Authentication and production hardening are not included.
