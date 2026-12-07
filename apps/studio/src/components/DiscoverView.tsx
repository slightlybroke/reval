import { type FormEvent, useState } from "react";
import { Check, Edit3, FileSearch, Play, Sparkles, X } from "lucide-react";
import { studioApi } from "../api";
import type { CandidateItem, DiscoveryResponse } from "../types";
import { StatusBadge } from "./StatusBadge";

interface Props {
  candidates: CandidateItem[];
  onRefresh: () => Promise<void>;
  onNavigateClaim: (claimId: string) => void;
  onAnnouncement: (msg: string) => void;
}

export function DiscoverView({ candidates, onRefresh, onNavigateClaim, onAnnouncement }: Props) {
  const [scanPath, setScanPath] = useState(".");
  const [fromSources, setFromSources] = useState(true);
  const [useAi, setUseAi] = useState(false);
  const [statusFilter, setStatusFilter] = useState("pending");
  const [scanning, setScanning] = useState(false);
  const [mutatingId, setMutatingId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [lastScan, setLastScan] = useState<DiscoveryResponse | null>(null);

  const [editingId, setEditingId] = useState<string | null>(null);
  const [editStmt, setEditStmt] = useState("");
  const [editObj, setEditObj] = useState("");
  const [editDepsText, setEditDepsText] = useState("");
  const [approveDeps, setApproveDeps] = useState(false);
  const [asUnverified, setAsUnverified] = useState(false);

  const visibleStored = candidates.filter((c) => statusFilter === "all" || c.status === statusFilter);
  const displayed = lastScan?.preview ? lastScan.candidates : visibleStored;

  const runScan = async (previewMode: boolean, e?: FormEvent) => {
    e?.preventDefault();
    setScanning(true);
    setError(null);
    try {
      const paths = fromSources
        ? []
        : scanPath
            .split(",")
            .map((p) => p.trim())
            .filter(Boolean);
      const res = await studioApi.discover({
        paths,
        preview: previewMode,
        from_sources: fromSources,
        use_ai: useAi,
      });
      setLastScan(res);
      if (!previewMode) {
        await onRefresh();
        onAnnouncement(`Staged ${res.new_candidates} new candidate(s)`);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Discovery failed");
    } finally {
      setScanning(false);
    }
  };

  const startEdit = (c: CandidateItem) => {
    setEditingId(c.candidate_id);
    setEditStmt(c.statement);
    setEditObj(c.object_value);
    setEditDepsText(
      c.proposed_dependencies.map((d) => `${d.target_id}:${d.semantics}`).join(", ")
    );
  };

  const saveEdit = async (candidateId: string) => {
    setMutatingId(candidateId);
    setError(null);
    try {
      const deps = editDepsText
        .split(",")
        .map((s) => s.trim())
        .filter(Boolean)
        .map((pair) => {
          const [target_id, semantics = "references"] = pair.split(":").map((x) => x.trim());
          return { target_id, semantics, origin: "operator_edit" };
        });
      await studioApi.updateCandidate(candidateId, {
        statement: editStmt,
        object_value: editObj,
        proposed_dependencies: deps,
      });
      setEditingId(null);
      await onRefresh();
      onAnnouncement(`Updated candidate ${candidateId}`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Update failed");
    } finally {
      setMutatingId(null);
    }
  };

  const handleAccept = async (c: CandidateItem) => {
    setMutatingId(c.candidate_id);
    setError(null);
    try {
      const res = await studioApi.acceptCandidate(c.candidate_id, {
        actor: "studio-operator",
        approve_dependencies: approveDeps,
        as_unverified: asUnverified,
      });
      setLastScan(null);
      await onRefresh();
      onAnnouncement(`Registered claim ${String(res.claim_id ?? c.candidate_id)}`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Accept failed");
    } finally {
      setMutatingId(null);
    }
  };

  const handleReject = async (c: CandidateItem) => {
    setMutatingId(c.candidate_id);
    setError(null);
    try {
      await studioApi.rejectCandidate(c.candidate_id, {
        actor: "studio-operator",
        reason: "Rejected in Studio candidate review",
      });
      setLastScan(null);
      await onRefresh();
      onAnnouncement(`Rejected candidate ${c.candidate_id}`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Reject failed");
    } finally {
      setMutatingId(null);
    }
  };

  return (
    <div className="flex flex-col gap-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">Reval Discover · Candidate Acquisition</h1>
        <p className="mt-1 text-sm text-[#9AB4AA]">
          Deterministically extract structured candidates from Markdown, YAML, JSON, TOML, or existing source revisions. Candidates stay separated from verified claims until reviewed.
        </p>
      </div>

      <form
        onSubmit={(e) => void runScan(false, e)}
        className="flex flex-col gap-4 rounded-xl border border-[#1F372E] bg-[#101B17] p-4"
      >
        <div className="grid gap-4 md:grid-cols-3">
          <div>
            <label htmlFor="disc-path" className="block font-mono text-xs text-[#9AB4AA]">
              Workspace Path(s)
            </label>
            <input
              id="disc-path"
              type="text"
              disabled={fromSources}
              value={scanPath}
              onChange={(e) => setScanPath(e.target.value)}
              placeholder="./docs, ./pyproject.toml"
              className="mt-1 w-full rounded-lg border border-[#2E5245] bg-[#0B1210] px-3 py-1.5 font-mono text-xs text-[#F1FAF5] disabled:opacity-50"
            />
          </div>

          <div className="flex flex-col justify-end gap-2">
            <label className="inline-flex cursor-pointer items-center gap-2 text-xs text-[#CFE0D9]">
              <input
                type="checkbox"
                checked={fromSources}
                onChange={(e) => setFromSources(e.target.checked)}
              />
              <span>Scan registered SourceRevisions in store</span>
            </label>
            <label className="inline-flex cursor-pointer items-center gap-2 text-xs text-[#CFE0D9]">
              <input
                type="checkbox"
                checked={useAi}
                onChange={(e) => setUseAi(e.target.checked)}
              />
              <span className="inline-flex items-center gap-1">
                <Sparkles className="h-3.5 w-3.5 text-[#FFB66C]" aria-hidden="true" />
                Include optional REVAL_LLM_* extractor
              </span>
            </label>
            {useAi && (
              <p className="rounded-md border border-[#FFB66C]/40 bg-[#FFB66C]/10 px-2.5 py-1.5 text-[11px] text-[#FFB66C]">
                External disclosure: bounded source snippets will be sent to REVAL_LLM_BASE_URL (requires REVAL_ALLOW_EXTERNAL_LLM=1 for non-localhost endpoints).
              </p>
            )}
          </div>

          <div className="flex flex-wrap items-end justify-end gap-2">
            <button
              type="button"
              disabled={scanning}
              onClick={() => void runScan(true)}
              className="inline-flex items-center gap-1.5 rounded-lg border border-[#2E5245] bg-[#16251F] px-3.5 py-2 font-mono text-xs font-medium text-[#F1FAF5] hover:border-[#55E6A5]"
            >
              <Play className="h-3.5 w-3.5" aria-hidden="true" />
              <span>Preview Candidates</span>
            </button>
            <button
              type="submit"
              disabled={scanning}
              className="inline-flex items-center gap-1.5 rounded-lg border border-[#276B50] bg-[#122D22] px-3.5 py-2 font-mono text-xs font-semibold text-[#55E6A5] hover:bg-[#17392B]"
            >
              <FileSearch className="h-3.5 w-3.5" aria-hidden="true" />
              <span>Stage in Store</span>
            </button>
          </div>
        </div>

        <div className="flex flex-wrap items-center justify-between gap-3 border-t border-[#1F372E] pt-3 text-xs text-[#9AB4AA]">
          <div className="flex flex-wrap items-center gap-4">
            <label className="inline-flex cursor-pointer items-center gap-2">
              <input
                type="checkbox"
                checked={approveDeps}
                onChange={(e) => setApproveDeps(e.target.checked)}
              />
              <span>Approve resolved proposed dependencies on accept</span>
            </label>
            <label className="inline-flex cursor-pointer items-center gap-2">
              <input
                type="checkbox"
                checked={asUnverified}
                onChange={(e) => setAsUnverified(e.target.checked)}
              />
              <span>Register accepted candidates as unverified</span>
            </label>
          </div>

          <div className="flex items-center gap-2">
            {lastScan?.preview && (
              <button
                type="button"
                onClick={() => setLastScan(null)}
                className="font-mono text-[11px] text-[#FFB66C] hover:underline"
              >
                Clear preview ({lastScan.candidates.length})
              </button>
            )}
            <select
              aria-label="Filter candidate review status"
              value={statusFilter}
              onChange={(e) => {
                setLastScan(null);
                setStatusFilter(e.target.value);
              }}
              className="rounded-lg border border-[#2E5245] bg-[#0B1210] px-2.5 py-1 font-mono text-xs text-[#F1FAF5]"
            >
              <option value="pending">pending ({candidates.filter((c) => c.status === "pending").length})</option>
              <option value="accepted">accepted ({candidates.filter((c) => c.status === "accepted").length})</option>
              <option value="rejected">rejected ({candidates.filter((c) => c.status === "rejected").length})</option>
              <option value="all">all ({candidates.length})</option>
            </select>
          </div>
        </div>
      </form>

      {error && (
        <p role="alert" className="rounded-xl border border-[#7A2D33] bg-[#311518] px-4 py-3 text-xs text-[#EF6767]">
          {error}
        </p>
      )}

      {lastScan && (
        <div className="rounded-xl border border-[#276B50]/60 bg-[#0E1915] px-4 py-3 text-xs text-[#CFE0D9]">
          <span className="font-mono text-[#55E6A5]">
            {lastScan.preview ? "Preview (not persisted)" : "Staged"}:
          </span>{" "}
          scanned {lastScan.sources_scanned} source(s), {lastScan.new_candidates} new / {lastScan.existing_candidates} existing candidate(s).
        </div>
      )}

      <div className="flex flex-col gap-3">
        {displayed.length === 0 ? (
          <div className="rounded-xl border border-[#1F372E] bg-[#101B17] p-8 text-center text-sm text-[#9AB4AA]">
            No candidates in this view. Click <strong className="text-[#55E6A5]">Preview Candidates</strong> or <strong className="text-[#55E6A5]">Stage in Store</strong> to scan tracked files or existing source revisions.
          </div>
        ) : (
          displayed.map((c) => {
            const isEditing = editingId === c.candidate_id;
            return (
              <div key={c.candidate_id} className="rounded-xl border border-[#1F372E] bg-[#101B17] p-4 text-xs">
                <div className="flex flex-wrap items-start justify-between gap-2">
                  <div className="flex flex-wrap items-center gap-2 font-mono">
                    <span className="font-semibold text-[#F1FAF5]">{c.candidate_id}</span>
                    <span className="rounded bg-[#16251F] px-2 py-0.5 text-[11px] text-[#9AB4AA]">
                      {c.source_id}
                    </span>
                    <span className="rounded bg-[#0B1210] px-2 py-0.5 text-[11px] text-[#739085]">
                      {c.extraction_method}
                    </span>
                    {c.section_hint && (
                      <span className="rounded border border-[#2E5245] px-2 py-0.5 text-[11px] text-[#55E6A5]">
                        [{c.section_hint}]
                      </span>
                    )}
                    <span className="text-[11px] text-[#9AB4AA]">
                      conf {c.proposed_confidence.toFixed(2)} · {c.authority}
                    </span>
                  </div>
                  <StatusBadge status={c.status === "pending" ? "unverified" : c.status === "accepted" ? "verified" : "invalid"} />
                </div>

                {isEditing ? (
                  <div className="mt-3 flex flex-col gap-2 rounded-lg border border-[#2E5245] bg-[#0B1210] p-3">
                    <label className="font-mono text-[11px] text-[#9AB4AA]">
                      Statement
                      <input
                        type="text"
                        value={editStmt}
                        onChange={(e) => setEditStmt(e.target.value)}
                        className="mt-1 w-full rounded border border-[#2E5245] bg-[#101B17] px-2.5 py-1.5 text-xs text-[#F1FAF5]"
                      />
                    </label>
                    <label className="font-mono text-[11px] text-[#9AB4AA]">
                      Structured Value
                      <input
                        type="text"
                        value={editObj}
                        onChange={(e) => setEditObj(e.target.value)}
                        className="mt-1 w-full rounded border border-[#2E5245] bg-[#101B17] px-2.5 py-1.5 font-mono text-xs text-[#F1FAF5]"
                      />
                    </label>
                    <label className="font-mono text-[11px] text-[#9AB4AA]">
                      Proposed Dependencies (comma-separated id:semantics)
                      <input
                        type="text"
                        value={editDepsText}
                        onChange={(e) => setEditDepsText(e.target.value)}
                        className="mt-1 w-full rounded border border-[#2E5245] bg-[#101B17] px-2.5 py-1.5 font-mono text-xs text-[#F1FAF5]"
                      />
                    </label>
                    <div className="flex justify-end gap-2">
                      <button
                        type="button"
                        onClick={() => setEditingId(null)}
                        className="rounded border border-[#2E5245] px-3 py-1 text-xs text-[#CFE0D9]"
                      >
                        Cancel
                      </button>
                      <button
                        type="button"
                        disabled={mutatingId === c.candidate_id}
                        onClick={() => void saveEdit(c.candidate_id)}
                        className="rounded border border-[#276B50] bg-[#122D22] px-3 py-1 font-semibold text-[#55E6A5]"
                      >
                        Save Edits
                      </button>
                    </div>
                  </div>
                ) : (
                  <>
                    <p className="mt-2 text-sm text-[#E5F2EC]">{c.statement}</p>
                    <p className="mt-1 font-mono text-[11px] text-[#739085]">
                      {c.subject}.{c.predicate} = {c.object_value}
                    </p>
                    <blockquote className="mt-2 rounded border-l-2 border-[#2E5245] bg-[#0B1210] px-3 py-1.5 font-mono text-[11px] text-[#9AB4AA]">
                      Evidence: “{c.evidence_excerpt}”
                    </blockquote>
                    {c.proposed_dependencies.length > 0 && (
                      <div className="mt-2 flex flex-wrap gap-1.5 font-mono text-[11px]">
                        <span className="text-[#FFB66C]">Proposed edges (unverified):</span>
                        {c.proposed_dependencies.map((d, idx) => (
                          <span
                            key={`${d.target_id}-${idx}`}
                            className="rounded border border-[#6F4E22] bg-[#2C2112]/50 px-2 py-0.5 text-[#FFB66C]"
                          >
                            {d.semantics} → {d.target_id} ({d.origin})
                          </span>
                        ))}
                      </div>
                    )}
                  </>
                )}

                {!lastScan?.preview && c.status === "pending" && !isEditing && (
                  <div className="mt-3 flex flex-wrap gap-2">
                    <button
                      type="button"
                      disabled={mutatingId === c.candidate_id}
                      onClick={() => void handleAccept(c)}
                      className="inline-flex items-center gap-1 rounded-md border border-[#276B50] bg-[#122D22] px-3 py-1 font-mono text-[11px] font-medium text-[#55E6A5] hover:bg-[#17392B]"
                    >
                      <Check className="h-3 w-3" aria-hidden="true" />
                      <span>Accept &amp; Register</span>
                    </button>
                    <button
                      type="button"
                      onClick={() => startEdit(c)}
                      className="inline-flex items-center gap-1 rounded-md border border-[#2E5245] bg-[#16251F] px-3 py-1 font-mono text-[11px] text-[#F1FAF5] hover:border-[#55E6A5]"
                    >
                      <Edit3 className="h-3 w-3" aria-hidden="true" />
                      <span>Edit</span>
                    </button>
                    <button
                      type="button"
                      disabled={mutatingId === c.candidate_id}
                      onClick={() => void handleReject(c)}
                      className="inline-flex items-center gap-1 rounded-md border border-[#7A2D33] bg-[#311518] px-3 py-1 font-mono text-[11px] text-[#EF6767] hover:bg-[#421C20]"
                    >
                      <X className="h-3 w-3" aria-hidden="true" />
                      <span>Reject</span>
                    </button>
                  </div>
                )}

                {c.status === "accepted" && c.accepted_claim_id && (
                  <div className="mt-2">
                    <button
                      type="button"
                      onClick={() => onNavigateClaim(c.accepted_claim_id!)}
                      className="font-mono text-[11px] text-[#55E6A5] hover:underline"
                    >
                      Registered Claim: {c.accepted_claim_id} →
                    </button>
                  </div>
                )}
              </div>
            );
          })
        )}
      </div>
    </div>
  );
}
