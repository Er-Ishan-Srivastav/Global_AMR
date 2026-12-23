export const API_BASE_URL =
  import.meta.env.VITE_API_BASE_URL?.replace(/\/$/, "") || "http://localhost:8000";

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

export interface AskResponse {
  answer: string;
  citations: string[];
  provider_mode: string;
  data_mode: string;
  limitations: string[];
  requires_human_review: boolean;
}

export interface IndicatorsResponse {
  source: "glass" | "ncbi";
  data_mode: string;
  grain_warning: string;
  count: number;
  records: IndicatorRow[];
}

export async function fetchJson<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${API_BASE_URL}${path}`, init);
  if (!response.ok) {
    throw new Error(`API ${response.status}: ${await response.text()}`);
  }
  return (await response.json()) as T;
}

export function exportCsv(filename: string, rows: IndicatorRow[]): void {
  if (!rows.length) return;
  const columns = Object.keys(rows[0]) as Array<keyof IndicatorRow>;
  const quote = (value: unknown) => `"${String(value ?? "").replace(/"/g, '""')}"`;
  const body = [
    columns.join(","),
    ...rows.map((row) => columns.map((column) => quote(row[column])).join(",")),
  ].join("\n");
  const blob = new Blob([body], { type: "text/csv;charset=utf-8" });
  const url = URL.createObjectURL(blob);
  const anchor = document.createElement("a");
  anchor.href = url;
  anchor.download = filename;
  anchor.click();
  URL.revokeObjectURL(url);
}
