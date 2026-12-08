export interface LifecycleStageSpec {
  id: string;
  step: string;
  verb: string;
  title: string;
  summary: string;
  guarantee: string;
  surface: string;
  artifactTitle: string;
  artifactCode: string;
}

export interface StudioShot {
  id: string;
  label: string;
  src: string;
  title: string;
  caption: string;
  highlights: string[];
}

export interface QuickstartTabSpec {
  id: string;
  label: string;
  filename: string;
  note: string;
  code: string;
}

export interface AssuranceCategory {
  category: string;
  target: string;
  meaning: string;
}

export interface FaqEntry {
  id: string;
  question: string;
  answer: string;
}

export const NAV_LINKS = [
  { href: "#lifecycle", label: "Product" },
  { href: "#architecture", label: "How it works" },
  { href: "#benchmarks", label: "Benchmarks" },
  { href: "#quickstart", label: "Documentation" },
] as const;

export const LIFECYCLE_CAPABILITIES: LifecycleStageSpec[] = [
  {
    id: "discover",
    step: "01",
    verb: "Discover",
    title: "Acquire candidate context safely",
    summary:
      "Deterministically parse Markdown headings, tables, KV bullets, normative statements, YAML, JSON, TOML, frontmatter, and stored revisions into reviewable ContextCandidate records.",
    guarantee:
      "Staged candidates never enter verified retrieval without actor-attributed acceptance and active source-hash verification. Optional AI extraction uses defense-in-depth safeguards (explicit opt-in, randomized delimiters, quote grounding, confidence <= 0.65) that reduce unsupported proposals without guaranteeing semantic correctness or immunity to adversarial text.",
    surface: "reval discover · /api/discover · Studio Discover",
    artifactTitle: "Staged Candidate (never auto-promoted)",
    artifactCode: `{
  "candidate_id": "cand_7f513407ad71",
  "source_id": "auth-spec",
  "extraction_method": "deterministic_markdown",
  "proposed_confidence": 0.55,
  "requires_human_review": true,
  "status": "pending",
  "evidence_excerpt": "Gateway signs JWTs using RS256 JWKS"
}`,
  },
  {
    id: "connect",
    step: "02",
    verb: "Connect",
    title: "Bind claims to evidence and typed relationships",
    summary:
      "Anchor every Claim to immutable SourceRevision records and link downstream assumptions, plans, and executed decisions with typed DEPENDS_ON and USED_CONTEXT relationships.",
    guarantee:
      "Distinguishes mandatory validity edges (requires, derived_from, constrained_by), alternative evidence (supports), and non-propagating informational links (references).",
    surface: "rv.remember(...) · rv.record_decision(...)",
    artifactTitle: "Relate Graph Topology Schema",
    artifactCode: `(c:Claim)-[:VERIFIED_AGAINST {section_hint: "Signing"}]->(rev:SourceRevision)
(mw:Claim)-[:DEPENDS_ON {semantics: "requires"}]->(c)
(docs:Claim)-[:DEPENDS_ON {semantics: "references"}]->(c)  // non-propagating
(dec:Decision {execution_status: "executed"})-[:USED_CONTEXT {
  recorded_status: "verified", recorded_revision: 1, historical: false
}]->(mw)`,
  },
  {
    id: "monitor",
    step: "03",
    verb: "Monitor",
    title: "Detect meaningful revisions locally",
    summary:
      "Sentinel monitors directories locally using debounced saves, symlink containment, .revalignore rules, secret-path exclusions (.env*, *.key, *.pem), and section hashing—reducing risk without claiming guarantees against secrets inside ordinary text files.",
    guarantee:
      "Section-level Markdown and YAML diffing keeps claims grounded in unchanged sections verified instead of invalidating an entire file.",
    surface: "reval watch · reval sync · SentinelWatcher",
    artifactTitle: "Sentinel Section Diff Output",
    artifactCode: `{
  "source_id": "auth-spec",
  "previous_revision_id": "rev_auth-spec_v1",
  "revision_id": "rev_auth-spec_v2",
  "analysis_mode": "granular_section",
  "modified_sections": ["Signing"],
  "preserved_sections": ["Onboarding", "Rate Limits"]
}`,
  },
  {
    id: "verify",
    step: "04",
    verb: "Verify",
    title: "Enforce separated lifecycle & quality dimensions",
    summary:
      "Track 8 explicit lifecycle states (unverified, verified, stale, disputed, revalidating, invalid, superseded, archived) without collapsing freshness, confidence, authority, and relevance into one score.",
    guarantee:
      "Incompatible assertions sharing subject, predicate, and environment trigger CONTRADICTED_BY disputes rather than silently overwriting earlier truth.",
    surface: "rv.check_context(...) · rv.resolve_dispute(...)",
    artifactTitle: "Dispute Quarantine & Resolution Gate",
    artifactCode: `status: "disputed"  // requires evidence-backed resolve_dispute
freshness_state: "unknown"
confidence: 0.40
authority: "authoritative"
conflicts: ["ctx_timeout_policy (15m)" <-> "ctx_timeout_gateway (60m)"]`,
  },
  {
    id: "invalidate",
    step: "05",
    verb: "Invalidate",
    title: "Trace downstream consequences with cycle safety",
    summary:
      "Traverse outbound propagating dependencies via cycle-safe BFS in Relate while checking backup verified supports before invalidating supports chains and sparing references citations.",
    guarantee:
      "Appends immutable StateTransition and InvalidationEvent audit nodes without deleting prior revisions or silently mutating historical claims.",
    surface: "reval impact · analyze_impact · Studio Graph",
    artifactTitle: "Blast Radius Traversal Path",
    artifactCode: `Source modified: auth-spec -> rev_auth-spec_v2
  ├── Directly stale:    ctx_auth_signing [Signing section changed]
  ├── Cascaded (requires): ctx_token_validation -> dec_gateway_jwt [remediation_required]
  ├── Preserved section:   ctx_rate_limits [verified]
  └── Preserved reference: ctx_onboarding_ref [verified · non-propagating]`,
  },
  {
    id: "assure",
    step: "06",
    verb: "Assure",
    title: "Expose eight structural diagnostic categories",
    summary:
      "Run deterministic diagnostics across eight categories to flag unanchored sources, orphaned claims, missing revisions, unresolved disputes, and pending candidates.",
    guarantee:
      "Explicit completeness warning clarifies that structural graph diagnostics do not guarantee discovery of unmodeled real-world dependencies.",
    surface: "reval assurance · GET /api/assurance · MCP coverage_assurance",
    artifactTitle: "Assurance Gap Sample",
    artifactCode: `{
  "category": "orphaned_context",
  "severity": "low",
  "target_id": "inc_unmodeled",
  "explanation": "Claim has no DEPENDS_ON edges and no active USED_CONTEXT decision links.",
  "suggested_action": "Connect upstream dependencies or archive if unused."
}`,
  },
  {
    id: "repair",
    step: "07",
    verb: "Repair",
    title: "Preview diffs and remediate executed decisions",
    summary:
      "Inspect unified source diffs, deterministic candidate replacements, spared citations, and downstream affected decisions via propose_repair before creating superseding Claim revisions.",
    guarantee:
      "Superseding stale claims recovers pending/proposed decisions automatically while executed decisions keep historical provenance and stay remediation_required until explicit remediate_decision().",
    surface: "reval repair --preview · reval remediate · Studio Repairs",
    artifactTitle: "Immutable SUPERSEDES + Executed Remediation",
    artifactCode: `(ctx_auth_v2)-[:SUPERSEDES]->(ctx_auth_v1 {status: "superseded"})
// Executed decision remains flagged after claim repair:
dec_gateway_jwt.integrity_status == "remediation_required"
// Cleared only on explicit operator remediation:
remediate_decision("dec_gateway_jwt", actor="sec-eng", action_taken="Rotated JWKS keys")`,
  },
  {
    id: "retrieve",
    step: "08",
    verb: "Retrieve",
    title: "Deliver policy-gated and bitemporal context",
    summary:
      "Agents query via STRICT (block stale/disputed/unverified), ADVISORY (annotate non-verified risks), or bitemporal HISTORICAL reconstruction across known_at and applicable_at timelines.",
    guarantee:
      "Agents query via STRICT, ADVISORY, or bitemporal HISTORICAL policies across CLI, Python SDK, FastAPI REST, or MCP stdio (8 read-only tools plus 7 mutating tools gated when --read-only is passed).",
    surface: "reval retrieve --policy strict | advisory | historical · MCP retrieve_context",
    artifactTitle: "Strict & Historical Reconstruction",
    artifactCode: `# Current STRICT query blocks stale nodes (0% stale exposure):
reval retrieve "authentication" --policy strict

# Reconstruct what the agent knew on 2026-11-15:
reval retrieve "authentication" --policy historical \\
  --as-of 2026-11-15T00:00:00Z --historical-mode known_at`,
  },
];

export const STUDIO_SHOTS: StudioShot[] = [
  {
    id: "overview",
    label: "Overview",
    src: "./screenshots/studio-overview.png",
    title: "Integrity Control Plane Overview",
    caption:
      "Real-time workspace breakdown across verified, stale, disputed, and superseded claims alongside open repair tasks and executed decisions needing remediation.",
    highlights: [
      "Explicit lifecycle state counts kept separate from confidence and freshness",
      "Strict vs advisory policy posture summary",
      "Review queues linked directly to source revisions and decision audits",
    ],
  },
  {
    id: "graph",
    label: "Graph Explorer",
    src: "./screenshots/studio-graph.png",
    title: "Interactive Relate Graph Explorer",
    caption:
      "Cytoscape topology view inspecting Claim, Source, SourceRevision, Dependency, Decision, and StateTransition edges persisted inside single-file .rl.",
    highlights: [
      "Visualizes propagating requires/derived_from vs non-propagating references",
      "Inspects bitemporal known_at and applicable_at timestamps",
      "Traces downstream decision attribution without rewriting history",
    ],
  },
  {
    id: "sources",
    label: "Sources",
    src: "./screenshots/studio-sources.png",
    title: "Connected Sources & Revision History",
    caption:
      "Monitors registered Markdown, YAML, JSON, and TOML sources with immutable HAS_REVISION chains, content hashes, and section anchors.",
    highlights: [
      "Granular section-level diffs keep unaffected sections verified",
      "Symlink-confined Sentinel synchronization and secret exclusion",
      "Immediate detection when registered files become unavailable",
    ],
  },
  {
    id: "discover",
    label: "Discover",
    src: "./screenshots/studio-discover.png",
    title: "Reval Discover Candidate Review",
    caption:
      "Deterministic extractor output from files and stored revisions—held strictly as pending ContextCandidate nodes until reviewed by a named operator.",
    highlights: [
      "Side-by-side extraction method, evidence excerpt, and proposed dependency tags",
      "Source-hash freshness re-verified before promotion to verified claims",
      "External AI providers disabled unless explicitly opted in",
    ],
  },
  {
    id: "assurance",
    label: "Assurance",
    src: "./screenshots/studio-assurance.png",
    title: "Reval Assurance Coverage Diagnostics",
    caption:
      "Surfaces eight deterministic diagnostic categories—such as incomplete section anchors, orphaned context, unverified dependency candidates, and open contradictions (gap counts vary per workspace).",
    highlights: [
      "Maps orphaned claims directly to ContextRotBench negative controls",
      "Explicit warning distinguishing structural Relate signs from real completeness",
      "Concrete CLI and Studio actions suggested per diagnostic finding",
    ],
  },
  {
    id: "repairs",
    label: "Repairs & Disputes",
    src: "./screenshots/studio-repairs.png",
    title: "Assisted Repairs, Disputes & Decision Remediation",
    caption:
      "Non-binding repair proposals preview unified source diffs and downstream claim/decision impact before committing superseding revisions or resolving disputes.",
    highlights: [
      "Deterministic match proposals or explicit human-review gate",
      "Downstream claims and remediation_required decisions surfaced upfront",
      "Partial conflict resolution preserves conflicting claim evidence",
    ],
  },
  {
    id: "simulator",
    label: "Policy Simulator",
    src: "./screenshots/studio-simulator.png",
    title: "Workspace Policy Retrieval Simulator",
    caption:
      "Interactive Studio testbed running directly against the FastAPI single-owner workspace to compare strict, advisory, and historical query outputs.",
    highlights: [
      "Compare returned vs blocked claims across policies",
      "Inspect bitemporal known_at and applicable_at point-in-time results",
      "Same engine exposed across CLI, Python SDK, REST, and MCP",
    ],
  },
];

export const ASSURANCE_CATEGORIES: AssuranceCategory[] = [
  { category: "insufficient_evidence", target: "Claim", meaning: "Active claim lacks minimum verified Source evidence." },
  { category: "orphaned_context", target: "Claim", meaning: "Claim has neither upstream nor downstream dependency links." },
  { category: "missing_source_revisions", target: "Source", meaning: "Registered source has zero active SourceRevision nodes." },
  { category: "sources_incomplete_anchors", target: "Source", meaning: "Chunked source defines sections omitted from claim anchors." },
  { category: "unverified_dependency_candidates", target: "ContextCandidate", meaning: "Pending candidates or unapproved dependency proposals await review." },
  { category: "decisions_without_context", target: "Decision", meaning: "Executed or proposed decision lacks USED_CONTEXT provenance." },
  { category: "unresolved_contradictions", target: "Claim", meaning: "Active CONTRADICTED_BY dispute remains unresolved." },
  { category: "unassessable_integrity", target: "Claim", meaning: "Unavailable sources or non-verified upstream links prevent verification." },
];

export const QUICKSTART_EXAMPLES: QuickstartTabSpec[] = [
  {
    id: "install",
    label: "Install",
    filename: "Windows PowerShell & macOS/Linux (source install)",
    note: "Reval v0.1.0 is currently distributed from source (verified on Windows 11 / Python 3.12.10; pyproject.toml declares >=3.11). PyPI publication is planned.",
    code: `# Clone default branch (once release tag v0.1.0 is pushed, --branch v0.1.0 targets the tag)
git clone https://github.com/slightlybroke/reval.git
cd reval

# Windows PowerShell (uses explicit .venv executable to avoid system Python mistakes)
python -m venv .venv
.\\.venv\\Scripts\\python.exe -m pip install -e ".[all]"
.\\.venv\\Scripts\\reval.exe --help

# macOS / Linux (Unix instructions use explicit .venv/bin executables)
python3 -m venv .venv
.venv/bin/python -m pip install -e ".[all]"
.venv/bin/reval --help`,
  },
  {
    id: "cli",
    label: "CLI",
    filename: "terminal (local workspace)",
    note: "Inspect reproducible seeded .rl store, trace blast radius, preview repairs, and query policies via explicit venv CLI.",
    code: `# Inspect pre-populated sample store or initialize a fresh seeded store at data/reval.rl
.\\.venv\\Scripts\\reval.exe health --db data\\reval.rl
.\\.venv\\Scripts\\reval.exe seed --db data\\reval.rl

# Preview structured discovery & inspect eight Assurance diagnostic categories
.\\.venv\\Scripts\\reval.exe discover ./docs --preview
.\\.venv\\Scripts\\reval.exe assurance --db data\\reval.rl

# Trace drift impact, enforce strict policy, and preview repair diff
.\\.venv\\Scripts\\reval.exe impact auth-spec --db data\\reval.rl
.\\.venv\\Scripts\\reval.exe retrieve "authentication" --policy strict --db data\\reval.rl
.\\.venv\\Scripts\\reval.exe repair ctx_auth_signing --preview --db data\\reval.rl
.\\.venv\\Scripts\\reval.exe inspect dec_gateway_jwt --db data\\reval.rl`,
  },
  {
    id: "python",
    label: "Python SDK",
    filename: "agent_guardrail.py",
    note: "Embed single-file .rl persistence directly inside Python agents with zero external server required.",
    code: `from reval import RetrievalPolicy, Reval

with Reval.open("data/reval.rl", workspace_id="engineering") as rv:
    # Preview candidate extraction without promoting unverified context
    report = rv.discover(["./docs"], preview=True)

    # Strict retrieval automatically withholds stale or disputed claims
    result = rv.retrieve("authentication", policy=RetrievalPolicy.STRICT)
    for item in result.items:
        print(item.claim_id, item.status, item.statement)

    # Non-binding repair preview shows revision diffs and affected decisions
    proposal = rv.propose_repair("ctx_auth_signing")
    print("Remediation required:", proposal["executed_decisions_requiring_remediation"])`,
  },
  {
    id: "rest",
    label: "REST API",
    filename: "local control plane (http://127.0.0.1:8787)",
    note: "Local single-owner FastAPI endpoint when running reval serve locally (not exposed on this public website).",
    code: `# Inspect Assurance gaps against local server at 127.0.0.1:8787
curl -s http://127.0.0.1:8787/api/assurance | jq '.gaps_by_category'

# Preview non-binding repair diff and affected downstream claims/decisions
curl -s http://127.0.0.1:8787/api/repairs/ctx_auth_signing/proposal | jq '{
  proposal_method,
  downstream_count: (.downstream_dependents | length),
  executed_decisions_requiring_remediation
}'

# Mutating routes check origin/client headers (and token when REVAL_API_TOKEN is set)
curl -s -X POST http://127.0.0.1:8787/api/discover \\
  -H "Content-Type: application/json" \\
  -H "X-Reval-Client: reval-cli" \\
  -d '{"paths": ["./docs"], "preview": true}'`,
  },
  {
    id: "mcp",
    label: "MCP Config",
    filename: ".gemini/settings.json or mcp.json",
    note: "Expose Reval's 15 stdio MCP tools (8 read-only tools plus 7 mutating tools gated when --read-only is passed).",
    code: `{
  "mcpServers": {
    "reval": {
      "command": "reval",
      "args": [
        "mcp",
        "--db",
        "examples/repo-dogfooding/.reval/repo_context.rl",
        "--workspace",
        "reval-dogfooding",
        "--read-only"
      ]
    }
  }
}`,
  },
  {
    id: "studio",
    label: "Local Studio",
    filename: "reval serve (local host only)",
    note: "Launch compiled Reval Studio + Sentinel file watcher on http://127.0.0.1:8787 (zero runtime Node.js needed).",
    code: `# Serve FastAPI API + bundled Studio assets locally at http://127.0.0.1:8787
.\\.venv\\Scripts\\reval.exe serve --db data\\reval.rl --port 8787

# Initialize the reproducible pre-drift live recording workspace & launch Studio
.\\.venv\\Scripts\\python.exe examples\\coding-agent\\recording_workspace.py --reset
.\\.venv\\Scripts\\reval.exe serve --db .reval\\recording-workspace\\recording.rl --workspace recording-demo --watch .reval\\recording-workspace\\docs --root .reval\\recording-workspace --port 8787

# Run standalone agent example demos in temporary isolated directories
.\\.venv\\Scripts\\python.exe examples\\coding-agent\\demo.py`,
  },
];

export const AGENT_EVAL_DATA = {
  cli: "gemini CLI v0.71.1",
  model: "gemini-3.5-flash-lite",
  fixture: "examples/repo-dogfooding/eval_agent_task.py",
  beforeDrift: {
    sessionId: "99bb6929-2f1c-45b9-97c3-0dc01196a52c",
    wallClockMs: "11,986 ms",
    mcpTotalMs: "95 ms",
    calls: [
      { tool: "mcp_reval_retrieve_context", ms: "29 ms", detail: "Returned repo_single_owner verified under STRICT policy" },
      { tool: "mcp_reval_inspect_context", ms: "30 ms", detail: "Verified rev_arch-overview_v1 provenance" },
      { tool: "mcp_reval_coverage_assurance", ms: "36 ms", detail: "Surfaced 4 findings across structural Assurance categories" },
    ],
  },
  afterDrift: {
    sessionId: "afa1f304-dd76-4e96-a7fd-2f39dde9f7e9",
    wallClockMs: "12,600 ms",
    mcpTotalMs: "242 ms",
    calls: [
      { tool: "mcp_reval_retrieve_context", ms: "34 ms", detail: "Returned 0 verified WorkspaceOwner items; withheld stale claims" },
      { tool: "mcp_reval_check_context (2x)", ms: "70 ms", detail: "Confirmed strict_eligible = false on repo_single_owner & repo_mcp_bridge" },
      { tool: "mcp_reval_analyze_impact", ms: "75 ms", detail: "Traced agents-md -> dec_arch_single_owner remediation_required" },
      { tool: "mcp_reval_preview_repair", ms: "63 ms", detail: "Inspected rev_agents-md_v2 diff & downstream repair dependencies" },
    ],
  },
} as const;

export const FAQ_ENTRIES: FaqEntry[] = [
  {
    id: "context-rot",
    question: "What is context rot?",
    answer:
      "Context rot happens when agent memories, stored facts, assumptions, or executed decisions remain active after underlying source documents change, contradict one another, or disappear. The most dangerous agent failures come not from missing context, but from retrieving context that used to be right.",
  },
  {
    id: "memory-db",
    question: "Is Reval a memory database?",
    answer:
      "No. Reval is context integrity infrastructure—a deterministic control plane that tracks evidence revisions, typed dependencies, integrity lifecycle states, disputes, and policy-gated retrieval. Think of Git for code changes or OpenTelemetry for telemetry; Reval governs whether persistent agent knowledge still matches reality.",
  },
  {
    id: "diff-rag",
    question: "How is Reval different from ordinary RAG?",
    answer:
      "RAG systems rank document chunks by semantic similarity regardless of dependency chains or contradictory revisions. Updating one paragraph leaves derived plans and past decisions unmarked, while rebuilding an entire vector store drops unaffected availability. Reval traces typed graph dependencies to invalidate only what actually depends on changed sections.",
  },
  {
    id: "why-graph",
    question: "Why does Reval use a graph?",
    answer:
      "Context integrity requires multi-hop transitive impact traversal (which claims, plans, and executed decisions depend on a changed section), semantic differentiation (why a mandatory requires edge propagates staleness while an informational references citation does not), dispute tracking (CONTRADICTED_BY), and immutable revision chains (HAS_REVISION, SUPERSEDES).",
  },
  {
    id: "why-relate",
    question: "Why Relate?",
    answer:
      "Relate by Neo4j runs embedded in-process in a portable single-file (.rl) format (and :memory: for tests) with native Cypher graph traversals, uniqueness constraints, and atomic transactions—requiring zero external database daemon while keeping entire workspace provenance portable between tools and agents.",
  },
  {
    id: "require-llm",
    question: "Does Reval require an LLM?",
    answer:
      "No. All core operations—source revision diffing, BFS dependency invalidation, contradiction detection, strict/advisory/historical retrieval, eight Assurance diagnostic categories, and deterministic repair proposals—execute locally without an LLM. Optional AI extraction uses defense-in-depth safeguards (explicit opt-in including REVAL_ALLOW_EXTERNAL_LLM=1, source-grounding checks, bounded confidence <= 0.65, and active source-revision verification), which reduce unsupported proposals without guaranteeing semantic correctness or verified human identity.",
  },
  {
    id: "require-cloud",
    question: "Does Reval require cloud infrastructure?",
    answer:
      "No. Reval v0.1.0 is local-first: workspaces are single .rl files on disk arbitrated by a single-owner local runtime (WorkspaceOwner), Reval Studio is compiled into the Python package, and MCP runs over stdio. Hosted synchronization and fleet management (Reval Cloud) belong strictly to future roadmap milestones.",
  },
  {
    id: "missing-dependency",
    question: "What happens when a dependency is missing?",
    answer:
      "Reval cannot automatically traverse an unmodeled real-world relationship—as demonstrated in our ContextRotBench incomplete_dependency_coverage negative control (50% invalidation recall, 50% stale exposure). Running reval assurance surfaces orphaned_context claims and incomplete section anchors explicitly so teams see coverage blind spots.",
  },
  {
    id: "auto-repair",
    question: "Can Reval automatically repair all knowledge?",
    answer:
      "No, and it intentionally refuses blind overwriting. propose_repair() generates non-binding revision diffs, downstream blast-radius lists, and deterministic candidate matches where sections align cleanly, leaving human/operator confirmation explicit. Crucially, repairing claims never clears executed decision remediation requirements without explicit remediate_decision().",
  },
  {
    id: "supported-interfaces",
    question: "Which agent interfaces are supported?",
    answer:
      "Reval v0.1.0 ships with a native Python SDK (reval-engine), CLI (reval), single-port FastAPI REST control plane + compiled Reval Studio web UI, Sentinel directory watcher, and a 15-tool stdio MCP server supporting --read-only and writable modes (compatible with Gemini CLI, Claude Code, Cursor, Codex, and OpenCode).",
  },
  {
    id: "open-source",
    question: "Is Reval open source?",
    answer:
      "Yes. Reval v0.1.0 is licensed under Apache-2.0 and developed openly at https://github.com/slightlybroke/reval.",
  },
  {
    id: "existing-memory",
    question: "Can Reval be used with existing memory systems?",
    answer:
      "Yes at the integration boundary: agents can call Reval's Python SDK, HTTP API, or MCP tools alongside existing vector stores or memory backends to register key assertions and gate retrieved facts before action. Dedicated turnkey adapters for third-party frameworks (such as Mem0, Graphiti, or LangGraph) are planned on the post-v0.1 roadmap and are not shipped in v0.1.0.",
  },
];
