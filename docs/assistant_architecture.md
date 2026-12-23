# Grounded Hub Assistant — implementation boundary

## Current implementation

The FastAPI route POST /v1/ask is connected to a deterministic mock response function. It validates request shape, carries the viewer mode and dashboard context, returns references/limitations, and refuses direct patient-specific diagnosis or antibiotic-prescribing requests.

The default LLM_PROVIDER is mock. The presence of Pydantic AI in requirements and a provider setting does not mean a live model is already connected. Ollama and hosted LLM provider execution remain integration tasks.

## Intended tool architecture

A production assistant should have a small, explicit tool allowlist:

- search_knowledge_base(query, source_filter): retrieve approved source definitions, method documentation and project FAQs.
- query_clinical_indicators(filters): read approved clinical Gold views and return resistant_n/tested_n.
- query_genomic_indicators(filters): read genomic Gold views and return gene-hit counts/eligible-genome denominators.
- get_source_provenance(source_id, release): return manifest metadata and checksums.
- get_data_quality_summary(filters): return validation and quarantine counts.
- get_anomaly_explanation(signal_id): return method, inputs, score and review reason.

All analytical tools must be read-only and use parameterized filters. The model must not generate executable arbitrary SQL, DDL, shell commands or data mutations.

## RAG extension

The knowledge/ folder documents allowed RAG sources and metadata requirements. A later implementation can use Qdrant (or another approved vector store), a multilingual embedding model, hybrid keyword/vector retrieval and a reranker. Every chunk must retain source URL, release/version, licence, document section and checksum.

Use vector retrieval for documentation and methodology. Use DuckDB/approved Gold queries for exact numerical values. Do not store every numeric fact as an embedding and do not use vector similarity as a substitute for SQL aggregation.

## Agentic workflow

The target orchestration is a constrained sequence:

1. Classify the viewer's intent and explanation level.
2. Resolve dashboard filters and identify the required metric grain.
3. Retrieve source/method documentation and/or call the appropriate read-only Gold query tool.
4. Validate that the source and denominator match the requested metric.
5. Draft an answer with citations, uncertainty and a limitations section.
6. Refuse or request human review when the request crosses into diagnosis, prescribing or unsupported epidemiological conclusions.

Pydantic AI is the selected structured agent boundary. Start with one orchestrator and a finite tool set; avoid multi-agent complexity until real use cases justify it.

## Evaluation gates

Measure retrieval precision/recall on a labelled question set, citation support, numeric exactness against DuckDB, refusal performance, p50/p95 latency, tool selection accuracy and hallucination rate. A response is not considered grounded merely because it contains a citation string.
