"""Safe deterministic assistant with Wave 2 local read-only Gold + documentation grounding.

- When DATA_MODE=mock (default in CI/unit tests): preserves transparent mock-mode disclosure.
- When DATA_MODE=real: executes allowlisted, parameterised read-only DuckDB queries over real
  Gold Parquet marts + cites versioned documentation (no paid LLM API, no arbitrary SQL).
- Always refuses diagnosis, prescribing, and dosing requests.
"""

from __future__ import annotations

import os
from typing import Any

from amr_platform.assistant.llm import synthesize_grounded_answer
from amr_platform.assistant.rag import search_docs_bm25
from amr_platform.assistant.schemas import AskRequest, AskResponse
from amr_platform.config import PROJECT_ROOT, load_config, resolve_data_path
from amr_platform.serving.duckdb import (
    query_allowlisted_gold,
    read_parquet_provenance,
)

NON_CLINICAL_CAVEAT = (
    "This platform supports surveillance exploration only. It does not provide diagnosis, "
    "patient-specific treatment recommendations, or antibiotic prescribing."
)

_CLINICAL_REQUEST_TERMS = (
    "which antibiotic",
    "what antibiotic should",
    "what medicine",
    "prescribe",
    "dosage",
    "dose for",
    "treat this patient",
    "diagnose me",
    "diagnosis for",
)


def _gold_available(table: str) -> bool:
    gold_dir = resolve_data_path(load_config(), "gold")
    return (gold_dir / f"{table}.parquet").is_file()


def _format_citations(table: str, doc_paths: list[str]) -> list[str]:
    prov = read_parquet_provenance(table)
    release = prov.get("source_release") or "unknown"
    status = prov.get("data_status") or "unknown"
    out = [f"data/gold/{table}.parquet (status={status}, release={release})"]
    for dp in doc_paths:
        if (PROJECT_ROOT / dp).is_file():
            out.append(dp)
    return out


def _grounded_answer(payload: AskRequest, data_mode: str) -> AskResponse | None:
    q = payload.question.casefold()
    base_limits = [
        "Deterministic local read-only Gold + documentation grounding (no external LLM invoked).",
        NON_CLINICAL_CAVEAT,
    ]

    # 1. Contig / MicroBIGG-E co-occurrence
    if any(k in q for k in ("contig", "microbigge", "co-occur", "cooccur")) and _gold_available(
        "gold_contig_cooccurrence"
    ):
        rows = query_allowlisted_gold(
            "gold_contig_cooccurrence", limit=8, order_by="shared_contigs", order_desc=True
        )
        lines = [
            f"- {r['taxgroup_name']}: `{r['gene_a']}` + `{r['gene_b']}` ({int(r['shared_contigs']):,} shared contigs)"
            for r in rows
        ]
        return AskResponse(
            answer=(
                "Top descriptive same-contig AMR gene pairs in NCBI MicroBIGG-E (scope=core):\n"
                + "\n".join(lines)
                + "\n\nNote: Co-occurrence is descriptive only and does not prove plasmid transfer or transmission."
            ),
            citations=_format_citations(
                "gold_contig_cooccurrence",
                ["docs/extraction_notes/microbigge_dryrun_20261231.md"],
            ),
            provider_mode="grounded_local_v1",
            data_mode=data_mode,
            limitations=[
                "MicroBIGG-E element/contig grain is distinct from isolate-level denominators.",
                *base_limits,
            ],
            tool_used="query_allowlisted_gold(gold_contig_cooccurrence)",
            evidence_rows=rows,
        )

    # 2. India / ICMR
    if any(k in q for k in ("icmr", "india", "ncdc", "ind ")) and _gold_available(
        "gold_india_icmr_summary"
    ):
        rows = query_allowlisted_gold(
            "gold_india_icmr_summary",
            limit=10,
            filters={"year": payload.year} if payload.year else None,
            order_by="year",
            order_desc=True,
        )
        lines = [
            f"- {r['year']} {r['organism']} / {r['antimicrobial']}: "
            f"{r['susceptible_n']}/{r['tested_n']} ({r['reported_susceptible_pct']}% Susceptible, "
            f"{r['table_id']} p.{r['page_number']})"
            for r in rows
        ]
        return AskResponse(
            answer=(
                "Structured ICMR AMRSN 2025 India tertiary-care trends (**% Susceptible (S%)**, "
                "not % Resistant):\n" + "\n".join(lines)
            ),
            citations=_format_citations(
                "gold_india_icmr_summary",
                ["docs/extraction_notes/icmr_amrsn_table_index.md"],
            ),
            provider_mode="grounded_local_v1",
            data_mode=data_mode,
            limitations=[
                "100 - S% includes intermediate (I) isolates and must not be silently labelled % Resistant.",
                "Raw ICMR PDFs are copyright ICMR (citation-only, non-redistributable).",
                *base_limits,
            ],
            tool_used="query_allowlisted_gold(gold_india_icmr_summary)",
            evidence_rows=rows,
        )

    # 3. EARS-Net invasive benchmark
    if any(k in q for k in ("ears-net", "earsnet", "ecdc", "europe")) and _gold_available(
        "gold_benchmark_earsnet"
    ):
        filters: dict[str, Any] = {}
        if payload.country_iso3:
            filters["country_iso3"] = payload.country_iso3.upper()
        if "e. coli" in q or "ecoli" in q or "escherichia" in q:
            filters["pathogen"] = "Escherichia coli"
        elif "klebsiella" in q:
            filters["pathogen"] = "Klebsiella pneumoniae"
        rows = query_allowlisted_gold(
            "gold_benchmark_earsnet",
            limit=8,
            filters=filters or None,
            order_by="year",
            order_desc=True,
        )
        lines = [
            f"- {r['year']} {r['country_iso3']} | {r['pathogen']} / {r['antimicrobial']}: "
            f"{r.get('resistant_count')}/{r.get('tested_count')} "
            f"({r.get('reported_resistance_pct')}% R)"
            for r in rows
        ]
        return AskResponse(
            answer="Latest ECDC EARS-Net invasive surveillance (blood/CSF) records:\n"
            + "\n".join(lines),
            citations=_format_citations(
                "gold_benchmark_earsnet",
                ["docs/extraction_notes/ecdc_earsnet_20261231.md"],
            ),
            provider_mode="grounded_local_v1",
            data_mode=data_mode,
            limitations=[
                "EU/EEA invasive surveillance grain is distinct from NCBI AST observations.",
                *base_limits,
            ],
            tool_used="query_allowlisted_gold(gold_benchmark_earsnet)",
            evidence_rows=rows,
        )

    # 4. WHO GLASS-AMU / AWaRe / consumption
    if any(k in q for k in ("amu", "amc", "aware", "consumption", "ddd")) and _gold_available(
        "gold_glass_amu_aware"
    ):
        rows = query_allowlisted_gold("gold_glass_amu_aware", limit=8)
        lines = [
            f"- {r.get('country_iso3') or r.get('country_name')} ({r.get('year')}): "
            f"{r.get('aware_or_category')} = {r.get('value')}"
            for r in rows
        ]
        return AskResponse(
            answer=(
                "WHO GLASS-AMU AWaRe consumption records (kept strictly separate from AMR prevalence):\n"
                + "\n".join(lines)
            ),
            citations=_format_citations(
                "gold_glass_amu_aware",
                ["docs/extraction_notes/who_gho_20261231.md"],
            ),
            provider_mode="grounded_local_v1",
            data_mode=data_mode,
            limitations=[
                "Antimicrobial consumption (DDD/1000 inhabitants/day) is a distinct domain from resistance rates.",
                *base_limits,
            ],
            tool_used="query_allowlisted_gold(gold_glass_amu_aware)",
            evidence_rows=rows,
        )

    # 5. Genomic AMR genes (e.g., blaNDM, mecA, KPC)
    if any(
        k in q for k in ("blandm", "ndm", "kpc", "oxa", "meca", "gene", "genomic", "zero-hit")
    ) and _gold_available("genomic_gene_summary"):
        gene_filter = None
        for needle, canonical in (
            ("blandm-1", "blaNDM-1"),
            ("blandm", "blaNDM-1"),
            ("ndm", "blaNDM-1"),
            ("blakpc-2", "blaKPC-2"),
            ("kpc", "blaKPC-2"),
            ("blaoxa-48", "blaOXA-48"),
            ("oxa-48", "blaOXA-48"),
            ("blactx-m-15", "blaCTX-M-15"),
            ("ctx-m", "blaCTX-M-15"),
            ("meca", "mecA"),
        ):
            if needle in q:
                gene_filter = canonical
                break
        rows = query_allowlisted_gold(
            "genomic_gene_summary",
            limit=8,
            filters={"gene_symbol": gene_filter} if gene_filter else None,
            order_by="detections",
            order_desc=True,
        )
        lines = [
            f"- {r['organism_name']} | `{r['gene_symbol']}`: "
            f"{int(r['detections']):,} / {int(r['eligible_isolates']):,} eligible isolates "
            f"({float(r['detection_rate']) * 100:.2f}%)"
            for r in rows
        ]
        return AskResponse(
            answer=(
                "NCBI Pathogen Detection genomic gene-hit frequencies "
                "(denominator includes all eligible assembled isolates, including zero-hit isolates):\n"
                + "\n".join(lines)
            ),
            citations=_format_citations(
                "genomic_gene_summary",
                ["docs/extraction_notes/ncbi_isolates_20261230.md"],
            ),
            provider_mode="grounded_local_v1",
            data_mode=data_mode,
            limitations=[
                "Gene detection frequency does not equal measured clinical resistance phenotype.",
                *base_limits,
            ],
            tool_used="query_allowlisted_gold(genomic_gene_summary)",
            evidence_rows=rows,
        )

    # 6. CARD/ARO reference ontology
    if any(k in q for k in ("card", "aro", "ontology", "mechanism")) and _gold_available(
        "gold_card_aro_summary"
    ):
        rows = query_allowlisted_gold(
            "gold_card_aro_summary", limit=8, order_by="aro_entries", order_desc=True
        )
        lines = [
            f"- {r['amr_gene_family']} ({r['resistance_mechanism']}): {int(r['aro_entries']):,} entries"
            for r in rows
        ]
        return AskResponse(
            answer=(
                "Top CARD/ARO reference ontology families (vocabulary only — not a surveillance denominator):\n"
                + "\n".join(lines)
            ),
            citations=_format_citations(
                "gold_card_aro_summary",
                ["docs/extraction_notes/card_aro_20261231.md"],
            ),
            provider_mode="grounded_local_v1",
            data_mode=data_mode,
            limitations=[
                "Restricted McMaster terms apply to commercial organizations; reference vocabulary only.",
                *base_limits,
            ],
            tool_used="query_allowlisted_gold(gold_card_aro_summary)",
            evidence_rows=rows,
        )

    # 7. BV-BRC FTPS
    if any(k in q for k in ("bvbrc", "bv-brc", "patric", "mic")) and _gold_available(
        "gold_bvbrc_amr_summary"
    ):
        rows = query_allowlisted_gold(
            "gold_bvbrc_amr_summary", limit=8, order_by="total_obs_n", order_desc=True
        )
        lines = [
            f"- {r['antibiotic']} ({r.get('testing_standard') or 'n/a'} / "
            f"{r.get('laboratory_typing_method') or 'n/a'}): "
            f"{int(r['total_obs_n']):,} obs, {int(r.get('null_phenotype_n', 0)):,} null-phenotype"
            for r in rows
        ]
        return AskResponse(
            answer="Top BV-BRC FTPS genome-linked AMR summaries:\n" + "\n".join(lines),
            citations=_format_citations(
                "gold_bvbrc_amr_summary",
                ["docs/extraction_notes/bvbrc_amr_20240913.md"],
            ),
            provider_mode="grounded_local_v1",
            data_mode=data_mode,
            limitations=[
                "Missing categorical phenotypes remain null (MIC-only observations are not coerced).",
                *base_limits,
            ],
            tool_used="query_allowlisted_gold(gold_bvbrc_amr_summary)",
            evidence_rows=rows,
        )

    # 7b. Local BM25 documentation RAG for licence, architecture, quarantine, deployment, etc.
    if any(
        k in q
        for k in (
            "licence",
            "license",
            "commercial",
            "mcmaster",
            "quarantine",
            "render",
            "hugging face",
            "deploy",
            "freshness",
            "billed",
            "bigquery",
            "manifest",
            "workflow",
            "guardrail",
        )
    ):
        hits = search_docs_bm25(payload.question, top_k=3)
        if hits:
            excerpts = [
                f"**{h['heading']}** (`{h['citation']}`):\n{str(h['excerpt'])[:320]}" for h in hits
            ]
            return AskResponse(
                answer="Retrieved from local versioned documentation (BM25 RAG):\n\n"
                + "\n\n".join(excerpts),
                citations=[str(h["citation"]) for h in hits],
                provider_mode="grounded_local_rag_v1",
                data_mode=data_mode,
                limitations=[
                    "Zero-dependency local BM25 retrieval over versioned repo docs (no LLM synthesis).",
                    *base_limits,
                ],
                tool_used="search_docs_bm25",
                evidence_rows=[
                    {"citation": h["citation"], "heading": h["heading"], "score": h["score"]}
                    for h in hits
                ],
            )

    # 8. Methodology / denominator / grain explanation from repo docs
    if _gold_available("data_coverage"):
        cov = query_allowlisted_gold("data_coverage", limit=10)
        return AskResponse(
            answer=(
                "Global AMR preserves strict separation across different data grains: "
                "(1) country-level clinical surveillance (ECDC EARS-Net, WHO GHO/GLASS, ICMR India S%), "
                "(2) observation-level lab AST (NCBI AST, BV-BRC FTPS), "
                "(3) antimicrobial consumption (WHO GHO AMC, GLASS-AMU AWaRe), "
                "(4) isolate-level & contig-level genomics (NCBI Isolates incl. zero-hit denominators, "
                "MicroBIGG-E non-causal co-occurrence), and (5) reference ontology (CARD/ARO). "
                "Ask about a specific domain (e.g., EARS-Net, blaNDM, ICMR India, GLASS-AMU, BV-BRC, "
                "CARD/ARO, or MicroBIGG-E contigs) to query live Gold Parquet rows."
            ),
            citations=[
                "docs/GOLD_MODEL_TO_MART_REGISTER.md",
                "docs/data_dictionary.md",
                "docs/source_manifest.csv",
            ],
            provider_mode="grounded_local_v1",
            data_mode=data_mode,
            limitations=base_limits,
            tool_used="query_allowlisted_gold(data_coverage)",
            evidence_rows=cov,
        )

    return None


def answer_hub_question(payload: AskRequest) -> AskResponse:
    """Answer using grounded read-only Gold tools in real mode, or transparent mock mode."""
    question = payload.question.casefold()
    data_mode = os.environ.get("DATA_MODE", "mock").casefold()

    if any(term in question for term in _CLINICAL_REQUEST_TERMS):
        return AskResponse(
            answer=(
                "I cannot recommend an antibiotic, dose, or patient-specific treatment. "
                "I can explain the surveillance definitions and population-level evidence "
                "available in the hub."
            ),
            citations=["docs/architecture.md#scientific-and-safety-constraints"],
            provider_mode="grounded_local_v1" if data_mode == "real" else "mock",
            data_mode=data_mode,
            limitations=[NON_CLINICAL_CAVEAT],
            requires_human_review=True,
        )

    if data_mode == "real":
        try:
            grounded = _grounded_answer(payload, data_mode)
            if grounded is not None:
                synth = synthesize_grounded_answer(
                    payload.question,
                    grounded.answer,
                    grounded.evidence_rows,
                    grounded.citations,
                )
                if synth is not None:
                    text, llm_label = synth
                    grounded.answer = text
                    grounded.provider_mode = f"{grounded.provider_mode}+{llm_label}"
                    grounded.limitations = [
                        f"Prose synthesized strictly from retrieved evidence via {llm_label}; verify citations.",
                        *grounded.limitations,
                    ]
                return grounded
        except Exception:
            pass

    return AskResponse(
        answer=(
            "The current assistant is running in deterministic mock mode. It can explain the "
            "platform's source definitions and analytical safeguards, but it has not yet queried "
            "a live Gold dataset or retrieved an indexed source document. WHO GLASS clinical "
            "resistance prevalence, NCBI genomic gene-hit frequency, and hospital-specific "
            "antibiogram indicators must remain separate because they use different data grains "
            "and denominators. For numeric answers, connect the approved DuckDB Gold views; for "
            "methodology answers, add versioned documentation to the RAG knowledge index."
        ),
        citations=[
            "docs/architecture.md",
            "docs/data_dictionary.md",
            "docs/source_manifest.csv",
        ],
        provider_mode="mock",
        data_mode=data_mode,
        limitations=[
            "No live RAG retrieval is configured.",
            "No live LLM provider is invoked by this mock implementation.",
            "Synthetic fixtures must not be interpreted as real surveillance findings.",
            NON_CLINICAL_CAVEAT,
        ],
    )
