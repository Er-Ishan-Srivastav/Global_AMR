export const API_BASE_URL =
  import.meta.env.VITE_API_BASE_URL?.replace(/\/$/, "") || "http://127.0.0.1:8000";

export interface IndicatorRow {
  country_iso3: string;
  country_name: string;
  year: number;
  organism_id: string;
  organism_name: string;
  antibiotic_class: string;
  antibiotic_class_name: string;
  resistance_prevalence?: number;
  gene_detect_freq?: number;
  tested_n?: number;
  eligible_isolates?: number;
  data_confidence: string;
  data_source: string;
}

export interface GoldEnvelope<T> {
  table: string;
  grain: string;
  storage_backend: string;
  data_mode: string;
  data_status: string;
  provenance: Record<string, string>;
  count: number;
  records: T[];
  caveat?: string;
}

export interface ReleaseMetadata {
  release_id: string;
  created_at_utc: string;
  data_mode: string;
  data_status: string;
  source_release: string;
  transform_engine: string;
  available_domains: Record<string, { status: string; rows: number | null }>;
  gold_tables: Record<string, number>;
  dq_passed: boolean;
  dq_checks: string;
  raw_checksums: Record<string, string>;
}

export interface DqCheck {
  name: string;
  passed: boolean;
  observed: unknown;
  detail: string;
}

export interface DqScorecard {
  scorecard_version: string;
  data_status: string;
  source_release: string;
  built_at_utc: string;
  passed: boolean;
  checks_passed: number;
  checks_total: number;
  failed_checks: string[];
  metrics: {
    isolates_total: number;
    eligible_assembled_isolates: number;
    zero_hit_isolates: number;
    mapped_geo_isolates: number;
    mapped_geo_pct: number;
    amr_gene_hit_annotations: number;
    ast_observations_total: number;
    ast_link_counts: Record<string, number>;
    reliability_rows: number;
    reliability_review_flags: number;
  };
  checks: DqCheck[];
}

export interface OrganismSummary {
  taxgroup_name: string;
  isolate_count: number;
  eligible_isolates: number;
  zero_hit_isolates: number;
  amr_positive_isolates: number;
  pct_with_amr_genes: number | null;
  mean_amr_genes: number | null;
  isolate_countries: number;
  ast_obs_count: number;
  ast_distinct_targets: number | null;
  ast_antibiotics: number | null;
  ast_resistant_n: number | null;
  ast_intermediate_n: number | null;
  ast_susceptible_n: number | null;
  ast_other_n: number | null;
  ast_tested_definitive_n: number | null;
  ast_resistance_pct: number | null;
  ast_matched_asm_n: number | null;
  ast_unmatched_no_asm_n: number | null;
  source_release: string;
}

export interface GenomicGeneRow {
  organism_name: string;
  gene_symbol: string;
  detections: number;
  eligible_isolates: number;
  detection_rate: number | null;
  ci_low: number | null;
  ci_high: number | null;
  confidence_tier: string;
  raw_hit_annotations: number;
  plus_annotations: number;
  source_release: string;
}

export interface GenomicTrendRow {
  taxgroup_name: string;
  year: number;
  gene_symbol: string;
  gene_hit_isolates: number;
  eligible_isolates: number;
  detection_rate: number | null;
  ci_low: number | null;
  ci_high: number | null;
  confidence_tier: string;
}

export interface GeneSharingRow {
  gene_symbol: string;
  species_count: number;
  organisms_observed: string[];
  gene_hit_isolates: number;
  total_eligible_isolates: number;
  global_detection_rate: number | null;
  interpretation_note: string;
  source_release: string;
}

export interface AstRow {
  taxgroup_name: string;
  antibiotic: string;
  year: number | null;
  country_iso3?: string | null;
  country_name?: string | null;
  resistant_n: number;
  intermediate_n: number;
  susceptible_n: number;
  other_n: number;
  tested_definitive_n: number;
  total_obs_n: number;
  distinct_targets_n: number;
  matched_asm_obs_n: number;
  unmatched_no_asm_obs_n: number;
  resistance_pct: number | null;
  ci_low: number | null;
  ci_high: number | null;
  confidence_tier: string;
  data_source: string;
  source_release: string;
}

export interface GeoRow {
  source_name: string;
  country_iso3: string;
  country_name: string;
  row_count: number;
  eligible_isolates: number | null;
  zero_hit_isolates: number | null;
  amr_positive_isolates: number | null;
  mean_amr_genes: number | null;
  organism_groups: number;
  resistant_n: number | null;
  tested_definitive_n: number | null;
  resistance_pct: number | null;
  source_release: string;
}

export interface CoverageRow {
  source_name: string;
  taxgroup_name?: string | null;
  row_count: number;
  eligible_records: number | null;
  eligibility_pct: number | null;
  zero_hit_isolates?: number | null;
  missing_geo_pct: number | null;
  missing_year_pct: number | null;
  missing_date_pct: number | null;
  min_year?: number | null;
  max_year?: number | null;
  mapped_countries?: number | null;
  coverage_note?: string | null;
}

export interface ReliabilityRow {
  taxgroup_name: string;
  antibiotic: string;
  year: number;
  resistant_n: number | null;
  tested_definitive_n: number | null;
  resistance_pct: number | null;
  ci_low: number | null;
  ci_high: number | null;
  method: string;
  eligible_history_years: number;
  baseline_median: number | null;
  baseline_mad: number | null;
  robust_z_score: number | null;
  is_review_flag: boolean;
  confidence_tier: string;
  review_reason: string;
  caveat: string;
}

export interface OverviewResponse {
  data_mode: string;
  data_status: string;
  release: ReleaseMetadata | null;
  scorecard_summary: {
    passed: boolean;
    checks_passed: number;
    checks_total: number;
    metrics: DqScorecard["metrics"];
  } | null;
  source_coverage: CoverageRow[];
  phenotype_totals: Record<string, number>;
  top_organisms: OrganismSummary[];
  top_genes: GenomicGeneRow[];
  counts?: { isolate_taxgroups: number; ast_taxgroups: number };
}

export interface CatalogSource {
  id: string;
  name: string;
  grain: string;
  phase: string;
  status: string;
  row_count: number | null;
}

export interface FacetsResponse {
  data_mode: string;
  taxgroups: string[];
  ast_taxgroups: string[];
  antibiotics: string[];
  years: number[];
  countries: string[];
  top_genes: string[];
}

export interface ProvenanceResponse {
  data_mode: string;
  source_manifest: Array<Record<string, string>>;
  release_metadata: ReleaseMetadata | null;
  dq_scorecard: DqScorecard | null;
  reconciliation_summary: Record<string, unknown> | null;
}

export interface AskResponse {
  answer: string;
  citations: string[];
  provider_mode: string;
  data_mode: string;
  limitations: string[];
  requires_human_review: boolean;
}

export async function fetchJson<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${API_BASE_URL}${path}`, init);
  if (!response.ok) {
    throw new Error(`API ${response.status}: ${await response.text()}`);
  }
  return (await response.json()) as T;
}

export function exportUrl(table: string, limit = 2000): string {
  return `${API_BASE_URL}/v1/export/${encodeURIComponent(table)}?limit=${limit}`;
}

export function fmtNum(value: number | null | undefined): string {
  if (value === null || value === undefined || Number.isNaN(value)) return "—";
  return new Intl.NumberFormat("en-US").format(value);
}

export function fmtPct(value: number | null | undefined, digits = 1): string {
  if (value === null || value === undefined || Number.isNaN(value)) return "—";
  return `${value.toFixed(digits)}%`;
}

export function fmtRatePct(value: number | null | undefined, digits = 1): string {
  if (value === null || value === undefined || Number.isNaN(value)) return "—";
  return `${(value * 100).toFixed(digits)}%`;
}
