export interface RotProblem {
  id: string;
  title: string;
  severity: "stale" | "disputed" | "remediation";
  symptom: string;
  revalMechanism: string;
}

export interface StudioShot {
  id: string;
  label: string;
  src: string;
  title: string;
  caption: string;
  highlights: string[];
}

export interface QuickstartExample {
  id: string;
  label: string;
  filename: string;
  note: string;
  code: string;
}

export interface BenchmarkRow {
  scenario: string;
  claims: number;
  truth: number;
  naiveExposure: string;
  fullAmp: string;
  revalPrecision: string;
  revalRecall: string;
  revalExposure: string;
  revalAvailability: string;
  medianMs: string;
  p95Ms: string;
  note: string;
}

export interface AssuranceCategory {
  category: string;
  target: string;
  meaning: string;
}

export const ROT_PROBLEMS: RotProblem[] = [
  {
    id: "source-drift",
    title: "Source Drift",
    severity: "stale",
    symptom: "Upstream docs, YAML/TOML configs, or specs change while an agent keeps citing yesterday's snapshot.",
    revalMechanism:
      "Content-hash and section-level diff detection flags only the claims grounded in modified sections via VERIFIED_AGAINST.",
  },
  {
    id: "dependency-decay",
    title: "Dependency Decay",
    severity: "stale",
    symptom: "A workflow or policy still reads as verified even though its underlying premise became invalid.",
    revalMechanism:
      "Typed DEPENDS_ON traversal cascades staleness over requires, derived_from, and constrained_by while sparing supports with backup evidence.",
  },
  {
    id: "over-invalidation",
    title: "Citation Over-Invalidation",
    severity: "stale",
    symptom: "Refreshing an entire knowledge base after minor changelog edits destroys availability for unaffected tasks.",
    revalMechanism:
      "Directional references edges preserve informational cross-links at zero invalidation amplification (0.00 across 9 topologies).",
  },
  {
    id: "contradiction",
    title: "Contradictory Context",
    severity: "disputed",
    symptom: "Last-write-wins overwrites older assertions so agents fail silently when authoritative sources disagree.",
    revalMechanism:
      "Same subject+predicate conflicts enter explicit disputed state via CONTRADICTED_BY until evidence-backed resolve_dispute.",
  },
  {
    id: "executed-decisions",
    title: "Unflagged Executed Decisions",
    severity: "remediation",
    symptom: "Actions shipped under previously valid context remain unmarked when their supporting facts rot later.",
    revalMechanism:
      "USED_CONTEXT freezes historical attribution while marking executed decisions remediation_required instead of rewriting history.",
  },
  {
    id: "unmodeled-gaps",
    title: "Silent Coverage Blind Spots",
    severity: "disputed",
    symptom: "Orphaned claims without source anchors or dependency edges give teams false confidence in strict gating.",
    revalMechanism:
      "Reval Discover stages candidates from files and Reval Assurance exposes 8 categories of structural graph gaps explicitly.",
  },
];

export const STUDIO_SHOTS: StudioShot[] = [
  {
    id: "overview",
    label: "Overview",
    src: "./screenshots/studio-overview.png",
    title: "Integrity Control Plane Overview",
    caption:
      "Real-time workspace breakdown across verified, stale, disputed, and superseded claims alongside open repairs and flagged executed decisions.",
    highlights: [
      "Deterministic lifecycle state counts separated from freshness/confidence",
      "Strict vs advisory policy posture preview",
      "Pinned review queues linked directly to source revisions",
    ],
  },
  {
    id: "discover",
    label: "Discover",
    src: "./screenshots/studio-discover.png",
    title: "Reval Discover Candidate Review",
    caption:
      "Deterministic extractor output from Markdown, YAML, JSON, TOML, and source revisions—held strictly as ContextCandidate nodes before operator approval.",
    highlights: [
      "Side-by-side source anchor, extraction method, and proposed subject/predicate",
      "Explicit opt-in approval for proposed dependency edges",
      "Candidates never bypass verification into strict retrieval",
    ],
  },
  {
    id: "assurance",
    label: "Assurance",
    src: "./screenshots/studio-assurance.png",
    title: "Reval Assurance Diagnostics",
    caption:
      "Actionable structural diagnostics highlighting missing anchors, orphaned context, unverified dependency candidates, and open contradictions.",
    highlights: [
      "8 deterministic diagnostic categories with severity and next actions",
      "Explicit completeness warning separating graph structure from external truth",
      "Maps directly to ContextRotBench incomplete-coverage negative control",
    ],
  },
  {
    id: "graph",
    label: "Relate Graph",
    src: "./screenshots/studio-graph.png",
    title: "Interactive Relate Topology Inspector",
    caption:
      "Cytoscape visualizer inspecting Claim, Source, SourceRevision, Dependency, Decision, and StateTransition edges persisted inside single-file .rl.",
    highlights: [
      "Distinguishes propagating requires/derived_from from non-propagating references",
      "Inspects bitemporal known_at and applicable_at timestamps",
      "Preserves immutable SUPERSEDES and HAS_REVISION history",
    ],
  },
  {
    id: "sources",
    label: "Sources",
    src: "./screenshots/studio-sources.png",
    title: "Source Revisions & Section Diffs",
    caption:
      "Tracks registered files and URIs with immutable HAS_REVISION lineage, section anchors, and granular change propagation.",
    highlights: [
      "Granular section-level diffs isolate unchanged sections from invalidation",
      "Supports symlink-safe local watching via Sentinel",
      "Detects missing or deleted sources immediately",
    ],
  },
  {
    id: "repairs",
    label: "Repairs",
    src: "./screenshots/studio-repairs.png",
    title: "Assisted Repair & Decision Remediation",
    caption:
      "Non-binding repair proposals surface revision diffs and transitive downstream claim/decision impact previews before committing a superseding revision.",
    highlights: [
      "Deterministic structured match or explicit human-review gate",
      "Downstream claims and remediation_required executed decisions previewed upfront",
      "Conflict resolution records winning claims without deleting losers",
    ],
  },
  {
    id: "simulator",
    label: "Simulator",
    src: "./screenshots/studio-simulator.png",
    title: "In-App Blast-Radius Sandbox",
    caption:
      "Live FastAPI-backed workspace sandbox inside Reval Studio to preview how source drift ripples through dependencies before writing changes.",
    highlights: [
      "Zero-mutation impact preview on connected claims and decisions",
      "Operates through the single-owner IPC workspace lock",
      "Same engine exposed over CLI, REST API, and read-only MCP",
    ],
  },
];

export const ASSURANCE_CATEGORIES: AssuranceCategory[] = [
  { category: "insufficient_evidence", target: "Claim", meaning: "Active claim lacks minimum verified Source evidence." },
  { category: "orphaned_context", target: "Claim", meaning: "Claim has neither upstream nor downstream dependency links." },
  { category: "missing_source_revisions", target: "Source", meaning: "Registered source has zero active SourceRevision nodes." },
  { category: "sources_incomplete_anchors", target: "Source", meaning: "Chunked source has section anchors omitted from claims." },
  { category: "unverified_dependency_candidates", target: "ContextCandidate", meaning: "Pending candidates or unapproved edges await operator review." },
  { category: "decisions_without_context", target: "Decision", meaning: "Executed or proposed decision lacks USED_CONTEXT provenance." },
  { category: "unresolved_contradictions", target: "Claim", meaning: "Active CONTRADICTED_BY dispute remains unacknowledged." },
  { category: "unassessable_integrity", target: "Claim", meaning: "Corrupted or unlinked evidence prevents deterministic integrity verification." },
];

export const QUICKSTART_EXAMPLES: QuickstartExample[] = [
  {
    id: "python",
    label: "Python SDK",
    filename: "agent_guardrail.py",
    note: "Embedded single-file .rl graph with strict retrieval gating and explicit provenance.",
    code: `from reval import RetrievalPolicy, Reval

with Reval.open("data/reval.rl", workspace_id="reval-default") as rv:
    # Discovery stages ContextCandidates without auto-promoting them
    report = rv.discover(["./docs"], preview=True)

    # Strict retrieval blocks stale or disputed claims automatically
    res = rv.retrieve("JWT token signing policy", policy=RetrievalPolicy.STRICT)
    for item in res.items:
        print(item.claim_id, item.status, item.statement)

    # Preview revision diff and downstream blast radius before repair
    preview = rv.propose_repair("ctx_auth_signing")
    print("Downstream affected:", len(preview["downstream_dependents"]))`,
  },
  {
    id: "cli",
    label: "CLI",
    filename: "terminal",
    note: "Full local workflow from source install: seed, discover, inspect assurance gaps, preview repairs, and launch Studio.",
    code: `# Install from source (PyPI package reval-engine is planned, not yet published)
git clone https://github.com/slightlybroke/reval.git
cd reval
python -m pip install -e ".[all]"

# Seed the persistent Relate single-file workspace & inspect context
reval seed --db data/reval.rl
reval discover ./docs --preview
reval assurance --db data/reval.rl
reval repair ctx_auth_signing --preview --db data/reval.rl

# Launch FastAPI + Reval Studio + Sentinel watcher on http://127.0.0.1:8787
reval serve --db data/reval.rl --watch ./docs`,
  },
  {
    id: "mcp",
    label: "MCP Config",
    filename: ".gemini/settings.json",
    note: "Connect Reval read-only or writable tools directly to Gemini CLI, Cursor, Claude Code, or Codex.",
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
      ],
      "trust": true
    }
  }
}`,
  },
  {
    id: "rest",
    label: "REST API",
    filename: "curl_examples.sh",
    note: "Local single-port HTTP API backed by WorkspaceOwner IPC forwarding across Studio, Sentinel, CLI, and MCP.",
    code: `# Run coverage diagnostics
curl -s http://127.0.0.1:8787/api/assurance | jq '.gaps_by_category'

# Preview repair diff & affected downstream decisions (non-mutating)
curl -s http://127.0.0.1:8787/api/repairs/ctx_auth_signing/proposal | jq '{
  proposal_method,
  downstream_count: (.downstream_dependents | length),
  executed_decisions_requiring_remediation
}'

# Stage discovery candidates (requires X-Reval-Token on mutations if auth enabled)
curl -s -X POST http://127.0.0.1:8787/api/discover \\
  -H "Content-Type: application/json" \\
  -d '{"paths": ["./docs"], "preview": false}'`,
  },
];

export const BENCHMARK_ROWS: BenchmarkRow[] = [
  {
    scenario: "linear_chains",
    claims: 16,
    truth: 3,
    naiveExposure: "0.1875",
    fullAmp: "1.000",
    revalPrecision: "1.000",
    revalRecall: "1.000",
    revalExposure: "0.000",
    revalAvailability: "1.000",
    medianMs: "21.61",
    p95Ms: "24.93",
    note: "Isolated :memory: Relate store",
  },
  {
    scenario: "diamond_dependencies",
    claims: 6,
    truth: 4,
    naiveExposure: "0.6667",
    fullAmp: "1.000",
    revalPrecision: "1.000",
    revalRecall: "1.000",
    revalExposure: "0.000",
    revalAvailability: "1.000",
    medianMs: "26.33",
    p95Ms: "28.16",
    note: "Deduplicated diamond convergence",
  },
  {
    scenario: "cyclic_graphs",
    claims: 4,
    truth: 3,
    naiveExposure: "0.750",
    fullAmp: "1.000",
    revalPrecision: "1.000",
    revalRecall: "1.000",
    revalExposure: "0.000",
    revalAvailability: "1.000",
    medianMs: "24.28",
    p95Ms: "35.36",
    note: "Terminates cleanly on dependency cycles",
  },
  {
    scenario: "independent_supports",
    claims: 5,
    truth: 2,
    naiveExposure: "0.400",
    fullAmp: "1.000",
    revalPrecision: "1.000",
    revalRecall: "1.000",
    revalExposure: "0.000",
    revalAvailability: "1.000",
    medianMs: "33.77",
    p95Ms: "42.33",
    note: "Backup verified support spares claim",
  },
  {
    scenario: "non_propagating_references",
    claims: 4,
    truth: 2,
    naiveExposure: "0.500",
    fullAmp: "1.000",
    revalPrecision: "1.000",
    revalRecall: "1.000",
    revalExposure: "0.000",
    revalAvailability: "1.000",
    medianMs: "14.35",
    p95Ms: "17.73",
    note: "references edges never trigger invalidation",
  },
  {
    scenario: "disputed_claims",
    claims: 3,
    truth: 2,
    naiveExposure: "0.500",
    fullAmp: "1.000",
    revalPrecision: "1.000",
    revalRecall: "1.000",
    revalExposure: "0.000",
    revalAvailability: "1.000",
    medianMs: "9.56",
    p95Ms: "10.42",
    note: "Conflicting claims surfaced as disputed",
  },
  {
    scenario: "missing_deleted_sources",
    claims: 3,
    truth: 2,
    naiveExposure: "0.6667",
    fullAmp: "1.000",
    revalPrecision: "1.000",
    revalRecall: "1.000",
    revalExposure: "0.000",
    revalAvailability: "1.000",
    medianMs: "14.05",
    p95Ms: "16.16",
    note: "Deleted sources invalidate dependents",
  },
  {
    scenario: "incomplete_dependency_coverage",
    claims: 3,
    truth: 2,
    naiveExposure: "0.6667",
    fullAmp: "1.000",
    revalPrecision: "1.000",
    revalRecall: "0.500",
    revalExposure: "0.500",
    revalAvailability: "1.000",
    medianMs: "15.21",
    p95Ms: "16.95",
    note: "Negative control: missing edge surfaced by Assurance",
  },
  {
    scenario: "rapid_successive_changes",
    claims: 3,
    truth: 2,
    naiveExposure: "0.6667",
    fullAmp: "1.000",
    revalPrecision: "1.000",
    revalRecall: "1.000",
    revalExposure: "0.000",
    revalAvailability: "1.000",
    medianMs: "25.03",
    p95Ms: "28.30",
    note: "Rapid source mutations remain consistent",
  },
  {
    scenario: "large_graph_scale",
    claims: 250,
    truth: 18,
    naiveExposure: "0.072",
    fullAmp: "1.000",
    revalPrecision: "1.000",
    revalRecall: "1.000",
    revalExposure: "0.000",
    revalAvailability: "1.000",
    medianMs: "140.25",
    p95Ms: "164.89",
    note: "50 sources, 250 claims on single-file .rl store",
  },
];
