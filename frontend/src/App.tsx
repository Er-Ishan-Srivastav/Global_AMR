import { useMutation, useQuery } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import { Activity, ArrowUpRight, Database, Download, MessageCircle, ShieldCheck } from "lucide-react";
import { TrendChart } from "./components/TrendChart";
import {
  API_BASE_URL,
  exportCsv,
  fetchJson,
  type AskResponse,
  type IndicatorsResponse,
} from "./lib/api";

type Source = "glass" | "ncbi";
type ViewerMode = "beginner" | "technical" | "developer";

function getInitialParam(key: string, fallback: string): string {
  return new URLSearchParams(window.location.search).get(key) || fallback;
}

export default function App() {
  const [source, setSource] = useState<Source>(
    getInitialParam("source", "glass") === "ncbi" ? "ncbi" : "glass",
  );
  const [country, setCountry] = useState(getInitialParam("country", "IND"));
  const [organism, setOrganism] = useState(getInitialParam("organism", ""));
  const [antibioticClass, setAntibioticClass] = useState(getInitialParam("class", ""));
  const [viewerMode, setViewerMode] = useState<ViewerMode>("technical");
  const [question, setQuestion] = useState(
    "Explain the difference between clinical resistance prevalence and genomic gene-hit frequency.",
  );

  useEffect(() => {
    const params = new URLSearchParams({
      source,
      country,
      organism,
      class: antibioticClass,
    });
    window.history.replaceState({}, "", `?${params.toString()}`);
  }, [source, country, organism, antibioticClass]);

  const statusQuery = useQuery({
    queryKey: ["status"],
    queryFn: () =>
      fetchJson<{
        platform: string;
        version: string;
        data_mode: string;
        storage_backend: string;
        assistant_provider: string;
        disclaimer: string;
      }>("/v1/meta/status"),
  });

  const indicatorsQuery = useQuery({
    queryKey: ["indicators", source, country, organism, antibioticClass],
    queryFn: () => {
      const params = new URLSearchParams({ source, limit: "250" });
      if (country) params.set("country_iso3", country);
      if (organism) params.set("organism_id", organism);
      if (antibioticClass) params.set("antibiotic_class", antibioticClass);
      return fetchJson<IndicatorsResponse>(`/v1/indicators?${params.toString()}`);
    },
  });

  const askMutation = useMutation({
    mutationFn: (prompt: string) =>
      fetchJson<AskResponse>("/v1/ask", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          question: prompt,
          viewer_mode: viewerMode,
          source,
          country_iso3: country || null,
          dashboard_context: {
            source,
            country_iso3: country,
            organism_id: organism,
            antibiotic_class: antibioticClass,
          },
        }),
      }),
  });

  const rows = indicatorsQuery.data?.records ?? [];
  const dataMode = statusQuery.data?.data_mode ?? "connecting";

  return (
    <main className="mx-auto max-w-7xl px-4 py-8 sm:px-6 lg:px-8">
      <header className="mb-8 flex flex-col gap-4 border-b border-slate-200 pb-6 md:flex-row md:items-center md:justify-between">
        <div>
          <div className="mb-2 flex items-center gap-2 text-sm font-semibold uppercase tracking-[0.16em] text-teal-700">
            <Activity size={17} /> Surveillance analytics platform
          </div>
          <h1 className="text-3xl font-bold tracking-tight text-slate-950 sm:text-4xl">
            Global AMR Data Hub
          </h1>
          <p className="mt-2 max-w-2xl text-sm text-slate-600">
            Explore clinical surveillance and genomic evidence with source-aware metrics,
            explicit denominators and provenance.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2 text-xs">
          <span className="rounded-full border border-slate-300 bg-white px-3 py-2 font-medium">
            Data mode: {dataMode}
          </span>
          <span className="rounded-full border border-teal-200 bg-teal-50 px-3 py-2 font-medium text-teal-800">
            <ShieldCheck className="mr-1 inline" size={14} />
            Read-only exploration
          </span>
        </div>
      </header>

      <section className="mb-6 grid gap-4 md:grid-cols-3">
        {[
          { label: "Data processing", value: "PySpark · Bronze / Silver / Gold", icon: Database },
          { label: "Analytical serving", value: "DuckDB · FastAPI", icon: Activity },
          { label: "Evidence safeguards", value: "Separate grains · Human review", icon: ShieldCheck },
        ].map((item) => (
          <article key={item.label} className="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm">
            <item.icon className="mb-3 text-teal-700" size={20} />
            <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">{item.label}</p>
            <p className="mt-1 font-semibold text-slate-900">{item.value}</p>
          </article>
        ))}
      </section>

      <section className="grid gap-6 lg:grid-cols-[minmax(0,1.5fr)_minmax(320px,0.8fr)]">
        <div className="space-y-6">
          <article className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
            <div className="mb-5 flex flex-wrap items-center justify-between gap-3">
              <div>
                <h2 className="text-lg font-semibold text-slate-950">Surveillance explorer</h2>
                <p className="text-sm text-slate-500">Choose one analytical source at a time.</p>
              </div>
              <div className="flex rounded-xl bg-slate-100 p-1">
                <button
                  className={`rounded-lg px-3 py-2 text-sm font-semibold ${source === "glass" ? "bg-white text-teal-800 shadow-sm" : "text-slate-600"}`}
                  onClick={() => setSource("glass")}
                  type="button"
                >
                  WHO GLASS
                </button>
                <button
                  className={`rounded-lg px-3 py-2 text-sm font-semibold ${source === "ncbi" ? "bg-white text-violet-800 shadow-sm" : "text-slate-600"}`}
                  onClick={() => setSource("ncbi")}
                  type="button"
                >
                  NCBI Genomics
                </button>
              </div>
            </div>

            <div className="mb-5 grid gap-3 sm:grid-cols-3">
              <label className="text-xs font-semibold text-slate-600">
                Country ISO-3
                <input
                  className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm font-normal"
                  value={country}
                  maxLength={3}
                  onChange={(event) => setCountry(event.target.value.toUpperCase())}
                  placeholder="IND"
                />
              </label>
              <label className="text-xs font-semibold text-slate-600">
                Organism ID
                <input
                  className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm font-normal"
                  value={organism}
                  onChange={(event) => setOrganism(event.target.value.toUpperCase())}
                  placeholder="Optional"
                />
              </label>
              <label className="text-xs font-semibold text-slate-600">
                Antibiotic class
                <input
                  className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm font-normal"
                  value={antibioticClass}
                  onChange={(event) => setAntibioticClass(event.target.value.toUpperCase())}
                  placeholder="Optional"
                />
              </label>
            </div>

            {indicatorsQuery.isLoading ? (
              <p className="rounded-xl bg-slate-50 p-8 text-center text-sm text-slate-500">
                Loading analytical records…
              </p>
            ) : indicatorsQuery.isError ? (
              <p className="rounded-xl bg-amber-50 p-4 text-sm text-amber-900">
                API unavailable: {indicatorsQuery.error.message}
              </p>
            ) : rows.length ? (
              <>
                <TrendChart source={source} rows={rows} />
                <div className="mt-4 flex flex-wrap items-center justify-between gap-3 border-t border-slate-100 pt-4">
                  <p className="text-xs text-slate-500">
                    {rows.length} records · {source === "glass" ? "tested isolates" : "eligible genomes"}
                  </p>
                  <button
                    className="inline-flex items-center gap-2 rounded-lg border border-slate-300 px-3 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50"
                    onClick={() => exportCsv(`amr-${source}-indicators.csv`, rows)}
                    type="button"
                  >
                    <Download size={14} /> Export CSV
                  </button>
                </div>
              </>
            ) : (
              <p className="rounded-xl bg-slate-50 p-8 text-center text-sm text-slate-500">
                No matching records in the current fixture. Check the selected filters or connect
                a validated Gold dataset.
              </p>
            )}
            <p className="mt-4 rounded-xl bg-amber-50 p-3 text-xs leading-5 text-amber-900">
              {indicatorsQuery.data?.grain_warning ??
                "Clinical and genomic indicators use different statistical grains and denominators."}
            </p>
          </article>

          <article className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
            <h2 className="text-lg font-semibold text-slate-950">Implementation status</h2>
            <p className="mt-2 text-sm leading-6 text-slate-600">
              The frontend and API currently provide a synthetic-fixture development path. Live
              source ingestion, Hugging Face Datasets (`hf://`)-backed production queries, vector retrieval and model-backed
              answers require their respective integration and release checks.
            </p>
            <a
              className="mt-3 inline-flex items-center gap-1 text-sm font-semibold text-teal-700 hover:underline"
              href={`${API_BASE_URL}/docs`}
              target="_blank"
              rel="noreferrer"
            >
              Explore API documentation <ArrowUpRight size={14} />
            </a>
          </article>
        </div>

        <aside className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
          <div className="mb-4 flex items-center gap-2">
            <MessageCircle className="text-violet-700" size={20} />
            <div>
              <h2 className="font-semibold text-slate-950">Ask Global AMR</h2>
              <p className="text-xs text-slate-500">Context-aware research assistant</p>
            </div>
          </div>
          <label className="text-xs font-semibold text-slate-600">
            Explanation level
            <select
              className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm font-normal"
              value={viewerMode}
              onChange={(event) => setViewerMode(event.target.value as ViewerMode)}
            >
              <option value="beginner">Beginner</option>
              <option value="technical">Technical</option>
              <option value="developer">Developer</option>
            </select>
          </label>
          <label className="mt-4 block text-xs font-semibold text-slate-600">
            Ask a question
            <textarea
              className="mt-1 min-h-32 w-full resize-y rounded-lg border border-slate-300 px-3 py-2 text-sm font-normal"
              value={question}
              onChange={(event) => setQuestion(event.target.value)}
            />
          </label>
          <button
            className="mt-3 w-full rounded-lg bg-teal-800 px-4 py-3 text-sm font-semibold text-white hover:bg-teal-900 disabled:cursor-not-allowed disabled:opacity-50"
            disabled={askMutation.isPending || question.trim().length < 3}
            onClick={() => askMutation.mutate(question)}
            type="button"
          >
            {askMutation.isPending ? "Preparing answer…" : "Ask assistant"}
          </button>

          {askMutation.isError && (
            <p className="mt-4 rounded-lg bg-rose-50 p-3 text-xs text-rose-800">
              {askMutation.error.message}
            </p>
          )}
          {askMutation.data && (
            <div className="mt-4 rounded-xl bg-violet-50 p-4">
              <p className="whitespace-pre-wrap text-sm leading-6 text-slate-800">
                {askMutation.data.answer}
              </p>
              <p className="mt-3 text-xs font-semibold text-violet-900">
                Provider: {askMutation.data.provider_mode}
              </p>
              {askMutation.data.citations.length > 0 && (
                <div className="mt-2">
                  <p className="text-xs font-semibold text-slate-600">References</p>
                  <ul className="mt-1 list-inside list-disc text-xs text-slate-600">
                    {askMutation.data.citations.map((citation) => (
                      <li key={citation}>{citation}</li>
                    ))}
                  </ul>
                </div>
              )}
              {askMutation.data.limitations.map((limitation) => (
                <p key={limitation} className="mt-2 text-xs leading-5 text-slate-600">
                  {limitation}
                </p>
              ))}
            </div>
          )}
          <p className="mt-4 text-xs leading-5 text-slate-500">
            Mock assistant mode is active by default. It does not execute live RAG retrieval or
            model inference and cannot provide diagnosis or prescribing.
          </p>
        </aside>
      </section>

      <footer className="mt-8 border-t border-slate-200 pt-5 text-xs leading-5 text-slate-500">
        Separate clinical, genomic and hospital metric grains. No live EMR / PHI. Review flags are
        not outbreak predictions.
      </footer>
    </main>
  );
}
