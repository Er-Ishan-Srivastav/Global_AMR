import { AlertTriangle, CheckCircle2, Info, Loader2, ShieldAlert } from "lucide-react";
import type { ReactNode } from "react";

export function KpiCard({
  label,
  value,
  sublabel,
  accent = "teal",
  icon,
}: {
  label: string;
  value: string;
  sublabel?: string;
  accent?: "teal" | "slate" | "violet" | "amber" | "emerald";
  icon?: ReactNode;
}) {
  const accentMap = {
    teal: "border-t-teal-600 text-teal-700",
    slate: "border-t-slate-600 text-slate-700",
    violet: "border-t-violet-600 text-violet-700",
    amber: "border-t-amber-500 text-amber-700",
    emerald: "border-t-emerald-600 text-emerald-700",
  };
  return (
    <div
      className={`rounded-xl border border-slate-200 border-t-4 bg-white p-4 shadow-sm ${accentMap[accent].split(" ")[0]}`}
    >
      <div className="flex items-center justify-between gap-2">
        <p className="text-xs font-semibold uppercase tracking-wider text-slate-500">{label}</p>
        {icon && <span className={accentMap[accent].split(" ")[1]}>{icon}</span>}
      </div>
      <p className="mt-2 text-2xl font-bold tracking-tight text-slate-950">{value}</p>
      {sublabel && <p className="mt-1 text-xs text-slate-500">{sublabel}</p>}
    </div>
  );
}

export function ConfidenceBadge({ tier }: { tier: string | null | undefined }) {
  const normalized = (tier || "insufficient").toLowerCase();
  const styles =
    normalized === "adequate"
      ? "bg-emerald-50 text-emerald-800 border-emerald-200"
      : normalized === "limited"
        ? "bg-amber-50 text-amber-800 border-amber-200"
        : "bg-slate-100 text-slate-700 border-slate-300";
  return (
    <span className={`inline-flex rounded-full border px-2 py-0.5 text-[11px] font-semibold ${styles}`}>
      {normalized}
    </span>
  );
}

export function SourceStatusBadge({ status }: { status: string }) {
  const isLive = status === "available";
  const isApi = status.includes("api_verified");
  const styles = isLive
    ? "bg-emerald-50 text-emerald-800 border-emerald-200"
    : isApi
      ? "bg-sky-50 text-sky-800 border-sky-200"
      : "bg-slate-100 text-slate-600 border-slate-300";
  const label = isLive
    ? "Active (Real)"
    : isApi
      ? "API Verified"
      : status === "planned_enrichment"
        ? "Planned"
        : status === "optional_deferred"
          ? "Optional"
          : "Pending Acquisition";
  return (
    <span className={`inline-flex items-center gap-1 rounded-full border px-2.5 py-0.5 text-[11px] font-semibold ${styles}`}>
      {isLive && <CheckCircle2 size={12} />}
      {label}
    </span>
  );
}

export function SectionCaveat({ children }: { children: ReactNode }) {
  return (
    <div className="flex items-start gap-2 rounded-lg border border-amber-200 bg-amber-50 px-3 py-2 text-xs leading-5 text-amber-900">
      <Info size={14} className="mt-0.5 shrink-0 text-amber-700" />
      <span>{children}</span>
    </div>
  );
}

export function DataStatusBanner({
  dataMode,
  sourceRelease,
  dqChecks,
}: {
  dataMode: string;
  sourceRelease?: string | null;
  dqChecks?: string | null;
}) {
  if (dataMode === "real") {
    return (
      <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-2 text-xs text-emerald-950">
        <span className="flex items-center gap-2 font-semibold">
          <CheckCircle2 size={15} className="text-emerald-700" />
          REAL MULTI-SOURCE DATA — NCBI ({sourceRelease ?? "2026-12-30"}) · MicroBIGG-E · ECDC EARS-Net · WHO GHO/GLASS · India ICMR S% · BV-BRC · CARD/ARO
          {dqChecks ? ` · DQ Gates ${dqChecks} PASSED` : ""}
        </span>
        <span className="text-emerald-800">
          Raw ICMR PDFs local (2018–2025, citation-only) · GLASS-AMR 12/12 2024 complete · Vivli ATLAS DUA required.
        </span>
      </div>
    );
  }
  return (
    <div className="flex flex-wrap items-center gap-2 rounded-xl border border-amber-300 bg-amber-50 px-4 py-2 text-xs font-semibold text-amber-950">
      <ShieldAlert size={15} className="text-amber-700" />
      <span>
        {dataMode === "connecting"
          ? "Connecting to Global AMR API…"
          : "SYNTHETIC / UNAVAILABLE MODE — Do not interpret as real surveillance evidence."}
      </span>
    </div>
  );
}

export function LoadingState({ message = "Querying Gold Parquet via DuckDB…" }: { message?: string }) {
  return (
    <div className="flex items-center justify-center gap-2 rounded-xl border border-dashed border-slate-300 bg-slate-50 py-12 text-sm text-slate-600">
      <Loader2 size={16} className="animate-spin text-teal-700" />
      <span>{message}</span>
    </div>
  );
}

export function ErrorState({ message }: { message: string }) {
  return (
    <div className="flex items-start gap-2 rounded-xl border border-rose-200 bg-rose-50 p-4 text-sm text-rose-900">
      <AlertTriangle size={16} className="mt-0.5 shrink-0 text-rose-600" />
      <span>{message}</span>
    </div>
  );
}

export function EmptyState({ message }: { message: string }) {
  return (
    <div className="rounded-xl border border-dashed border-slate-300 bg-slate-50 p-10 text-center text-sm text-slate-500">
      {message}
    </div>
  );
}
