# Coding Agent Context Integrity Protocol (Optional)

When working in this repository with the `reval` MCP server enabled, follow these integrity practices so persistent beliefs, architecture assumptions, and decisions remain aligned with changing code and documentation:

1. **Retrieve verified context before architecture-sensitive tasks**
   Call `retrieve_context(query=..., policy="strict")` before modifying core storage, graph semantics, concurrency, security, or API contracts. Use `policy="advisory"` only when you explicitly need to inspect flagged claims alongside warnings.

2. **Inspect evidence rather than blindly trusting stored claims**
   Before acting on a retrieved claim, call `inspect_context(target_id=claim_id)` to verify supporting source revisions (`is_current_revision`), upstream dependencies (`upstream_dependencies`), authority level, and state transition history.

3. **Register consequential decisions and their dependencies**
   When making non-trivial engineering decisions or recording newly learned invariants, register structured claims with `remember_context(..., depends_on=[...])` using exact edge semantics (`requires`, `derived_from`, `constrained_by`, `supports`, or `references`), and link decisions with `record_decision(...)`.

4. **Report meaningful source changes**
   Whenever key specifications, guardrails, dependencies, or schemas change on disk, notify Reval immediately via `report_change(...)` (or `reval sync`) and inspect downstream impact with `analyze_impact(source_id=...)`.

5. **Avoid relying on blocked or disputed context**
   Always validate claim readiness with `check_context(target_id=...)`. If strict retrieval withholds a `stale`, `disputed`, or `revalidating` claim, do not bypass the gate silently or guess which side of a contradiction is true.

6. **Request revalidation or perform evidence-backed repair**
   Use `request_revalidation(...)` when evidence looks questionable, `repair_context(...)` once updated source evidence confirms the replacement statement, and `resolve_dispute(...)` with a non-empty rationale, actor, and corroborating source for conflicting claims.

7. **Preserve executed decision history and remediate when inputs drift**
   Never rewrite history to hide that an executed rollout relied on outdated assumptions. When a relied-upon claim drifts, keep the historical decision attribution intact and explicitly record remediation via `remediate_decision(...)` once the codebase or deployment has been updated and verified.
