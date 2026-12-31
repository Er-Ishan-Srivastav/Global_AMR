import { useMutation, useQuery } from "@tanstack/react-query";
import {
  Activity,
  BarChart3,
  Dna,
  FileCheck2,
  Globe2,
  LayoutDashboard,
  MessageCircle,
  Microscope,
  ShieldCheck,
  Table2,
  X,
} from "lucide-react";
import { lazy, Suspense, useState } from "react";
import { DataStatusBanner, LoadingState } from "./components/StatusPrimitives";
import {
  API_BASE_URL,
  type AskResponse,
  type FacetsResponse,
  fetchJson,
  type OverviewResponse,
} from "./lib/api";

const ExecutiveOverview = lazy(() =>
  import("./views/CoreViews").then((m) => ({ default: m.ExecutiveOverview })),
);
const TrendExplorer = lazy(() =>
  import("./views/CoreViews").then((m) => ({ default: m.TrendExplorer })),
);
const PathogenExplorer = lazy(() =>
  import("./views/CoreViews").then((m) => ({ default: m.PathogenExplorer })),
);
const GeoAnalysis = lazy(() =>
  import("./views/CoreViews").then((m) => ({ default: m.GeoAnalysis })),
);
const GenomicEvidence = lazy(() =>
  import("./views/EvidenceViews").then((m) => ({ default: m.GenomicEvidence })),
);
const CoverageMatrix = lazy(() =>
  import("./views/EvidenceViews").then((m) => ({ default: m.CoverageMatrix })),
);
const ReliabilityInspector = lazy(() =>
  import("./views/EvidenceViews").then((m) => ({ default: m.ReliabilityInspector })),
);
const ProvenanceExports = lazy(() =>
  import("./views/EvidenceViews").then((m) => ({ default: m.ProvenanceExports })),
);
const MultiSourceView = lazy(() =>
  import("./views/MultiSourceView").then((m) => ({ default: m.MultiSourceView })),
);

const NAV_ITEMS = [
  { id: "overview", label: "Executive Overview", icon: LayoutDashboard },
  { id: "multisource", label: "Multi-Source Benchmarks", icon: Globe2 },
  { id: "trends", label: "AMR Trend Explorer", icon: BarChart3 },
  { id: "pathogens", label: "Pathogens & Drugs", icon: Microscope },
  { id: "geo", label: "Geographic Analysis", icon: Globe2 },
  { id: "genomic", label: "Genomic Evidence", icon: Dna },
  { id: "coverage", label: "Source Coverage", icon: Table2 },
  { id: "reliability", label: "DQ & Reliability", icon: ShieldCheck },
  { id: "provenance", label: "Provenance & Exports", icon: FileCheck2 },
] as const;

type TabId = (typeof NAV_ITEMS)[number]["id"];

export default function App() {
  const [activeTab, setActiveTab] = useState<TabId>("overview");
  const [drawerOpen, setDrawerOpen] = useState(false);
  const [question, setQuestion] = useState(
    "Explain the difference between clinical resistance prevalence, AST observations, and genomic gene-hit frequency.",
  );

  const overviewQuery = useQuery({
    queryKey: ["overview"],
    queryFn: () => fetchJson<OverviewResponse>("/v1/overview"),
  });

  const facetsQuery = useQuery({
    queryKey: ["facets"],
    queryFn: () => fetchJson<FacetsResponse>("/v1/gold/facets"),
  });

  const askMutation = useMutation({
    mutationFn: (prompt: string) =>
      fetchJson<AskResponse>("/v1/ask", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ question: prompt, viewer_mode: "technical", source: "all" }),
      }),
  });

  const dataMode = overviewQuery.data?.data_mode ?? (overviewQuery.isLoading ? "connecting" : "mock");
  const release = overviewQuery.data?.release;
  const dqChecks = overviewQuery.data?.scorecard_summary
    ? `${overviewQuery.data.scorecard_summary.checks_passed}/${overviewQuery.data.scorecard_summary.checks_total}`
    : null;

  return (
    <div className="min-h-screen bg-slate-50 text-slate-900">
      {/* Top header */}
      <header className="sticky top-0 z-20 border-b border-slate-200 bg-white/95 backdrop-blur">
        <div className="mx-auto flex max-w-[1440px] flex-wrap items-center justify-between gap-3 px-4 py-3 sm:px-6">
          <div className="flex items-center gap-3">
            <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-teal-700 text-white shadow-sm">
              <Activity size={19} />
            </div>
            <div>
              <h1 className="text-base font-bold leading-tight tracking-tight text-slate-950">
                Global AMR Data Hub
              </h1>
              <p className="text-[11px] text-slate-500">
                Antimicrobial Resistance Evidence &amp; Surveillance Workspace
              </p>
            </div>
          </div>

          <div className="flex items-center gap-2">
            <a
              href={`${API_BASE_URL}/docs`}
              target="_blank"
              rel="noreferrer"
              className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-50"
            >
              OpenAPI Docs
            </a>
            <button
              type="button"
              onClick={() => setDrawerOpen(true)}
              className="inline-flex items-center gap-1.5 rounded-lg bg-violet-700 px-3 py-1.5 text-xs font-semibold text-white hover:bg-violet-800"
            >
              <MessageCircle size={14} /> Ask Assistant
            </button>
          </div>
        </div>
      </header>

      <div className="mx-auto flex max-w-[1440px] flex-col gap-5 px-4 py-5 sm:px-6 lg:flex-row">
        {/* Sidebar nav */}
        <nav className="flex shrink-0 gap-1 overflow-x-auto pb-2 lg:w-56 lg:flex-col lg:pb-0">
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            const active = activeTab === item.id;
            return (
              <button
                key={item.id}
                type="button"
                onClick={() => setActiveTab(item.id)}
                className={`flex shrink-0 items-center gap-2.5 rounded-lg px-3 py-2 text-left text-xs font-semibold transition ${
                  active
                    ? "bg-teal-700 text-white shadow-sm"
                    : "text-slate-600 hover:bg-white hover:text-slate-900"
                }`}
              >
                <Icon size={15} />
                <span>{item.label}</span>
              </button>
            );
          })}
        </nav>

        {/* Main workspace */}
        <main className="min-w-0 flex-1 space-y-5">
          <DataStatusBanner
            dataMode={dataMode}
            sourceRelease={release?.source_release}
            dqChecks={dqChecks}
          />

          <Suspense fallback={<LoadingState message="Loading workspace module…" />}>
            {activeTab === "overview" && (
              <ExecutiveOverview onNavigate={(id) => setActiveTab(id as TabId)} />
            )}
            {activeTab === "multisource" && <MultiSourceView />}
            {activeTab === "trends" && <TrendExplorer facets={facetsQuery.data} />}
            {activeTab === "pathogens" && <PathogenExplorer facets={facetsQuery.data} />}
            {activeTab === "geo" && <GeoAnalysis />}
            {activeTab === "genomic" && <GenomicEvidence facets={facetsQuery.data} />}
            {activeTab === "coverage" && <CoverageMatrix />}
            {activeTab === "reliability" && <ReliabilityInspector />}
            {activeTab === "provenance" && <ProvenanceExports />}
          </Suspense>

          <footer className="border-t border-slate-200 pt-4 pb-8 text-[11px] leading-5 text-slate-500">
            Read-only analytical serving via DuckDB 2.0.1 LTS over allowlisted Gold Parquet tables (no arbitrary SQL).
            Clinical, AST observation, hospital, and genomic grains remain separate. Not for diagnosis, prescribing,
            or outbreak prediction.
          </footer>
        </main>
      </div>

      {/* Grounded Evidence Assistant Drawer */}
      {drawerOpen && (
        <div className="fixed inset-0 z-40 flex justify-end bg-slate-950/30">
          <div className="flex h-full w-full max-w-md flex-col bg-white p-5 shadow-xl">
            <div className="mb-4 flex items-center justify-between border-b border-slate-200 pb-3">
              <div className="flex items-center gap-2">
                <MessageCircle size={18} className="text-violet-700" />
                <div>
                  <h2 className="text-sm font-bold text-slate-950">Ask Global AMR</h2>
                  <p className="text-[11px] text-slate-500">
                    {dataMode === "real"
                      ? "Grounded read-only Gold + docs retrieval (no LLM)"
                      : "Mock deterministic mode (non-clinical)"}
                  </p>
                </div>
              </div>
              <button
                type="button"
                onClick={() => setDrawerOpen(false)}
                className="rounded-lg p-1 text-slate-500 hover:bg-slate-100"
              >
                <X size={18} />
              </button>
            </div>
            <textarea
              className="min-h-28 w-full rounded-lg border border-slate-300 p-3 text-xs"
              value={question}
              onChange={(e) => setQuestion(e.target.value)}
            />
            <div className="mt-2 flex flex-wrap gap-1.5">
              {[
                "Top EARS-Net E. coli resistance",
                "Compare clinical vs genomic denominators",
                "Show blaNDM genes in NCBI isolates",
                "Summary of WHO GLASS-AMU AWaRe",
              ].map((q) => (
                <button
                  key={q}
                  type="button"
                  onClick={() => setQuestion(q)}
                  className="rounded-full border border-slate-200 bg-slate-50 px-2.5 py-1 text-[10px] font-medium text-slate-600 hover:border-violet-300 hover:text-violet-800"
                >
                  {q}
                </button>
              ))}
            </div>
            <button
              type="button"
              disabled={askMutation.isPending || question.trim().length < 3}
              onClick={() => askMutation.mutate(question)}
              className="mt-3 rounded-lg bg-violet-700 px-4 py-2 text-xs font-semibold text-white hover:bg-violet-800 disabled:opacity-50"
            >
              {askMutation.isPending ? "Querying governed evidence…" : "Ask assistant"}
            </button>
            <div className="mt-4 flex-1 overflow-y-auto">
              {askMutation.data && (
                <div className="rounded-xl bg-violet-50 p-4 text-xs leading-5 text-slate-800">
                  <p className="whitespace-pre-wrap">{askMutation.data.answer}</p>
                  <p className="mt-3 font-semibold text-violet-900">
                    Provider: {askMutation.data.provider_mode} · Mode: {askMutation.data.data_mode}
                  </p>
                  {askMutation.data.citations.length > 0 && (
                    <div className="mt-2">
                      <p className="text-[10px] font-bold uppercase tracking-wide text-slate-500">
                        Citations
                      </p>
                      <ul className="mt-1 list-disc space-y-0.5 pl-4 text-[11px] text-slate-700">
                        {askMutation.data.citations.map((c) => (
                          <li key={c}>{c}</li>
                        ))}
                      </ul>
                    </div>
                  )}
                  {askMutation.data.limitations.map((l) => (
                    <p key={l} className="mt-1.5 text-[11px] text-slate-600">
                      {l}
                    </p>
                  ))}
                </div>
              )}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
