# Grounded Assistant Knowledge Base

This folder is reserved for approved, versioned documentation used by the planned RAG ingestion job.

## Allowed inputs

- Project data dictionary and approved metric definitions.
- Public WHO GLASS and NCBI source documentation.
- CARD/ARO public reference documentation.
- Data-quality and quarantine rules.
- Model cards, baseline definitions and surveillance interpretation limitations.
- User guide and project FAQs.

## Ingestion requirements

1. Record source URL, version/release, retrieval timestamp and licence.
2. Extract text while preserving headings, tables and section identifiers.
3. Chunk by semantic section, not arbitrary fixed character windows alone.
4. Store source metadata and a stable document/chunk identifier with each embedding.
5. Support document deletion/re-indexing when a source release is superseded.
6. Return evidence references with each retrieval result.

Do not place PHI, private hospital records or patient-level data in this knowledge index.

**Status:** documentation contract only. No vector database or live RAG retrieval is configured in the current mock assistant.
