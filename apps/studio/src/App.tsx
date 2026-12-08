import { type FormEvent, useCallback, useEffect, useMemo, useRef, useState } from "react";
import {
  Activity,
  AlertTriangle,
  Compass,
  Database,
  FileText,
  GitFork,
  History,
  Layers,
  Play,
  RefreshCw,
  Search,
  ShieldAlert,
  ShieldCheck,
  Terminal,
  Wrench,
  X,
} from "lucide-react";
import { studioApi } from "./api";
import { AssuranceView } from "./components/AssuranceView";
import { DiscoverView } from "./components/DiscoverView";
import { GraphExplorer } from "./components/GraphExplorer";
import { NodeInspector } from "./components/NodeInspector";
import { StatusBadge } from "./components/StatusBadge";
import type {
  AssuranceReport,
  CandidateItem,
  ClaimItem,
  DecisionItem,
  EventsResponse,
  GraphSnapshot,
  HealthResponse,
  ImpactReport,
  InspectionResponse,
  NavRoute,
  RepairProposal,
  RepairTaskItem,
  RetrievalResponse,
  SourceItem,
  SourceRevisionsResponse,
} from "./types";

const NAV_ITEMS: Array<{ id: NavRoute; label: string; icon: typeof ShieldCheck }> = [
  { id: "overview", label: "Overview", icon: ShieldCheck },
  { id: "discover", label: "Discover", icon: Compass },
  { id: "assurance", label: "Assurance", icon: ShieldAlert },
  { id: "graph", label: "Graph", icon: GitFork },
  { id: "context", label: "Context", icon: Layers },
  { id: "sources", label: "Sources", icon: FileText },
  { id: "repairs", label: "Repairs", icon: Wrench },
  { id: "simulator", label: "Simulator", icon: Play },
  { id: "activity", label: "Activity", icon: Activity },
];

function routeFromLocation(): NavRoute {
  const seg = window.location.pathname.replace(/^\/+|\/+$/g, "").split("/")[0];
  const valid = NAV_ITEMS.find((n) => n.id === seg);
  return valid ? valid.id : "overview";
}

export function App() {
  const [route, setRoute] = useState<NavRoute>(() => routeFromLocation());
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [graph, setGraph] = useState<GraphSnapshot | null>(null);
  const [sources, setSources] = useState<SourceItem[]>([]);
  const [claims, setClaims] = useState<ClaimItem[]>([]);
  const [decisions, setDecisions] = useState<DecisionItem[]>([]);
  const [repairs, setRepairs] = useState<RepairTaskItem[]>([]);
  const [events, setEvents] = useState<EventsResponse | null>(null);
  const [candidates, setCandidates] = useState<CandidateItem[]>([]);
  const [assurance, setAssurance] = useState<AssuranceReport | null>(null);
  const [loading, setLoading] = useState(true);
  const [globalError, setGlobalError] = useState<string | null>(null);
  const [connectionLost, setConnectionLost] = useState(false);
  const [announcement, setAnnouncement] = useState<string>("");

  // Inspector & impact state
  const [selectedSourceImpact, setSelectedSourceImpact] = useState<string>("auth-spec");
  const [impact, setImpact] = useState<ImpactReport | null>(null);
  const [inspection, setInspection] = useState<InspectionResponse | null>(null);
  const [inspectLoading, setInspectLoading] = useState(false);
  const [inspectError, setInspectError] = useState<string | null>(null);

  // Source revision history dialog state
  const [sourceHistory, setSourceHistory] = useState<SourceRevisionsResponse | null>(null);
  const [historyLoading, setHistoryLoading] = useState(false);
  const [historyError, setHistoryError] = useState<string | null>(null);

  // Context registry filters
  const [contextFilter, setContextFilter] = useState("");
  const [statusFilter, setStatusFilter] = useState("all");
  const [showHistoricalClaims, setShowHistoricalClaims] = useState(false);

  // Policy simulator state
  const [simQuery, setSimQuery] = useState("authentication");
  const [simPolicy, setSimPolicy] = useState<"strict" | "advisory" | "historical">("strict");
  const [simAsOf, setSimAsOf] = useState("2026-11-15T00:00:00Z");
  const [simHistoricalMode, setSimHistoricalMode] = useState<"known_at" | "applicable_at">("known_at");
  const [simEnv, setSimEnv] = useState("");
  const [simResult, setSimResult] = useState<RetrievalResponse | null>(null);
  const [simError, setSimError] = useState<string | null>(null);

  // Modals (native <dialog>.showModal())
  const repairDialogRef = useRef<HTMLDialogElement | null>(null);
  const disputeDialogRef = useRef<HTMLDialogElement | null>(null);
  const sourceDialogRef = useRef<HTMLDialogElement | null>(null);
  const remediateDialogRef = useRef<HTMLDialogElement | null>(null);
  const historyDialogRef = useRef<HTMLDialogElement | null>(null);

  const [activeRepairClaim, setActiveRepairClaim] = useState<ClaimItem | null>(null);
  const [repairProposal, setRepairProposal] = useState<RepairProposal | null>(null);
  const [proposalLoading, setProposalLoading] = useState(false);
  const [repairStmt, setRepairStmt] = useState("");
  const [repairObj, setRepairObj] = useState("");
  const [repairSourceId, setRepairSourceId] = useState("");
  const [repairNote, setRepairNote] = useState("");

  const [activeDisputeClaim, setActiveDisputeClaim] = useState<ClaimItem | null>(null);
  const [disputeActor, setDisputeActor] = useState("security-lead");
  const [disputeNote, setDisputeNote] = useState("");
  const [disputeEvidenceSource, setDisputeEvidenceSource] = useState("");

  const [activeSourceEdit, setActiveSourceEdit] = useState<SourceItem | null>(null);
  const [sourceContent, setSourceContent] = useState("");

  const [activeRemediateDecision, setActiveRemediateDecision] = useState<DecisionItem | null>(null);
  const [remediateActor, setRemediateActor] = useState("platform-eng");
  const [remediateNote, setRemediateNote] = useState("");
  const [remediateAction, setRemediateAction] = useState("");

  const [mutating, setMutating] = useState(false);
  const [modalError, setModalError] = useState<string | null>(null);
  const lastSeqRef = useRef<number | undefined>(undefined);

  const navigate = useCallback((next: NavRoute) => {
    setRoute(next);
    const label = NAV_ITEMS.find((i) => i.id === next)?.label ?? "Overview";
    document.title = `${label} | Reval Studio`;
    const targetPath = `/${next}`;
    if (window.location.pathname !== targetPath) {
      window.history.pushState({}, "", targetPath);
    }
  }, []);

  useEffect(() => {
    const onPop = () => setRoute(routeFromLocation());
    window.addEventListener("popstate", onPop);
    return () => window.removeEventListener("popstate", onPop);
  }, []);

  const loadWorkspace = useCallback(async (quiet = false) => {
    if (!quiet) setLoading(true);
    try {
      const [h, g, s, c, d, r, ev, candRes, assRes] = await Promise.all([
        studioApi.health(),
        studioApi.graph(),
        studioApi.sources(),
        studioApi.claims(true),
        studioApi.decisions(),
        studioApi.repairs("all"),
        studioApi.events(60),
        studioApi.candidates("all"),
        studioApi.assurance(),
      ]);
      setHealth(h);
      setGraph(g);
      setSources(s.items);
      setClaims(c.items);
      setDecisions(d.items);
      setRepairs(r.items);
      setEvents(ev);
      setCandidates(candRes.items);
      setAssurance(assRes);
      lastSeqRef.current = h.activity_seq;
      setGlobalError(null);
      setConnectionLost(false);
    } catch (err) {
      setGlobalError(err instanceof Error ? err.message : "Failed to load Reval workspace.");
    } finally {
      if (!quiet) setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadWorkspace(false);
  }, [loadWorkspace]);

  useEffect(() => {
    if (sources.length === 0) return;
    if (!sources.some((s) => s.id === selectedSourceImpact)) {
      const preferred = sources.find((s) => s.id === "auth-spec")?.id ?? sources[0].id;
      setSelectedSourceImpact(preferred);
    }
  }, [sources, selectedSourceImpact]);

  useEffect(() => {
    if (!selectedSourceImpact) {
      setImpact(null);
      return;
    }
    let cancelled = false;
    studioApi
      .impact(selectedSourceImpact)
      .then((res) => {
        if (!cancelled) setImpact(res);
      })
      .catch(() => {
        if (!cancelled) setImpact(null);
      });
    return () => {
      cancelled = true;
    };
  }, [selectedSourceImpact, health?.activity_seq]);

  // Lightweight live polling when visible
  useEffect(() => {
    const id = window.setInterval(async () => {
      if (document.visibilityState !== "visible") return;
      try {
        const h = await studioApi.health();
        setConnectionLost(false);
        if (lastSeqRef.current !== undefined && h.activity_seq !== lastSeqRef.current) {
          await loadWorkspace(true);
        }
      } catch {
        setConnectionLost(true);
      }
    }, 5000);
    return () => window.clearInterval(id);
  }, [loadWorkspace]);

  const openSourceHistory = useCallback(async (sourceId: string) => {
    setHistoryLoading(true);
    setHistoryError(null);
    setSourceHistory(null);
    historyDialogRef.current?.showModal();
    try {
      const data = await studioApi.sourceRevisions(sourceId);
      setSourceHistory(data);
    } catch (err) {
      setHistoryError(err instanceof Error ? err.message : "Failed to load source revisions");
    } finally {
      setHistoryLoading(false);
    }
  }, []);

  // Fallback outside-click light dismiss when browser lacks HTMLDialogElement.closedBy
  useEffect(() => {
    const dialog = historyDialogRef.current;
    if (!dialog || "closedBy" in HTMLDialogElement.prototype) return;
    let pressedOutside = false;
    const isOutside = (evt: PointerEvent) => {
      const r = dialog.getBoundingClientRect();
      return (
        evt.clientX < r.left ||
        evt.clientX > r.right ||
        evt.clientY < r.top ||
        evt.clientY > r.bottom
      );
    };
    const onDown = (evt: PointerEvent) => {
      pressedOutside = isOutside(evt);
    };
    const onUp = (evt: PointerEvent) => {
      if (pressedOutside && isOutside(evt)) dialog.close();
      pressedOutside = false;
    };
    dialog.addEventListener("pointerdown", onDown);
    dialog.addEventListener("pointerup", onUp);
    return () => {
      dialog.removeEventListener("pointerdown", onDown);
      dialog.removeEventListener("pointerup", onUp);
    };
  }, []);

  const handleInspect = useCallback(async (targetId: string) => {
    setInspectLoading(true);
    setInspectError(null);
    try {
      const data = await studioApi.inspect(targetId);
      setInspection(data);
    } catch (err) {
      setInspectError(err instanceof Error ? err.message : "Failed to inspect node");
    } finally {
      setInspectLoading(false);
    }
  }, []);

  const handleSelectGraphNode = useCallback(
    (nodeId: string, kind: string) => {
      if (kind === "source") {
        setSelectedSourceImpact(nodeId);
        return;
      }
      void handleInspect(nodeId);
    },
    [handleInspect]
  );

  const runSimulation = useCallback(
    async (e?: FormEvent) => {
      e?.preventDefault();
      setSimError(null);
      try {
        const res = await studioApi.retrieve({
          q: simQuery.trim() || "a",
          policy: simPolicy,
          env: simEnv.trim() || undefined,
          as_of: simPolicy === "historical" ? simAsOf.trim() : undefined,
          historical_mode: simPolicy === "historical" ? simHistoricalMode : undefined,
        });
        setSimResult(res);
      } catch (err) {
        setSimError(err instanceof Error ? err.message : "Retrieval query failed");
      }
    },
    [simQuery, simPolicy, simEnv, simAsOf, simHistoricalMode]
  );

  useEffect(() => {
    if (route === "simulator" && !simResult && !simError) {
      void runSimulation();
    }
  }, [route, simResult, simError, runSimulation]);

  const filteredClaims = useMemo(() => {
    return claims.filter((c) => {
      if (!showHistoricalClaims && ["superseded", "invalid", "archived"].includes(c.status)) {
        return false;
      }
      if (statusFilter !== "all" && c.status !== statusFilter) return false;
      if (contextFilter.trim()) {
        const q = contextFilter.toLowerCase();
        return (
          c.id.toLowerCase().includes(q) ||
          c.statement.toLowerCase().includes(q) ||
          c.subject.toLowerCase().includes(q)
        );
      }
      return true;
    });
  }, [claims, showHistoricalClaims, statusFilter, contextFilter]);

  const staleClaims = useMemo(() => claims.filter((c) => c.status === "stale"), [claims]);
  const disputedClaims = useMemo(() => claims.filter((c) => c.status === "disputed"), [claims]);

  useEffect(() => {
    if (route === "graph" && !inspection && !inspectLoading && !inspectError && claims.length > 0) {
      const preferred =
        staleClaims.find((c) => c.id === "ctx_token_validation") ??
        staleClaims[0] ??
        disputedClaims[0] ??
        claims[0];
      if (preferred) {
        void handleInspect(preferred.id);
      }
    }
  }, [route, inspection, inspectLoading, inspectError, claims, staleClaims, disputedClaims, handleInspect]);
  const flaggedDecisions = useMemo(
    () => decisions.filter((d) => d.integrity_status === "needs_review" || d.integrity_status === "remediation_required"),
    [decisions]
  );

  const openRepairModal = (claim: ClaimItem) => {
    setActiveRepairClaim(claim);
    setRepairStmt(claim.statement);
    setRepairObj(claim.object_value);
    setRepairSourceId(claim.evidence_sources[0] ?? sources[0]?.id ?? "");
    setRepairNote("");
    setRepairProposal(null);
    setProposalLoading(true);
    setModalError(null);
    repairDialogRef.current?.showModal();
    void studioApi
      .repairProposal(claim.id)
      .then((prop) => {
        setRepairProposal(prop);
        if (prop.proposed_statement && prop.proposed_object_value) {
          setRepairStmt(prop.proposed_statement);
          setRepairObj(prop.proposed_object_value);
        }
      })
      .catch(() => {
        setRepairProposal(null);
      })
      .finally(() => {
        setProposalLoading(false);
      });
  };

  const submitRepair = async (e: FormEvent) => {
    e.preventDefault();
    if (!activeRepairClaim) return;
    setMutating(true);
    setModalError(null);
    try {
      await studioApi.repairClaim(activeRepairClaim.id, {
        new_statement: repairStmt,
        new_object_value: repairObj,
        source_id: repairSourceId,
        resolution_note: repairNote || "Verified via Reval Studio",
        actor: "studio-operator",
      });
      repairDialogRef.current?.close();
      await loadWorkspace(true);
      setAnnouncement(`Repaired claim ${activeRepairClaim.id}`);
    } catch (err) {
      setModalError(err instanceof Error ? err.message : "Repair failed");
    } finally {
      setMutating(false);
    }
  };

  const openDisputeModal = (claim: ClaimItem) => {
    setActiveDisputeClaim(claim);
    setDisputeNote("Verified authoritative source supersedes conflicting claim");
    setDisputeEvidenceSource(claim.evidence_sources[0] ?? "");
    setModalError(null);
    disputeDialogRef.current?.showModal();
  };

  const submitDisputeResolution = async (e: FormEvent) => {
    e.preventDefault();
    if (!activeDisputeClaim) return;
    setMutating(true);
    setModalError(null);
    try {
      await studioApi.resolveDispute(activeDisputeClaim.id, {
        resolution_note: disputeNote,
        actor: disputeActor,
        evidence_source_id: disputeEvidenceSource || undefined,
      });
      disputeDialogRef.current?.close();
      await loadWorkspace(true);
      setAnnouncement(`Resolved dispute in favor of ${activeDisputeClaim.id}`);
    } catch (err) {
      setModalError(err instanceof Error ? err.message : "Dispute resolution failed");
    } finally {
      setMutating(false);
    }
  };

  const openSourceModal = (src: SourceItem) => {
    setActiveSourceEdit(src);
    setSourceContent("");
    setModalError(null);
    sourceDialogRef.current?.showModal();
  };

  const submitSourceUpdate = async (e: FormEvent) => {
    e.preventDefault();
    if (!activeSourceEdit) return;
    setMutating(true);
    setModalError(null);
    try {
      await studioApi.updateSource(activeSourceEdit.id, {
        uri: activeSourceEdit.uri,
        content: sourceContent,
        title: activeSourceEdit.title,
      });
      sourceDialogRef.current?.close();
      setSelectedSourceImpact(activeSourceEdit.id);
      await loadWorkspace(true);
      setAnnouncement(`Updated source ${activeSourceEdit.id} and propagated impact`);
    } catch (err) {
      setModalError(err instanceof Error ? err.message : "Source update failed");
    } finally {
      setMutating(false);
    }
  };

  const openRemediateModal = (dec: DecisionItem) => {
    setActiveRemediateDecision(dec);
    setRemediateNote("Validated downstream rollout against current claims");
    setRemediateAction("Updated middleware deployment and verified tests");
    setModalError(null);
    remediateDialogRef.current?.showModal();
  };

  const submitRemediation = async (e: FormEvent) => {
    e.preventDefault();
    if (!activeRemediateDecision) return;
    setMutating(true);
    setModalError(null);
    try {
      await studioApi.remediateDecision(activeRemediateDecision.id, {
        actor: remediateActor,
        remediation_note: remediateNote,
        action_taken: remediateAction,
      });
      remediateDialogRef.current?.close();
      await loadWorkspace(true);
      setAnnouncement(`Recorded remediation for ${activeRemediateDecision.id}`);
    } catch (err) {
      setModalError(err instanceof Error ? err.message : "Remediation failed");
    } finally {
      setMutating(false);
    }
  };

  const handleSyncSources = async () => {
    setMutating(true);
    try {
      await studioApi.syncSources();
      await loadWorkspace(true);
      setAnnouncement("Synchronized local workspace sources");
    } catch (err) {
      setGlobalError(err instanceof Error ? err.message : "Source sync failed");
    } finally {
      setMutating(false);
    }
  };

  return (
    <div className="min-h-screen bg-[#0B1210] text-[#F1FAF5]">
      <a href="#main-content" className="skip-link">
        Skip to main content
      </a>

      <div aria-live="polite" className="sr-only">
        {announcement}
      </div>

      <header className="sticky top-0 z-30 border-b border-[#1F372E] bg-[#0B1210]/95 backdrop-blur">
        <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-4 px-4 py-3 sm:px-6">
          <div className="flex items-center gap-3">
            <svg viewBox="0 0 78 72" width="28" height="26" aria-hidden="true">
              <path d="M12 36 L39 9 L66 36 L39 63 Z" fill="none" stroke="#55E6A5" strokeWidth="4" />
              <circle cx="39" cy="9" r="5" fill="#55E6A5" />
              <circle cx="12" cy="36" r="5" fill="#55E6A5" />
              <circle cx="39" cy="63" r="5" fill="#55E6A5" />
              <circle cx="66" cy="36" r="6" fill="#0B1210" stroke="#FFB66C" strokeWidth="3" />
              <circle cx="39" cy="36" r="4" fill="#55E6A5" />
            </svg>
            <span className="text-lg font-bold tracking-tight">
              reval<span className="text-[#55E6A5]">.</span>
            </span>
            <span className="hidden rounded border border-[#1F372E] bg-[#101B17] px-2 py-0.5 font-mono text-xs text-[#9AB4AA] sm:inline-flex">
              / {health?.workspace_id ?? "engineering"}
            </span>
          </div>

          <nav aria-label="Primary" className="flex flex-wrap items-center gap-1">
            {NAV_ITEMS.map((item) => {
              const Icon = item.icon;
              const active = route === item.id;
              return (
                <button
                  key={item.id}
                  type="button"
                  aria-current={active ? "page" : undefined}
                  onClick={() => navigate(item.id)}
                  className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-medium transition-colors ${
                    active
                      ? "border border-[#276B50] bg-[#122D22] text-[#55E6A5]"
                      : "border border-transparent text-[#9AB4AA] hover:border-[#1F372E] hover:bg-[#101B17] hover:text-[#F1FAF5]"
                  }`}
                >
                  <Icon className="h-3.5 w-3.5" aria-hidden="true" />
                  <span>{item.label}</span>
                </button>
              );
            })}
          </nav>

          <button
            type="button"
            onClick={() => void loadWorkspace(false)}
            className="inline-flex items-center gap-1.5 rounded-lg border border-[#2E5245] bg-[#101B17] px-2.5 py-1.5 font-mono text-xs text-[#CFE0D9] hover:border-[#55E6A5]"
          >
            <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
            <span>Refresh</span>
          </button>
        </div>
      </header>

      <main id="main-content" className="mx-auto max-w-7xl px-4 py-6 sm:px-6">
        {globalError && (
          <div role="alert" className="mb-6 flex flex-wrap items-center justify-between gap-3 rounded-xl border border-[#7A2D33] bg-[#311518] px-4 py-3 text-sm text-[#EF6767]">
            <span>{globalError}</span>
            <button
              type="button"
              onClick={() => void loadWorkspace(false)}
              className="rounded border border-[#7A2D33] bg-[#1D0C0E] px-3 py-1 font-mono text-xs text-[#F1FAF5] hover:border-[#EF6767]"
            >
              Retry Connection
            </button>
          </div>
        )}

        {!globalError && connectionLost && (
          <div role="status" className="mb-6 flex flex-wrap items-center justify-between gap-3 rounded-xl border border-[#6F4E22] bg-[#2C2112] px-4 py-2.5 text-xs text-[#FFB66C]">
            <span>Connection to the Reval server interrupted — showing last synchronized snapshot.</span>
            <button
              type="button"
              onClick={() => void loadWorkspace(true)}
              className="rounded border border-[#6F4E22] bg-[#1C140A] px-2.5 py-1 font-mono text-[11px] text-[#F1FAF5] hover:border-[#FFB66C]"
            >
              Reconnect
            </button>
          </div>
        )}

        {loading && !health ? (
          <div className="rounded-xl border border-[#1F372E] bg-[#101B17] p-8 text-sm text-[#9AB4AA]">
            Connecting to embedded Relate workspace...
          </div>
        ) : (
          <>
            {route === "overview" && health && (
              <div className="flex flex-col gap-6">
                <div className="flex flex-wrap items-end justify-between gap-4">
                  <div>
                    <h1 className="text-2xl font-semibold tracking-tight text-[#F1FAF5]">
                      Workspace Integrity Overview
                    </h1>
                    <p className="mt-1 font-mono text-xs text-[#9AB4AA]">
                      Store: {health.database_path} · Schema v{health.schema_version}
                    </p>
                  </div>
                  <div className="flex gap-2">
                    <button
                      type="button"
                      onClick={() => navigate("graph")}
                      className="rounded-lg border border-[#276B50] bg-[#122D22] px-3.5 py-2 text-xs font-medium text-[#55E6A5] hover:bg-[#17392B]"
                    >
                      Explore Dependency Graph
                    </button>
                    <button
                      type="button"
                      onClick={() => navigate("repairs")}
                      className="rounded-lg border border-[#6F4E22] bg-[#2C2112] px-3.5 py-2 text-xs font-medium text-[#FFB66C] hover:bg-[#3A2B17]"
                    >
                      Open Repair Queue ({health.open_repair_tasks})
                    </button>
                  </div>
                </div>

                <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-5">
                  <div className="rounded-xl border border-[#1F372E] bg-[#101B17] p-4">
                    <p className="font-mono text-xs uppercase text-[#739085]">Active Claims</p>
                    <p className="mt-2 font-mono text-3xl font-semibold text-[#F1FAF5]">{health.total_claims}</p>
                  </div>
                  <div className="rounded-xl border border-[#276B50] bg-[#101B17] p-4">
                    <p className="font-mono text-xs uppercase text-[#55E6A5]">Verified</p>
                    <p className="mt-2 font-mono text-3xl font-semibold text-[#55E6A5]">
                      {health.status_counts.verified ?? 0}
                    </p>
                  </div>
                  <div className="rounded-xl border border-[#6F4E22] bg-[#101B17] p-4">
                    <p className="font-mono text-xs uppercase text-[#FFB66C]">Stale</p>
                    <p className="mt-2 font-mono text-3xl font-semibold text-[#FFB66C]">
                      {health.status_counts.stale ?? 0}
                    </p>
                  </div>
                  <div className="rounded-xl border border-[#6F4E22] bg-[#101B17] p-4">
                    <p className="font-mono text-xs uppercase text-[#FFB66C]">Disputed</p>
                    <p className="mt-2 font-mono text-3xl font-semibold text-[#FFB66C]">
                      {health.status_counts.disputed ?? 0}
                    </p>
                  </div>
                  <div className="rounded-xl border border-[#7A2D33] bg-[#101B17] p-4">
                    <p className="font-mono text-xs uppercase text-[#EF6767]">Decisions Flagged</p>
                    <p className="mt-2 font-mono text-3xl font-semibold text-[#EF6767]">
                      {health.decisions_needing_review} / {health.total_decisions}
                    </p>
                  </div>
                </div>

                <div className="grid gap-6 lg:grid-cols-2">
                  <section className="rounded-xl border border-[#1F372E] bg-[#101B17] p-5">
                    <h2 className="text-base font-semibold text-[#F1FAF5]">Attention Required</h2>
                    {health.total_sources === 0 && health.total_claims === 0 ? (
                      <div className="mt-3 flex flex-col gap-3 rounded-lg border border-[#276B50]/60 bg-[#0B1210] p-4 text-xs text-[#CFE0D9]">
                        <div className="flex items-center gap-2 font-mono text-[#55E6A5]">
                          <Terminal className="h-4 w-4" aria-hidden="true" />
                          <span>Fresh Workspace — Initialize Context</span>
                        </div>
                        <p className="text-[#9AB4AA]">
                          This Relate store has no registered sources or claims yet. Populate the sample graph or sync files from your repository:
                        </p>
                        <pre className="overflow-x-auto rounded border border-[#1F372E] bg-[#080D0B] p-2.5 font-mono text-[11px] text-[#E5F2EC]">
                          reval seed --db {health.database_path}
                        </pre>
                        <div className="flex flex-wrap gap-2">
                          <button
                            type="button"
                            disabled={mutating}
                            onClick={() => void handleSyncSources()}
                            className="rounded-md border border-[#276B50] bg-[#122D22] px-3 py-1.5 font-mono text-[11px] text-[#55E6A5] hover:bg-[#17392B]"
                          >
                            Sync Tracked Workspace Sources
                          </button>
                          <button
                            type="button"
                            onClick={() => navigate("simulator")}
                            className="rounded-md border border-[#2E5245] bg-[#16251F] px-3 py-1.5 font-mono text-[11px] text-[#F1FAF5] hover:border-[#55E6A5]"
                          >
                            Open Policy Simulator
                          </button>
                        </div>
                      </div>
                    ) : staleClaims.length === 0 && disputedClaims.length === 0 && flaggedDecisions.length === 0 ? (
                      <p className="mt-3 text-sm text-[#55E6A5]">All active claims and decisions satisfy verification policies.</p>
                    ) : (
                      <ul className="mt-3 flex flex-col gap-2">
                        {staleClaims.map((c) => (
                          <li key={c.id}>
                            <button
                              type="button"
                              onClick={() => {
                                void handleInspect(c.id);
                                navigate("graph");
                              }}
                              className="flex w-full items-center justify-between gap-2 rounded-lg border border-[#1F372E] bg-[#0B1210] px-3 py-2.5 text-left text-xs hover:border-[#6F4E22]"
                            >
                              <div className="min-w-0">
                                <span className="font-mono font-semibold text-[#F1FAF5]">{c.id}</span>
                                <p className="truncate text-[#9AB4AA]">{c.stale_reason ?? c.statement}</p>
                              </div>
                              <StatusBadge status={c.status} />
                            </button>
                          </li>
                        ))}
                        {disputedClaims.map((c) => (
                          <li key={c.id}>
                            <button
                              type="button"
                              onClick={() => {
                                void handleInspect(c.id);
                                navigate("repairs");
                              }}
                              className="flex w-full items-center justify-between gap-2 rounded-lg border border-[#1F372E] bg-[#0B1210] px-3 py-2.5 text-left text-xs hover:border-[#6F4E22]"
                            >
                              <div className="min-w-0">
                                <span className="font-mono font-semibold text-[#F1FAF5]">{c.id}</span>
                                <p className="truncate text-[#9AB4AA]">{c.statement}</p>
                              </div>
                              <StatusBadge status={c.status} />
                            </button>
                          </li>
                        ))}
                        {flaggedDecisions.map((d) => (
                          <li key={d.id}>
                            <button
                              type="button"
                              onClick={() => {
                                void handleInspect(d.id);
                                navigate("repairs");
                              }}
                              className="flex w-full items-center justify-between gap-2 rounded-lg border border-[#7A2D33]/60 bg-[#181113] px-3 py-2.5 text-left text-xs hover:border-[#EF6767]"
                            >
                              <div className="min-w-0">
                                <span className="font-mono font-semibold text-[#F1FAF5]">{d.id}</span>
                                <p className="truncate text-[#C49EA2]">
                                  {d.execution_status}: {d.summary}
                                </p>
                              </div>
                              <StatusBadge status={d.integrity_status} />
                            </button>
                          </li>
                        ))}
                      </ul>
                    )}
                  </section>

                  <section className="rounded-xl border border-[#1F372E] bg-[#101B17] p-5">
                    <h2 className="text-base font-semibold text-[#F1FAF5]">Recent Integrity Activity</h2>
                    <ul className="mt-3 flex flex-col gap-2">
                      {(events?.graph_events ?? []).slice(0, 6).map((ev) => (
                        <li key={ev.id} className="rounded-lg border border-[#1F372E] bg-[#0B1210] px-3 py-2 text-xs">
                          <div className="flex items-center justify-between font-mono text-[#739085]">
                            <span>{ev.event_type} · {ev.actor_or_source}</span>
                            <span>{ev.timestamp.slice(0, 19)}</span>
                          </div>
                          <p className="mt-1 text-[#CFE0D9]">{ev.summary}</p>
                        </li>
                      ))}
                    </ul>
                  </section>
                </div>
              </div>
            )}

            {route === "discover" && (
              <DiscoverView
                candidates={candidates}
                onRefresh={() => loadWorkspace(true)}
                onNavigateClaim={(cid) => {
                  void handleInspect(cid);
                  navigate("context");
                }}
                onAnnouncement={setAnnouncement}
              />
            )}

            {route === "assurance" && (
              <AssuranceView
                assurance={assurance}
                onRefresh={() => loadWorkspace(true)}
                onJumpToTarget={(tid, tkind) => {
                  if (tkind === "source") {
                    setSelectedSourceImpact(tid);
                    navigate("graph");
                  } else if (tkind === "candidate") {
                    navigate("discover");
                  } else {
                    void handleInspect(tid);
                    navigate("context");
                  }
                }}
              />
            )}

            {route === "graph" && (
              <div className="flex flex-col gap-4">
                <div>
                  <h1 className="text-2xl font-semibold tracking-tight">Context Dependency Graph</h1>
                  <p className="mt-1 text-sm text-[#9AB4AA]">
                    Trace upstream evidence, propagating dependencies, unaffected citations, and downstream decisions.
                  </p>
                </div>
                <div className="grid gap-6 lg:grid-cols-3">
                  <div className="lg:col-span-2">
                    <GraphExplorer
                      graph={graph}
                      sources={sources}
                      impact={impact}
                      selectedSourceImpact={selectedSourceImpact}
                      onSelectSourceImpact={setSelectedSourceImpact}
                      onSelectNode={handleSelectGraphNode}
                    />
                  </div>
                  <div className="flex flex-col gap-4">
                    <NodeInspector
                      inspection={inspection}
                      loading={inspectLoading}
                      error={inspectError}
                      onSelectId={(id) => void handleInspect(id)}
                      onInspectSourceHistory={(sid) => void openSourceHistory(sid)}
                      onClose={() => setInspection(null)}
                    />
                    <div className="rounded-xl border border-[#1F372E] bg-[#101B17] p-4">
                      <h2 className="font-mono text-xs uppercase tracking-wider text-[#739085]">Keyboard Node Index</h2>
                      <div className="mt-2 flex max-h-48 flex-col gap-1 overflow-y-auto">
                        {claims.filter((c) => !["superseded", "invalid", "archived"].includes(c.status)).map((c) => (
                          <button
                            key={c.id}
                            type="button"
                            onClick={() => void handleInspect(c.id)}
                            className="flex items-center justify-between rounded px-2 py-1 text-left font-mono text-xs hover:bg-[#16251F]"
                          >
                            <span className="truncate text-[#F1FAF5]">{c.id}</span>
                            <StatusBadge status={c.status} />
                          </button>
                        ))}
                      </div>
                    </div>
                  </div>
                </div>
              </div>
            )}

            {route === "context" && (
              <div className="flex flex-col gap-5">
                <div className="flex flex-wrap items-end justify-between gap-4">
                  <div>
                    <h1 className="text-2xl font-semibold tracking-tight">Context Registry</h1>
                    <p className="mt-1 text-sm text-[#9AB4AA]">
                      Inspect active and historical claims with separated freshness, confidence, and authority dimensions.
                    </p>
                  </div>
                  <div className="flex flex-wrap items-center gap-3">
                    <div className="relative">
                      <Search className="pointer-events-none absolute left-2.5 top-2 h-4 w-4 text-[#739085]" aria-hidden="true" />
                      <input
                        type="search"
                        aria-label="Filter claims"
                        placeholder="Filter by ID or text..."
                        value={contextFilter}
                        onChange={(e) => setContextFilter(e.target.value)}
                        className="rounded-lg border border-[#2E5245] bg-[#101B17] py-1.5 pl-8 pr-3 text-xs text-[#F1FAF5]"
                      />
                    </div>
                    <select
                      aria-label="Filter by lifecycle status"
                      value={statusFilter}
                      onChange={(e) => setStatusFilter(e.target.value)}
                      className="rounded-lg border border-[#2E5245] bg-[#101B17] px-3 py-1.5 font-mono text-xs text-[#F1FAF5]"
                    >
                      <option value="all">All statuses</option>
                      <option value="verified">verified</option>
                      <option value="stale">stale</option>
                      <option value="disputed">disputed</option>
                      <option value="invalid">invalid</option>
                      <option value="superseded">superseded</option>
                      <option value="archived">archived</option>
                    </select>
                    <label className="inline-flex cursor-pointer items-center gap-2 text-xs text-[#CFE0D9]">
                      <input
                        type="checkbox"
                        checked={showHistoricalClaims}
                        onChange={(e) => setShowHistoricalClaims(e.target.checked)}
                      />
                      <span>Include historical</span>
                    </label>
                  </div>
                </div>

                <div className="grid gap-6 lg:grid-cols-3">
                  <div
                    tabIndex={0}
                    role="region"
                    aria-label="Context claims table"
                    className="table-wrapper rounded-xl border border-[#1F372E] bg-[#101B17] lg:col-span-2"
                  >
                    <table>
                      <caption className="sr-only">Workspace claims and integrity dimensions</caption>
                      <thead>
                        <tr className="border-b border-[#1F372E] text-left font-mono text-xs uppercase text-[#739085]">
                          <th scope="col" className="px-4 py-3">Claim</th>
                          <th scope="col" className="px-4 py-3">Lifecycle</th>
                          <th scope="col" className="px-4 py-3">Freshness</th>
                          <th scope="col" className="px-4 py-3">Authority</th>
                          <th scope="col" className="px-4 py-3">Conf.</th>
                          <th scope="col" className="px-4 py-3">Rev</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-[#182B24] text-xs">
                        {filteredClaims.length === 0 ? (
                          <tr>
                            <td colSpan={6} className="px-4 py-8 text-center text-sm text-[#9AB4AA]">
                              No claims match the current filter criteria.
                            </td>
                          </tr>
                        ) : (
                          filteredClaims.map((c) => (
                            <tr key={c.id} className="hover:bg-[#14231D]">
                              <th scope="row" className="px-4 py-3 text-left font-normal">
                                <div className="flex flex-wrap items-center gap-2">
                                  <button
                                    type="button"
                                    onClick={() => void handleInspect(c.id)}
                                    className="font-mono font-semibold text-[#55E6A5] hover:underline"
                                  >
                                    {c.id}
                                  </button>
                                  <span className="rounded border border-[#1F372E] bg-[#0B1210] px-1.5 py-0.5 font-mono text-[10px] text-[#9AB4AA]">
                                    {c.environment}
                                  </span>
                                  {c.observed_at && (
                                    <button
                                      type="button"
                                      onClick={() => {
                                        setSimQuery(c.subject || c.statement.split(" ")[0] || c.id);
                                        setSimPolicy("historical");
                                        setSimAsOf(c.observed_at ?? "2026-11-15T00:00:00Z");
                                        setSimHistoricalMode("known_at");
                                        setSimResult(null);
                                        navigate("simulator");
                                      }}
                                      className="font-mono text-[10px] text-[#739085] hover:text-[#55E6A5]"
                                    >
                                      [as_of]
                                    </button>
                                  )}
                                </div>
                                <p className="mt-0.5 max-w-md text-[#CFE0D9]">{c.statement}</p>
                              </th>
                              <td className="px-4 py-3"><StatusBadge status={c.status} /></td>
                              <td className="px-4 py-3 font-mono text-[#9AB4AA]">{c.freshness_state}</td>
                              <td className="px-4 py-3 font-mono text-[#9AB4AA]">{c.authority}</td>
                              <td className="px-4 py-3 font-mono text-[#CFE0D9]">{c.confidence.toFixed(2)}</td>
                              <td className="px-4 py-3 font-mono text-[#9AB4AA]">v{c.revision}</td>
                            </tr>
                          ))
                        )}
                      </tbody>
                    </table>
                  </div>
                  <NodeInspector
                    inspection={inspection}
                    loading={inspectLoading}
                    error={inspectError}
                    onSelectId={(id) => void handleInspect(id)}
                    onInspectSourceHistory={(sid) => void openSourceHistory(sid)}
                    onClose={() => setInspection(null)}
                  />
                </div>
              </div>
            )}

            {route === "sources" && (
              <div className="flex flex-col gap-5">
                <div className="flex flex-wrap items-end justify-between gap-4">
                  <div>
                    <h1 className="text-2xl font-semibold tracking-tight">Connected Sources</h1>
                    <p className="mt-1 text-sm text-[#9AB4AA]">
                      Immutable SHA-256 source revisions tracked inside the single-file Relate graph.
                    </p>
                  </div>
                  <button
                    type="button"
                    disabled={mutating}
                    onClick={() => void handleSyncSources()}
                    className="inline-flex items-center gap-1.5 rounded-lg border border-[#276B50] bg-[#122D22] px-3.5 py-2 text-xs font-medium text-[#55E6A5] hover:bg-[#17392B]"
                  >
                    <Database className="h-3.5 w-3.5" aria-hidden="true" />
                    <span>Sync Workspace Files</span>
                  </button>
                </div>

                <div tabIndex={0} role="region" aria-label="Connected sources table" className="table-wrapper rounded-xl border border-[#1F372E] bg-[#101B17]">
                  <table>
                    <caption className="sr-only">Workspace sources and revisions</caption>
                    <thead>
                      <tr className="border-b border-[#1F372E] text-left font-mono text-xs uppercase text-[#739085]">
                        <th scope="col" className="px-4 py-3">Source</th>
                        <th scope="col" className="px-4 py-3">URI</th>
                        <th scope="col" className="px-4 py-3">Status</th>
                        <th scope="col" className="px-4 py-3">Revision</th>
                        <th scope="col" className="px-4 py-3">Claims</th>
                        <th scope="col" className="px-4 py-3">Actions</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-[#182B24] text-xs">
                      {sources.length === 0 ? (
                        <tr>
                          <td colSpan={6} className="px-4 py-8 text-center text-sm text-[#9AB4AA]">
                            No tracked sources registered yet. Run <code className="font-mono text-[#55E6A5]">reval source-add</code> or click Sync Workspace Files.
                          </td>
                        </tr>
                      ) : (
                        sources.map((s) => (
                          <tr key={s.id} className="hover:bg-[#14231D]">
                            <th scope="row" className="px-4 py-3 text-left font-mono font-semibold text-[#F1FAF5]">
                              {s.id}
                            </th>
                            <td className="px-4 py-3 font-mono text-[#9AB4AA]">{s.uri}</td>
                            <td className="px-4 py-3"><StatusBadge status={s.status} /></td>
                            <td className="px-4 py-3 font-mono text-[#CFE0D9]">
                              v{s.latest_revision} · {s.content_hash?.slice(0, 10)}
                            </td>
                            <td className="px-4 py-3 font-mono text-[#CFE0D9]">{s.linked_claims}</td>
                            <td className="px-4 py-3">
                              <div className="flex flex-wrap gap-2">
                                <button
                                  type="button"
                                  onClick={() => void openSourceHistory(s.id)}
                                  className="inline-flex items-center gap-1 rounded border border-[#2E5245] px-2.5 py-1 font-mono text-[11px] text-[#CFE0D9] hover:border-[#55E6A5]"
                                >
                                  <History className="h-3 w-3" aria-hidden="true" />
                                  <span>History</span>
                                </button>
                                <button
                                  type="button"
                                  onClick={() => {
                                    setSelectedSourceImpact(s.id);
                                    navigate("graph");
                                  }}
                                  className="rounded border border-[#2E5245] px-2.5 py-1 font-mono text-[11px] text-[#55E6A5] hover:bg-[#16251F]"
                                >
                                  Impact
                                </button>
                                <button
                                  type="button"
                                  onClick={() => openSourceModal(s)}
                                  className="rounded border border-[#6F4E22] px-2.5 py-1 font-mono text-[11px] text-[#FFB66C] hover:bg-[#2C2112]"
                                >
                                  Push Revision
                                </button>
                              </div>
                            </td>
                          </tr>
                        ))
                      )}
                    </tbody>
                  </table>
                </div>
              </div>
            )}

            {route === "repairs" && (
              <div className="flex flex-col gap-6">
                <div>
                  <h1 className="text-2xl font-semibold tracking-tight">Repairs, Disputes &amp; Decision Remediation</h1>
                  <p className="mt-1 text-sm text-[#9AB4AA]">
                    Verify replacement claims, resolve contradictions with evidence, and explicitly remediate executed decisions.
                  </p>
                </div>

                <div className="grid gap-6 lg:grid-cols-3">
                  <section className="rounded-xl border border-[#1F372E] bg-[#101B17] p-5">
                    <h2 className="flex items-center gap-2 text-base font-semibold text-[#FFB66C]">
                      <AlertTriangle className="h-4 w-4" aria-hidden="true" />
                      <span>Stale Claims ({staleClaims.length})</span>
                    </h2>
                    <div className="mt-3 flex flex-col gap-3">
                      {staleClaims.length === 0 ? (
                        <p className="text-xs text-[#9AB4AA]">No stale claims pending repair.</p>
                      ) : (
                        staleClaims.map((c) => (
                          <div key={c.id} className="rounded-lg border border-[#1F372E] bg-[#0B1210] p-3 text-xs">
                            <div className="flex items-center justify-between gap-2">
                              <span className="font-mono font-semibold text-[#F1FAF5]">{c.id}</span>
                              <StatusBadge status={c.status} />
                            </div>
                            <p className="mt-1.5 text-[#CFE0D9]">{c.statement}</p>
                            {c.stale_reason && <p className="mt-1 text-[#FFB66C]">{c.stale_reason}</p>}
                            <button
                              type="button"
                              onClick={() => openRepairModal(c)}
                              className="mt-3 rounded-md border border-[#276B50] bg-[#122D22] px-3 py-1 font-mono text-[11px] font-medium text-[#55E6A5] hover:bg-[#17392B]"
                            >
                              Verify &amp; Supersede
                            </button>
                          </div>
                        ))
                      )}
                    </div>
                  </section>

                  <section className="rounded-xl border border-[#1F372E] bg-[#101B17] p-5">
                    <h2 className="flex items-center gap-2 text-base font-semibold text-[#FFB66C]">
                      <GitFork className="h-4 w-4" aria-hidden="true" />
                      <span>Disputed Contradictions ({disputedClaims.length})</span>
                    </h2>
                    <div className="mt-3 flex flex-col gap-3">
                      {disputedClaims.length === 0 ? (
                        <p className="text-xs text-[#9AB4AA]">No unresolved contradictions.</p>
                      ) : (
                        disputedClaims.map((c) => (
                          <div key={c.id} className="rounded-lg border border-[#1F372E] bg-[#0B1210] p-3 text-xs">
                            <div className="flex items-center justify-between gap-2">
                              <span className="font-mono font-semibold text-[#F1FAF5]">{c.id}</span>
                              <StatusBadge status={c.status} />
                            </div>
                            <p className="mt-1.5 text-[#CFE0D9]">{c.statement}</p>
                            <p className="mt-1 font-mono text-[#739085]">
                              {c.subject}.{c.predicate} = {c.object_value} ({c.authority})
                            </p>
                            <button
                              type="button"
                              onClick={() => openDisputeModal(c)}
                              className="mt-3 rounded-md border border-[#6F4E22] bg-[#2C2112] px-3 py-1 font-mono text-[11px] font-medium text-[#FFB66C] hover:bg-[#3A2B17]"
                            >
                              Review Resolution
                            </button>
                          </div>
                        ))
                      )}
                    </div>
                  </section>

                  <section className="rounded-xl border border-[#1F372E] bg-[#101B17] p-5">
                    <h2 className="text-base font-semibold text-[#EF6767]">
                      Decisions ({flaggedDecisions.length} flagged)
                    </h2>
                    <div className="mt-3 flex flex-col gap-3">
                      {decisions.map((d) => (
                        <div key={d.id} className="rounded-lg border border-[#1F372E] bg-[#0B1210] p-3 text-xs">
                          <div className="flex items-center justify-between gap-2">
                            <span className="font-mono font-semibold text-[#F1FAF5]">{d.id}</span>
                            <StatusBadge status={d.integrity_status} />
                          </div>
                          <p className="mt-1.5 text-[#CFE0D9]">{d.summary}</p>
                          <p className="mt-1 font-mono text-[#739085]">
                            execution: {d.execution_status} · owner: {d.owner}
                          </p>
                          {d.integrity_status === "remediated" && d.action_taken && (
                            <p className="mt-1.5 rounded border border-[#276B50]/60 bg-[#122D22]/40 px-2 py-1 text-[11px] text-[#55E6A5]">
                              {d.action_taken} ({d.remediated_by})
                            </p>
                          )}
                          {(d.integrity_status === "remediation_required" || d.integrity_status === "needs_review") && (
                            <button
                              type="button"
                              onClick={() => openRemediateModal(d)}
                              className="mt-3 rounded-md border border-[#7A2D33] bg-[#311518] px-3 py-1 font-mono text-[11px] font-medium text-[#EF6767] hover:bg-[#421C20]"
                            >
                              Record Remediation
                            </button>
                          )}
                        </div>
                      ))}
                    </div>
                  </section>
                </div>

                <section className="rounded-xl border border-[#1F372E] bg-[#101B17] p-5">
                  <h2 className="text-base font-semibold text-[#F1FAF5]">Repair Task Audit Log ({repairs.length})</h2>
                  <div className="mt-3 flex flex-col gap-2">
                    {repairs.map((t) => (
                      <div key={t.id} className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-[#1F372E] bg-[#0B1210] px-3 py-2 text-xs">
                        <div>
                          <span className="font-mono font-semibold text-[#F1FAF5]">{t.target_id}</span>
                          <span className="ml-2 font-mono text-[#739085]">[{t.task_kind}]</span>
                          <p className="text-[#9AB4AA]">{t.resolution_note || t.reason}</p>
                        </div>
                        <StatusBadge status={t.status} />
                      </div>
                    ))}
                  </div>
                </section>
              </div>
            )}

            {route === "simulator" && (
              <div className="flex flex-col gap-6">
                <div>
                  <h1 className="text-2xl font-semibold tracking-tight">Policy Retrieval Simulator</h1>
                  <p className="mt-1 text-sm text-[#9AB4AA]">
                    Compare strict policy gating, advisory warnings, and bitemporal historical state reconstruction.
                  </p>
                </div>

                <form onSubmit={(e) => void runSimulation(e)} className="grid gap-3 rounded-xl border border-[#1F372E] bg-[#101B17] p-4 sm:grid-cols-2 lg:grid-cols-6">
                  <div className="lg:col-span-2">
                    <label htmlFor="sim-query" className="block font-mono text-xs text-[#9AB4AA]">
                      Search query
                    </label>
                    <input
                      id="sim-query"
                      type="text"
                      required
                      value={simQuery}
                      onChange={(e) => setSimQuery(e.target.value)}
                      className="mt-1 w-full rounded-lg border border-[#2E5245] bg-[#0B1210] px-3 py-1.5 font-mono text-xs text-[#F1FAF5]"
                    />
                  </div>
                  <div>
                    <label htmlFor="sim-policy" className="block font-mono text-xs text-[#9AB4AA]">
                      Policy
                    </label>
                    <select
                      id="sim-policy"
                      value={simPolicy}
                      onChange={(e) => setSimPolicy(e.target.value as "strict" | "advisory" | "historical")}
                      className="mt-1 w-full rounded-lg border border-[#2E5245] bg-[#0B1210] px-3 py-1.5 font-mono text-xs text-[#F1FAF5]"
                    >
                      <option value="strict">strict</option>
                      <option value="advisory">advisory</option>
                      <option value="historical">historical</option>
                    </select>
                  </div>
                  <div>
                    <label htmlFor="sim-env" className="block font-mono text-xs text-[#9AB4AA]">
                      Environment
                    </label>
                    <input
                      id="sim-env"
                      type="text"
                      placeholder="any"
                      value={simEnv}
                      onChange={(e) => setSimEnv(e.target.value)}
                      className="mt-1 w-full rounded-lg border border-[#2E5245] bg-[#0B1210] px-3 py-1.5 font-mono text-xs text-[#F1FAF5]"
                    />
                  </div>
                  {simPolicy === "historical" && (
                    <>
                      <div>
                        <label htmlFor="sim-asof" className="block font-mono text-xs text-[#9AB4AA]">
                          As of (UTC ISO)
                        </label>
                        <input
                          id="sim-asof"
                          type="text"
                          required
                          value={simAsOf}
                          onChange={(e) => setSimAsOf(e.target.value)}
                          className="mt-1 w-full rounded-lg border border-[#2E5245] bg-[#0B1210] px-3 py-1.5 font-mono text-xs text-[#F1FAF5]"
                        />
                      </div>
                      <div>
                        <label htmlFor="sim-hmode" className="block font-mono text-xs text-[#9AB4AA]">
                          Historical mode
                        </label>
                        <select
                          id="sim-hmode"
                          value={simHistoricalMode}
                          onChange={(e) => setSimHistoricalMode(e.target.value as "known_at" | "applicable_at")}
                          className="mt-1 w-full rounded-lg border border-[#2E5245] bg-[#0B1210] px-3 py-1.5 font-mono text-xs text-[#F1FAF5]"
                        >
                          <option value="known_at">known_at</option>
                          <option value="applicable_at">applicable_at</option>
                        </select>
                      </div>
                    </>
                  )}
                  <div className="flex items-end">
                    <button
                      type="submit"
                      className="w-full rounded-lg border border-[#276B50] bg-[#122D22] px-4 py-1.5 font-mono text-xs font-semibold text-[#55E6A5] hover:bg-[#17392B]"
                    >
                      Run Retrieve
                    </button>
                  </div>
                </form>

                {simError && (
                  <p role="alert" className="rounded-xl border border-[#7A2D33] bg-[#311518] px-4 py-3 text-sm text-[#EF6767]">
                    {simError}
                  </p>
                )}

                {simResult && (
                  <div className="grid gap-6 lg:grid-cols-2">
                    <section className="rounded-xl border border-[#276B50]/60 bg-[#101B17] p-5">
                      <h2 className="font-mono text-sm font-semibold text-[#55E6A5]">
                        Returned ({simResult.items.length}) · policy={simResult.policy}
                      </h2>
                      <div className="mt-3 flex flex-col gap-3">
                        {simResult.items.length === 0 ? (
                          <p className="text-xs text-[#9AB4AA]">No claims matched and passed policy.</p>
                        ) : (
                          simResult.items.map((item) => (
                            <div key={item.claim_id} className="rounded-lg border border-[#1F372E] bg-[#0B1210] p-3 text-xs">
                              <div className="flex items-center justify-between gap-2">
                                <span className="font-mono font-semibold text-[#F1FAF5]">
                                  {item.claim_id} (rev {item.revision})
                                </span>
                                <StatusBadge status={item.status} />
                              </div>
                              <p className="mt-1.5 text-[#E5F2EC]">{item.statement}</p>
                              <p className="mt-1 font-mono text-[#739085]">
                                freshness: {item.freshness_state} · authority: {item.authority} · confidence: {item.confidence.toFixed(2)}
                              </p>
                              {item.warning && (
                                <p className="mt-2 rounded border border-[#6F4E22] bg-[#2C2112]/70 px-2 py-1 text-[#FFB66C]">
                                  Warning: {item.warning}
                                </p>
                              )}
                            </div>
                          ))
                        )}
                      </div>
                    </section>

                    <section className="rounded-xl border border-[#7A2D33]/60 bg-[#101B17] p-5">
                      <h2 className="font-mono text-sm font-semibold text-[#EF6767]">
                        Blocked by Policy ({simResult.blocked.length})
                      </h2>
                      <div className="mt-3 flex flex-col gap-3">
                        {simResult.blocked.length === 0 ? (
                          <p className="text-xs text-[#9AB4AA]">No matching claims were blocked.</p>
                        ) : (
                          simResult.blocked.map((b) => (
                            <div key={b.claim_id} className="rounded-lg border border-[#7A2D33]/50 bg-[#181113] p-3 text-xs">
                              <div className="flex items-center justify-between gap-2">
                                <span className="font-mono font-semibold text-[#F1FAF5]">{b.claim_id}</span>
                                <StatusBadge status={b.status} />
                              </div>
                              <p className="mt-1.5 text-[#C49EA2]">{b.statement}</p>
                              <p className="mt-1 text-[#EF6767]">Reason: {b.reason}</p>
                            </div>
                          ))
                        )}
                      </div>
                    </section>
                  </div>
                )}
              </div>
            )}

            {route === "activity" && (
              <div className="flex flex-col gap-5">
                <div>
                  <h1 className="text-2xl font-semibold tracking-tight">Workspace Activity &amp; Audit Timeline</h1>
                  <p className="mt-1 text-sm text-[#9AB4AA]">
                    Append-only state transitions, invalidation cascades, and dispute resolutions recorded in Relate.
                  </p>
                </div>

                <div className="grid gap-6 lg:grid-cols-2">
                  <section className="rounded-xl border border-[#1F372E] bg-[#101B17] p-5">
                    <h2 className="text-base font-semibold text-[#F1FAF5]">Graph Audit Events</h2>
                    <ul className="mt-3 flex flex-col gap-2">
                      {(events?.graph_events ?? []).map((ev) => (
                        <li key={ev.id} className="rounded-lg border border-[#1F372E] bg-[#0B1210] px-3 py-2.5 text-xs">
                          <div className="flex items-center justify-between font-mono text-[#739085]">
                            <span>{ev.event_type} · {ev.actor_or_source}</span>
                            <span>{ev.timestamp}</span>
                          </div>
                          <p className="mt-1 text-[#CFE0D9]">{ev.summary}</p>
                        </li>
                      ))}
                    </ul>
                  </section>

                  <section className="rounded-xl border border-[#1F372E] bg-[#101B17] p-5">
                    <h2 className="text-base font-semibold text-[#F1FAF5]">Live Server Operations (seq #{events?.seq ?? 0})</h2>
                    <ul className="mt-3 flex flex-col gap-2">
                      {(events?.live_activity ?? []).length === 0 ? (
                        <li className="text-xs text-[#9AB4AA]">No mutations executed in this server session yet.</li>
                      ) : (
                        events?.live_activity.map((item) => (
                          <li key={item.seq} className="rounded-lg border border-[#1F372E] bg-[#0B1210] px-3 py-2.5 text-xs">
                            <div className="flex items-center justify-between font-mono text-[#55E6A5]">
                              <span>#{item.seq} · {item.category}</span>
                              <span className="text-[#739085]">{item.timestamp}</span>
                            </div>
                            <p className="mt-1 text-[#CFE0D9]">{item.summary}</p>
                          </li>
                        ))
                      )}
                    </ul>
                  </section>
                </div>
              </div>
            )}
          </>
        )}
      </main>

      {/* Native <dialog> modals */}
      <dialog ref={repairDialogRef} aria-labelledby="repair-dialog-title">
        <form onSubmit={(e) => void submitRepair(e)} className="flex flex-col gap-4 p-6">
          <h1 id="repair-dialog-title" className="text-lg font-semibold text-[#F1FAF5]">
            Repair Claim {activeRepairClaim?.id}
          </h1>

          {proposalLoading && (
            <p className="font-mono text-xs text-[#9AB4AA]">Analyzing revision diff &amp; downstream blast radius...</p>
          )}

          {repairProposal && !proposalLoading && (
            <div className="flex flex-col gap-2.5 rounded-lg border border-[#2E5245] bg-[#0B1210] p-3 text-xs">
              <div className="flex flex-wrap items-center justify-between gap-2 font-mono">
                <span className="text-[#55E6A5]">Proposal: {repairProposal.proposal_method}</span>
                {repairProposal.downstream_dependents.length > 0 && (
                  <span className="text-[#FFB66C]">
                    {repairProposal.downstream_dependents.length} downstream dependent(s)
                  </span>
                )}
              </div>
              <p className="text-[#CFE0D9]">{repairProposal.explanation}</p>

              {repairProposal.revision_diff && (
                <pre className="max-h-32 overflow-auto whitespace-pre-wrap rounded border border-[#1F372E] bg-[#070B09] p-2 font-mono text-[11px] text-[#9AB4AA]">
                  {repairProposal.revision_diff}
                </pre>
              )}

              {repairProposal.executed_decisions_requiring_remediation.length > 0 && (
                <div className="rounded border border-[#7A2D33] bg-[#311518]/70 px-2.5 py-1.5 text-[11px] text-[#EF6767]">
                  Executed decisions affected ({repairProposal.executed_decisions_requiring_remediation.join(", ")}):{" "}
                  {repairProposal.policy_notice}
                </div>
              )}
            </div>
          )}
          <div>
            <label htmlFor="rep-source" className="block font-mono text-xs text-[#9AB4AA]">
              Supporting Source
            </label>
            <select
              id="rep-source"
              required
              value={repairSourceId}
              onChange={(e) => setRepairSourceId(e.target.value)}
              className="mt-1 w-full rounded-lg border border-[#2E5245] bg-[#0B1210] px-3 py-2 font-mono text-xs text-[#F1FAF5]"
            >
              {sources.map((s) => (
                <option key={s.id} value={s.id}>{s.id} (rev {s.latest_revision})</option>
              ))}
            </select>
          </div>
          <div>
            <label htmlFor="rep-obj" className="block font-mono text-xs text-[#9AB4AA]">
              Updated Structured Value
            </label>
            <input
              id="rep-obj"
              type="text"
              required
              value={repairObj}
              onChange={(e) => setRepairObj(e.target.value)}
              className="mt-1 w-full rounded-lg border border-[#2E5245] bg-[#0B1210] px-3 py-2 font-mono text-xs text-[#F1FAF5]"
            />
          </div>
          <div>
            <label htmlFor="rep-stmt" className="block font-mono text-xs text-[#9AB4AA]">
              Verified Claim Statement
            </label>
            <textarea
              id="rep-stmt"
              required
              rows={3}
              value={repairStmt}
              onChange={(e) => setRepairStmt(e.target.value)}
              className="mt-1 w-full rounded-lg border border-[#2E5245] bg-[#0B1210] px-3 py-2 text-xs text-[#F1FAF5]"
            />
          </div>
          <div>
            <label htmlFor="rep-note" className="block font-mono text-xs text-[#9AB4AA]">
              Resolution Audit Note
            </label>
            <input
              id="rep-note"
              type="text"
              value={repairNote}
              onChange={(e) => setRepairNote(e.target.value)}
              className="mt-1 w-full rounded-lg border border-[#2E5245] bg-[#0B1210] px-3 py-2 text-xs text-[#F1FAF5]"
            />
          </div>
          {modalError && <p role="alert" className="text-xs text-[#EF6767]">{modalError}</p>}
          <div className="flex justify-end gap-2">
            <button
              type="button"
              onClick={() => repairDialogRef.current?.close()}
              className="rounded-lg border border-[#2E5245] px-4 py-2 text-xs text-[#CFE0D9]"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={mutating}
              className="rounded-lg border border-[#276B50] bg-[#122D22] px-4 py-2 text-xs font-semibold text-[#55E6A5]"
            >
              Commit Verified Revision
            </button>
          </div>
        </form>
      </dialog>

      <dialog ref={disputeDialogRef} aria-labelledby="dispute-dialog-title">
        <form onSubmit={(e) => void submitDisputeResolution(e)} className="flex flex-col gap-4 p-6">
          <h1 id="dispute-dialog-title" className="text-lg font-semibold text-[#F1FAF5]">
            Resolve Dispute: {activeDisputeClaim?.id}
          </h1>
          <div>
            <label htmlFor="disp-actor" className="block font-mono text-xs text-[#9AB4AA]">
              Resolution Actor
            </label>
            <input
              id="disp-actor"
              type="text"
              required
              value={disputeActor}
              onChange={(e) => setDisputeActor(e.target.value)}
              className="mt-1 w-full rounded-lg border border-[#2E5245] bg-[#0B1210] px-3 py-2 font-mono text-xs text-[#F1FAF5]"
            />
          </div>
          <div>
            <label htmlFor="disp-ev" className="block font-mono text-xs text-[#9AB4AA]">
              Supporting Source (optional if already linked)
            </label>
            <select
              id="disp-ev"
              value={disputeEvidenceSource}
              onChange={(e) => setDisputeEvidenceSource(e.target.value)}
              className="mt-1 w-full rounded-lg border border-[#2E5245] bg-[#0B1210] px-3 py-2 font-mono text-xs text-[#F1FAF5]"
            >
              <option value="">Use existing active evidence</option>
              {sources.map((s) => (
                <option key={s.id} value={s.id}>{s.id}</option>
              ))}
            </select>
          </div>
          <div>
            <label htmlFor="disp-note" className="block font-mono text-xs text-[#9AB4AA]">
              Evidence-Backed Resolution Rationale
            </label>
            <textarea
              id="disp-note"
              required
              rows={3}
              value={disputeNote}
              onChange={(e) => setDisputeNote(e.target.value)}
              className="mt-1 w-full rounded-lg border border-[#2E5245] bg-[#0B1210] px-3 py-2 text-xs text-[#F1FAF5]"
            />
          </div>
          {modalError && <p role="alert" className="text-xs text-[#EF6767]">{modalError}</p>}
          <div className="flex justify-end gap-2">
            <button
              type="button"
              onClick={() => disputeDialogRef.current?.close()}
              className="rounded-lg border border-[#2E5245] px-4 py-2 text-xs text-[#CFE0D9]"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={mutating}
              className="rounded-lg border border-[#6F4E22] bg-[#2C2112] px-4 py-2 text-xs font-semibold text-[#FFB66C]"
            >
              Confirm Resolution
            </button>
          </div>
        </form>
      </dialog>

      <dialog ref={sourceDialogRef} aria-labelledby="source-dialog-title">
        <form onSubmit={(e) => void submitSourceUpdate(e)} className="flex flex-col gap-4 p-6">
          <h1 id="source-dialog-title" className="text-lg font-semibold text-[#F1FAF5]">
            Push Revision to {activeSourceEdit?.id}
          </h1>
          <div>
            <label htmlFor="src-content" className="block font-mono text-xs text-[#9AB4AA]">
              New Source Content
            </label>
            <textarea
              id="src-content"
              required
              rows={4}
              value={sourceContent}
              onChange={(e) => setSourceContent(e.target.value)}
              placeholder="Paste updated specification or policy content..."
              className="mt-1 w-full rounded-lg border border-[#2E5245] bg-[#0B1210] px-3 py-2 font-mono text-xs text-[#F1FAF5]"
            />
          </div>
          {modalError && <p role="alert" className="text-xs text-[#EF6767]">{modalError}</p>}
          <div className="flex justify-end gap-2">
            <button
              type="button"
              onClick={() => sourceDialogRef.current?.close()}
              className="rounded-lg border border-[#2E5245] px-4 py-2 text-xs text-[#CFE0D9]"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={mutating}
              className="rounded-lg border border-[#276B50] bg-[#122D22] px-4 py-2 text-xs font-semibold text-[#55E6A5]"
            >
              Commit Revision &amp; Propagate
            </button>
          </div>
        </form>
      </dialog>

      <dialog ref={remediateDialogRef} aria-labelledby="remediate-dialog-title">
        <form onSubmit={(e) => void submitRemediation(e)} className="flex flex-col gap-4 p-6">
          <h1 id="remediate-dialog-title" className="text-lg font-semibold text-[#F1FAF5]">
            Remediate Decision {activeRemediateDecision?.id}
          </h1>
          <div>
            <label htmlFor="rem-actor" className="block font-mono text-xs text-[#9AB4AA]">
              Remediating Operator / Agent
            </label>
            <input
              id="rem-actor"
              type="text"
              required
              value={remediateActor}
              onChange={(e) => setRemediateActor(e.target.value)}
              className="mt-1 w-full rounded-lg border border-[#2E5245] bg-[#0B1210] px-3 py-2 font-mono text-xs text-[#F1FAF5]"
            />
          </div>
          <div>
            <label htmlFor="rem-action" className="block font-mono text-xs text-[#9AB4AA]">
              Action Taken
            </label>
            <input
              id="rem-action"
              type="text"
              required
              value={remediateAction}
              onChange={(e) => setRemediateAction(e.target.value)}
              className="mt-1 w-full rounded-lg border border-[#2E5245] bg-[#0B1210] px-3 py-2 text-xs text-[#F1FAF5]"
            />
          </div>
          <div>
            <label htmlFor="rem-note" className="block font-mono text-xs text-[#9AB4AA]">
              Remediation Verification Note
            </label>
            <textarea
              id="rem-note"
              required
              rows={2}
              value={remediateNote}
              onChange={(e) => setRemediateNote(e.target.value)}
              className="mt-1 w-full rounded-lg border border-[#2E5245] bg-[#0B1210] px-3 py-2 text-xs text-[#F1FAF5]"
            />
          </div>
          {modalError && <p role="alert" className="text-xs text-[#EF6767]">{modalError}</p>}
          <div className="flex justify-end gap-2">
            <button
              type="button"
              onClick={() => remediateDialogRef.current?.close()}
              className="rounded-lg border border-[#2E5245] px-4 py-2 text-xs text-[#CFE0D9]"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={mutating}
              className="rounded-lg border border-[#7A2D33] bg-[#311518] px-4 py-2 text-xs font-semibold text-[#EF6767]"
            >
              Record Remediation
            </button>
          </div>
        </form>
      </dialog>

      <dialog
        ref={historyDialogRef}
        aria-labelledby="history-dialog-title"
        {...({ closedby: "any" } as Record<string, string>)}
      >
        <div className="flex flex-col gap-4 p-6">
          <div className="flex items-start justify-between gap-4">
            <div>
              <h1 id="history-dialog-title" className="text-lg font-semibold text-[#F1FAF5]">
                Source Revision History {sourceHistory ? `· ${sourceHistory.source.id}` : ""}
              </h1>
              {sourceHistory && (
                <p className="mt-0.5 font-mono text-xs text-[#9AB4AA]">
                  {sourceHistory.source.uri} · active {sourceHistory.source.active_revision_id}
                </p>
              )}
            </div>
            <button
              type="button"
              onClick={() => historyDialogRef.current?.close()}
              aria-label="Close revision history dialog"
              className="rounded-md border border-[#2E5245] p-1.5 text-[#9AB4AA] hover:text-[#F1FAF5]"
            >
              <X className="h-4 w-4" aria-hidden="true" />
            </button>
          </div>

          {historyLoading && <p className="text-xs text-[#9AB4AA]">Loading immutable revision lineage...</p>}
          {historyError && (
            <p role="alert" className="rounded border border-[#7A2D33] bg-[#311518] px-3 py-2 text-xs text-[#EF6767]">
              {historyError}
            </p>
          )}

          {sourceHistory && !historyLoading && (
            <div className="flex max-h-[60vh] flex-col gap-3 overflow-y-auto pr-1">
              {sourceHistory.revisions.map((rev) => (
                <div
                  key={rev.revision_id}
                  className={`rounded-lg border p-3 text-xs ${
                    rev.is_active
                      ? "border-[#276B50] bg-[#0F1F19]"
                      : "border-[#1F372E] bg-[#0B1210]"
                  }`}
                >
                  <div className="flex flex-wrap items-center justify-between gap-2 font-mono">
                    <span className="font-semibold text-[#F1FAF5]">
                      v{rev.revision_number} · {rev.revision_id}
                    </span>
                    <div className="flex items-center gap-2">
                      {rev.supersedes_revision_id && (
                        <span className="text-[11px] text-[#739085]">
                          SUPERSEDES → {rev.supersedes_revision_id}
                        </span>
                      )}
                      <StatusBadge status={rev.is_active ? "verified" : "superseded"} />
                    </div>
                  </div>
                  <p className="mt-1 font-mono text-[11px] text-[#739085]">
                    sha256: {rev.content_hash.slice(0, 16)}… · observed {rev.observed_at.slice(0, 19)}
                  </p>
                  <pre className="mt-2 max-h-40 overflow-auto whitespace-pre-wrap rounded border border-[#1F372E] bg-[#080D0B] p-2.5 font-mono text-[11px] text-[#CFE0D9]">
                    {rev.content}
                  </pre>
                </div>
              ))}
            </div>
          )}

          <div className="flex justify-end">
            <button
              type="button"
              onClick={() => historyDialogRef.current?.close()}
              className="rounded-lg border border-[#2E5245] px-4 py-2 text-xs text-[#CFE0D9] hover:border-[#55E6A5]"
            >
              Close
            </button>
          </div>
        </div>
      </dialog>
    </div>
  );
}
