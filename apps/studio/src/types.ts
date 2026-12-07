export type NavRoute =
  | "overview"
  | "discover"
  | "assurance"
  | "graph"
  | "context"
  | "sources"
  | "repairs"
  | "simulator"
  | "activity";

export interface HealthResponse {
  workspace_id: string;
  database_path: string;
  total_sources: number;
  total_claims: number;
  status_counts: Record<string, number>;
  open_repair_tasks: number;
  decisions_needing_review: number;
  total_decisions: number;
  remediation_required_decisions: number;
  schema_version: number;
  activity_seq?: number;
  studio_available?: boolean;
}

export interface GraphNode {
  id: string;
  kind: "source" | "claim" | "decision";
  label: string;
  status: string;
  metadata: Record<string, unknown>;
}

export interface GraphEdge {
  id: string;
  source: string;
  target: string;
  type: string;
  semantics: string;
}

export interface GraphSnapshot {
  workspace_id: string;
  nodes: GraphNode[];
  edges: GraphEdge[];
  summary: HealthResponse;
}

export interface SourceItem {
  id: string;
  uri: string;
  title: string;
  status: string;
  latest_revision: number;
  active_revision_id: string;
  content_hash: string;
  observed_at: string;
  linked_claims: number;
}

export interface ClaimItem {
  id: string;
  kind: string;
  subject: string;
  predicate: string;
  object_value: string;
  statement: string;
  environment: string;
  status: string;
  freshness_state: string;
  confidence: number;
  authority: string;
  revision: number;
  stale_reason: string | null;
  valid_from: string | null;
  valid_to: string | null;
  observed_at: string | null;
  verified_at: string | null;
  evidence_sources: string[];
}

export interface SourceRevisionItem {
  revision_id: string;
  revision_number: number;
  content_hash: string;
  observed_at: string;
  content: string;
  supersedes_revision_id: string | null;
  is_active: boolean;
}

export interface SourceRevisionsResponse {
  source: SourceItem & { unavailable_reason?: string | null };
  revisions: SourceRevisionItem[];
}

export interface DecisionItem {
  id: string;
  summary: string;
  execution_status: string;
  integrity_status: string;
  owner: string;
  created_at: string;
  remediated_at?: string | null;
  remediated_by?: string | null;
  remediation_note?: string | null;
  action_taken?: string | null;
  claims: Array<{ claim_id: string; status: string; historical: boolean }>;
}

export interface RepairTaskItem {
  id: string;
  target_id: string;
  target_kind: string;
  task_kind: string;
  status: string;
  reason: string;
  created_at: string;
  resolved_at: string | null;
  resolution_note: string | null;
}

export interface ImpactPath {
  target_id: string;
  target_kind: string;
  target_status: string;
  disposition: string;
  path_ids: string[];
  edge_chain: string[];
  depth: number;
}

export interface ImpactReport {
  source_id: string;
  active_revision_id: string | null;
  affected_claims: ImpactPath[];
  flagged_decisions: ImpactPath[];
  unaffected_references: ImpactPath[];
}

export interface RetrievedItem {
  claim_id: string;
  statement: string;
  subject: string;
  predicate: string;
  object_value: string;
  environment: string;
  status: string;
  revision: number;
  freshness_state: string;
  confidence: number;
  authority: string;
  valid_from: string;
  valid_to: string | null;
  observed_at: string;
  recorded_at: string;
  verified_at: string | null;
  warning: string | null;
  evidence_sources: string[];
}

export interface BlockedItem {
  claim_id: string;
  statement: string;
  status: string;
  reason: string;
  freshness_state: string;
  confidence: number;
  authority: string;
}

export interface RetrievalResponse {
  query: string;
  policy: string;
  items: RetrievedItem[];
  blocked: BlockedItem[];
  as_of: string | null;
  historical_mode: string | null;
}

export interface InspectionResponse {
  kind: "claim" | "decision";
  record: Record<string, unknown>;
  evidence?: Array<Record<string, unknown>>;
  upstream_dependencies?: Array<Record<string, unknown>>;
  downstream_dependents?: Array<Record<string, unknown>>;
  conflicts?: Array<Record<string, unknown>>;
  transitions?: Array<Record<string, unknown>>;
  used_by_decisions?: Array<Record<string, unknown>>;
  used_context?: Array<Record<string, unknown>>;
  repair_tasks?: Array<Record<string, unknown>>;
}

export interface EventsResponse {
  seq: number;
  live_activity: Array<{
    seq: number;
    category: string;
    summary: string;
    timestamp: string;
    payload: Record<string, unknown>;
  }>;
  graph_events: Array<{
    id: string;
    event_type: string;
    actor_or_source: string;
    summary: string;
    timestamp: string;
  }>;
}

export interface ProposedDependencyItem {
  target_id: string;
  semantics: string;
  origin: string;
  rationale: string;
  verified: boolean;
}

export interface CandidateItem {
  candidate_id: string;
  source_id: string;
  source_uri: string;
  revision_id: string | null;
  content_hash: string;
  subject: string;
  predicate: string;
  object_value: string;
  statement: string;
  kind: string;
  environment: string;
  authority: string;
  proposed_confidence: number;
  extraction_method: string;
  section_hint: string | null;
  evidence_excerpt: string;
  proposed_dependencies: ProposedDependencyItem[];
  status: string;
  accepted_claim_id: string | null;
  requires_human_review: boolean;
  reviewed_by?: string | null;
  reviewed_at?: string | null;
  rejection_reason?: string | null;
}

export interface DiscoveryResponse {
  workspace_root: string;
  preview: boolean;
  sources_scanned: number;
  files_skipped: number;
  candidates: CandidateItem[];
  new_candidates: number;
  existing_candidates: number;
  errors: string[];
  limitations: string[];
}

export interface AssuranceGapItem {
  gap_id: string;
  category: string;
  severity: string;
  target_id: string;
  target_kind: string;
  explanation: string;
  suggested_action: string;
}

export interface AssuranceReport {
  workspace_id: string;
  observed_metrics: Record<string, number>;
  gaps_by_category: Record<string, number>;
  gaps: AssuranceGapItem[];
  suggested_tasks: string[];
  completeness_warning: string;
}

export interface RepairProposal {
  claim_id: string;
  current_status: string;
  current_statement: string;
  current_object_value: string;
  source_id: string | null;
  section_hint: string | null;
  previous_revision_id: string | null;
  active_revision_id: string | null;
  revision_diff: string;
  proposed_statement: string | null;
  proposed_object_value: string | null;
  proposal_method: string;
  proposal_confidence: number;
  requires_human_review: boolean;
  explanation: string;
  downstream_dependents: Array<{ id: string; status: string; statement: string; depth: number }>;
  unaffected_reference_dependents: Array<{ id: string; status: string; statement: string }>;
  proposed_decisions_recoverable: string[];
  executed_decisions_requiring_remediation: string[];
  policy_notice: string;
}
