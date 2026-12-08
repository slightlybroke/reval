import rawArtifact from "./benchmark-v0.1.0-corrected.json";

export interface StrategyStats {
  scenario: string;
  strategy: "naive_retrieval" | "full_refresh" | "reval_selective";
  repeats: number;
  total_claims: number;
  ground_truth_affected: number;
  truly_unaffected: number;
  returned_count: number;
  flagged_for_review: number;
  preserved_safe: number;
  tp: number;
  fp: number;
  fn: number;
  tn: number;
  stale_exposure_rate: number;
  invalidation_precision: number;
  invalidation_recall: number;
  repair_amplification: number;
  context_availability: number;
  median_latency_ms: number;
  p95_latency_ms: number;
  per_trial_correctness_consistent: boolean;
  trial_latencies_ms: number[];
}

export interface ScenarioData {
  scenario: string;
  description: string;
  storage_mode: "single_file_rl" | "in_memory";
  per_trial_correctness_consistent: boolean;
  strategies: StrategyStats[];
  assurance_diagnostics?: {
    gaps_by_category: Record<string, number>;
    orphaned_claim_ids: string[];
    completeness_warning: string;
  };
}

const scenarios = rawArtifact.scenarios as ScenarioData[];

function getStrategy(scenarioName: string, strategyName: StrategyStats["strategy"]): StrategyStats {
  const sc = scenarios.find((s) => s.scenario === scenarioName);
  if (!sc) {
    throw new Error(`Missing scenario '${scenarioName}' in benchmark-v0.1.0-corrected.json`);
  }
  const st = sc.strategies.find((x) => x.strategy === strategyName);
  if (!st) {
    throw new Error(`Missing strategy '${strategyName}' in scenario '${scenarioName}'`);
  }
  return st;
}

const lgNaive = getStrategy("large_graph_scale", "naive_retrieval");
const lgFull = getStrategy("large_graph_scale", "full_refresh");
const lgReval = getStrategy("large_graph_scale", "reval_selective");
const lgDesc = scenarios.find((s) => s.scenario === "large_graph_scale")?.description ?? "";
const sourcesMatch = lgDesc.match(/(\d+)\s+sources/);
const largeSourcesCount = sourcesMatch ? Number(sourcesMatch[1]) : 50;

const negCtrlScenario = scenarios.find((s) => s.scenario === "incomplete_dependency_coverage");
const negCtrlReval = getStrategy("incomplete_dependency_coverage", "reval_selective");

export const BENCHMARK_META = {
  artifactVersion: rawArtifact.artifact_version,
  relateVersion: rawArtifact.provenance.relate_db_version,
  pythonVersion: rawArtifact.provenance.python_version,
  osPlatform: rawArtifact.provenance.os_platform,
  processor: rawArtifact.provenance.processor,
  cpuCount: rawArtifact.provenance.cpu_count_logical,
  measuredAtUtc: rawArtifact.provenance.measured_at_utc,
  gitHead: rawArtifact.provenance.git_head,
  workingTreeDirty: rawArtifact.provenance.working_tree_dirty,
  sourcesSha256: rawArtifact.provenance.evaluated_sources_sha256,
  repeatsPerScenario: rawArtifact.repeats_per_scenario,
  totalScenarios: scenarios.length,
  methodologyNote: rawArtifact.methodology_note,
  timingBoundaries: rawArtifact.timing_boundaries,
  metricDefinitions: rawArtifact.metric_definitions,
} as const;

export const LARGE_SCALE_SUMMARY = {
  sourcesCount: largeSourcesCount,
  totalClaims: lgReval.total_claims,
  affectedClaims: lgReval.ground_truth_affected,
  preservedUnaffected: lgReval.preserved_safe,
  reviewScopeReductionPct: Number(
    (((lgFull.flagged_for_review - lgReval.flagged_for_review) / lgFull.flagged_for_review) * 100).toFixed(1)
  ),
  staleExposurePct: Number((lgReval.stale_exposure_rate * 100).toFixed(1)),
  naiveStaleExposurePct: Number((lgNaive.stale_exposure_rate * 100).toFixed(1)),
  medianMs: lgReval.median_latency_ms,
  p95Ms: lgReval.p95_latency_ms,
  naiveMedianMs: lgNaive.median_latency_ms,
  fullMedianMs: lgFull.median_latency_ms,
  precisionPct: Number((lgReval.invalidation_precision * 100).toFixed(0)),
  recallPct: Number((lgReval.invalidation_recall * 100).toFixed(0)),
} as const;

export const NEGATIVE_CONTROL_SUMMARY = {
  scenarioName: "incomplete_dependency_coverage",
  description: negCtrlScenario?.description ?? "",
  recallPct: Number((negCtrlReval.invalidation_recall * 100).toFixed(0)),
  staleExposurePct: Number((negCtrlReval.stale_exposure_rate * 100).toFixed(0)),
  precisionPct: Number((negCtrlReval.invalidation_precision * 100).toFixed(0)),
  tp: negCtrlReval.tp,
  fn: negCtrlReval.fn,
  orphanedGaps: negCtrlScenario?.assurance_diagnostics?.gaps_by_category.orphaned_context ?? 0,
  orphanedClaimIds: negCtrlScenario?.assurance_diagnostics?.orphaned_claim_ids ?? [],
  completenessWarning: negCtrlScenario?.assurance_diagnostics?.completeness_warning ?? "",
} as const;

export const ALL_SCENARIOS = scenarios;
