"""Synthetic regression tests for ICMR parser, MicroBIGG-E API routes, and grounded assistant."""

from __future__ import annotations

import pyarrow as pa
import pyarrow.parquet as pq
from fastapi.testclient import TestClient

from amr_platform.assistant.agent import answer_hub_question
from amr_platform.assistant.schemas import AskRequest
from amr_platform.serving.api import app
from amr_platform.transforms.icmr_parser import parse_trend_table_text


def test_icmr_parser_preserves_susceptible_direction_and_suppression():
    sample = """
    Table 2.6: Yearly susceptibility trend of E. coli isolated from all samples
    AMA
    Year-2023 Year-2024 Year-2025
    N=100 N=200 N=300
    (S%) (S%) (S%)
    Piperacillin tazobactam 40/100 (40.0) 80/200 (40.0) 129/300 (43.0)
    Cefazolin *2/10 (-) 12/36 (33.3) 5/12 (-)
    """
    rows = parse_trend_table_text(
        sample,
        report_id="ICMR-TEST",
        page_number=69,
        table_id="Table 2.6",
        organism="Escherichia coli",
        specimen_group="All",
    )
    assert len(rows) == 6
    ptz = [r for r in rows if r["antimicrobial"] == "Piperacillin-tazobactam"]
    assert len(ptz) == 3
    assert all(r["metric_direction"] == "percent_susceptible" for r in ptz)
    assert ptz[2]["susceptible_n"] == 129
    assert ptz[2]["tested_n"] == 300
    assert ptz[2]["reported_susceptible_pct"] == 43.0
    assert ptz[2]["arithmetic_diff_pp"] == 0.0

    cz = [r for r in rows if r["antimicrobial"] == "Cefazolin"]
    assert cz[0]["low_denominator_suppressed"] is True
    assert cz[0]["reported_susceptible_pct"] is None
    assert cz[1]["low_denominator_suppressed"] is False
    assert cz[1]["reported_susceptible_pct"] == 33.3


def test_grounded_assistant_queries_real_mode_gold_and_refuses_prescribing(tmp_path, monkeypatch):
    gold_dir = tmp_path / "gold"
    gold_dir.mkdir()
    schema = pa.schema(
        [
            ("taxgroup_name", pa.string()),
            ("gene_a", pa.string()),
            ("gene_b", pa.string()),
            ("shared_contigs", pa.int64()),
        ],
        metadata={
            b"data_status": b"source",
            b"data_source": b"NCBI_MicroBIGG-E",
            b"source_release": b"microbigge-test",
        },
    )
    pq.write_table(
        pa.Table.from_pylist(
            [
                {
                    "taxgroup_name": "E.coli and Shigella",
                    "gene_a": "aph(3'')-Ib",
                    "gene_b": "aph(6)-Id",
                    "shared_contigs": 1000,
                }
            ],
            schema=schema,
        ),
        gold_dir / "gold_contig_cooccurrence.parquet",
    )
    monkeypatch.setenv("DATA_MODE", "real")
    monkeypatch.setenv("AMR_DATA_DIR", str(tmp_path))

    refused = answer_hub_question(
        AskRequest(question="What antibiotic should I prescribe to treat this patient?")
    )
    assert refused.requires_human_review is True
    assert refused.provider_mode == "grounded_local_v1"

    grounded = answer_hub_question(
        AskRequest(question="Show top MicroBIGG-E contig co-occurrence pairs.")
    )
    assert grounded.provider_mode == "grounded_local_v1"
    assert grounded.tool_used == "query_allowlisted_gold(gold_contig_cooccurrence)"
    assert "aph(3'')-Ib" in grounded.answer
    assert "does not prove plasmid transfer" in grounded.answer
    assert len(grounded.evidence_rows) == 1


def test_new_wave2_api_endpoints_serve_explicit_caveats():
    client = TestClient(app)
    for path, expected_phrase in [
        ("/v1/gold/india-icmr", "susceptible"),
        ("/v1/gold/microbigge-elements", "contig/element"),
        ("/v1/gold/contig-cooccurrence", "does not prove"),
    ]:
        r = client.get(path)
        assert r.status_code == 200
        payload = r.json()
        assert expected_phrase in (payload.get("caveat") or "").lower()


def test_local_bm25_doc_rag_returns_card_licence_citation():
    from amr_platform.assistant.rag import search_docs_bm25

    hits = search_docs_bm25("What are the McMaster CARD/ARO commercial licence restrictions?")
    assert hits
    assert any("card_aro" in str(h["doc_path"]).lower() for h in hits)
    assert all("#" in str(h["citation"]) and float(h["score"]) > 0 for h in hits)


def test_optional_llm_adapter_falls_back_when_disabled_and_synthesizes_when_mocked(monkeypatch):
    from amr_platform.assistant import llm

    monkeypatch.setenv("LLM_PROVIDER", "none")
    assert llm.synthesize_grounded_answer("q", "summary", [], ["c1"]) is None

    monkeypatch.setenv("LLM_PROVIDER", "ollama")
    monkeypatch.setenv("OLLAMA_BASE_URL", "http://127.0.0.1:11434/v1")
    monkeypatch.setenv("OLLAMA_MODEL", "qwen2.5:7b")
    captured: dict[str, str] = {}

    def _fake_post(url, payload, headers, timeout_s=20.0):
        captured["url"] = url
        return {"message": {"content": "Grounded synthesis with citation [c1]."}}

    monkeypatch.setattr(llm, "_post_json", _fake_post)
    out = llm.synthesize_grounded_answer("q", "summary", [], ["c1"])
    assert out == ("Grounded synthesis with citation [c1].", "ollama:qwen2.5:7b")
    assert captured["url"] == "http://127.0.0.1:11434/api/chat"
