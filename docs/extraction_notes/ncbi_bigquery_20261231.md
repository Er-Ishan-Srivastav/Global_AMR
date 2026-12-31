# Extraction Note: NCBI Pathogen Detection BigQuery Snapshots (`2026-12-31`)

- **Extractor:** Kshitij Dhiraj Jaiswal | **Branch:** `feature/kshitij-jaiswal` | **Date:** `2026-12-31`
- **Source Table:** `ncbi-pathogen-detect.pdbrowser.isolates`
- **GCP Project:** `global-amr-519407` (Location: `US`)
- **Licence:** US Federal Public Domain (NCBI Pathogen Detection; upstream terms verified)

## 1. Isolates Snapshot (`ncbi_isolates_20261231`)
- **Local File (gitignored):** `data/raw/ncbi/ncbi_isolates_20261231.parquet`
- **BigQuery Job ID:** `e42c1eb3-58e4-4abd-aba1-60c0aa82a4d0`
- **Row Count:** `2,324,918` (`45` columns)
- **File Size:** `296,917,845` bytes
- **SHA-256:** `7a51e68e6020b3a38133502ee124dec3096beb1596e575f1dfa903aca06adff3`
- **Scope & Grain:** Assembly-backed isolates (`asm_acc IS NOT NULL`), all taxonomic groups included (`taxonomic_filter: null`), including non-bacterial groups (`Candidozyma auris`: `1,552`) flagged/excluded downstream.

## 2. AST Observations Snapshot (`ncbi_ast_20261231`)
- **Local File (gitignored):** `data/raw/ncbi/ncbi_ast_20261231.parquet`
- **BigQuery Job ID:** `064b140b-59b1-49d0-a6d6-bf572eb0d56f`
- **Row Count:** `515,452` (`9` columns)
- **File Size:** `1,814,708` bytes
- **SHA-256:** `ea073110a0472a8e2a19fe2ff8e4dc23ccc4f7d789c40859a0ad92bccb75222f`
- **Scope & Grain:** One row per unnested `AST_phenotypes` observation across all taxonomic groups (`taxonomic_filter: null`); unmatched AST records without assembly linkage are preserved without force-matching.
