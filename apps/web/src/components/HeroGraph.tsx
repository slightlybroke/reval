import { useState } from "react";
import { AlertTriangle, CheckCircle2, FileCode2, GitCommitHorizontal, ShieldCheck } from "lucide-react";

type HeroScenario = "before" | "after";
type HeroNodeKey = "source" | "signing" | "gateway" | "onboarding" | "decision";

interface HeroNodeInfo {
  id: HeroNodeKey;
  codeId: string;
  kind: string;
  label: string;
  beforeStatus: "verified";
  afterStatus: "verified" | "stale" | "remediation_required";
  beforeDetail: string;
  afterDetail: string;
  edgeLabel: string;
}

const HERO_NODES: Record<HeroNodeKey, HeroNodeInfo> = {
  source: {
    id: "source",
    codeId: "auth-spec",
    kind: "Source Rev",
    label: "Authentication Spec",
    beforeStatus: "verified",
    afterStatus: "verified",
    beforeDetail: "rev_auth_v1: Tokens signed with HS256 shared secret.",
    afterDetail: "rev_auth_v2: §Signing changed HS256 -> RS256 JWKS (HAS_REVISION).",
    edgeLabel: "VERIFIED_AGAINST -> Claim",
  },
  signing: {
    id: "signing",
    codeId: "ctx_auth_signing",
    kind: "Claim",
    label: "JWT Signing Algorithm",
    beforeStatus: "verified",
    afterStatus: "stale",
    beforeDetail: "verified · fresh · confidence 0.94 (HS256 active)",
    afterDetail: "stale · directly invalidated by rev_auth_v2 diff in §Signing",
    edgeLabel: "propagates outbound requires",
  },
  gateway: {
    id: "gateway",
    codeId: "ctx_token_validation",
    kind: "Claim",
    label: "Gateway Middleware Rule",
    beforeStatus: "verified",
    afterStatus: "stale",
    beforeDetail: "verified · relies on ctx_auth_signing via DERIVED_FROM",
    afterDetail: "stale · cascaded via DERIVED_FROM · blocked by STRICT retrieval",
    edgeLabel: "USED_CONTEXT -> Decision",
  },
  onboarding: {
    id: "onboarding",
    codeId: "ctx_onboarding_ref",
    kind: "Claim",
    label: "Onboarding Guide Citation",
    beforeStatus: "verified",
    afterStatus: "verified",
    beforeDetail: "verified · cites auth-spec via non-propagating REFERENCES",
    afterDetail: "verified · spared (REFERENCES never triggers automatic invalidation)",
    edgeLabel: "non-propagating citation",
  },
  decision: {
    id: "decision",
    codeId: "dec_gateway_jwt",
    kind: "Decision",
    label: "Production Middleware Rollout",
    beforeStatus: "verified",
    afterStatus: "remediation_required",
    beforeDetail: "executed · integrity verified under HS256 assumption",
    afterDetail: "executed · remediation_required · original USED_CONTEXT audit retained",
    edgeLabel: "requires explicit remediate()",
  },
};

function statusToken(status: "verified" | "stale" | "remediation_required") {
  if (status === "verified") {
    return { stroke: "#55E6A5", bg: "#112820", pillText: "#55E6A5", tag: "verified" };
  }
  if (status === "stale") {
    return { stroke: "#FFB66C", bg: "#261E14", pillText: "#FFB66C", tag: "stale" };
  }
  return { stroke: "#EF6767", bg: "#2B1718", pillText: "#EF6767", tag: "remediation" };
}

export function HeroGraph() {
  const [mode, setMode] = useState<HeroScenario>("after");
  const [selected, setSelected] = useState<HeroNodeKey>("gateway");

  const activeInfo = HERO_NODES[selected];
  const nodeStatus = (k: HeroNodeKey) =>
    mode === "before" ? HERO_NODES[k].beforeStatus : HERO_NODES[k].afterStatus;

  const boxProps = (key: HeroNodeKey, x: number, y: number, w: number, h: number) => {
    const st = statusToken(nodeStatus(key));
    const isSel = selected === key;
    return {
      x,
      y,
      w,
      h,
      st,
      isSel,
    };
  };

  const nodes = [
    boxProps("source", 20, 118, 162, 74),
    boxProps("signing", 226, 118, 168, 74),
    boxProps("gateway", 442, 42, 178, 74),
    boxProps("onboarding", 442, 200, 178, 74),
    boxProps("decision", 442, 121, 178, 70),
  ];
  void nodes;

  return (
    <div className="rounded-2xl border border-[#1E352D] bg-[#111C18] p-4 sm:p-5">
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[#1E352D] pb-3">
        <div className="flex items-center gap-2">
          <GitCommitHorizontal className="h-4 w-4 text-[#55E6A5]" aria-hidden="true" />
          <span className="font-mono text-xs font-semibold text-[#EDF7F1]">
            Relate Context Integrity Graph
          </span>
        </div>

        <div
          className="inline-flex rounded-lg border border-[#1E352D] bg-[#0B1210] p-0.5"
          role="group"
          aria-label="Hero graph drift preview state"
        >
          {(
            [
              { id: "before", label: "Baseline (v1)" },
              { id: "after", label: "After Drift (v2)" },
            ] as const
          ).map((opt) => (
            <button
              key={opt.id}
              type="button"
              onClick={() => setMode(opt.id)}
              aria-pressed={mode === opt.id}
              className={`min-h-9 rounded-md px-2.5 font-mono text-xs font-medium ${
                mode === opt.id
                  ? "bg-[#55E6A5] text-[#0B1210]"
                  : "text-[#A5BBAE] hover:text-[#EDF7F1]"
              }`}
            >
              {opt.label}
            </button>
          ))}
        </div>
      </div>

      {/* SVG semantic dependency topology */}
      <div className="mt-3 overflow-x-auto">
        <svg
          viewBox="0 0 640 310"
          className="block h-auto w-full"
          role="img"
          aria-label="Relate graph showing source revision propagating staleness to mandatory dependents and decisions while sparing informational references"
        >
          {/* Graph background subtle dots/grid */}
          <rect width="640" height="310" rx="10" fill="#080E0C" stroke="#1E352D" />

          {/* Edges */}
          {/* Source -> Signing */}
          <path
            d="M180 155 L224 155"
            stroke={mode === "after" ? "#FFB66C" : "#55E6A5"}
            strokeWidth="2"
          />
          <text x="202" y="146" textAnchor="middle" fill="#A5BBAE" fontSize="9" fontFamily="JetBrains Mono, monospace">
            {mode === "after" ? "v2 diff" : "v1"}
          </text>

          {/* Signing -> Gateway (DERIVED_FROM propagating) */}
          <path
            d="M394 140 C418 140, 418 68, 442 68"
            fill="none"
            stroke={mode === "after" ? "#FFB66C" : "#55E6A5"}
            strokeWidth="2"
          />
          <text x="410" y="70" textAnchor="end" fill="#FFB66C" fontSize="9" fontFamily="JetBrains Mono, monospace">
            derived
          </text>

          {/* Gateway -> Decision (USED_CONTEXT) */}
          <path
            d="M531 106 L531 124"
            fill="none"
            stroke={mode === "after" ? "#EF6767" : "#55E6A5"}
            strokeWidth="2"
          />

          {/* Signing -> Onboarding (REFERENCES dashed non-propagating) */}
          <path
            d="M394 170 C418 170, 418 250, 442 250"
            fill="none"
            stroke="#55E6A5"
            strokeWidth="1.75"
            strokeDasharray="5 4"
          />
          <text x="416" y="236" textAnchor="middle" fill="#55E6A5" fontSize="9" fontFamily="JetBrains Mono, monospace">
            refs
          </text>

          {/* Interactive SVG node cards */}
          {(
            [
              { key: "source", x: 18, y: 118, w: 162, h: 74 },
              { key: "signing", x: 224, y: 118, w: 170, h: 74 },
              { key: "gateway", x: 442, y: 26, w: 180, h: 76 },
              { key: "decision", x: 442, y: 124, w: 180, h: 72 },
              { key: "onboarding", x: 442, y: 214, w: 180, h: 74 },
            ] as const
          ).map(({ key, x, y, w, h }) => {
            const info = HERO_NODES[key];
            const st = statusToken(nodeStatus(key));
            const isSel = selected === key;
            return (
              <g
                key={key}
                role="button"
                tabIndex={0}
                aria-pressed={isSel}
                aria-label={`${info.label} (${info.codeId}) status ${st.tag}`}
                onClick={() => setSelected(key)}
                onKeyDown={(e) => {
                  if (e.key === "Enter" || e.key === " ") {
                    e.preventDefault();
                    setSelected(key);
                  }
                }}
                style={{ cursor: "pointer" }}
              >
                <rect
                  x={x}
                  y={y}
                  width={w}
                  height={h}
                  rx="8"
                  fill={isSel ? "#16251F" : "#111C18"}
                  stroke={isSel ? "#55E6A5" : st.stroke}
                  strokeWidth={isSel ? "2" : "1.25"}
                />
                <text
                  x={x + 12}
                  y={y + 20}
                  fill="#A5BBAE"
                  fontSize="9.5"
                  fontFamily="JetBrains Mono, monospace"
                >
                  {info.kind}
                </text>
                <rect x={x + w - 78} y={y + 8} width="68" height="17" rx="4" fill={st.bg} stroke={st.stroke} strokeOpacity="0.6" />
                <text
                  x={x + w - 44}
                  y={y + 19.5}
                  textAnchor="middle"
                  fill={st.pillText}
                  fontSize="9"
                  fontWeight="600"
                  fontFamily="JetBrains Mono, monospace"
                >
                  {st.tag}
                </text>
                <text
                  x={x + 12}
                  y={y + 42}
                  fill="#EDF7F1"
                  fontSize="12"
                  fontWeight="600"
                  fontFamily="Geist, Inter, sans-serif"
                >
                  {info.label}
                </text>
                <text
                  x={x + 12}
                  y={y + 60}
                  fill="#A5BBAE"
                  fontSize="10"
                  fontFamily="JetBrains Mono, monospace"
                >
                  {info.codeId}
                </text>
              </g>
            );
          })}
        </svg>
      </div>

      {/* Selected Node Detail Inspector + Retrieval Effect */}
      <div className="mt-3 rounded-xl border border-[#1E352D] bg-[#080E0C] p-3.5">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <FileCode2 className="h-4 w-4 text-[#55E6A5]" aria-hidden="true" />
            <code className="text-xs font-semibold text-[#EDF7F1]">{activeInfo.codeId}</code>
            <span className="font-mono text-[11px] text-[#A5BBAE]">({activeInfo.kind})</span>
          </div>
          <span
            className={`inline-flex items-center gap-1 rounded px-2 py-0.5 font-mono text-[11px] font-semibold ${
              nodeStatus(selected) === "verified"
                ? "bg-[#55E6A5]/15 text-[#55E6A5]"
                : nodeStatus(selected) === "stale"
                ? "bg-[#FFB66C]/15 text-[#FFB66C]"
                : "bg-[#EF6767]/15 text-[#EF6767]"
            }`}
          >
            {nodeStatus(selected) === "verified" ? (
              <CheckCircle2 className="h-3 w-3" aria-hidden="true" />
            ) : (
              <AlertTriangle className="h-3 w-3" aria-hidden="true" />
            )}
            {statusToken(nodeStatus(selected)).tag}
          </span>
        </div>

        <p className="mt-1.5 text-xs text-[#EDF7F1]">
          {mode === "before" ? activeInfo.beforeDetail : activeInfo.afterDetail}
        </p>

        <div className="mt-2.5 flex flex-wrap items-center justify-between gap-2 border-t border-[#1E352D] pt-2.5 font-mono text-[11px]">
          <span className="inline-flex items-center gap-1.5 text-[#A5BBAE]">
            <ShieldCheck className="h-3.5 w-3.5 text-[#55E6A5]" aria-hidden="true" />
            {mode === "before"
              ? "STRICT policy: all 3 claims eligible"
              : "STRICT gate: withholds 2 stale claims · preserves ctx_onboarding_ref"}
          </span>
          <span className="text-[#A5BBAE]">Browser semantic model (not live DB)</span>
        </div>
      </div>
    </div>
  );
}
