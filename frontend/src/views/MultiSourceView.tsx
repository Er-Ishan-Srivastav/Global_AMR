import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { ConfidenceBadge, EmptyState, ErrorState, LoadingState, SectionCaveat } from "../components/StatusPrimitives";
import { fetchJson, fmtNum, fmtPct, type GoldEnvelope } from "../lib/api";

interface EarsnetRow {
  country_iso3: string | null;
  country_name: string;
  year: number;
  pathogen: string;
  antimicrobial: string | null;
  resistant_count: number | null;
  tested_count: number | null;
  resistance_pct: number | null;
  ci_low: number | null;
  ci_high: number | null;
  confidence_tier: string;
}

interface WhoAmrRow {
  indicator_code: string;
  country_iso3: string;
  country_name: string;
  who_region: string | null;
  year: number;
  numeric_value: number | null;
}

interface WhoAmcRow {
  indicator_code: string;
  country_iso3: string;
  country_name: string;
  year: number;
  aware_or_category: string | null;
  numeric_value: number | null;
  unit: string;
}

interface BvbrcRow {
  antibiotic: string;
  testing_standard: string;
  laboratory_typing_method: string;
  measurement_unit: string;
  total_obs_n: number;
  distinct_genomes_n: number;
  mic_or_disk_obs_n: number;
  resistant_n: number;
  tested_definitive_n: number;
  null_phenotype_n: number;
  resistance_pct: number | null;
  confidence_tier: string;
}

interface CardRow {
  amr_gene_family: string;
  resistance_mechanism: string;
  aro_entries: number;
}

interface GlassAmrRow {
  country_iso3: string;
  country_name: string;
  year: number;
  specimen_group: string;
  pathogen: string;
  antimicrobial: string;
  tested_count: number | null;
  resistant_count: number | null;
  reported_resistance_pct: number | null;
}

interface GlassAmuAwareRow {
  countryiso3: string;
  countryterritoryarea: string;
  year: number;
  awarelabel: string;
  ddd: number | null;
}

interface IcmrRow {
  report_id: string;
  table_id: string;
  page_number: number;
  organism: string;
  specimen_group: string;
  antimicrobial: string;
  year: number;
  susceptible_n: number;
  tested_n: number;
  reported_susceptible_pct: number | null;
  low_denominator_suppressed: boolean;
  metric_direction: string;
}

interface ContigRow {
  taxgroup_name: string;
  gene_a: string;
  gene_b: string;
  shared_contigs: number;
}

type SubTab =
  | "earsnet"
  | "india_icmr"
  | "contigs"
  | "glass_amr"
  | "glass_amu"
  | "who_amr"
  | "who_amc"
  | "bvbrc"
  | "card";

export function MultiSourceView() {
  const [subTab, setSubTab] = useState<SubTab>("earsnet");
  const [country, setCountry] = useState("");

  const earsnet = useQuery({
    queryKey: ["earsnet", country],
    queryFn: () => {
      const p = new URLSearchParams({ limit: "200" });
      if (country.length === 3) p.set("country_iso3", country.toUpperCase());
      return fetchJson<GoldEnvelope<EarsnetRow>>(`/v1/gold/earsnet?${p.toString()}`);
    },
    enabled: subTab === "earsnet",
  });

  const whoAmr = useQuery({
    queryKey: ["who-amr", country],
    queryFn: () => {
      const p = new URLSearchParams({ limit: "200" });
      if (country.length === 3) p.set("country_iso3", country.toUpperCase());
      return fetchJson<GoldEnvelope<WhoAmrRow>>(`/v1/gold/who-amr?${p.toString()}`);
    },
    enabled: subTab === "who_amr",
  });

  const whoAmc = useQuery({
    queryKey: ["who-amc", country],
    queryFn: () => {
      const p = new URLSearchParams({ limit: "200" });
      if (country.length === 3) p.set("country_iso3", country.toUpperCase());
      return fetchJson<GoldEnvelope<WhoAmcRow>>(`/v1/gold/who-amc?${p.toString()}`);
    },
    enabled: subTab === "who_amc",
  });

  const bvbrc = useQuery({
    queryKey: ["bvbrc"],
    queryFn: () => fetchJson<GoldEnvelope<BvbrcRow>>("/v1/gold/bvbrc?limit=200"),
    enabled: subTab === "bvbrc",
  });

  const glassAmr = useQuery({
    queryKey: ["glass-amr-sample", country],
    queryFn: () => {
      const p = new URLSearchParams({ limit: "200" });
      if (country.length === 3) p.set("country_iso3", country.toUpperCase());
      return fetchJson<GoldEnvelope<GlassAmrRow>>(`/v1/gold/glass-amr-sample?${p.toString()}`);
    },
    enabled: subTab === "glass_amr",
  });

  const glassAmu = useQuery({
    queryKey: ["glass-amu-aware"],
    queryFn: () => fetchJson<GoldEnvelope<GlassAmuAwareRow>>("/v1/gold/glass-amu-aware?limit=200"),
    enabled: subTab === "glass_amu",
  });

  const card = useQuery({
    queryKey: ["card-aro"],
    queryFn: () => fetchJson<GoldEnvelope<CardRow>>("/v1/gold/card-aro?limit=100"),
    enabled: subTab === "card",
  });

  const indiaIcmr = useQuery({
    queryKey: ["india-icmr"],
    queryFn: () => fetchJson<GoldEnvelope<IcmrRow>>("/v1/gold/india-icmr?limit=250"),
    enabled: subTab === "india_icmr",
  });

  const contigs = useQuery({
    queryKey: ["contig-cooccurrence"],
    queryFn: () => fetchJson<GoldEnvelope<ContigRow>>("/v1/gold/contig-cooccurrence?limit=200"),
    enabled: subTab === "contigs",
  });

  return (
    <div className="space-y-5">
      <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
        <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
          <div className="flex flex-wrap gap-1 rounded-lg bg-slate-100 p-1 text-xs font-semibold">
            {(
              [
                ["earsnet", "ECDC EARS-Net (23.8K)"],
                ["india_icmr", "India ICMR S% (1.3K)"],
                ["contigs", "MicroBIGG-E Contigs (8.5K)"],
                ["glass_amr", "GLASS-AMR Counts (3.9K)"],
                ["glass_amu", "GLASS-AMU AWaRe (2.4K)"],
                ["who_amr", "WHO GHO AMR (7.7K)"],
                ["who_amc", "WHO GHO AMC (3.6K)"],
                ["bvbrc", "BV-BRC FTPS (1.2M)"],
                ["card", "CARD/ARO Ontology (6.5K)"],
              ] as const
            ).map(([id, label]) => (
              <button
                key={id}
                type="button"
                onClick={() => setSubTab(id)}
                className={`rounded-md px-3 py-1.5 ${subTab === id ? "bg-white text-teal-800 shadow-sm" : "text-slate-600"}`}
              >
                {label}
              </button>
            ))}
          </div>

          {(subTab === "earsnet" || subTab === "who_amr" || subTab === "who_amc") && (
            <input
              type="text"
              maxLength={3}
              placeholder="ISO-3 filter (e.g. IND, GBR)"
              className="w-44 rounded-lg border border-slate-300 px-3 py-1.5 text-xs uppercase"
              value={country}
              onChange={(e) => setCountry(e.target.value.toUpperCase())}
            />
          )}
        </div>

        {subTab === "earsnet" && (
          earsnet.isLoading ? <LoadingState /> : earsnet.isError ? <ErrorState message={earsnet.error.message} /> :
          !(earsnet.data?.records.length) ? <EmptyState message="No EARS-Net records match." /> : (
            <div className="max-h-[480px] overflow-auto">
              <table className="min-w-full divide-y divide-slate-200 text-xs">
                <thead className="sticky top-0 bg-slate-50 text-left font-semibold text-slate-600">
                  <tr>
                    <th className="px-3 py-2">Year</th>
                    <th className="px-3 py-2">Country</th>
                    <th className="px-3 py-2">Pathogen</th>
                    <th className="px-3 py-2">Antimicrobial</th>
                    <th className="px-3 py-2 text-right">R</th>
                    <th className="px-3 py-2 text-right">Tested</th>
                    <th className="px-3 py-2 text-right">R %</th>
                    <th className="px-3 py-2">Confidence</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {earsnet.data.records.map((r, i) => (
                    <tr key={`${r.country_name}-${r.year}-${r.pathogen}-${r.antimicrobial}-${i}`} className="hover:bg-slate-50">
                      <td className="px-3 py-2 font-semibold">{r.year}</td>
                      <td className="px-3 py-2">{r.country_name} ({r.country_iso3 ?? "—"})</td>
                      <td className="px-3 py-2">{r.pathogen}</td>
                      <td className="px-3 py-2">{r.antimicrobial ?? "—"}</td>
                      <td className="px-3 py-2 text-right">{fmtNum(r.resistant_count)}</td>
                      <td className="px-3 py-2 text-right">{fmtNum(r.tested_count)}</td>
                      <td className="px-3 py-2 text-right font-semibold">{fmtPct(r.resistance_pct, 1)}</td>
                      <td className="px-3 py-2"><ConfidenceBadge tier={r.confidence_tier} /></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )
        )}

        {subTab === "who_amr" && (
          whoAmr.isLoading ? <LoadingState /> : whoAmr.isError ? <ErrorState message={whoAmr.error.message} /> :
          !(whoAmr.data?.records.length) ? <EmptyState message="No WHO GHO AMR records match." /> : (
            <div className="max-h-[480px] overflow-auto">
              <table className="min-w-full divide-y divide-slate-200 text-xs">
                <thead className="sticky top-0 bg-slate-50 text-left font-semibold text-slate-600">
                  <tr>
                    <th className="px-3 py-2">Indicator</th>
                    <th className="px-3 py-2">Country</th>
                    <th className="px-3 py-2">Region</th>
                    <th className="px-3 py-2">Year</th>
                    <th className="px-3 py-2 text-right">Value</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {whoAmr.data.records.map((r, i) => (
                    <tr key={`${r.indicator_code}-${r.country_iso3}-${r.year}-${i}`} className="hover:bg-slate-50">
                      <td className="px-3 py-2 font-mono">{r.indicator_code}</td>
                      <td className="px-3 py-2">{r.country_name} ({r.country_iso3})</td>
                      <td className="px-3 py-2 text-slate-500">{r.who_region ?? "—"}</td>
                      <td className="px-3 py-2">{r.year}</td>
                      <td className="px-3 py-2 text-right font-semibold">{r.numeric_value?.toFixed(2) ?? "—"}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )
        )}

        {subTab === "who_amc" && (
          whoAmc.isLoading ? <LoadingState /> : whoAmc.isError ? <ErrorState message={whoAmc.error.message} /> :
          !(whoAmc.data?.records.length) ? <EmptyState message="No WHO GLASS-AMC records match." /> : (
            <div className="max-h-[480px] overflow-auto">
              <table className="min-w-full divide-y divide-slate-200 text-xs">
                <thead className="sticky top-0 bg-slate-50 text-left font-semibold text-slate-600">
                  <tr>
                    <th className="px-3 py-2">Indicator</th>
                    <th className="px-3 py-2">Country</th>
                    <th className="px-3 py-2">Year</th>
                    <th className="px-3 py-2">Category</th>
                    <th className="px-3 py-2 text-right">Value</th>
                    <th className="px-3 py-2">Unit</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {whoAmc.data.records.map((r, i) => (
                    <tr key={`${r.indicator_code}-${r.country_iso3}-${r.year}-${i}`} className="hover:bg-slate-50">
                      <td className="px-3 py-2 font-mono">{r.indicator_code}</td>
                      <td className="px-3 py-2">{r.country_name} ({r.country_iso3})</td>
                      <td className="px-3 py-2">{r.year}</td>
                      <td className="px-3 py-2">{r.aware_or_category ?? "—"}</td>
                      <td className="px-3 py-2 text-right font-semibold">{r.numeric_value?.toFixed(2) ?? "—"}</td>
                      <td className="px-3 py-2 text-slate-500">{r.unit}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )
        )}

        {subTab === "bvbrc" && (
          bvbrc.isLoading ? <LoadingState /> : bvbrc.isError ? <ErrorState message={bvbrc.error.message} /> :
          !(bvbrc.data?.records.length) ? <EmptyState message="No BV-BRC records available." /> : (
            <div className="max-h-[480px] overflow-auto">
              <table className="min-w-full divide-y divide-slate-200 text-xs">
                <thead className="sticky top-0 bg-slate-50 text-left font-semibold text-slate-600">
                  <tr>
                    <th className="px-3 py-2">Antibiotic</th>
                    <th className="px-3 py-2">Standard</th>
                    <th className="px-3 py-2">Method</th>
                    <th className="px-3 py-2">Unit</th>
                    <th className="px-3 py-2 text-right">Total Obs</th>
                    <th className="px-3 py-2 text-right">MIC/Disk Obs</th>
                    <th className="px-3 py-2 text-right">Null Pheno</th>
                    <th className="px-3 py-2 text-right">R % (R+I+S)</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {bvbrc.data.records.map((r, i) => (
                    <tr key={`${r.antibiotic}-${r.testing_standard}-${r.laboratory_typing_method}-${r.measurement_unit}-${i}`} className="hover:bg-slate-50">
                      <td className="px-3 py-2 font-medium">{r.antibiotic}</td>
                      <td className="px-3 py-2">{r.testing_standard}</td>
                      <td className="px-3 py-2">{r.laboratory_typing_method}</td>
                      <td className="px-3 py-2">{r.measurement_unit}</td>
                      <td className="px-3 py-2 text-right">{fmtNum(r.total_obs_n)}</td>
                      <td className="px-3 py-2 text-right">{fmtNum(r.mic_or_disk_obs_n)}</td>
                      <td className="px-3 py-2 text-right text-slate-500">{fmtNum(r.null_phenotype_n)}</td>
                      <td className="px-3 py-2 text-right font-semibold">{fmtPct(r.resistance_pct, 1)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )
        )}

        {subTab === "glass_amr" && (
          glassAmr.isLoading ? <LoadingState /> : glassAmr.isError ? <ErrorState message={glassAmr.error.message} /> :
          !(glassAmr.data?.records.length) ? <EmptyState message="No GLASS-AMR portal records match." /> : (
            <div className="max-h-[480px] overflow-auto">
              <table className="min-w-full divide-y divide-slate-200 text-xs">
                <thead className="sticky top-0 bg-slate-50 text-left font-semibold text-slate-600">
                  <tr>
                    <th className="px-3 py-2">Year</th>
                    <th className="px-3 py-2">Country</th>
                    <th className="px-3 py-2">Specimen</th>
                    <th className="px-3 py-2">Pathogen</th>
                    <th className="px-3 py-2">Antibiotic</th>
                    <th className="px-3 py-2 text-right">R</th>
                    <th className="px-3 py-2 text-right">Tested (AST)</th>
                    <th className="px-3 py-2 text-right">R %</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {glassAmr.data.records.map((r, i) => (
                    <tr key={`${r.country_iso3}-${r.year}-${r.antimicrobial}-${i}`} className="hover:bg-slate-50">
                      <td className="px-3 py-2 font-semibold">{r.year}</td>
                      <td className="px-3 py-2">{r.country_name} ({r.country_iso3})</td>
                      <td className="px-3 py-2">{r.specimen_group}</td>
                      <td className="px-3 py-2">{r.pathogen}</td>
                      <td className="px-3 py-2">{r.antimicrobial}</td>
                      <td className="px-3 py-2 text-right">{fmtNum(r.resistant_count)}</td>
                      <td className="px-3 py-2 text-right">{fmtNum(r.tested_count)}</td>
                      <td className="px-3 py-2 text-right font-semibold">{fmtPct(r.reported_resistance_pct, 1)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )
        )}

        {subTab === "glass_amu" && (
          glassAmu.isLoading ? <LoadingState /> : glassAmu.isError ? <ErrorState message={glassAmu.error.message} /> :
          !(glassAmu.data?.records.length) ? <EmptyState message="No GLASS-AMU AWaRe records available." /> : (
            <div className="max-h-[480px] overflow-auto">
              <table className="min-w-full divide-y divide-slate-200 text-xs">
                <thead className="sticky top-0 bg-slate-50 text-left font-semibold text-slate-600">
                  <tr>
                    <th className="px-3 py-2">Year</th>
                    <th className="px-3 py-2">Country</th>
                    <th className="px-3 py-2">AWaRe Category</th>
                    <th className="px-3 py-2 text-right">DDD</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {glassAmu.data.records.map((r, i) => (
                    <tr key={`${r.countryiso3}-${r.year}-${r.awarelabel}-${i}`} className="hover:bg-slate-50">
                      <td className="px-3 py-2 font-semibold">{r.year}</td>
                      <td className="px-3 py-2">{r.countryterritoryarea} ({r.countryiso3})</td>
                      <td className="px-3 py-2">{r.awarelabel}</td>
                      <td className="px-3 py-2 text-right font-mono">{r.ddd !== null ? fmtNum(Math.round(r.ddd)) : "—"}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )
        )}

        {subTab === "india_icmr" && (
          indiaIcmr.isLoading ? <LoadingState /> : indiaIcmr.isError ? <ErrorState message={indiaIcmr.error.message} /> :
          !(indiaIcmr.data?.records.length) ? <EmptyState message="No structured ICMR AMRSN records available." /> : (
            <div className="space-y-2">
              <p className="text-[11px] font-medium text-amber-800">
                Metric direction: <strong>% Susceptible (S%)</strong> — never silently inverted to % Resistant (100 - S% includes intermediate isolates). Copyright ICMR; raw PDFs kept local.
              </p>
              <div className="max-h-[480px] overflow-auto">
                <table className="min-w-full divide-y divide-slate-200 text-xs">
                  <thead className="sticky top-0 bg-slate-50 text-left font-semibold text-slate-600">
                    <tr>
                      <th className="px-3 py-2">Year</th>
                      <th className="px-3 py-2">Organism</th>
                      <th className="px-3 py-2">Specimen</th>
                      <th className="px-3 py-2">Antimicrobial</th>
                      <th className="px-3 py-2 text-right">S / Tested</th>
                      <th className="px-3 py-2 text-right">% S</th>
                      <th className="px-3 py-2">Ref</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {indiaIcmr.data.records.map((r, i) => (
                      <tr key={`${r.table_id}-${r.antimicrobial}-${r.year}-${i}`} className="hover:bg-slate-50">
                        <td className="px-3 py-2 font-semibold">{r.year}</td>
                        <td className="px-3 py-2">{r.organism}</td>
                        <td className="px-3 py-2 text-slate-600">{r.specimen_group}</td>
                        <td className="px-3 py-2">{r.antimicrobial}</td>
                        <td className="px-3 py-2 text-right font-mono">{fmtNum(r.susceptible_n)} / {fmtNum(r.tested_n)}</td>
                        <td className="px-3 py-2 text-right font-semibold">{r.low_denominator_suppressed ? "n<30" : fmtPct(r.reported_susceptible_pct)}</td>
                        <td className="px-3 py-2 text-slate-500">{r.table_id} p.{r.page_number}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )
        )}

        {subTab === "contigs" && (
          contigs.isLoading ? <LoadingState /> : contigs.isError ? <ErrorState message={contigs.error.message} /> :
          !(contigs.data?.records.length) ? <EmptyState message="No MicroBIGG-E contig co-occurrence records available." /> : (
            <div className="space-y-2">
              <p className="text-[11px] font-medium text-sky-900">
                Descriptive same-contig co-occurrence (MicroBIGG-E <code>scope=core</code>, &ge;50 shared contigs). Does <strong>not</strong> prove plasmid transfer or transmission.
              </p>
              <div className="max-h-[480px] overflow-auto">
                <table className="min-w-full divide-y divide-slate-200 text-xs">
                  <thead className="sticky top-0 bg-slate-50 text-left font-semibold text-slate-600">
                    <tr>
                      <th className="px-3 py-2">Taxonomic Group</th>
                      <th className="px-3 py-2">Gene A</th>
                      <th className="px-3 py-2">Gene B</th>
                      <th className="px-3 py-2 text-right">Shared Contigs</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {contigs.data.records.map((r, i) => (
                      <tr key={`${r.taxgroup_name}-${r.gene_a}-${r.gene_b}-${i}`} className="hover:bg-slate-50">
                        <td className="px-3 py-2">{r.taxgroup_name}</td>
                        <td className="px-3 py-2 font-mono text-teal-800">{r.gene_a}</td>
                        <td className="px-3 py-2 font-mono text-teal-800">{r.gene_b}</td>
                        <td className="px-3 py-2 text-right font-semibold">{fmtNum(r.shared_contigs)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )
        )}

        {subTab === "card" && (
          card.isLoading ? <LoadingState /> : card.isError ? <ErrorState message={card.error.message} /> :
          !(card.data?.records.length) ? <EmptyState message="No CARD/ARO records available." /> : (
            <div className="max-h-[480px] overflow-auto">
              <table className="min-w-full divide-y divide-slate-200 text-xs">
                <thead className="sticky top-0 bg-slate-50 text-left font-semibold text-slate-600">
                  <tr>
                    <th className="px-3 py-2">AMR Gene Family</th>
                    <th className="px-3 py-2">Resistance Mechanism</th>
                    <th className="px-3 py-2 text-right">ARO Entries</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {card.data.records.map((r, i) => (
                    <tr key={`${r.amr_gene_family}-${r.resistance_mechanism}-${i}`} className="hover:bg-slate-50">
                      <td className="px-3 py-2 font-medium">{r.amr_gene_family}</td>
                      <td className="px-3 py-2 text-slate-600">{r.resistance_mechanism}</td>
                      <td className="px-3 py-2 text-right font-semibold">{fmtNum(r.aro_entries)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )
        )}
      </div>
      <SectionCaveat>
        Every tab represents a <strong>separate analytical grain and denominator</strong>: ECDC EARS-Net invasive
        blood/CSF surveillance, WHO GHO indicator-level AMR, WHO GLASS-AMC consumption (DDD/1000/day &amp; AWaRe),
        BV-BRC genome-linked lab AST/MIC, and CARD/ARO reference vocabulary (never a surveillance denominator).
      </SectionCaveat>
    </div>
  );
}
