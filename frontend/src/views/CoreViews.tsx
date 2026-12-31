import { useQuery } from "@tanstack/react-query";
import {
  createColumnHelper,
  flexRender,
  getCoreRowModel,
  getSortedRowModel,
  type SortingState,
  useReactTable,
} from "@tanstack/react-table";
import {
  Activity,
  ArrowRight,
  Database,
  Dna,
  Globe2,
  Microscope,
  ShieldCheck,
} from "lucide-react";
import { useMemo, useState } from "react";
import { EChart } from "../components/EChart";
import {
  ConfidenceBadge,
  EmptyState,
  ErrorState,
  KpiCard,
  LoadingState,
  SectionCaveat,
  SourceStatusBadge,
} from "../components/StatusPrimitives";
import {
  type AstRow,
  type CatalogSource,
  type FacetsResponse,
  fetchJson,
  fmtNum,
  fmtPct,
  type GeoRow,
  type GoldEnvelope,
  type OrganismSummary,
  type OverviewResponse,
} from "../lib/api";

// ---------------------------------------------------------------------------
// 1. Executive Overview
// ---------------------------------------------------------------------------

export function ExecutiveOverview({ onNavigate }: { onNavigate: (tab: string) => void }) {
  const overviewQuery = useQuery({
    queryKey: ["overview"],
    queryFn: () => fetchJson<OverviewResponse>("/v1/overview"),
  });
  const catalogQuery = useQuery({
    queryKey: ["catalog"],
    queryFn: () => fetchJson<{ sources: CatalogSource[] }>("/v1/catalog"),
  });

  if (overviewQuery.isLoading) return <LoadingState message="Loading executive AMR overview…" />;
  if (overviewQuery.isError) return <ErrorState message={overviewQuery.error.message} />;
  const data = overviewQuery.data;
  if (!data || !data.scorecard_summary || !data.release) {
    return (
      <EmptyState message="Gold marts are not yet built. Run scripts/run_ncbi_demo_pipeline.py to populate real NCBI surveillance analytics." />
    );
  }

  const m = data.scorecard_summary.metrics;
  const topOrgs = data.top_organisms.slice(0, 12);
  const pheno = data.phenotype_totals;

  const orgOption = {
    tooltip: { trigger: "axis" as const, axisPointer: { type: "shadow" as const } },
    grid: { left: 175, right: 24, top: 16, bottom: 28 },
    xAxis: { type: "value" as const, axisLabel: { fontSize: 11 } },
    yAxis: {
      type: "category" as const,
      inverse: true,
      data: topOrgs.map((o) => o.taxgroup_name),
      axisLabel: { fontSize: 11, width: 160, overflow: "truncate" as const },
    },
    series: [
      {
        name: "Assembled Isolates",
        type: "bar" as const,
        data: topOrgs.map((o) => o.isolate_count),
        itemStyle: { color: "#0f766e", borderRadius: [0, 4, 4, 0] },
      },
    ],
  };

  const phenoOption = {
    tooltip: { trigger: "item" as const, formatter: "{b}: {c} ({d}%)" },
    legend: { bottom: 0, textStyle: { fontSize: 11 } },
    series: [
      {
        name: "AST Phenotypes",
        type: "pie" as const,
        radius: ["48%", "74%"],
        center: ["50%", "44%"],
        label: { show: false },
        data: [
          { value: pheno.susceptible ?? 0, name: "Susceptible", itemStyle: { color: "#10b981" } },
          { value: pheno.resistant ?? 0, name: "Resistant", itemStyle: { color: "#dc2626" } },
          { value: pheno.other ?? 0, name: "Other / Non-std", itemStyle: { color: "#94a3b8" } },
          { value: pheno.intermediate ?? 0, name: "Intermediate", itemStyle: { color: "#f59e0b" } },
        ],
      },
    ],
  };

  const stages = [
    { label: "Raw", detail: "Immutable Parquet + SHA-256" },
    { label: "Bronze", detail: `${fmtNum(m.isolates_total)} iso · ${fmtNum(m.ast_observations_total)} AST` },
    { label: "Silver", detail: `${fmtNum(m.amr_gene_hit_annotations)} gene hits` },
    { label: "Gold", detail: `${Object.keys(data.release.gold_tables).length} analytical marts` },
    { label: "DQ Gates", detail: `${data.scorecard_summary.checks_passed}/${data.scorecard_summary.checks_total} passed` },
    { label: "API + UI", detail: "DuckDB read-only serving" },
  ];

  return (
    <div className="space-y-6">
      {/* KPI row */}
      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <KpiCard
          label="Assembled Isolates"
          value={fmtNum(m.isolates_total)}
          sublabel={`${data.counts?.isolate_taxgroups ?? 128} taxonomic groups · incl. ${fmtNum(m.zero_hit_isolates)} zero-hit`}
          accent="teal"
          icon={<Microscope size={17} />}
        />
        <KpiCard
          label="AMR Gene Annotations"
          value={fmtNum(m.amr_gene_hit_annotations)}
          sublabel="Exploded from AMR_genotypes (genomic grain)"
          accent="violet"
          icon={<Dna size={17} />}
        />
        <KpiCard
          label="AST Observations"
          value={fmtNum(m.ast_observations_total)}
          sublabel={`${data.counts?.ast_taxgroups ?? 60} groups · ${fmtNum(m.ast_link_counts.matched_by_asm_acc ?? 0)} linked`}
          accent="slate"
          icon={<Activity size={17} />}
        />
        <KpiCard
          label="Quality & Geo Coverage"
          value={`${data.scorecard_summary.checks_passed}/${data.scorecard_summary.checks_total} DQ`}
          sublabel={`${fmtPct(m.mapped_geo_pct, 1)} ISO-3 mapped · ${fmtNum(m.reliability_review_flags)} review flags`}
          accent="emerald"
          icon={<ShieldCheck size={17} />}
        />
      </div>

      {/* Pipeline lifecycle */}
      <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
        <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
          <h2 className="text-sm font-semibold uppercase tracking-wider text-slate-600">
            End-to-End Medallion Data Lifecycle
          </h2>
          <span className="text-xs text-slate-500">Release: {data.release.source_release} · {data.release.transform_engine}</span>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          {stages.map((s, idx) => (
            <div key={s.label} className="flex items-center gap-2">
              <div className="rounded-lg border border-teal-200 bg-teal-50/70 px-3 py-2">
                <p className="text-xs font-bold text-teal-900">{s.label}</p>
                <p className="text-[11px] text-teal-800">{s.detail}</p>
              </div>
              {idx < stages.length - 1 && <ArrowRight size={14} className="text-slate-400" />}
            </div>
          ))}
        </div>
      </section>

      {/* Charts */}
      <div className="grid gap-6 lg:grid-cols-3">
        <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm lg:col-span-2">
          <div className="mb-2 flex items-center justify-between gap-2">
            <div>
              <h2 className="text-base font-semibold text-slate-950">Top Taxonomic Groups — Isolate Volume</h2>
              <p className="text-xs text-slate-500">NCBI Pathogen Detection · All eligible assembled isolates (asm_acc IS NOT NULL)</p>
            </div>
            <button
              type="button"
              onClick={() => onNavigate("pathogens")}
              className="text-xs font-semibold text-teal-700 hover:underline"
            >
              Explore all 128 →
            </button>
          </div>
          <EChart option={orgOption} height={310} />
        </section>

        <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
          <h2 className="text-base font-semibold text-slate-950">AST Phenotype Distribution</h2>
          <p className="text-xs text-slate-500">Observation grain ({fmtNum(m.ast_observations_total)} rows)</p>
          <EChart option={phenoOption} height={280} />
          <p className="mt-2 text-[11px] text-slate-500">
            Definitive R+I+S denominator excludes &ldquo;other&rdquo; ({fmtNum(pheno.other ?? 0)} rows).
          </p>
        </section>
      </div>

      {/* Source availability matrix */}
      <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
        <div className="mb-3 flex items-center gap-2">
          <Database size={16} className="text-teal-700" />
          <h2 className="text-base font-semibold text-slate-950">Multi-Source Platform Catalogue</h2>
        </div>
        <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-4">
          {(catalogQuery.data?.sources ?? []).map((src) => (
            <div key={src.id} className="rounded-lg border border-slate-200 bg-slate-50/60 p-3">
              <div className="mb-1.5 flex items-start justify-between gap-2">
                <p className="text-xs font-bold text-slate-900">{src.name}</p>
              </div>
              <SourceStatusBadge status={src.status} />
              <p className="mt-2 text-[11px] leading-4 text-slate-600">{src.grain}</p>
              {src.row_count !== null && (
                <p className="mt-1 text-[11px] font-semibold text-teal-800">{fmtNum(src.row_count)} rows loaded</p>
              )}
            </div>
          ))}
        </div>
      </section>

      <SectionCaveat>
        Clinical AMR surveillance (WHO GLASS / ECDC EARS-Net), NCBI AST observation phenotypes, and genomic
        AMR gene-hit frequencies use distinct populations and denominators. They are intentionally displayed
        in separate analytical panels and never blended into one rate.
      </SectionCaveat>
    </div>
  );
}

// ---------------------------------------------------------------------------
// 2. AMR Trend Explorer (NCBI AST observation grain)
// ---------------------------------------------------------------------------

export function TrendExplorer({ facets }: { facets?: FacetsResponse }) {
  const [taxgroup, setTaxgroup] = useState("Klebsiella pneumoniae");
  const [antibiotic, setAntibiotic] = useState("meropenem");
  const [minTested, setMinTested] = useState(20);

  const query = useQuery({
    queryKey: ["ast-annual", taxgroup, antibiotic, minTested],
    queryFn: () => {
      const params = new URLSearchParams({ limit: "200" });
      if (taxgroup) params.set("taxgroup_name", taxgroup);
      if (antibiotic) params.set("antibiotic", antibiotic);
      if (minTested > 0) params.set("min_tested", String(minTested));
      return fetchJson<GoldEnvelope<AstRow>>(`/v1/gold/ast-annual?${params.toString()}`);
    },
  });

  const rows = query.data?.records ?? [];

  const option = useMemo(
    () => ({
      tooltip: { trigger: "axis" as const },
      legend: { bottom: 0, textStyle: { fontSize: 11 } },
      grid: { left: 52, right: 60, top: 24, bottom: 48 },
      xAxis: { type: "category" as const, data: rows.map((r) => String(r.year)) },
      yAxis: [
        { type: "value" as const, name: "Resistance %", min: 0, max: 100, axisLabel: { formatter: "{value}%" } },
        { type: "value" as const, name: "Tested (n)", splitLine: { show: false } },
      ],
      series: [
        {
          name: "Tested definitive (R+I+S)",
          type: "bar" as const,
          yAxisIndex: 1,
          data: rows.map((r) => r.tested_definitive_n),
          itemStyle: { color: "rgba(15, 118, 110, 0.20)" },
        },
        {
          name: "Resistance %",
          type: "line" as const,
          smooth: false,
          data: rows.map((r) => r.resistance_pct),
          lineStyle: { width: 2.5, color: "#dc2626" },
          itemStyle: { color: "#dc2626" },
          symbolSize: 7,
        },
        {
          name: "Wilson 95% CI high",
          type: "line" as const,
          smooth: false,
          symbol: "none",
          lineStyle: { width: 1, type: "dashed" as const, color: "#94a3b8" },
          data: rows.map((r) => r.ci_high),
        },
        {
          name: "Wilson 95% CI low",
          type: "line" as const,
          smooth: false,
          symbol: "none",
          lineStyle: { width: 1, type: "dashed" as const, color: "#94a3b8" },
          data: rows.map((r) => r.ci_low),
        },
      ],
    }),
    [rows],
  );

  return (
    <div className="space-y-5">
      <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
        <div className="mb-4 flex flex-wrap items-end gap-3">
          <label className="text-xs font-semibold text-slate-600">
            Organism Group (AST)
            <select
              className="mt-1 block min-w-[220px] rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm font-normal"
              value={taxgroup}
              onChange={(e) => setTaxgroup(e.target.value)}
            >
              {(facets?.ast_taxgroups ?? ["Klebsiella pneumoniae"]).map((tg) => (
                <option key={tg} value={tg}>{tg}</option>
              ))}
            </select>
          </label>
          <label className="text-xs font-semibold text-slate-600">
            Antibiotic
            <select
              className="mt-1 block min-w-[180px] rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm font-normal"
              value={antibiotic}
              onChange={(e) => setAntibiotic(e.target.value)}
            >
              {(facets?.antibiotics ?? ["meropenem"]).map((ab) => (
                <option key={ab} value={ab}>{ab}</option>
              ))}
            </select>
          </label>
          <label className="text-xs font-semibold text-slate-600">
            Min. Definitive Tested (n)
            <input
              type="number"
              min={0}
              max={1000}
              className="mt-1 block w-32 rounded-lg border border-slate-300 px-3 py-2 text-sm font-normal"
              value={minTested}
              onChange={(e) => setMinTested(Math.max(0, Number(e.target.value) || 0))}
            />
          </label>
        </div>

        {query.isLoading ? (
          <LoadingState />
        ) : query.isError ? (
          <ErrorState message={query.error.message} />
        ) : !rows.length ? (
          <EmptyState message="No annual AST observations match this organism, antibiotic, and minimum sample size filter." />
        ) : (
          <>
            <h2 className="text-base font-semibold text-slate-950">
              {taxgroup} · {antibiotic} — Historical AST Resistance % &amp; Sample Size
            </h2>
            <p className="mb-3 text-xs text-slate-500">
              Grain: {query.data?.grain} · Denominator: definitive R+I+S observations · Wilson 95% confidence bounds
            </p>
            <EChart option={option} height={350} />
            <div className="mt-4 overflow-x-auto">
              <table className="min-w-full divide-y divide-slate-200 text-xs">
                <thead className="bg-slate-50 text-left font-semibold text-slate-600">
                  <tr>
                    <th className="px-3 py-2">Year</th>
                    <th className="px-3 py-2 text-right">R</th>
                    <th className="px-3 py-2 text-right">I</th>
                    <th className="px-3 py-2 text-right">S</th>
                    <th className="px-3 py-2 text-right">Other</th>
                    <th className="px-3 py-2 text-right">Definitive (n)</th>
                    <th className="px-3 py-2 text-right">Resistance %</th>
                    <th className="px-3 py-2 text-right">95% Wilson CI</th>
                    <th className="px-3 py-2">Confidence</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {rows.map((r) => (
                    <tr key={`${r.year}`} className="hover:bg-slate-50">
                      <td className="px-3 py-2 font-semibold">{r.year}</td>
                      <td className="px-3 py-2 text-right">{fmtNum(r.resistant_n)}</td>
                      <td className="px-3 py-2 text-right">{fmtNum(r.intermediate_n)}</td>
                      <td className="px-3 py-2 text-right">{fmtNum(r.susceptible_n)}</td>
                      <td className="px-3 py-2 text-right text-slate-500">{fmtNum(r.other_n)}</td>
                      <td className="px-3 py-2 text-right font-medium">{fmtNum(r.tested_definitive_n)}</td>
                      <td className="px-3 py-2 text-right font-semibold">{fmtPct(r.resistance_pct, 1)}</td>
                      <td className="px-3 py-2 text-right text-slate-600">
                        {r.ci_low !== null && r.ci_high !== null ? `${r.ci_low.toFixed(1)}–${r.ci_high.toFixed(1)}%` : "—"}
                      </td>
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
        NCBI Pathogen Detection AST data is submission-driven observation-grain data, not a systematic national
        probability sample like WHO GLASS or ECDC EARS-Net. Year-to-year shifts may reflect changing laboratory
        submissions rather than true population incidence change.
      </SectionCaveat>
    </div>
  );
}

// ---------------------------------------------------------------------------
// 3. Pathogen & Antimicrobial Explorer
// ---------------------------------------------------------------------------

const orgHelper = createColumnHelper<OrganismSummary>();

export function PathogenExplorer({ facets }: { facets?: FacetsResponse }) {
  const [search, setSearch] = useState("");
  const [mode, setMode] = useState<"organisms" | "ast">("organisms");
  const [astTaxgroup, setAstTaxgroup] = useState("");
  const [sorting, setSorting] = useState<SortingState>([{ id: "isolate_count", desc: true }]);

  const orgQuery = useQuery({
    queryKey: ["organisms"],
    queryFn: () => fetchJson<GoldEnvelope<OrganismSummary>>("/v1/gold/organisms?limit=150"),
  });
  const astQuery = useQuery({
    queryKey: ["ast-explorer", astTaxgroup],
    queryFn: () => {
      const p = new URLSearchParams({ limit: "250", min_tested: "10" });
      if (astTaxgroup) p.set("taxgroup_name", astTaxgroup);
      return fetchJson<GoldEnvelope<AstRow>>(`/v1/gold/ast?${p.toString()}`);
    },
    enabled: mode === "ast",
  });

  const filteredOrgs = useMemo(() => {
    const q = search.trim().toLowerCase();
    return (orgQuery.data?.records ?? []).filter((r) => !q || r.taxgroup_name.toLowerCase().includes(q));
  }, [orgQuery.data, search]);

  const columns = useMemo(
    () => [
      orgHelper.accessor("taxgroup_name", { header: "Taxonomic Group" }),
      orgHelper.accessor("isolate_count", { header: "Isolates", cell: (c) => fmtNum(c.getValue()) }),
      orgHelper.accessor("zero_hit_isolates", { header: "Zero-hit", cell: (c) => fmtNum(c.getValue()) }),
      orgHelper.accessor("pct_with_amr_genes", { header: "AMR Gene %", cell: (c) => fmtPct(c.getValue(), 1) }),
      orgHelper.accessor("mean_amr_genes", { header: "Mean Genes", cell: (c) => c.getValue()?.toFixed(2) ?? "—" }),
      orgHelper.accessor("ast_obs_count", { header: "AST Obs", cell: (c) => fmtNum(c.getValue()) }),
      orgHelper.accessor("ast_resistance_pct", { header: "AST R % (sep.)", cell: (c) => fmtPct(c.getValue(), 1) }),
    ],
    [],
  );

  const table = useReactTable({
    data: filteredOrgs,
    columns,
    state: { sorting },
    onSortingChange: setSorting,
    getCoreRowModel: getCoreRowModel(),
    getSortedRowModel: getSortedRowModel(),
  });

  return (
    <div className="space-y-5">
      <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
        <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
          <div className="flex rounded-lg bg-slate-100 p-1 text-xs font-semibold">
            <button
              type="button"
              onClick={() => setMode("organisms")}
              className={`rounded-md px-3 py-1.5 ${mode === "organisms" ? "bg-white text-teal-800 shadow-sm" : "text-slate-600"}`}
            >
              All 128 Taxonomic Groups
            </button>
            <button
              type="button"
              onClick={() => setMode("ast")}
              className={`rounded-md px-3 py-1.5 ${mode === "ast" ? "bg-white text-teal-800 shadow-sm" : "text-slate-600"}`}
            >
              AST Organism × Drug Matrix
            </button>
          </div>

          {mode === "organisms" ? (
            <input
              type="search"
              placeholder="Search organism group…"
              className="rounded-lg border border-slate-300 px-3 py-1.5 text-sm"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
            />
          ) : (
            <select
              className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-sm"
              value={astTaxgroup}
              onChange={(e) => setAstTaxgroup(e.target.value)}
            >
              <option value="">All AST organism groups</option>
              {(facets?.ast_taxgroups ?? []).map((tg) => (
                <option key={tg} value={tg}>{tg}</option>
              ))}
            </select>
          )}
        </div>

        {mode === "organisms" ? (
          orgQuery.isLoading ? (
            <LoadingState />
          ) : orgQuery.isError ? (
            <ErrorState message={orgQuery.error.message} />
          ) : (
            <div className="max-h-[540px] overflow-auto">
              <table className="min-w-full divide-y divide-slate-200 text-xs">
                <thead className="sticky top-0 bg-slate-50 text-left font-semibold text-slate-600">
                  {table.getHeaderGroups().map((hg) => (
                    <tr key={hg.id}>
                      {hg.headers.map((h) => (
                        <th
                          key={h.id}
                          onClick={h.column.getToggleSortingHandler()}
                          className="cursor-pointer select-none px-3 py-2 hover:text-teal-700"
                        >
                          {flexRender(h.column.columnDef.header, h.getContext())}
                          {{ asc: " ▲", desc: " ▼" }[h.column.getIsSorted() as string] ?? ""}
                        </th>
                      ))}
                    </tr>
                  ))}
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {table.getRowModel().rows.map((row) => (
                    <tr key={row.id} className="hover:bg-slate-50">
                      {row.getVisibleCells().map((cell) => (
                        <td key={cell.id} className="px-3 py-2">
                          {flexRender(cell.column.columnDef.cell, cell.getContext())}
                        </td>
                      ))}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )
        ) : astQuery.isLoading ? (
          <LoadingState />
        ) : astQuery.isError ? (
          <ErrorState message={astQuery.error.message} />
        ) : (
          <div className="max-h-[540px] overflow-auto">
            <table className="min-w-full divide-y divide-slate-200 text-xs">
              <thead className="sticky top-0 bg-slate-50 text-left font-semibold text-slate-600">
                <tr>
                  <th className="px-3 py-2">Organism</th>
                  <th className="px-3 py-2">Antibiotic</th>
                  <th className="px-3 py-2">Year</th>
                  <th className="px-3 py-2">Country</th>
                  <th className="px-3 py-2 text-right">R</th>
                  <th className="px-3 py-2 text-right">Tested (n)</th>
                  <th className="px-3 py-2 text-right">R %</th>
                  <th className="px-3 py-2">Confidence</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {(astQuery.data?.records ?? []).map((r, i) => (
                  <tr key={`${r.taxgroup_name}-${r.antibiotic}-${r.year}-${r.country_iso3}-${i}`} className="hover:bg-slate-50">
                    <td className="px-3 py-2 font-medium">{r.taxgroup_name}</td>
                    <td className="px-3 py-2">{r.antibiotic}</td>
                    <td className="px-3 py-2">{r.year ?? "—"}</td>
                    <td className="px-3 py-2">{r.country_iso3 ?? "Unmapped"}</td>
                    <td className="px-3 py-2 text-right">{fmtNum(r.resistant_n)}</td>
                    <td className="px-3 py-2 text-right">{fmtNum(r.tested_definitive_n)}</td>
                    <td className="px-3 py-2 text-right font-semibold">{fmtPct(r.resistance_pct, 1)}</td>
                    <td className="px-3 py-2"><ConfidenceBadge tier={r.confidence_tier} /></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
      <SectionCaveat>
        AMR gene presence (%) and AST phenotypic resistance (%) are shown in separate columns with separate
        denominators — detecting an AMR gene does not automatically imply phenotypic resistance.
      </SectionCaveat>
    </div>
  );
}

// ---------------------------------------------------------------------------
// 4. Geographic Analysis (strictly separated by source grain)
// ---------------------------------------------------------------------------

export function GeoAnalysis() {
  const [source, setSource] = useState<"NCBI_ISOLATES" | "NCBI_AST">("NCBI_ISOLATES");
  const query = useQuery({
    queryKey: ["geo", source],
    queryFn: () => fetchJson<GoldEnvelope<GeoRow>>(`/v1/gold/geo?source_name=${source}&limit=100`),
  });

  const rows = query.data?.records ?? [];
  const top = rows.slice(0, 20);

  const chartOption = {
    tooltip: { trigger: "axis" as const, axisPointer: { type: "shadow" as const } },
    grid: { left: 150, right: 32, top: 16, bottom: 32 },
    xAxis: { type: "value" as const },
    yAxis: {
      type: "category" as const,
      inverse: true,
      data: top.map((r) => `${r.country_name} (${r.country_iso3})`),
      axisLabel: { fontSize: 11 },
    },
    series: [
      {
        name: source === "NCBI_ISOLATES" ? "Assembled Isolates" : "AST Observations",
        type: "bar" as const,
        data: top.map((r) => r.row_count),
        itemStyle: { color: source === "NCBI_ISOLATES" ? "#0f766e" : "#7c3aed", borderRadius: [0, 4, 4, 0] },
      },
    ],
  };

  return (
    <div className="space-y-5">
      <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
        <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2">
            <Globe2 size={18} className="text-teal-700" />
            <div>
              <h2 className="text-base font-semibold text-slate-950">Geographic Coverage &amp; Counts</h2>
              <p className="text-xs text-slate-500">ISO-3 mapped via config/country_iso_mapping.csv (missing/unmapped geo excluded from country bars)</p>
            </div>
          </div>
          <div className="flex rounded-lg bg-slate-100 p-1 text-xs font-semibold">
            <button
              type="button"
              onClick={() => setSource("NCBI_ISOLATES")}
              className={`rounded-md px-3 py-1.5 ${source === "NCBI_ISOLATES" ? "bg-white text-teal-800 shadow-sm" : "text-slate-600"}`}
            >
              NCBI Isolates
            </button>
            <button
              type="button"
              onClick={() => setSource("NCBI_AST")}
              className={`rounded-md px-3 py-1.5 ${source === "NCBI_AST" ? "bg-white text-violet-800 shadow-sm" : "text-slate-600"}`}
            >
              NCBI AST Observations
            </button>
          </div>
        </div>

        {query.isLoading ? (
          <LoadingState />
        ) : query.isError ? (
          <ErrorState message={query.error.message} />
        ) : (
          <>
            <EChart option={chartOption} height={420} />
            <div className="mt-4 max-h-[380px] overflow-auto">
              <table className="min-w-full divide-y divide-slate-200 text-xs">
                <thead className="sticky top-0 bg-slate-50 text-left font-semibold text-slate-600">
                  <tr>
                    <th className="px-3 py-2">Country</th>
                    <th className="px-3 py-2">ISO-3</th>
                    <th className="px-3 py-2 text-right">{source === "NCBI_ISOLATES" ? "Isolates" : "AST Obs"}</th>
                    <th className="px-3 py-2 text-right">Organisms</th>
                    {source === "NCBI_ISOLATES" ? (
                      <>
                        <th className="px-3 py-2 text-right">Zero-hit</th>
                        <th className="px-3 py-2 text-right">Mean AMR Genes</th>
                      </>
                    ) : (
                      <>
                        <th className="px-3 py-2 text-right">Definitive (n)</th>
                        <th className="px-3 py-2 text-right">Resistance %</th>
                      </>
                    )}
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {rows.map((r) => (
                    <tr key={r.country_iso3} className="hover:bg-slate-50">
                      <td className="px-3 py-2 font-medium">{r.country_name}</td>
                      <td className="px-3 py-2 font-mono text-slate-600">{r.country_iso3}</td>
                      <td className="px-3 py-2 text-right font-semibold">{fmtNum(r.row_count)}</td>
                      <td className="px-3 py-2 text-right">{fmtNum(r.organism_groups)}</td>
                      {source === "NCBI_ISOLATES" ? (
                        <>
                          <td className="px-3 py-2 text-right">{fmtNum(r.zero_hit_isolates)}</td>
                          <td className="px-3 py-2 text-right">{r.mean_amr_genes?.toFixed(2) ?? "—"}</td>
                        </>
                      ) : (
                        <>
                          <td className="px-3 py-2 text-right">{fmtNum(r.tested_definitive_n)}</td>
                          <td className="px-3 py-2 text-right font-semibold">{fmtPct(r.resistance_pct, 1)}</td>
                        </>
                      )}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </>
        )}
      </div>
      <SectionCaveat>
        Geographic volume heavily reflects sequencing and submission capacity (e.g., USA represents ~44% of NCBI
        assembled isolates). High isolate counts must not be interpreted as higher disease burden.
      </SectionCaveat>
    </div>
  );
}
