import { useState } from "react";
import { ArrowRight, CheckCircle2, AlertTriangle, RotateCcw, ShieldCheck, ShieldAlert } from "lucide-react";

type SimStage = 0 | 1 | 2 | 3;
type SimPolicy = "STRICT" | "ADVISORY";

interface SimNodeState {
  id: string;
  kind: "Source" | "Claim" | "Decision";
  statement: string;
  status: "verified" | "stale" | "superseded" | "remediation_required" | "remediated";
  detail: string;
}

const STAGE_META: { step: SimStage; label: string; summary: string }[] = [
  {
    step: 0,
    label: "1. Verified Baseline",
    summary: "Every active claim is grounded against source revision rev_auth_v1 and eligible for strict retrieval.",
  },
  {
    step: 1,
    label: "2. Source Drift",
    summary:
      "src_auth_spec updates to rev_auth_v2 (RS256 -> EdDSA). Only requires dependents cascade stale; references stay verified and executed decision dec_gateway_rollout is flagged remediation_required.",
  },
  {
    step: 2,
    label: "3. Policy Gate & Repair Preview",
    summary:
      "STRICT retrieval withholds ctx_auth_signing and ctx_session_rule while returning unaffected ctx_audit_note. propose_repair previews the revision diff and downstream blast radius before committing.",
  },
  {
    step: 3,
    label: "4. Selective Repair & Remediate",
    summary:
      "ctx_auth_signing_v2 and ctx_session_rule_v2 supersede prior claims via SUPERSEDES edges. Executed decision dec_gateway_rollout records remediation without erasing historical USED_CONTEXT.",
  },
];

function getNodesForStage(stage: SimStage): SimNodeState[] {
  if (stage === 0) {
    return [
      {
        id: "src_auth_spec",
        kind: "Source",
        statement: "Auth Spec §Signing (rev_auth_v1): Gateway tokens signed with RS256.",
        status: "verified",
        detail: "Active revision rev_auth_v1 · hash 4f9a2c",
      },
      {
        id: "ctx_auth_signing",
        kind: "Claim",
        statement: "API gateway signs access tokens using RS256 keys.",
        status: "verified",
        detail: "VERIFIED_AGAINST src_auth_spec#Signing · confidence 0.94",
      },
      {
        id: "ctx_session_rule",
        kind: "Claim",
        statement: "Edge verify middleware loads RS256 JWKS keys on startup.",
        status: "verified",
        detail: "DEPENDS_ON [requires] -> ctx_auth_signing",
      },
      {
        id: "ctx_audit_note",
        kind: "Claim",
        statement: "SOC2 audit log cites Auth Spec in quarterly architecture index.",
        status: "verified",
        detail: "DEPENDS_ON [references] -> ctx_auth_signing (non-propagating)",
      },
      {
        id: "dec_gateway_rollout",
        kind: "Decision",
        statement: "Deployed production gateway cluster v1.8 using RS256 verifier.",
        status: "verified",
        detail: "executed · USED_CONTEXT -> ctx_auth_signing",
      },
    ];
  }

  if (stage === 1 || stage === 2) {
    return [
      {
        id: "src_auth_spec",
        kind: "Source",
        statement: "Auth Spec §Signing (rev_auth_v2): Gateway tokens migrated to EdDSA.",
        status: "verified",
        detail: "Updated revision rev_auth_v2 · hash 9d14b0 (+1 section changed)",
      },
      {
        id: "ctx_auth_signing",
        kind: "Claim",
        statement: "API gateway signs access tokens using RS256 keys.",
        status: "stale",
        detail: "Directly invalidated by rev_auth_v2 diff in §Signing",
      },
      {
        id: "ctx_session_rule",
        kind: "Claim",
        statement: "Edge verify middleware loads RS256 JWKS keys on startup.",
        status: "stale",
        detail: "Cascaded stale via requires -> ctx_auth_signing",
      },
      {
        id: "ctx_audit_note",
        kind: "Claim",
        statement: "SOC2 audit log cites Auth Spec in quarterly architecture index.",
        status: "verified",
        detail: "Preserved verified (references edge never propagates invalidation)",
      },
      {
        id: "dec_gateway_rollout",
        kind: "Decision",
        statement: "Deployed production gateway cluster v1.8 using RS256 verifier.",
        status: "remediation_required",
        detail: "executed · historical USED_CONTEXT frozen · flagged for operator review",
      },
    ];
  }

  return [
    {
      id: "src_auth_spec",
      kind: "Source",
      statement: "Auth Spec §Signing (rev_auth_v2): Gateway tokens migrated to EdDSA.",
      status: "verified",
      detail: "Active revision rev_auth_v2 · HAS_REVISION chain intact",
    },
    {
      id: "ctx_auth_signing_v2",
      kind: "Claim",
      statement: "API gateway signs access tokens using EdDSA keys.",
      status: "verified",
      detail: "SUPERSEDES ctx_auth_signing (prior claim preserved as superseded)",
    },
    {
      id: "ctx_session_rule_v2",
      kind: "Claim",
      statement: "Edge verify middleware loads EdDSA JWKS keys on startup.",
      status: "verified",
      detail: "SUPERSEDES ctx_session_rule · requires -> ctx_auth_signing_v2",
    },
    {
      id: "ctx_audit_note",
      kind: "Claim",
      statement: "SOC2 audit log cites Auth Spec in quarterly architecture index.",
      status: "verified",
      detail: "Zero unnecessary churn across entire cycle",
    },
    {
      id: "dec_gateway_rollout",
      kind: "Decision",
      statement: "Deployed production gateway cluster v1.8 using RS256 verifier.",
      status: "remediated",
      detail: "remediated · rotated prod keys & linked ctx_auth_signing historical audit",
    },
  ];
}

function badgeClasses(status: SimNodeState["status"]): string {
  switch (status) {
    case "verified":
    case "remediated":
      return "border-[#55E6A5]/40 bg-[#55E6A5]/15 text-[#55E6A5]";
    case "stale":
      return "border-[#FFB66C]/45 bg-[#FFB66C]/15 text-[#FFB66C]";
    case "remediation_required":
      return "border-[#EF6767]/50 bg-[#EF6767]/15 text-[#EF6767]";
    case "superseded":
      return "border-[#9AB4AA]/40 bg-[#16251F] text-[#CFE0D9]";
  }
}

export function DriftSimulation() {
  const [stage, setStage] = useState<SimStage>(0);
  const [policy, setPolicy] = useState<SimPolicy>("STRICT");

  const nodes = getNodesForStage(stage);
  const claimNodes = nodes.filter((n) => n.kind === "Claim");
  const returnedClaims =
    policy === "STRICT"
      ? claimNodes.filter((n) => n.status === "verified")
      : claimNodes;
  const withheldCount = claimNodes.length - returnedClaims.length;

  return (
    <div className="rounded-2xl border border-[#2E5245] bg-[#101B17] p-5 sm:p-7">
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[#1F372E] pb-4">
        <div className="flex flex-wrap items-center gap-2.5">
          <span className="inline-flex items-center gap-1.5 rounded-full border border-[#FFB66C]/45 bg-[#FFB66C]/12 px-3 py-1 font-mono text-xs font-medium text-[#FFB66C]">
            CLIENT-SIDE SIMULATION
          </span>
          <span className="text-xs text-[#9AB4AA]">
            Deterministic browser state model mirroring Reval semantics (no local files or backend connected)
          </span>
        </div>

        <button
          type="button"
          onClick={() => setStage(0)}
          className="inline-flex min-h-11 items-center gap-1.5 rounded-lg border border-[#2E5245] bg-[#16251F] px-3 py-1.5 text-xs font-medium text-[#F1FAF5] hover:border-[#55E6A5]/60"
        >
          <RotateCcw className="h-3.5 w-3.5 text-[#55E6A5]" aria-hidden="true" />
          Reset simulation
        </button>
      </div>

      {/* Stage selector */}
      <div className="mt-4 grid grid-cols-1 gap-2 sm:grid-cols-2 lg:grid-cols-4" role="group" aria-label="Simulation lifecycle steps">
        {STAGE_META.map((item) => {
          const active = stage === item.step;
          return (
            <button
              key={item.step}
              type="button"
              onClick={() => setStage(item.step)}
              aria-pressed={active}
              className={`min-h-11 rounded-xl border px-3.5 py-2.5 text-left text-sm font-medium transition-colors ${
                active
                  ? "border-[#55E6A5] bg-[#16251F] text-[#F1FAF5]"
                  : "border-[#1F372E] bg-[#0B1210]/70 text-[#9AB4AA] hover:border-[#2E5245] hover:text-[#F1FAF5]"
              }`}
            >
              <span className="block font-mono text-xs text-[#55E6A5]">
                Step {item.step + 1} / 4
              </span>
              <span className="mt-0.5 block">{item.label.replace(/^\d+\.\s*/, "")}</span>
            </button>
          );
        })}
      </div>

      <p className="mt-4 rounded-xl border border-[#1F372E] bg-[#0B1210]/75 px-4 py-3 text-sm text-[#CFE0D9]">
        <strong className="text-[#F1FAF5]">State summary: </strong>
        {STAGE_META[stage].summary}
      </p>

      <div className="mt-5 grid gap-5 lg:grid-cols-12">
        {/* Left: Graph node state list */}
        <div className="min-w-0 space-y-2.5 lg:col-span-7">
          <div className="flex items-center justify-between">
            <h3 className="font-mono text-xs font-semibold uppercase tracking-wider text-[#9AB4AA]">
              Relate Graph State ({nodes.length} nodes)
            </h3>
            <span className="font-mono text-xs text-[#9AB4AA]">Single-file .rl topology</span>
          </div>

          {nodes.map((node) => (
            <div
              key={node.id}
              className="rounded-xl border border-[#1F372E] bg-[#0B1210]/85 p-3.5"
            >
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  <span className="rounded bg-[#16251F] px-2 py-0.5 font-mono text-[11px] font-medium text-[#9AB4AA]">
                    {node.kind}
                  </span>
                  <code className="text-xs font-semibold text-[#F1FAF5]">{node.id}</code>
                </div>
                <span
                  className={`inline-flex items-center gap-1 rounded-full border px-2.5 py-0.5 font-mono text-[11px] font-semibold ${badgeClasses(
                    node.status
                  )}`}
                >
                  {node.status === "verified" || node.status === "remediated" ? (
                    <CheckCircle2 className="h-3 w-3" aria-hidden="true" />
                  ) : (
                    <AlertTriangle className="h-3 w-3" aria-hidden="true" />
                  )}
                  {node.status}
                </span>
              </div>
              <p className="mt-2 text-sm text-[#CFE0D9]">{node.statement}</p>
              <p className="mt-1 font-mono text-xs text-[#9AB4AA]">{node.detail}</p>
            </div>
          ))}
        </div>

        {/* Right: Policy Retrieval Output + Repair Diff */}
        <div className="min-w-0 space-y-4 lg:col-span-5">
          <div className="rounded-xl border border-[#1F372E] bg-[#0B1210]/85 p-4">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                {policy === "STRICT" ? (
                  <ShieldCheck className="h-4 w-4 text-[#55E6A5]" aria-hidden="true" />
                ) : (
                  <ShieldAlert className="h-4 w-4 text-[#FFB66C]" aria-hidden="true" />
                )}
                <span className="font-mono text-xs font-semibold uppercase tracking-wider text-[#F1FAF5]">
                  Retrieval Gate Preview
                </span>
              </div>
              <div className="inline-flex rounded-lg border border-[#1F372E] bg-[#101B17] p-0.5" role="group" aria-label="Retrieval policy toggle">
                {(["STRICT", "ADVISORY"] as const).map((p) => (
                  <button
                    key={p}
                    type="button"
                    onClick={() => setPolicy(p)}
                    aria-pressed={policy === p}
                    className={`min-h-9 rounded-md px-2.5 font-mono text-xs font-semibold ${
                      policy === p
                        ? "bg-[#55E6A5] text-[#0B1210]"
                        : "text-[#9AB4AA] hover:text-[#F1FAF5]"
                    }`}
                  >
                    {p}
                  </button>
                ))}
              </div>
            </div>

            <div className="mt-3 font-mono text-xs text-[#9AB4AA]">
              rv.retrieve("token signing policy", policy={policy})
            </div>

            <div className="mt-3 space-y-2">
              {returnedClaims.map((c) => (
                <div
                  key={c.id}
                  className="flex items-start justify-between gap-2 rounded-lg border border-[#1F372E] bg-[#101B17] px-3 py-2 text-xs"
                >
                  <div className="min-w-0">
                    <code className="font-semibold text-[#F1FAF5]">{c.id}</code>
                    <p className="mt-0.5 text-[#CFE0D9]">{c.statement}</p>
                  </div>
                  <span
                    className={`shrink-0 rounded border px-1.5 py-0.5 font-mono text-[10px] ${badgeClasses(
                      c.status
                    )}`}
                  >
                    {c.status}
                  </span>
                </div>
              ))}
            </div>

            <div className="mt-3 rounded-lg border border-[#1F372E] bg-[#16251F]/60 px-3 py-2 font-mono text-xs">
              {policy === "STRICT" && withheldCount > 0 ? (
                <span className="text-[#FFB66C]">
                  STRICT GATE: withheld {withheldCount} stale claim(s) from agent context. Returned {returnedClaims.length} verified claim(s).
                </span>
              ) : policy === "ADVISORY" && (stage === 1 || stage === 2) ? (
                <span className="text-[#FFB66C]">
                  ADVISORY WARNING: returning 2 stale claim(s) explicitly flagged with staleness metadata.
                </span>
              ) : (
                <span className="text-[#55E6A5]">
                  0 stale claims exposed · availability {(returnedClaims.length / claimNodes.length).toFixed(2)}
                </span>
              )}
            </div>
          </div>

          <div className="rounded-xl border border-[#1F372E] bg-[#0B1210]/85 p-4">
            <h4 className="font-mono text-xs font-semibold uppercase tracking-wider text-[#F1FAF5]">
              {stage === 2
                ? "Non-Binding Repair Preview (propose_repair)"
                : stage === 3
                ? "Immutable Lineage Recorded"
                : "Source Revision & Lineage Inspector"}
            </h4>
            <pre className="mt-2 overflow-x-auto rounded-lg border border-[#1F372E] bg-[#070C0A] p-3 font-mono text-xs leading-relaxed text-[#CFE0D9]">
              {stage === 0
                ? `# No drift detected against rev_auth_v1\nsection: §Signing\nalgorithm: RS256`
                : stage === 1
                ? `--- src_auth_spec:rev_auth_v1\n+++ src_auth_spec:rev_auth_v2\n- Gateway tokens signed with RS256.\n+ Gateway tokens migrated to EdDSA.`
                : stage === 2
                ? `proposal_method: deterministic_section_match\nproposed_claim: "API gateway signs access tokens using EdDSA."\ndownstream_dependents: ["ctx_session_rule"]\nunaffected_references: ["ctx_audit_note"]\nexecuted_remediation: ["dec_gateway_rollout"]`
                : `ctx_auth_signing_v2 -[:SUPERSEDES]-> ctx_auth_signing\nctx_session_rule_v2 -[:SUPERSEDES]-> ctx_session_rule\ndec_gateway_rollout.integrity_status = "remediated"`}
            </pre>

            <div className="mt-3 flex justify-end">
              {stage < 3 ? (
                <button
                  type="button"
                  onClick={() => setStage((s) => (s < 3 ? ((s + 1) as SimStage) : s))}
                  className="inline-flex min-h-11 items-center gap-1.5 rounded-lg bg-[#55E6A5] px-4 py-2 text-xs font-semibold text-[#0B1210] hover:bg-[#6DF0B7]"
                >
                  Advance to Step {stage + 2}
                  <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
                </button>
              ) : (
                <button
                  type="button"
                  onClick={() => setStage(0)}
                  className="inline-flex min-h-11 items-center gap-1.5 rounded-lg border border-[#55E6A5] px-4 py-2 text-xs font-semibold text-[#55E6A5] hover:bg-[#55E6A5]/10"
                >
                  Replay cycle
                  <RotateCcw className="h-3.5 w-3.5" aria-hidden="true" />
                </button>
              )}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
