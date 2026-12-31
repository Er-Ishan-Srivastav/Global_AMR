import { useQuery } from "@tanstack/react-query";
import { CheckCircle2, Download, FileCheck2, ShieldAlert, XCircle } from "lucide-react";
import { useMemo, useState } from "react";
import { EChart } from "../components/EChart";
import {
  ConfidenceBadge,
  EmptyState,
  ErrorState,
  KpiCard,
  LoadingState,
  SectionCaveat,
} from "../components/StatusPrimitives";
import {
  type CoverageRow,
  exportUrl,
  type FacetsResponse,
  fetchJson,
  fmtNum,
  fmtPct,
  fmtRatePct,
  type GeneSharingRow,
  type GenomicGeneRow,
  type GenomicTrendRow,
  type GoldEnvelope,
  type ProvenanceResponse,
  type ReliabilityRow,
} from "../lib/api";

// ---------------------------------------------------------------------------
// 5. Genomic Resistance Evidence
// ---------------------------------------------------------------------------

export function GenomicEvidence({ facets }: { facets?: FacetsResponse }) {
  const [organism, setOrganism] = useState("E.coli and Shigella");
  const [selectedGene, setSelectedGene] = useState("");
  const [minSpecies, setMinSpecies] = useState(5);

  const genesQuery = useQuery({
    queryKey: ["genomic-genes", organism],
    queryFn: () => {
      const p = new URLSearchParams({ limit: "30" });
      if (organism) p.set("organism_name", organism);
      return fetchJson<GoldEnvelope<GenomicGeneRow>>(`/v1/gold/genomic?${p.toString()}`);
    },
  });

  const activeGene = selectedGene || genesQuery.data?.records?.[0]?.gene_symbol || "";
  const trendQuery = useQuery({
    queryKey: ["genomic-trends", organism, activeGene],
    queryFn: () => {
      const p = new URLSearchParams({ limit: "100", taxgroup_name: organism, gene_symbol: activeGene });
      return fetchJson<GoldEnvelope<GenomicTrendRow>>(`/v1/gold/genomic-trends?${p.toString()}`);
    },
    enabled: Boolean(organism && activeGene),
  });

  const sharingQuery = useQuery({
    queryKey: ["gene-sharing", minSpecies],
    queryFn: () => fetchJson<GoldEnvelope<GeneSharingRow>>(`/v1/gold/gene-sharing?min_species=${minSpecies}&limit=40`),
  });

  const topGenes = (genesQuery.data?.records ?? []).slice(0, 18);
  const barOption = {
    tooltip: { trigger: "axis" as const, axisPointer: { type: "shadow" as const } },
    grid: { left: 135, right: 30, top: 14, bottom: 28 },
    xAxis: { type: "value" as const, axisLabel: { formatter: (v: number) => `${(v * 100).toFixed(0)}%` } },
    yAxis: {
      type: "category" as const,
      inverse: true,
      data: topGenes.map((g) => g.gene_symbol),
      axisLabel: { fontSize: 11, fontFamily: "monospace" },
    },
    series: [
      {
        name: "Detection Rate",
        type: "bar" as const,
        data: topGenes.map((g) => g.detection_rate ?? 0),
        itemStyle: { color: "#7c3aed", borderRadius: [0, 4, 4, 0] },
      },
    ],
  };

  const tRows = trendQuery.data?.records ?? [];
  const trendOption = {
    tooltip: { trigger: "axis" as const },
    grid: { left: 52, right: 56, top: 20, bottom: 32 },
    xAxis: { type: "category" as const, data: tRows.map((r) => String(r.year)) },
    yAxis: [
      { type: "value" as const, name: "Rate %", axisLabel: { formatter: "{value}%" } },
      { type: "value" as const, name: "Eligible (n)", splitLine: { show: false } },
    ],
    series: [
      {
        name: "Eligible isolates",
        type: "bar" as const,
        yAxisIndex: 1,
        data: tRows.map((r) => r.eligible_isolates),
        itemStyle: { color: "rgba(124, 58, 237, 0.16)" },
      },
      {
        name: "Gene detection %",
        type: "line" as const,
        data: tRows.map((r) => (r.detection_rate !== null ? Number((r.detection_rate * 100).toFixed(2)) : null)),
        lineStyle: { color: "#6d28d9", width: 2.5 },
        itemStyle: { color: "#6d28d9" },
      },
    ],
  };

  return (
    <div className="space-y-6">
      <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
        <div className="mb-4 flex flex-wrap items-end gap-3">
          <label className="text-xs font-semibold text-slate-600">
            Organism Group
            <select
              className="mt-1 block min-w-[230px] rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm font-normal"
              value={organism}
              onChange={(e) => {
                setOrganism(e.target.value);
                setSelectedGene("");
              }}
            >
              {(facets?.taxgroups ?? ["E.coli and Shigella"]).map((tg) => (
                <option key={tg} value={tg}>{tg}</option>
              ))}
            </select>
          </label>
          <label className="text-xs font-semibold text-slate-600">
            Highlight Gene (Trend)
            <select
              className="mt-1 block min-w-[180px] rounded-lg border border-slate-300 bg-white px-3 py-2 font-mono text-sm font-normal"
              value={activeGene}
              onChange={(e) => setSelectedGene(e.target.value)}
            >
              {(genesQuery.data?.records ?? []).map((g) => (
                <option key={g.gene_symbol} value={g.gene_symbol}>{g.gene_symbol}</option>
              ))}
            </select>
          </label>
        </div>

        <div className="grid gap-6 lg:grid-cols-2">
          <div>
            <h2 className="text-base font-semibold text-slate-950">Top AMR Gene Detection Rates</h2>
            <p className="mb-2 text-xs text-slate-500">
              Denominator: ALL eligible assembled isolates in {organism} (including zero-hit isolates)
            </p>
            {genesQuery.isLoading ? (
              <LoadingState />
            ) : genesQuery.isError ? (
              <ErrorState message={genesQuery.error.message} />
            ) : (
              <EChart option={barOption} height={380} />
            )}
          </div>
          <div>
            <h2 className="text-base font-semibold text-slate-950">
              Annual Trend: <span className="font-mono text-violet-800">{activeGene || "—"}</span>
            </h2>
            <p className="mb-2 text-xs text-slate-500">
              Detection frequency within eligible assembled genomes by collection year
            </p>
            {trendQuery.isLoading ? (
              <LoadingState />
            ) : !tRows.length ? (
              <EmptyState message="No annual series with ≥10 detections for this organism and gene." />
            ) : (
              <EChart option={trendOption} height={380} />
            )}
          </div>
        </div>
      </div>

      <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
        <div className="mb-3 flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="text-base font-semibold text-slate-950">Cross-Species AMR Gene Presence</h2>
            <p className="text-xs text-slate-500">Observed shared presence across taxonomic groups (non-causal descriptive evidence)</p>
          </div>
          <label className="text-xs font-semibold text-slate-600">
            Min. species:{" "}
            <input
              type="number"
              min={2}
              max={60}
              className="ml-1 w-16 rounded-md border border-slate-300 px-2 py-1 text-xs"
              value={minSpecies}
              onChange={(e) => setMinSpecies(Math.max(2, Number(e.target.value) || 2))}
            />
          </label>
        </div>
        {sharingQuery.isLoading ? (
          <LoadingState />
        ) : sharingQuery.isError ? (
          <ErrorState message={sharingQuery.error.message} />
        ) : (
          <div className="max-h-[380px] overflow-auto">
            <table className="min-w-full divide-y divide-slate-200 text-xs">
              <thead className="sticky top-0 bg-slate-50 text-left font-semibold text-slate-600">
                <tr>
                  <th className="px-3 py-2">Gene Symbol</th>
                  <th className="px-3 py-2 text-right">Species Count</th>
                  <th className="px-3 py-2 text-right">Isolates w/ Gene</th>
                  <th className="px-3 py-2 text-right">Global Rate</th>
                  <th className="px-3 py-2">Sample Taxonomic Groups</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {(sharingQuery.data?.records ?? []).map((r) => (
                  <tr key={r.gene_symbol} className="hover:bg-slate-50">
                    <td className="px-3 py-2 font-mono font-semibold text-violet-900">{r.gene_symbol}</td>
                    <td className="px-3 py-2 text-right font-semibold">{r.species_count}</td>
                    <td className="px-3 py-2 text-right">{fmtNum(r.gene_hit_isolates)}</td>
                    <td className="px-3 py-2 text-right">{fmtRatePct(r.global_detection_rate, 2)}</td>
                    <td className="px-3 py-2 text-slate-600">
                      {(r.organisms_observed ?? []).slice(0, 5).join(", ")}
                      {(r.organisms_observed?.length ?? 0) > 5 ? ` (+${r.organisms_observed.length - 5} more)` : ""}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      <SectionCaveat>
        Observed cross-species gene presence does <strong>not</strong> prove horizontal gene transfer, plasmid
        transmission, or epidemiological linkage. MicroBIGG-E same-contig co-occurrence enrichment is planned
        for a subsequent iteration.
      </SectionCaveat>
    </div>
  );
}

// ---------------------------------------------------------------------------
// 6. Source Coverage Matrix
// ---------------------------------------------------------------------------

export function CoverageMatrix() {
  const [source, setSource] = useState<"NCBI_ISOLATES" | "NCBI_AST">("NCBI_ISOLATES");
  const covSummary = useQuery({
    queryKey: ["coverage-summary"],
    queryFn: () => fetchJson<GoldEnvelope<CoverageRow>>("/v1/gold/coverage"),
  });
  const matrixQuery = useQuery({
    queryKey: ["coverage-matrix", source],
    queryFn: () => fetchJson<GoldEnvelope<CoverageRow>>(`/v1/gold/coverage-matrix?source_name=${source}&limit=150`),
  });

  const rows = matrixQuery.data?.records ?? [];
  const top = rows.slice(0, 20);
  const missOption = {
    tooltip: { trigger: "axis" as const, axisPointer: { type: "shadow" as const } },
    legend: { bottom: 0, textStyle: { fontSize: 11 } },
    grid: { left: 165, right: 24, top: 16, bottom: 44 },
    xAxis: { type: "value" as const, max: 100, axisLabel: { formatter: "{value}%" } },
    yAxis: {
      type: "category" as const,
      inverse: true,
      data: top.map((r) => r.taxgroup_name ?? r.source_name),
      axisLabel: { fontSize: 11, width: 150, overflow: "truncate" as const },
    },
    series: [
      {
        name: "Missing Geo %",
        type: "bar" as const,
        data: top.map((r) => r.missing_geo_pct ?? 0),
        itemStyle: { color: "#f59e0b" },
      },
      {
        name: "Missing Date %",
        type: "bar" as const,
        data: top.map((r) => r.missing_date_pct ?? 0),
        itemStyle: { color: "#64748b" },
      },
    ],
  };

  return (
    <div className="space-y-6">
      <div className="grid gap-4 md:grid-cols-2">
        {(covSummary.data?.records ?? []).map((s) => (
          <div key={s.source_name} className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
            <p className="text-xs font-bold uppercase tracking-wider text-teal-700">{s.source_name}</p>
            <p className="mt-1 text-2xl font-bold text-slate-950">{fmtNum(s.row_count)} rows</p>
            <div className="mt-3 grid grid-cols-3 gap-2 text-xs">
              <div className="rounded-lg bg-slate-50 p-2">
                <p className="text-slate-500">Eligible / Linked</p>
                <p className="font-semibold text-slate-900">{fmtPct(s.eligibility_pct, 1)}</p>
              </div>
              <div className="rounded-lg bg-slate-50 p-2">
                <p className="text-slate-500">Missing Geo</p>
                <p className="font-semibold text-amber-800">{fmtPct(s.missing_geo_pct, 1)}</p>
              </div>
              <div className="rounded-lg bg-slate-50 p-2">
                <p className="text-slate-500">Missing Date</p>
                <p className="font-semibold text-slate-800">{fmtPct(s.missing_date_pct, 1)}</p>
              </div>
            </div>
            {s.coverage_note && <p className="mt-3 text-[11px] text-slate-500">{s.coverage_note}</p>}
          </div>
        ))}
      </div>

      <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
        <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
          <h2 className="text-base font-semibold text-slate-950">Missingness by Organism Group (Top 20)</h2>
          <div className="flex rounded-lg bg-slate-100 p-1 text-xs font-semibold">
            <button
              type="button"
              onClick={() => setSource("NCBI_ISOLATES")}
              className={`rounded-md px-3 py-1.5 ${source === "NCBI_ISOLATES" ? "bg-white text-teal-800 shadow-sm" : "text-slate-600"}`}
            >
              Isolates
            </button>
            <button
              type="button"
              onClick={() => setSource("NCBI_AST")}
              className={`rounded-md px-3 py-1.5 ${source === "NCBI_AST" ? "bg-white text-violet-800 shadow-sm" : "text-slate-600"}`}
            >
              AST Observations
            </button>
          </div>
        </div>
        {matrixQuery.isLoading ? (
          <LoadingState />
        ) : matrixQuery.isError ? (
          <ErrorState message={matrixQuery.error.message} />
        ) : (
          <>
            <EChart option={missOption} height={380} />
            <div className="mt-4 max-h-[360px] overflow-auto">
              <table className="min-w-full divide-y divide-slate-200 text-xs">
                <thead className="sticky top-0 bg-slate-50 text-left font-semibold text-slate-600">
                  <tr>
                    <th className="px-3 py-2">Organism Group</th>
                    <th className="px-3 py-2 text-right">Rows</th>
                    <th className="px-3 py-2 text-right">Eligible/Linked %</th>
                    <th className="px-3 py-2 text-right">Missing Geo %</th>
                    <th className="px-3 py-2 text-right">Missing Date %</th>
                    <th className="px-3 py-2 text-right">Years</th>
                    <th className="px-3 py-2 text-right">Countries</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {rows.map((r) => (
                    <tr key={`${r.source_name}-${r.taxgroup_name}`} className="hover:bg-slate-50">
                      <td className="px-3 py-2 font-medium">{r.taxgroup_name}</td>
                      <td className="px-3 py-2 text-right">{fmtNum(r.row_count)}</td>
                      <td className="px-3 py-2 text-right">{fmtPct(r.eligibility_pct, 1)}</td>
                      <td className="px-3 py-2 text-right">{fmtPct(r.missing_geo_pct, 1)}</td>
                      <td className="px-3 py-2 text-right">{fmtPct(r.missing_date_pct, 1)}</td>
                      <td className="px-3 py-2 text-right text-slate-600">
                        {r.min_year && r.max_year ? `${r.min_year}–${r.max_year}` : "—"}
                      </td>
                      <td className="px-3 py-2 text-right">{fmtNum(r.mapped_countries)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </>
        )}
      </div>
    </div>
  );
}

// ---------------------------------------------------------------------------
// 7. Data Quality & Reliability Inspector
// ---------------------------------------------------------------------------

export function ReliabilityInspector() {
  const [flaggedOnly, setFlaggedOnly] = useState(true);
  const provQuery = useQuery({
    queryKey: ["provenance"],
    queryFn: () => fetchJson<ProvenanceResponse>("/v1/provenance"),
  });
  const relQuery = useQuery({
    queryKey: ["reliability", flaggedOnly],
    queryFn: () =>
      fetchJson<GoldEnvelope<ReliabilityRow>>(`/v1/gold/reliability?flagged_only=${flaggedOnly}&limit=250`),
  });

  const sc = provQuery.data?.dq_scorecard;
  const relRows = relQuery.data?.records ?? [];

  const scatterOption = useMemo(
    () => ({
      tooltip: {
        trigger: "item" as const,
        formatter: (params: unknown) => {
          const item = params as { data?: [number, number, string] };
          if (!item?.data) return "";
          return `${item.data[2]}<br/>Tested: ${item.data[0]}<br/>Robust Z: ${item.data[1]}`;
        },
      },
      grid: { left: 56, right: 24, top: 20, bottom: 42 },
      xAxis: { type: "log" as const, name: "Definitive Tested (n)", nameLocation: "middle" as const, nameGap: 26 },
      yAxis: { type: "value" as const, name: "Robust Z (MAD)" },
      series: [
        {
          name: "Series Year",
          type: "scatter" as const,
          symbolSize: 8,
          data: relRows
            .filter((r) => r.robust_z_score !== null && (r.tested_definitive_n ?? 0) > 0)
            .map((r) => [r.tested_definitive_n as number, r.robust_z_score as number, `${r.taxgroup_name} · ${r.antibiotic} (${r.year})`]),
          itemStyle: {
            color: (params: unknown) => {
              const item = params as { data?: [number, number, string] };
              return item?.data && Math.abs(item.data[1]) >= 3 ? "#dc2626" : "#0f766e";
            },
          },
        },
      ],
    }),
    [relRows],
  );

  return (
    <div className="space-y-6">
      {sc && (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <KpiCard
            label="DQ Gate Status"
            value={sc.passed ? "PASSED" : "FAILED"}
            sublabel={`${sc.checks_passed}/${sc.checks_total} fail-closed checks`}
            accent={sc.passed ? "emerald" : "amber"}
            icon={<CheckCircle2 size={16} />}
          />
          <KpiCard
            label="Zero-hit Denominator"
            value={fmtNum(sc.metrics.zero_hit_isolates)}
            sublabel="Eligible isolates retained"
            accent="teal"
          />
          <KpiCard
            label="Unlinked AST Retained"
            value={fmtNum(sc.metrics.ast_link_counts.unmatched_no_asm_acc ?? 0)}
            sublabel="No asm_acc (quarantine view)"
            accent="amber"
            icon={<ShieldAlert size={16} />}
          />
          <KpiCard
            label="Median/MAD Review Flags"
            value={fmtNum(sc.metrics.reliability_review_flags)}
            sublabel={`of ${fmtNum(sc.metrics.reliability_rows)} eligible series-years`}
            accent="violet"
          />
        </div>
      )}

      <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
        <h2 className="mb-3 text-base font-semibold text-slate-950">Fail-Closed Data Quality Gate Scorecard</h2>
        {provQuery.isLoading ? (
          <LoadingState />
        ) : !sc ? (
          <EmptyState message="No DQ scorecard found." />
        ) : (
          <div className="grid gap-2 md:grid-cols-2">
            {sc.checks.map((c) => (
              <div
                key={c.name}
                className={`flex items-start gap-2.5 rounded-lg border p-3 text-xs ${
                  c.passed ? "border-emerald-200 bg-emerald-50/50" : "border-rose-200 bg-rose-50"
                }`}
              >
                {c.passed ? (
                  <CheckCircle2 size={16} className="mt-0.5 shrink-0 text-emerald-700" />
                ) : (
                  <XCircle size={16} className="mt-0.5 shrink-0 text-rose-700" />
                )}
                <div className="min-w-0">
                  <p className="font-mono font-semibold text-slate-900">{c.name}</p>
                  <p className="mt-0.5 text-slate-600">{c.detail}</p>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>

      <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
        <div className="mb-3 flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="text-base font-semibold text-slate-950">Historical Reliability &amp; Review-Priority Flags</h2>
            <p className="text-xs text-slate-500">Method: median_mad_v1 (min 4 history years, min 30 tested, |z| ≥ 3.0)</p>
          </div>
          <label className="flex items-center gap-2 text-xs font-semibold text-slate-700">
            <input
              type="checkbox"
              checked={flaggedOnly}
              onChange={(e) => setFlaggedOnly(e.target.checked)}
              className="rounded border-slate-300"
            />
            Show flagged only
          </label>
        </div>
        {relQuery.isLoading ? (
          <LoadingState />
        ) : relQuery.isError ? (
          <ErrorState message={relQuery.error.message} />
        ) : !relRows.length ? (
          <EmptyState message="No series match the selected filter." />
        ) : (
          <>
            <EChart option={scatterOption} height={280} />
            <div className="mt-4 max-h-[340px] overflow-auto">
              <table className="min-w-full divide-y divide-slate-200 text-xs">
                <thead className="sticky top-0 bg-slate-50 text-left font-semibold text-slate-600">
                  <tr>
                    <th className="px-3 py-2">Organism</th>
                    <th className="px-3 py-2">Antibiotic</th>
                    <th className="px-3 py-2">Year</th>
                    <th className="px-3 py-2 text-right">R %</th>
                    <th className="px-3 py-2 text-right">Median %</th>
                    <th className="px-3 py-2 text-right">Robust Z</th>
                    <th className="px-3 py-2 text-right">Tested (n)</th>
                    <th className="px-3 py-2">Reason</th>
                    <th className="px-3 py-2">Confidence</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {relRows.map((r, idx) => (
                    <tr key={`${r.taxgroup_name}-${r.antibiotic}-${r.year}-${idx}`} className="hover:bg-slate-50">
                      <td className="px-3 py-2 font-medium">{r.taxgroup_name}</td>
                      <td className="px-3 py-2">{r.antibiotic}</td>
                      <td className="px-3 py-2">{r.year}</td>
                      <td className="px-3 py-2 text-right font-semibold">{fmtPct(r.resistance_pct, 1)}</td>
                      <td className="px-3 py-2 text-right text-slate-600">{fmtPct(r.baseline_median, 1)}</td>
                      <td className="px-3 py-2 text-right font-mono">{r.robust_z_score?.toFixed(2) ?? "step"}</td>
                      <td className="px-3 py-2 text-right">{fmtNum(r.tested_definitive_n)}</td>
                      <td className="px-3 py-2 text-slate-600">{r.review_reason}</td>
                      <td className="px-3 py-2"><ConfidenceBadge tier={r.confidence_tier} /></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </>
        )}
      </div>

      <SectionCaveat>
        Review flags prioritize <strong>human data-quality and epidemiological investigation only</strong>. They are
        not forecasts, outbreak alerts, or clinical recommendations.
      </SectionCaveat>
    </div>
  );
}

// ---------------------------------------------------------------------------
// 8. Provenance & Exports
// ---------------------------------------------------------------------------

const EXPORT_TABLES = [
  { id: "gold_organism_summary", label: "Organism Summary (128 groups)", desc: "Separate isolate & AST columns" },
  { id: "gold_ncbi_ast_annual", label: "AST Annual Trends", desc: "taxgroup × antibiotic × year" },
  { id: "gold_ncbi_ast_summary", label: "AST Country × Year Matrix", desc: "Full observation-grain summary" },
  { id: "genomic_gene_summary", label: "Genomic Gene Summary", desc: "Incl. zero-hit denominator & Wilson CI" },
  { id: "gold_gene_sharing", label: "Cross-Species Gene Sharing", desc: "Descriptive shared presence" },
  { id: "gold_geo_summary", label: "Geographic Summary", desc: "Separated by source grain" },
  { id: "gold_coverage_matrix", label: "Coverage Matrix", desc: "Missingness & eligibility per group" },
  { id: "gold_trend_reliability", label: "Reliability Review Flags", desc: "Median/MAD historical flags" },
];

export function ProvenanceExports() {
  const query = useQuery({
    queryKey: ["provenance"],
    queryFn: () => fetchJson<ProvenanceResponse>("/v1/provenance"),
  });

  if (query.isLoading) return <LoadingState />;
  if (query.isError) return <ErrorState message={query.error.message} />;
  const data = query.data;
  const manifest = data?.source_manifest ?? [];

  return (
    <div className="space-y-6">
      <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
        <div className="mb-3 flex items-center gap-2">
          <FileCheck2 size={18} className="text-teal-700" />
          <div>
            <h2 className="text-base font-semibold text-slate-950">Provenance-Stamped Gold Exports</h2>
            <p className="text-xs text-slate-500">
              Every CSV download includes embedded release, source, timestamp, and status header metadata (formula-injection safe).
            </p>
          </div>
        </div>
        <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-4">
          {EXPORT_TABLES.map((t) => (
            <div key={t.id} className="flex flex-col justify-between rounded-lg border border-slate-200 bg-slate-50/70 p-3">
              <div>
                <p className="text-xs font-bold text-slate-900">{t.label}</p>
                <p className="mt-1 text-[11px] text-slate-500">{t.desc}</p>
              </div>
              <a
                href={exportUrl(t.id, 5000)}
                className="mt-3 inline-flex items-center justify-center gap-1.5 rounded-lg bg-teal-700 px-3 py-1.5 text-xs font-semibold text-white hover:bg-teal-800"
              >
                <Download size={13} /> Download CSV
              </a>
            </div>
          ))}
        </div>
      </div>

      <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
        <h2 className="mb-3 text-base font-semibold text-slate-950">Registered Source Manifest (`docs/source_manifest.csv`)</h2>
        <div className="overflow-x-auto">
          <table className="min-w-full divide-y divide-slate-200 text-xs">
            <thead className="bg-slate-50 text-left font-semibold text-slate-600">
              <tr>
                <th className="px-3 py-2">Source ID</th>
                <th className="px-3 py-2">Release</th>
                <th className="px-3 py-2">Retrieved</th>
                <th className="px-3 py-2 text-right">Rows</th>
                <th className="px-3 py-2">SHA-256 (prefix)</th>
                <th className="px-3 py-2">Licence</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {manifest.map((m) => (
                <tr key={`${m.source_id}-${m.sha256}`} className="hover:bg-slate-50">
                  <td className="px-3 py-2 font-mono font-semibold text-slate-900">{m.source_id}</td>
                  <td className="px-3 py-2">{m.release_version}</td>
                  <td className="px-3 py-2">{m.retrieval_date}</td>
                  <td className="px-3 py-2 text-right">{fmtNum(Number(m.row_count))}</td>
                  <td className="px-3 py-2 font-mono text-slate-600">{(m.sha256 ?? "").slice(0, 16)}…</td>
                  <td className="px-3 py-2 text-slate-600">{m.licence}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      <SectionCaveat>
        Non-clinical research platform only: no diagnosis, prescribing, dosing, patient-level PHI, causal
        transmission claims, wastewater surveillance, or future resistance forecasting.
      </SectionCaveat>
    </div>
  );
}
