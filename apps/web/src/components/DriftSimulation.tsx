import { useEffect, useState } from "react";
import {
  AlertTriangle,
  ArrowRight,
  CheckCircle2,
  ChevronLeft,
  ChevronRight,
  GitBranch,
  Play,
  RotateCcw,
  ShieldAlert,
  ShieldCheck,
} from "lucide-react";

type NodeVisualState = "verified" | "stale" | "superseded" | "remediation_required" | "remediated";

interface SimNodeSpec {
  id: string;
  label: string;
  sublabel: string;
  state: NodeVisualState;
  policyNote: string;
}

interface SimStage {
  step: number;
  title: string;
  shortLabel: string;
  phase: string;
  summary: string;
  sourceRevision: "rev 1 (HS256)" | "rev 2 (RS256 + JWKS)";
  showSupersedesNode: boolean;
  highlightEdges: boolean;
  nodes: Record<
    "source" | "auth_signing" | "jwt_middleware" | "deploy_runbook" | "onboarding_guide" | "dec_gateway_jwt",
    SimNodeSpec
  >;
  logEntry: string;
  diffLines: { type: "ctx" | "del" | "add"; text: string }[];
}

const SIM_STAGES: SimStage[] = [
  {
    step: 1,
    title: "Verified Context",
    shortLabel: "Verified",
    phase: "Baseline",
    summary:
      "All claims and executed decision dec_gateway_jwt are anchored cleanly to immutable auth-spec rev 1 (HS256 shared secret).",
    sourceRevision: "rev 1 (HS256)",
    showSupersedesNode: false,
    highlightEdges: false,
    nodes: {
      source: { id: "auth-spec", label: "auth-spec", sublabel: "rev 1 (HS256)", state: "verified", policyNote: "Active revision hash sha256:94b1e" },
      auth_signing: { id: "auth_signing", label: "auth_signing", sublabel: "HS256 signing", state: "verified", policyNote: "Eligible under STRICT & ADVISORY" },
      jwt_middleware: { id: "jwt_middleware", label: "jwt_middleware", sublabel: "requires auth_signing", state: "verified", policyNote: "Eligible under STRICT & ADVISORY" },
      deploy_runbook: { id: "deploy_runbook", label: "deploy_runbook", sublabel: "derived_from mw", state: "verified", policyNote: "Eligible under STRICT & ADVISORY" },
      onboarding_guide: { id: "onboarding_guide", label: "onboarding_guide", sublabel: "references auth_signing", state: "verified", policyNote: "Eligible under STRICT & ADVISORY" },
      dec_gateway_jwt: { id: "dec_gateway_jwt", label: "dec_gateway_jwt", sublabel: "executed @ rev 1", state: "verified", policyNote: "Decision aligned with active evidence" },
    },
    logEntry: "INIT: auth-spec@rev1 registered; 4 claims + 1 decision verified.",
    diffLines: [
      { type: "ctx", text: "## Signing Policy (rev 1)" },
      { type: "ctx", text: "Gateway validates internal tokens using HS256 shared secret." },
    ],
  },
  {
    step: 2,
    title: "Source Changes",
    shortLabel: "Source Edits",
    phase: "External Reality",
    summary:
      "Platform security edits auth-spec.md to migrate gateway verification to asymmetric RS256 with rotating JWKS endpoints and deprecate HS256.",
    sourceRevision: "rev 2 (RS256 + JWKS)",
    showSupersedesNode: false,
    highlightEdges: false,
    nodes: {
      source: { id: "auth-spec", label: "auth-spec", sublabel: "modified on disk", state: "stale", policyNote: "Filesystem hash changed; awaiting revision commit" },
      auth_signing: { id: "auth_signing", label: "auth_signing", sublabel: "HS256 signing", state: "verified", policyNote: "Not yet invalidated prior to Sentinel sync" },
      jwt_middleware: { id: "jwt_middleware", label: "jwt_middleware", sublabel: "requires auth_signing", state: "verified", policyNote: "Pending Sentinel sync" },
      deploy_runbook: { id: "deploy_runbook", label: "deploy_runbook", sublabel: "derived_from mw", state: "verified", policyNote: "Pending Sentinel sync" },
      onboarding_guide: { id: "onboarding_guide", label: "onboarding_guide", sublabel: "references auth_signing", state: "verified", policyNote: "Informational citation only" },
      dec_gateway_jwt: { id: "dec_gateway_jwt", label: "dec_gateway_jwt", sublabel: "executed @ rev 1", state: "verified", policyNote: "Pending sync" },
    },
    logEntry: "FS EVENT: auth-spec.md modified in watched workspace directory.",
    diffLines: [
      { type: "ctx", text: "## Signing Policy" },
      { type: "del", text: "- Gateway validates internal tokens using HS256 shared secret." },
      { type: "add", text: "+ Gateway requires asymmetric RS256 with rotating JWKS; HS256 rejected." },
    ],
  },
  {
    step: 3,
    title: "Revision Detected",
    shortLabel: "Revision",
    phase: "Sentinel",
    summary:
      "Sentinel computes section-level hashes and appends immutable SourceRevision rev 2 via HAS_REVISION while preserving rev 1.",
    sourceRevision: "rev 2 (RS256 + JWKS)",
    showSupersedesNode: false,
    highlightEdges: false,
    nodes: {
      source: { id: "auth-spec", label: "auth-spec", sublabel: "rev 2 recorded", state: "verified", policyNote: "HAS_REVISION -> rev_2 created; rev_1 retained" },
      auth_signing: { id: "auth_signing", label: "auth_signing", sublabel: "anchored to rev 1", state: "stale", policyNote: "Direct evidence revision mismatch (rev 1 != rev 2)" },
      jwt_middleware: { id: "jwt_middleware", label: "jwt_middleware", sublabel: "requires auth_signing", state: "verified", policyNote: "BFS traversal queued" },
      deploy_runbook: { id: "deploy_runbook", label: "deploy_runbook", sublabel: "derived_from mw", state: "verified", policyNote: "BFS traversal queued" },
      onboarding_guide: { id: "onboarding_guide", label: "onboarding_guide", sublabel: "references auth_signing", state: "verified", policyNote: "Unaffected by section drift" },
      dec_gateway_jwt: { id: "dec_gateway_jwt", label: "dec_gateway_jwt", sublabel: "executed @ rev 1", state: "verified", policyNote: "Queued for decision check" },
    },
    logEntry: "SENTINEL: SourceRevision rev_auth_v2 committed (section: Signing Policy).",
    diffLines: [
      { type: "del", text: "- rev 1: HS256 shared secret (superseded source revision)" },
      { type: "add", text: "+ rev 2: RS256 + JWKS endpoint validation (active revision)" },
    ],
  },
  {
    step: 4,
    title: "Impact Traced",
    shortLabel: "Impact BFS",
    phase: "Graph Traversal",
    summary:
      "Deterministic BFS traverses requires and derived_from edges and checks USED_CONTEXT links, classifying which relationships carry validity risk.",
    sourceRevision: "rev 2 (RS256 + JWKS)",
    showSupersedesNode: false,
    highlightEdges: true,
    nodes: {
      source: { id: "auth-spec", label: "auth-spec", sublabel: "rev 2 active", state: "verified", policyNote: "Source root of impact graph" },
      auth_signing: { id: "auth_signing", label: "auth_signing", sublabel: "root stale claim", state: "stale", policyNote: "Propagates along requires / derived_from" },
      jwt_middleware: { id: "jwt_middleware", label: "jwt_middleware", sublabel: "hop 1: requires", state: "stale", policyNote: "Reached via mandatory requires edge" },
      deploy_runbook: { id: "deploy_runbook", label: "deploy_runbook", sublabel: "hop 2: derived_from", state: "stale", policyNote: "Reached via transitive derived_from edge" },
      onboarding_guide: { id: "onboarding_guide", label: "onboarding_guide", sublabel: "hop 1: references (skipped)", state: "verified", policyNote: "Traversal halts at non-propagating references edge" },
      dec_gateway_jwt: { id: "dec_gateway_jwt", label: "dec_gateway_jwt", sublabel: "USED_CONTEXT -> mw", state: "remediation_required", policyNote: "Executed decision linked via USED_CONTEXT" },
    },
    logEntry: "IMPACT: BFS reached 3 claims + 1 executed decision; 1 references branch halted.",
    diffLines: [
      { type: "ctx", text: "requires:     auth_signing -> jwt_middleware     [PROPAGATE]" },
      { type: "ctx", text: "derived_from: jwt_middleware -> deploy_runbook [PROPAGATE]" },
      { type: "ctx", text: "references:   auth_signing -> onboarding_guide [PRESERVE]" },
    ],
  },
  {
    step: 5,
    title: "Knowledge Stale",
    shortLabel: "Invalidated",
    phase: "Lifecycle State",
    summary:
      "auth_signing, jwt_middleware, and deploy_runbook transition to stale in Relate, while executed decision dec_gateway_jwt transitions to remediation_required.",
    sourceRevision: "rev 2 (RS256 + JWKS)",
    showSupersedesNode: false,
    highlightEdges: true,
    nodes: {
      source: { id: "auth-spec", label: "auth-spec", sublabel: "rev 2 active", state: "verified", policyNote: "Current source of truth" },
      auth_signing: { id: "auth_signing", label: "auth_signing", sublabel: "state: stale", state: "stale", policyNote: "StateTransition recorded: verified -> stale" },
      jwt_middleware: { id: "jwt_middleware", label: "jwt_middleware", sublabel: "state: stale", state: "stale", policyNote: "Propagated from upstream auth_signing" },
      deploy_runbook: { id: "deploy_runbook", label: "deploy_runbook", sublabel: "state: stale", state: "stale", policyNote: "Propagated from jwt_middleware" },
      onboarding_guide: { id: "onboarding_guide", label: "onboarding_guide", sublabel: "state: verified", state: "verified", policyNote: "Preserved intact" },
      dec_gateway_jwt: { id: "dec_gateway_jwt", label: "dec_gateway_jwt", sublabel: "remediation_required", state: "remediation_required", policyNote: "Production rollout used HS256 assumptions" },
    },
    logEntry: "LIFECYCLE: 3 claims -> stale; dec_gateway_jwt -> remediation_required.",
    diffLines: [
      { type: "del", text: "- auth_signing, jwt_middleware, deploy_runbook = stale" },
      { type: "add", text: "+ StateTransition audit nodes appended with timestamps" },
    ],
  },
  {
    step: 6,
    title: "References Preserved",
    shortLabel: "Refs Safe",
    phase: "Precision Gate",
    summary:
      "onboarding_guide only cites auth_signing with a references edge, so it remains verified—preventing cascade noise across unrelated docs.",
    sourceRevision: "rev 2 (RS256 + JWKS)",
    showSupersedesNode: false,
    highlightEdges: false,
    nodes: {
      source: { id: "auth-spec", label: "auth-spec", sublabel: "rev 2 active", state: "verified", policyNote: "Source stable" },
      auth_signing: { id: "auth_signing", label: "auth_signing", sublabel: "state: stale", state: "stale", policyNote: "Awaiting repair" },
      jwt_middleware: { id: "jwt_middleware", label: "jwt_middleware", sublabel: "state: stale", state: "stale", policyNote: "Blocked in strict mode" },
      deploy_runbook: { id: "deploy_runbook", label: "deploy_runbook", sublabel: "state: stale", state: "stale", policyNote: "Blocked in strict mode" },
      onboarding_guide: { id: "onboarding_guide", label: "onboarding_guide", sublabel: "state: verified", state: "verified", policyNote: "Returned safely under STRICT retrieval" },
      dec_gateway_jwt: { id: "dec_gateway_jwt", label: "dec_gateway_jwt", sublabel: "remediation_required", state: "remediation_required", policyNote: "Retained in audit history" },
    },
    logEntry: "PRECISION: references edge excluded from cascade; onboarding_guide remains verified.",
    diffLines: [
      { type: "ctx", text: "Unaffected claims across workspace stay verified." },
      { type: "add", text: "+ onboarding_guide (references) -> STRICT eligible: true" },
    ],
  },
  {
    step: 7,
    title: "Strict Blocks Stale",
    shortLabel: "Policy Gate",
    phase: "Policy Retrieval",
    summary:
      "Agents querying authentication policy under STRICT receive zero stale HS256 instructions; switching to ADVISORY surfaces explicit warnings.",
    sourceRevision: "rev 2 (RS256 + JWKS)",
    showSupersedesNode: false,
    highlightEdges: false,
    nodes: {
      source: { id: "auth-spec", label: "auth-spec", sublabel: "rev 2 active", state: "verified", policyNote: "Available as raw source reference" },
      auth_signing: { id: "auth_signing", label: "auth_signing", sublabel: "STRICT: blocked", state: "stale", policyNote: "Withheld under STRICT; flagged [STALE] in ADVISORY" },
      jwt_middleware: { id: "jwt_middleware", label: "jwt_middleware", sublabel: "STRICT: blocked", state: "stale", policyNote: "Withheld under STRICT; flagged [STALE] in ADVISORY" },
      deploy_runbook: { id: "deploy_runbook", label: "deploy_runbook", sublabel: "STRICT: blocked", state: "stale", policyNote: "Withheld under STRICT; flagged [STALE] in ADVISORY" },
      onboarding_guide: { id: "onboarding_guide", label: "onboarding_guide", sublabel: "STRICT: eligible", state: "verified", policyNote: "Returned cleanly under both policies" },
      dec_gateway_jwt: { id: "dec_gateway_jwt", label: "dec_gateway_jwt", sublabel: "remediation_required", state: "remediation_required", policyNote: "Flagged in inspect output" },
    },
    logEntry: "POLICY: STRICT blocked 3 stale claims (0% unsafe leakage). Toggle ADVISORY below to compare.",
    diffLines: [
      { type: "ctx", text: "retrieve('authentication', policy='strict')   -> withheld: 3, eligible: 1" },
      { type: "ctx", text: "retrieve('authentication', policy='advisory') -> annotated [STALE] warnings" },
    ],
  },
  {
    step: 8,
    title: "Repair Previewed",
    shortLabel: "Preview",
    phase: "Repair Workflow",
    summary:
      "propose_repair() computes deterministic section matches, shows unified diff & affected graph impact, and waits cleanly without overwriting state.",
    sourceRevision: "rev 2 (RS256 + JWKS)",
    showSupersedesNode: false,
    highlightEdges: false,
    nodes: {
      source: { id: "auth-spec", label: "auth-spec", sublabel: "rev 2 target", state: "verified", policyNote: "Target evidence for replacement claim" },
      auth_signing: { id: "auth_signing", label: "auth_signing", sublabel: "repair candidate ready", state: "stale", policyNote: "Proposed statement matches RS256 JWKS diff" },
      jwt_middleware: { id: "jwt_middleware", label: "jwt_middleware", sublabel: "downstream review", state: "stale", policyNote: "Listed in repair blast radius" },
      deploy_runbook: { id: "deploy_runbook", label: "deploy_runbook", sublabel: "downstream review", state: "stale", policyNote: "Listed in repair blast radius" },
      onboarding_guide: { id: "onboarding_guide", label: "onboarding_guide", sublabel: "state: verified", state: "verified", policyNote: "No change required" },
      dec_gateway_jwt: { id: "dec_gateway_jwt", label: "dec_gateway_jwt", sublabel: "remediation_required", state: "remediation_required", policyNote: "Repair plan notes decision stays separate" },
    },
    logEntry: "REPAIR PREVIEW: non-binding candidate staged (auth_signing rev 1 -> rev 2).",
    diffLines: [
      { type: "del", text: "- Proposed replacement preserves rev 1 via [:SUPERSEDES]" },
      { type: "add", text: "+ Target statement: Gateway validates internal tokens via RS256 JWKS." },
    ],
  },
  {
    step: 9,
    title: "Repair Applied",
    shortLabel: "Applied",
    phase: "Supersession",
    summary:
      "Confirming repair creates a new verified claim anchored to rev 2 linked via [:SUPERSEDES] -> rev 1 claim (marked superseded, never deleted).",
    sourceRevision: "rev 2 (RS256 + JWKS)",
    showSupersedesNode: true,
    highlightEdges: false,
    nodes: {
      source: { id: "auth-spec", label: "auth-spec", sublabel: "rev 2 active", state: "verified", policyNote: "Re-anchored to current revision" },
      auth_signing: { id: "auth_signing", label: "auth_signing_v2", sublabel: "RS256 JWKS (verified)", state: "verified", policyNote: "[:SUPERSEDES]->auth_signing_v1 (preserved)" },
      jwt_middleware: { id: "jwt_middleware", label: "jwt_middleware", sublabel: "re-verified RS256", state: "verified", policyNote: "Verified against updated RS256 middleware config" },
      deploy_runbook: { id: "deploy_runbook", label: "deploy_runbook", sublabel: "re-verified RS256", state: "verified", policyNote: "Updated for JWKS endpoint env var" },
      onboarding_guide: { id: "onboarding_guide", label: "onboarding_guide", sublabel: "state: verified", state: "verified", policyNote: "Uninterrupted throughout" },
      dec_gateway_jwt: { id: "dec_gateway_jwt", label: "dec_gateway_jwt", sublabel: "remediation_required", state: "remediation_required", policyNote: "Executed against rev 1; MUST stay flagged" },
    },
    logEntry: "REPAIR COMMITTED: auth_signing_v2 -[:SUPERSEDES]-> auth_signing_v1; downstream claims updated.",
    diffLines: [
      { type: "ctx", text: "(auth_signing_v2 {status: 'verified'})-[:SUPERSEDES]->(auth_signing_v1 {status: 'superseded'})" },
      { type: "ctx", text: "rev 1 knowledge remains inspectable at prior known_at / applicable_at timestamps." },
    ],
  },
  {
    step: 10,
    title: "Updated Context Eligible",
    shortLabel: "Re-Eligible",
    phase: "Recovery",
    summary:
      "Strict retrieval immediately resumes serving RS256 JWKS guidance safely while retaining full point-in-time historical reconstructability.",
    sourceRevision: "rev 2 (RS256 + JWKS)",
    showSupersedesNode: true,
    highlightEdges: false,
    nodes: {
      source: { id: "auth-spec", label: "auth-spec", sublabel: "rev 2 active", state: "verified", policyNote: "Latest verified revision" },
      auth_signing: { id: "auth_signing", label: "auth_signing_v2", sublabel: "STRICT: eligible", state: "verified", policyNote: "Returned under STRICT retrieval" },
      jwt_middleware: { id: "jwt_middleware", label: "jwt_middleware", sublabel: "STRICT: eligible", state: "verified", policyNote: "Returned under STRICT retrieval" },
      deploy_runbook: { id: "deploy_runbook", label: "deploy_runbook", sublabel: "STRICT: eligible", state: "verified", policyNote: "Returned under STRICT retrieval" },
      onboarding_guide: { id: "onboarding_guide", label: "onboarding_guide", sublabel: "STRICT: eligible", state: "verified", policyNote: "Returned under STRICT retrieval" },
      dec_gateway_jwt: { id: "dec_gateway_jwt", label: "dec_gateway_jwt", sublabel: "remediation_required", state: "remediation_required", policyNote: "Still awaiting explicit execution review" },
    },
    logEntry: "RETRIEVAL: STRICT query returns RS256 claims cleanly; old HS256 archived.",
    diffLines: [
      { type: "add", text: "+ retrieve('authentication', policy='strict') -> 4 verified claims" },
      { type: "ctx", text: "Historical query (as of Day 1) reconstructs original HS256 claim unchanged." },
    ],
  },
  {
    step: 11,
    title: "Executed Decision Remains Subject to Remediation",
    shortLabel: "Remediation",
    phase: "Execution Governance",
    summary:
      "Updating documentation does not magically patch running production config: dec_gateway_jwt remains flagged remediation_required until explicitly remediated.",
    sourceRevision: "rev 2 (RS256 + JWKS)",
    showSupersedesNode: true,
    highlightEdges: true,
    nodes: {
      source: { id: "auth-spec", label: "auth-spec", sublabel: "rev 2 active", state: "verified", policyNote: "Source updated" },
      auth_signing: { id: "auth_signing", label: "auth_signing_v2", sublabel: "STRICT: eligible", state: "verified", policyNote: "Updated claim" },
      jwt_middleware: { id: "jwt_middleware", label: "jwt_middleware", sublabel: "STRICT: eligible", state: "verified", policyNote: "Updated claim" },
      deploy_runbook: { id: "deploy_runbook", label: "deploy_runbook", sublabel: "STRICT: eligible", state: "verified", policyNote: "Updated claim" },
      onboarding_guide: { id: "onboarding_guide", label: "onboarding_guide", sublabel: "STRICT: eligible", state: "verified", policyNote: "Unchanged" },
      dec_gateway_jwt: {
        id: "dec_gateway_jwt",
        label: "dec_gateway_jwt",
        sublabel: "remediation_required",
        state: "remediation_required",
        policyNote: "Immutable executed history: resolve via remediate_decision()",
      },
    },
    logEntry: "GOVERNANCE: dec_gateway_jwt stays flagged even after claim repair until explicit remediation.",
    diffLines: [
      { type: "del", text: "! dec_gateway_jwt.remediation_status = 'remediation_required'" },
      { type: "ctx", text: "USED_CONTEXT retains historical=true pointer to rev 1 HS256 input." },
    ],
  },
];

function stateColors(state: NodeVisualState) {
  switch (state) {
    case "verified":
    case "remediated":
      return { stroke: "#55E6A5", fill: "#111C18", badge: "#55E6A5", text: "#55E6A5" };
    case "stale":
      return { stroke: "#FFB66C", fill: "#1A1811", badge: "#FFB66C", text: "#FFB66C" };
    case "remediation_required":
      return { stroke: "#EF6767", fill: "#1E1213", badge: "#EF6767", text: "#EF6767" };
    case "superseded":
      return { stroke: "#567065", fill: "#0F1613", badge: "#A5BBAE", text: "#A5BBAE" };
  }
}

export function DriftSimulation() {
  const [stageIndex, setStageIndex] = useState(0);
  const [policy, setPolicy] = useState<"strict" | "advisory">("strict");
  const [isPlaying, setIsPlaying] = useState(false);
  const [decisionRemediated, setDecisionRemediated] = useState(false);

  const stage = SIM_STAGES[stageIndex];

  useEffect(() => {
    if (!isPlaying) return;
    const prefersReduced =
      typeof window !== "undefined" &&
      window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    const intervalMs = prefersReduced ? 2200 : 1700;
    const timer = window.setInterval(() => {
      setStageIndex((prev) => {
        if (prev >= SIM_STAGES.length - 1) {
          setIsPlaying(false);
          return prev;
        }
        return prev + 1;
      });
    }, intervalMs);
    return () => window.clearInterval(timer);
  }, [isPlaying]);

  function handleSelectStage(index: number) {
    setIsPlaying(false);
    setStageIndex(index);
    if (index < 10) setDecisionRemediated(false);
  }

  function handleReset() {
    setIsPlaying(false);
    setStageIndex(0);
    setDecisionRemediated(false);
  }

  const effectiveDecisionState: NodeVisualState =
    stage.step === 11 && decisionRemediated ? "remediated" : stage.nodes.dec_gateway_jwt.state;

  const claimsList = [
    stage.nodes.auth_signing,
    stage.nodes.jwt_middleware,
    stage.nodes.deploy_runbook,
    stage.nodes.onboarding_guide,
  ];

  const eligibleClaims = claimsList.filter((c) => {
    if (c.state === "verified") return true;
    return policy === "advisory";
  });
  const withheldCount = claimsList.length - eligibleClaims.length;

  return (
    <section
      id="simulation"
      aria-labelledby="simulation-heading"
      className="border-b border-[#1E352D] py-16 lg:py-24"
    >
      <div className="mx-auto max-w-[82rem] px-4 sm:px-6 lg:px-8">
        {/* Section Header + explicit client-side framing */}
        <div className="flex flex-wrap items-end justify-between gap-4">
          <div className="max-w-3xl">
            <div className="flex flex-wrap items-center gap-2.5">
              <span className="rounded-md border border-[#55E6A5]/35 bg-[#55E6A5]/10 px-2.5 py-0.5 font-mono text-[11px] font-medium uppercase tracking-wider text-[#55E6A5]">
                Client-Side Simulation
              </span>
              <span className="font-mono text-xs text-[#A5BBAE]">
                Interactive Walkthrough · 11 Deterministic Lifecycle Stages
              </span>
            </div>
            <h2 id="simulation-heading" className="section-title mt-3 font-semibold text-[#EDF7F1]">
              Watch drift propagate, block safely, repair selectively, and govern executed decisions.
            </h2>
          </div>

          {/* Playback + Policy controls */}
          <div className="flex flex-wrap items-center gap-2">
            <button
              type="button"
              onClick={() => handleSelectStage(Math.max(0, stageIndex - 1))}
              disabled={stageIndex === 0}
              aria-label="Previous stage"
              className="inline-flex min-h-10 items-center gap-1 rounded-lg border border-[#1E352D] bg-[#111C18] px-3 text-xs font-medium text-[#EDF7F1] transition hover:border-[#2E5245] disabled:cursor-not-allowed disabled:opacity-45"
            >
              <ChevronLeft className="size-4" aria-hidden="true" />
              Prev
            </button>
            <button
              type="button"
              onClick={() => setIsPlaying((v) => !v)}
              className="inline-flex min-h-10 items-center gap-1.5 rounded-lg border border-[#55E6A5]/45 bg-[#55E6A5]/12 px-3.5 text-xs font-semibold text-[#55E6A5] transition hover:bg-[#55E6A5]/20"
            >
              <Play className="size-3.5" aria-hidden="true" />
              {isPlaying ? "Pause" : stageIndex === SIM_STAGES.length - 1 ? "Replay" : "Auto-Play"}
            </button>
            <button
              type="button"
              onClick={() => handleSelectStage(Math.min(SIM_STAGES.length - 1, stageIndex + 1))}
              disabled={stageIndex === SIM_STAGES.length - 1}
              aria-label="Next stage"
              className="inline-flex min-h-10 items-center gap-1 rounded-lg border border-[#1E352D] bg-[#111C18] px-3 text-xs font-medium text-[#EDF7F1] transition hover:border-[#2E5245] disabled:cursor-not-allowed disabled:opacity-45"
            >
              Next
              <ChevronRight className="size-4" aria-hidden="true" />
            </button>
            <button
              type="button"
              onClick={handleReset}
              aria-label="Reset simulation to stage 1"
              className="inline-flex min-h-10 items-center gap-1.5 rounded-lg border border-[#1E352D] bg-[#111C18] px-3 text-xs text-[#A5BBAE] transition hover:border-[#2E5245] hover:text-[#EDF7F1]"
            >
              <RotateCcw className="size-3.5" aria-hidden="true" />
              Reset
            </button>
          </div>
        </div>

        {/* 11-Stage selector strip */}
        <div
          role="group"
          aria-label="Simulation lifecycle stages"
          className="mt-6 grid grid-cols-2 gap-1.5 sm:grid-cols-4 lg:grid-cols-11"
        >
          {SIM_STAGES.map((item, idx) => {
            const active = idx === stageIndex;
            return (
              <button
                key={item.step}
                type="button"
                aria-current={active ? "step" : undefined}
                onClick={() => handleSelectStage(idx)}
                className={`min-h-11 rounded-lg border px-2 py-1.5 text-left transition ${
                  active
                    ? "border-[#55E6A5] bg-[#16251F] text-[#EDF7F1]"
                    : idx < stageIndex
                    ? "border-[#1E352D] bg-[#111C18]/80 text-[#A5BBAE] hover:border-[#2E5245]"
                    : "border-[#1E352D] bg-[#0B1210] text-[#7D9487] hover:border-[#2E5245] hover:text-[#A5BBAE]"
                }`}
              >
                <span
                  className={`block font-mono text-[10px] ${
                    active ? "text-[#55E6A5]" : "text-[#7D9487]"
                  }`}
                >
                  {String(item.step).padStart(2, "0")}
                </span>
                <span className="mt-0.5 block truncate text-[11px] font-medium">
                  {item.shortLabel}
                </span>
              </button>
            );
          })}
        </div>

        {/* Main Workspace Split */}
        <div className="mt-6 grid gap-6 lg:grid-cols-12">
          {/* Left: Interactive SVG Dependency & Revision Graph */}
          <div className="min-w-0 rounded-2xl border border-[#1E352D] bg-[#111C18] p-4 sm:p-5 lg:col-span-7">
            <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[#1E352D] pb-3">
              <div>
                <span className="font-mono text-[11px] uppercase tracking-wider text-[#55E6A5]">
                  Stage {stage.step} / 11 · {stage.phase}
                </span>
                <h3 className="mt-0.5 text-base font-semibold text-[#EDF7F1]" aria-live="polite">
                  {stage.title}
                </h3>
              </div>
              <span className="rounded bg-[#070D0B] px-2.5 py-1 font-mono text-xs text-[#A5BBAE]">
                {stage.sourceRevision}
              </span>
            </div>

            <p className="mt-3 text-sm leading-relaxed text-[#A5BBAE]" aria-live="polite">
              {stage.summary}
            </p>

            {/* SVG Graph */}
            <div className="mt-4 overflow-hidden rounded-xl border border-[#1E352D] bg-[#070D0B] p-2">
              <svg
                viewBox="0 0 640 315"
                className="h-auto w-full"
                role="img"
                aria-label={`Context integrity graph at stage ${stage.step}: ${stage.title}`}
              >
                <defs>
                  <marker id="sim-arrow" markerWidth="7" markerHeight="7" refX="6" refY="3.5" orient="auto">
                    <path d="M0,0 L7,3.5 L0,7 z" fill="#466859" />
                  </marker>
                  <marker id="sim-arrow-warn" markerWidth="7" markerHeight="7" refX="6" refY="3.5" orient="auto">
                    <path d="M0,0 L7,3.5 L0,7 z" fill="#FFB66C" />
                  </marker>
                </defs>

                {/* Edges */}
                {/* source -> auth_signing (VERIFIED_AGAINST) */}
                <line
                  x1="150"
                  y1="82"
                  x2="232"
                  y2="82"
                  stroke={stage.nodes.auth_signing.state === "stale" ? "#FFB66C" : "#2E5245"}
                  strokeWidth={stage.nodes.auth_signing.state === "stale" ? "2.2" : "1.5"}
                  markerEnd={stage.nodes.auth_signing.state === "stale" ? "url(#sim-arrow-warn)" : "url(#sim-arrow)"}
                />
                <text x="191" y="72" textAnchor="middle" fill="#7D9487" fontSize="9.5" fontFamily="JetBrains Mono, monospace">
                  evidence
                </text>

                {/* auth_signing -> jwt_middleware (requires) */}
                <line
                  x1="364"
                  y1="82"
                  x2="452"
                  y2="82"
                  stroke={stage.highlightEdges ? "#FFB66C" : "#2E5245"}
                  strokeWidth={stage.highlightEdges ? "2.4" : "1.5"}
                  markerEnd={stage.highlightEdges ? "url(#sim-arrow-warn)" : "url(#sim-arrow)"}
                />
                <text x="408" y="72" textAnchor="middle" fill="#A5BBAE" fontSize="9.5" fontFamily="JetBrains Mono, monospace">
                  requires
                </text>

                {/* jwt_middleware -> deploy_runbook (derived_from) */}
                <line
                  x1="528"
                  y1="108"
                  x2="528"
                  y2="165"
                  stroke={stage.highlightEdges ? "#FFB66C" : "#2E5245"}
                  strokeWidth={stage.highlightEdges ? "2.2" : "1.5"}
                  markerEnd={stage.highlightEdges ? "url(#sim-arrow-warn)" : "url(#sim-arrow)"}
                />
                <text x="536" y="140" fill="#A5BBAE" fontSize="9.5" fontFamily="JetBrains Mono, monospace">
                  derived_from
                </text>

                {/* auth_signing -> onboarding_guide (references - dashed non-propagating) */}
                <path
                  d="M 278 108 L 210 185"
                  fill="none"
                  stroke="#365749"
                  strokeWidth="1.5"
                  strokeDasharray="5 4"
                  markerEnd="url(#sim-arrow)"
                />
                <text x="164" y="146" textAnchor="middle" fill="#55E6A5" fontSize="9.5" fontFamily="JetBrains Mono, monospace">
                  references (safe)
                </text>

                {/* jwt_middleware -> dec_gateway_jwt (USED_CONTEXT) */}
                <path
                  d="M 476 108 L 368 232"
                  fill="none"
                  stroke={effectiveDecisionState === "remediation_required" ? "#EF6767" : "#2E5245"}
                  strokeWidth={effectiveDecisionState === "remediation_required" ? "2.2" : "1.5"}
                  markerEnd="url(#sim-arrow)"
                />
                <text x="394" y="216" textAnchor="end" fill="#A5BBAE" fontSize="9.5" fontFamily="JetBrains Mono, monospace">
                  USED_CONTEXT
                </text>

                {/* Optional historical SUPERSEDES lineage node on steps 9-11 */}
                {stage.showSupersedesNode && (
                  <g>
                    <path
                      d="M 296 108 L 296 168"
                      fill="none"
                      stroke="#55E6A5"
                      strokeWidth="1.5"
                      strokeDasharray="3 3"
                      markerEnd="url(#sim-arrow)"
                    />
                    <rect
                      x="226"
                      y="170"
                      width="140"
                      height="38"
                      rx="8"
                      fill="#0F1613"
                      stroke="#567065"
                      strokeDasharray="4 3"
                    />
                    <text x="236" y="187" fill="#A5BBAE" fontSize="10" fontFamily="JetBrains Mono, monospace">
                      auth_signing_v1
                    </text>
                    <text x="236" y="200" fill="#7D9487" fontSize="9" fontFamily="JetBrains Mono, monospace">
                      superseded · preserved
                    </text>
                  </g>
                )}

                {/* Node boxes */}
                {(
                  [
                    { spec: stage.nodes.source, x: 16, y: 54, w: 134, h: 56 },
                    { spec: stage.nodes.auth_signing, x: 232, y: 54, w: 132, h: 56 },
                    { spec: stage.nodes.jwt_middleware, x: 452, y: 54, w: 156, h: 56 },
                    { spec: stage.nodes.deploy_runbook, x: 452, y: 168, w: 156, h: 56 },
                    { spec: stage.nodes.onboarding_guide, x: 32, y: 186, w: 164, h: 56 },
                    {
                      spec: { ...stage.nodes.dec_gateway_jwt, state: effectiveDecisionState },
                      x: 242,
                      y: 234,
                      w: 186,
                      h: 62,
                    },
                  ] as const
                ).map(({ spec, x, y, w, h }) => {
                  const clr = stateColors(spec.state);
                  return (
                    <g key={spec.id}>
                      <rect x={x} y={y} width={w} height={h} rx="10" fill={clr.fill} stroke={clr.stroke} strokeWidth="1.75" />
                      <circle cx={x + 14} cy={y + 18} r="4.5" fill={clr.badge} />
                      <text x={x + 25} y={y + 21} fill="#EDF7F1" fontSize="11.5" fontWeight="600" fontFamily="JetBrains Mono, monospace">
                        {spec.label}
                      </text>
                      <text x={x + 14} y={y + 40} fill={clr.text} fontSize="9.5" fontFamily="JetBrains Mono, monospace">
                        {spec.sublabel}
                      </text>
                    </g>
                  );
                })}
              </svg>
            </div>

            {/* Stage 11 Explicit Execute Remediation Control */}
            {stage.step === 11 && (
              <div className="mt-4 flex flex-wrap items-center justify-between gap-3 rounded-xl border border-[#EF6767]/40 bg-[#EF6767]/10 px-4 py-3">
                <div className="flex items-start gap-2.5 text-xs">
                  <ShieldAlert className="mt-0.5 size-4 shrink-0 text-[#EF6767]" aria-hidden="true" />
                  <div>
                    <span className="font-semibold text-[#EDF7F1]">
                      {decisionRemediated
                        ? "Executed decision remediated explicitly."
                        : "Execution Governance Gate: dec_gateway_jwt remains remediation_required."}
                    </span>
                    <p className="mt-0.5 text-[#A5BBAE]">
                      {decisionRemediated
                        ? "remediate_decision() recorded operator confirmation while keeping historical rev 1 audit linkage immutable."
                        : "Claim repairs never silently dismiss prior production deployments."}
                    </p>
                  </div>
                </div>
                <button
                  type="button"
                  onClick={() => setDecisionRemediated((v) => !v)}
                  className="min-h-9 rounded-lg border border-[#55E6A5]/50 bg-[#0B1210] px-3 font-mono text-xs font-semibold text-[#55E6A5] transition hover:bg-[#16251f]"
                >
                  {decisionRemediated ? "Undo simulated remediation" : "Simulate remediate_decision()"}
                </button>
              </div>
            )}
          </div>

          {/* Right: Policy Retrieval Output + Source Diff + State Log */}
          <div className="flex min-w-0 flex-col gap-4 lg:col-span-5">
            {/* Interactive Retrieval Policy Toggle */}
            <div className="rounded-2xl border border-[#1E352D] bg-[#111C18] p-4 sm:p-5">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className="font-mono text-xs uppercase tracking-wider text-[#A5BBAE]">
                  Retrieval Policy Filter
                </span>
                <div role="group" aria-label="Retrieval policy mode" className="inline-flex rounded-lg border border-[#1E352D] bg-[#0B1210] p-1">
                  <button
                    type="button"
                    aria-pressed={policy === "strict"}
                    onClick={() => setPolicy("strict")}
                    className={`rounded-md px-2.5 py-1 font-mono text-xs font-medium transition ${
                      policy === "strict"
                        ? "bg-[#55E6A5] text-[#0B1210]"
                        : "text-[#A5BBAE] hover:text-[#EDF7F1]"
                    }`}
                  >
                    STRICT
                  </button>
                  <button
                    type="button"
                    aria-pressed={policy === "advisory"}
                    onClick={() => setPolicy("advisory")}
                    className={`rounded-md px-2.5 py-1 font-mono text-xs font-medium transition ${
                      policy === "advisory"
                        ? "bg-[#FFB66C] text-[#0B1210]"
                        : "text-[#A5BBAE] hover:text-[#EDF7F1]"
                    }`}
                  >
                    ADVISORY
                  </button>
                </div>
              </div>

              <div className="mt-3 space-y-2">
                {claimsList.map((claim) => {
                  const blocked = claim.state !== "verified" && policy === "strict";
                  const flagged = claim.state !== "verified" && policy === "advisory";
                  return (
                    <div
                      key={claim.id}
                      className={`flex items-center justify-between gap-2 rounded-lg border px-3 py-2 font-mono text-xs ${
                        blocked
                          ? "border-[#EF6767]/35 bg-[#070D0B] text-[#7D9487]"
                          : flagged
                          ? "border-[#FFB66C]/45 bg-[#FFB66C]/8 text-[#FFB66C]"
                          : "border-[#1E352D] bg-[#070D0B] text-[#EDF7F1]"
                      }`}
                    >
                      <span className="truncate">{claim.label}</span>
                      <span className="shrink-0 text-[11px]">
                        {blocked ? "WITHHELD" : flagged ? "[STALE WARNING]" : "ELIGIBLE"}
                      </span>
                    </div>
                  );
                })}
              </div>

              <div className="mt-3 flex items-center justify-between text-xs text-[#A5BBAE]">
                <span className="inline-flex items-center gap-1.5">
                  {withheldCount > 0 ? (
                    <ShieldCheck className="size-3.5 text-[#55E6A5]" aria-hidden="true" />
                  ) : (
                    <CheckCircle2 className="size-3.5 text-[#55E6A5]" aria-hidden="true" />
                  )}
                  {policy === "strict"
                    ? `${withheldCount} stale claim${withheldCount === 1 ? "" : "s"} blocked from model context`
                    : `${claimsList.filter((c) => c.state !== "verified").length} stale claims returned with explicit integrity tags`}
                </span>
              </div>
            </div>

            {/* Revision / Edge Diff Panel */}
            <div className="rounded-2xl border border-[#1E352D] bg-[#070D0B] p-4 sm:p-5">
              <div className="flex items-center gap-2 font-mono text-xs text-[#A5BBAE]">
                <GitBranch className="size-3.5 text-[#55E6A5]" aria-hidden="true" />
                <span>Revision &amp; Graph Diff</span>
              </div>
              <div className="mt-3 space-y-1.5 font-mono text-xs">
                {stage.diffLines.map((line, idx) => (
                  <div
                    key={idx}
                    className={`rounded px-2 py-1 ${
                      line.type === "add"
                        ? "bg-[#55E6A5]/10 text-[#55E6A5]"
                        : line.type === "del"
                        ? "bg-[#EF6767]/10 text-[#EF6767]"
                        : "text-[#A5BBAE]"
                    }`}
                  >
                    {line.text}
                  </div>
                ))}
              </div>
            </div>

            {/* Transition Log */}
            <div className="rounded-2xl border border-[#1E352D] bg-[#111C18] p-4 sm:p-5">
              <div className="flex items-center gap-2 font-mono text-[11px] uppercase tracking-wider text-[#A5BBAE]">
                <AlertTriangle className="size-3.5 text-[#FFB66C]" aria-hidden="true" />
                <span>Deterministic Event Log</span>
              </div>
              <div className="mt-2.5 flex items-start gap-2 font-mono text-xs text-[#EDF7F1]" aria-live="polite">
                <ArrowRight className="mt-0.5 size-3.5 shrink-0 text-[#55E6A5]" aria-hidden="true" />
                <span>{stage.logEntry}</span>
              </div>
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}
