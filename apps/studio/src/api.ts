import type {
  AssuranceReport,
  CandidateItem,
  ClaimItem,
  DecisionItem,
  DiscoveryResponse,
  EventsResponse,
  GraphSnapshot,
  HealthResponse,
  ImpactReport,
  InspectionResponse,
  RepairProposal,
  RepairTaskItem,
  RetrievalResponse,
  SourceItem,
  SourceRevisionsResponse,
} from "./types";

async function requestJson<T>(path: string, init?: RequestInit): Promise<T> {
  const headers = new Headers(init?.headers);
  if (init?.method && init.method !== "GET") {
    headers.set("Content-Type", "application/json");
    headers.set("X-Reval-Client", "reval-studio");
  }
  const resp = await fetch(path, { ...init, headers });
  const body = await resp.json().catch(() => ({}));
  if (!resp.ok) {
    const message =
      (body as { error?: string; detail?: string }).error ||
      (body as { detail?: string }).detail ||
      `Request failed (${resp.status})`;
    throw new Error(message);
  }
  return body as T;
}

export const studioApi = {
  health: () => requestJson<HealthResponse>("/api/health"),
  graph: () => requestJson<GraphSnapshot>("/api/graph"),
  sources: () => requestJson<{ items: SourceItem[] }>("/api/sources"),
  claims: (includeHistorical = true) =>
    requestJson<{ items: ClaimItem[] }>(
      `/api/claims?include_historical=${includeHistorical ? "true" : "false"}`
    ),
  decisions: () => requestJson<{ items: DecisionItem[] }>("/api/decisions"),
  repairs: (status = "all") => requestJson<{ items: RepairTaskItem[] }>(`/api/repairs?status=${encodeURIComponent(status)}`),
  events: (limit = 60) => requestJson<EventsResponse>(`/api/events?limit=${limit}`),
  sourceRevisions: (sourceId: string) =>
    requestJson<SourceRevisionsResponse>(`/api/sources/${encodeURIComponent(sourceId)}/revisions`),
  impact: (sourceId: string) => requestJson<ImpactReport>(`/api/impact/${encodeURIComponent(sourceId)}`),
  inspect: (targetId: string) => requestJson<InspectionResponse>(`/api/inspect/${encodeURIComponent(targetId)}`),
  retrieve: (params: {
    q: string;
    policy: string;
    env?: string;
    as_of?: string;
    historical_mode?: string;
  }) => {
    const qs = new URLSearchParams({ q: params.q, policy: params.policy });
    if (params.env) qs.set("env", params.env);
    if (params.as_of) qs.set("as_of", params.as_of);
    if (params.historical_mode) qs.set("historical_mode", params.historical_mode);
    return requestJson<RetrievalResponse>(`/api/retrieve?${qs.toString()}`);
  },
  updateSource: (sourceId: string, body: { uri: string; content: string; title?: string }) =>
    requestJson(`/api/sources/${encodeURIComponent(sourceId)}/update`, {
      method: "POST",
      body: JSON.stringify(body),
    }),
  syncSources: () =>
    requestJson<{ results: Array<Record<string, unknown>> }>("/api/sources/sync", {
      method: "POST",
      body: JSON.stringify({}),
    }),
  repairClaim: (
    claimId: string,
    body: {
      new_statement: string;
      new_object_value: string;
      source_id: string;
      resolution_note: string;
      actor: string;
    }
  ) =>
    requestJson(`/api/repairs/${encodeURIComponent(claimId)}`, {
      method: "POST",
      body: JSON.stringify(body),
    }),
  resolveDispute: (
    winningClaimId: string,
    body: {
      resolution_note: string;
      actor: string;
      evidence_source_id?: string;
    }
  ) =>
    requestJson(`/api/disputes/${encodeURIComponent(winningClaimId)}/resolve`, {
      method: "POST",
      body: JSON.stringify(body),
    }),
  remediateDecision: (
    decisionId: string,
    body: {
      actor: string;
      remediation_note: string;
      action_taken: string;
    }
  ) =>
    requestJson(`/api/decisions/${encodeURIComponent(decisionId)}/remediate`, {
      method: "POST",
      body: JSON.stringify(body),
    }),
  assurance: () => requestJson<AssuranceReport>("/api/assurance"),
  repairProposal: (claimId: string, useAi = false) =>
    requestJson<RepairProposal>(
      `/api/repairs/${encodeURIComponent(claimId)}/proposal?use_ai=${useAi ? "true" : "false"}`
    ),
  discover: (body: { paths: string[]; preview: boolean; from_sources: boolean; use_ai?: boolean }) =>
    requestJson<DiscoveryResponse>("/api/discover", {
      method: "POST",
      body: JSON.stringify(body),
    }),
  candidates: (status = "pending") =>
    requestJson<{ items: CandidateItem[] }>(`/api/candidates?status=${encodeURIComponent(status)}`),
  updateCandidate: (
    candidateId: string,
    body: {
      statement?: string;
      object_value?: string;
      section_hint?: string | null;
      proposed_dependencies?: Array<{ target_id: string; semantics: string; origin?: string; rationale?: string }>;
    }
  ) =>
    requestJson<CandidateItem>(`/api/candidates/${encodeURIComponent(candidateId)}`, {
      method: "POST",
      body: JSON.stringify(body),
    }),
  acceptCandidate: (
    candidateId: string,
    body: {
      actor: string;
      approve_dependencies?: boolean;
      as_unverified?: boolean;
      statement?: string;
      object_value?: string;
    }
  ) =>
    requestJson<Record<string, unknown>>(`/api/candidates/${encodeURIComponent(candidateId)}/accept`, {
      method: "POST",
      body: JSON.stringify(body),
    }),
  rejectCandidate: (candidateId: string, body: { actor: string; reason: string }) =>
    requestJson<Record<string, unknown>>(`/api/candidates/${encodeURIComponent(candidateId)}/reject`, {
      method: "POST",
      body: JSON.stringify(body),
    }),
};
