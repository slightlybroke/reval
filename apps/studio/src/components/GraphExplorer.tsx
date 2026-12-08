import { useEffect, useMemo, useRef, useState } from "react";
import cytoscape, { type Core } from "cytoscape";
import { Maximize2, RefreshCw } from "lucide-react";
import type { GraphSnapshot, ImpactReport, SourceItem } from "../types";
import { StatusBadge } from "./StatusBadge";

interface Props {
  graph: GraphSnapshot | null;
  sources: SourceItem[];
  impact: ImpactReport | null;
  selectedSourceImpact: string;
  onSelectSourceImpact: (sourceId: string) => void;
  onSelectNode: (nodeId: string, kind: string) => void;
}

function nodeColor(status: string, kind: string): string {
  if (kind === "source") {
    return status === "unavailable" ? "#EF6767" : "#38BDF8";
  }
  if (status === "verified" || status === "remediated") return "#55E6A5";
  if (status === "stale" || status === "disputed" || status === "needs_review") return "#FFB66C";
  if (status === "invalid" || status === "remediation_required") return "#EF6767";
  return "#739085";
}

export function GraphExplorer({
  graph,
  sources,
  impact,
  selectedSourceImpact,
  onSelectSourceImpact,
  onSelectNode,
}: Props) {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const cyRef = useRef<Core | null>(null);
  const [hideHistorical, setHideHistorical] = useState(true);
  const [layoutTick, setLayoutTick] = useState(0);

  const visibleData = useMemo(() => {
    if (!graph) return { nodes: [], edges: [] };
    const nodes = hideHistorical
      ? graph.nodes.filter((n) => !["superseded", "invalid", "archived"].includes(n.status))
      : graph.nodes;
    const nodeIds = new Set(nodes.map((n) => n.id));
    const edges = graph.edges.filter((e) => nodeIds.has(e.source) && nodeIds.has(e.target));
    return { nodes, edges };
  }, [graph, hideHistorical]);

  const impactSets = useMemo(() => {
    if (!impact) return null;
    const affected = new Set<string>([impact.source_id]);
    for (const p of impact.affected_claims) {
      for (const id of p.path_ids) affected.add(id);
    }
    for (const p of impact.flagged_decisions) {
      for (const id of p.path_ids) affected.add(id);
    }
    const unaffectedRefs = new Set<string>(impact.unaffected_references.map((p) => p.target_id));
    return { affected, unaffectedRefs };
  }, [impact]);

  useEffect(() => {
    if (!containerRef.current) return;

    const elements = [
      ...visibleData.nodes.map((n) => {
        const classes: string[] = [n.kind];
        if (impactSets) {
          if (impactSets.affected.has(n.id)) classes.push("impact-hit");
          else if (impactSets.unaffectedRefs.has(n.id)) classes.push("impact-ref");
          else classes.push("impact-dim");
        }
        return {
          data: {
            id: n.id,
            label: n.id,
            kind: n.kind,
            status: n.status,
            color: nodeColor(n.status, n.kind),
          },
          classes: classes.join(" "),
        };
      }),
      ...visibleData.edges.map((e) => {
        const classes: string[] = [e.semantics];
        if (impactSets) {
          if (impactSets.affected.has(e.source) && impactSets.affected.has(e.target) && e.semantics !== "references") {
            classes.push("impact-edge");
          } else if (e.semantics === "references" && (impactSets.unaffectedRefs.has(e.source) || impactSets.unaffectedRefs.has(e.target))) {
            classes.push("impact-ref-edge");
          } else {
            classes.push("impact-dim");
          }
        }
        return {
          data: {
            id: e.id,
            source: e.source,
            target: e.target,
            label: e.semantics === "supports_revision" ? "SUPPORTED_BY" : e.semantics,
            semantics: e.semantics,
          },
          classes: classes.join(" "),
        };
      }),
    ];

    const cy = cytoscape({
      container: containerRef.current,
      elements,
      style: [
        {
          selector: "node",
          style: {
            label: "data(label)",
            "background-color": "#13221D",
            "border-color": "data(color)",
            "border-width": 2.5,
            color: "#F1FAF5",
            "font-family": "JetBrains Mono, ui-monospace, monospace",
            "font-size": 14,
            "font-weight": 600,
            "text-valign": "bottom",
            "text-margin-y": 7,
            width: 44,
            height: 44,
            "text-background-color": "#090F0D",
            "text-background-opacity": 0.94,
            "text-background-padding": "4px",
          },
        },
        {
          selector: "node.source",
          style: { shape: "diamond", width: 46, height: 46 },
        },
        {
          selector: "node.decision",
          style: { shape: "hexagon", width: 46, height: 46 },
        },
        {
          selector: "edge",
          style: {
            width: 2.0,
            "line-color": "#386454",
            "target-arrow-color": "#386454",
            "target-arrow-shape": "triangle",
            "curve-style": "bezier",
            label: "data(label)",
            color: "#CBE0D7",
            "font-family": "JetBrains Mono, ui-monospace, monospace",
            "font-size": 11,
            "text-rotation": "autorotate",
            "text-background-color": "#090F0D",
            "text-background-opacity": 0.94,
            "text-background-padding": "3px",
          },
        },
        {
          selector: "edge.derived_from, edge.requires, edge.constrained_by",
          style: { "line-color": "#FFB66C", "target-arrow-color": "#FFB66C" },
        },
        {
          selector: "edge.references",
          style: { "line-color": "#55E6A5", "target-arrow-color": "#55E6A5", "line-style": "dashed" },
        },
        {
          selector: "edge.contradicts",
          style: { "line-color": "#EF6767", "target-arrow-color": "#EF6767", "line-style": "dotted" },
        },
        {
          selector: "edge.used_context",
          style: { "line-color": "#EF6767", "target-arrow-color": "#EF6767", width: 2.2 },
        },
        {
          selector: "edge.historical, edge.superseded_revision, edge.supersedes",
          style: { "line-color": "#445D53", "target-arrow-color": "#445D53", "line-style": "dashed", opacity: 0.65 },
        },
        {
          selector: ".impact-hit",
          style: {
            "border-width": 3.5,
            "underlay-color": "#FFB66C",
            "underlay-opacity": 0.22,
            "underlay-padding": 6,
          },
        },
        {
          selector: ".impact-ref",
          style: { "border-style": "dashed", "border-width": 2.5, "border-color": "#55E6A5" },
        },
        {
          selector: ".impact-dim",
          style: { opacity: 0.72 },
        },
        {
          selector: ".impact-edge",
          style: { width: 3.4 },
        },
      ],
      layout: {
        name: "cose",
        animate: false,
        randomize: false,
        padding: 28,
        componentSpacing: 65,
        nodeOverlap: 32,
        nodeRepulsion: () => 32000,
        idealEdgeLength: () => 135,
        edgeElasticity: () => 95,
        gravity: 0.72,
        numIter: 900,
      },
    });

    cy.ready(() => {
      cy.fit(undefined, 28);
    });

    cy.on("tap", "node", (evt) => {
      const node = evt.target;
      onSelectNode(node.data("id"), node.data("kind"));
    });

    cyRef.current = cy;
    return () => {
      cy.destroy();
      cyRef.current = null;
    };
  }, [visibleData, impactSets, layoutTick, onSelectNode]);

  return (
    <div className="flex flex-col gap-4">
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-[#1F372E] bg-[#101B17] p-4">
        <div className="flex flex-wrap items-center gap-3">
          <label htmlFor="impact-source-select" className="font-mono text-xs uppercase tracking-wider text-[#9AB4AA]">
            Blast-radius overlay:
          </label>
          <select
            id="impact-source-select"
            value={selectedSourceImpact}
            onChange={(e) => onSelectSourceImpact(e.target.value)}
            className="rounded-lg border border-[#2E5245] bg-[#0B1210] px-3 py-1.5 font-mono text-xs text-[#F1FAF5]"
          >
            <option value="">None (full workspace)</option>
            {sources.map((s) => (
              <option key={s.id} value={s.id}>
                {s.id} (rev {s.latest_revision})
              </option>
            ))}
          </select>

          <label className="inline-flex cursor-pointer items-center gap-2 text-xs text-[#CFE0D9]">
            <input
              type="checkbox"
              checked={hideHistorical}
              onChange={(e) => setHideHistorical(e.target.checked)}
              className="h-4 w-4 rounded border-[#2E5245]"
            />
            <span>Hide superseded / invalid / archived</span>
          </label>
        </div>

        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={() => setLayoutTick((n) => n + 1)}
            className="inline-flex items-center gap-1.5 rounded-lg border border-[#2E5245] bg-[#16251F] px-3 py-1.5 text-xs font-medium text-[#F1FAF5] hover:border-[#55E6A5]"
          >
            <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
            <span>Relayout</span>
          </button>
          <button
            type="button"
            onClick={() => cyRef.current?.fit(undefined, 28)}
            className="inline-flex items-center gap-1.5 rounded-lg border border-[#2E5245] bg-[#16251F] px-3 py-1.5 text-xs font-medium text-[#F1FAF5] hover:border-[#55E6A5]"
          >
            <Maximize2 className="h-3.5 w-3.5" aria-hidden="true" />
            <span>Fit</span>
          </button>
        </div>
      </div>

      <div className="relative overflow-hidden rounded-xl border border-[#1F372E] bg-[#090F0D]">
        <div
          ref={containerRef}
          aria-label="Interactive Reval context dependency graph"
          className="h-[520px] w-full"
        />
        {visibleData.nodes.length === 0 && (
          <div className="pointer-events-none absolute inset-0 flex flex-col items-center justify-center p-6 text-center">
            <p className="font-mono text-xs uppercase tracking-wider text-[#55E6A5]">
              Empty Graph Viewport
            </p>
            <p className="mt-2 max-w-md text-sm text-[#9AB4AA]">
              No active sources, claims, or decisions match the current filter. Seed or register sources to visualize dependency paths.
            </p>
          </div>
        )}
        <div className="flex flex-wrap items-center justify-between gap-2 border-t border-[#1F372E] bg-[#101B17] px-4 py-2.5 font-mono text-[11px] text-[#9AB4AA]">
          <div className="flex flex-wrap items-center gap-x-4 gap-y-1">
            <span>◆ Source</span>
            <span>● Claim</span>
            <span>⬡ Decision</span>
            <span className="text-[#FFB66C]">── propagating</span>
            <span className="text-[#55E6A5]">- - references</span>
            <span className="text-[#EF6767]">··· contradicts / used_context</span>
          </div>
          <span className="text-[#739085]">
            {visibleData.nodes.length} nodes · {visibleData.edges.length} edges
          </span>
        </div>
      </div>

      {impact && (
        <div className="rounded-xl border border-[#2E5245] bg-[#101B17] p-4">
          <h3 className="font-mono text-xs uppercase tracking-wider text-[#55E6A5]">
            Impact Paths for {impact.source_id}
          </h3>
          <div className="mt-3 grid gap-2 md:grid-cols-2">
            {[...impact.affected_claims, ...impact.flagged_decisions, ...impact.unaffected_references].map((p) => (
              <button
                key={`${p.target_kind}-${p.target_id}`}
                type="button"
                onClick={() => onSelectNode(p.target_id, p.target_kind.startsWith("decision") ? "decision" : "claim")}
                className="flex items-center justify-between gap-2 rounded-lg border border-[#1F372E] bg-[#0B1210] px-3 py-2 text-left hover:border-[#2E5245]"
              >
                <div className="min-w-0">
                  <div className="truncate font-mono text-xs text-[#F1FAF5]">
                    {p.path_ids.join(" → ")}
                  </div>
                  <div className="font-mono text-[11px] text-[#739085]">
                    {p.disposition} · {p.edge_chain.join(" / ")}
                  </div>
                </div>
                <StatusBadge status={p.target_status} />
              </button>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
