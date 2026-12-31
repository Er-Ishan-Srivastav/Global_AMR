# Five-Minute Live Demo Script — Global AMR Data Hub (`demo`)

Launch both services locally:
- **Windows:** `.\scripts\start_demo.ps1 -DataMode real`
- **Linux / WSL2 / macOS:** `DATA_MODE=real ./scripts/start_demo.sh`

Open **Dashboard:** `http://localhost:5173` · **OpenAPI:** `http://127.0.0.1:8000/docs`

---

1. **0:00–0:40 — Executive Overview & Trust Banner**  
   Show `DATA_MODE=real`, **DQ `75/75` PASS**, `25` SHA-256 verified active snapshots, and explain the two-zone architecture: local medallion Lakehouse → fail-closed release bridge (`scripts/publish_gold.py`) → read-only DuckDB + FastAPI (`32` routes, zero arbitrary SQL).

2. **0:40–1:40 — Multi-Source Benchmarks (Strict Separate Grains)**  
   Walk through the distinct tabs without mixing denominators:
   - **ECDC EARS-Net (`23.8K`):** All 8 invasive EU/EEA pathogens (2000–2025) with Wilson 95% CIs.
   - **India ICMR S% (`1.3K`):** Highlight **`% Susceptible (S%)`** across 2017–2025 (`0.095 pp` max diff, `59` suppressed `<30` cells) — explain why `100 - S%` is *not* silently flipped to `% Resistant`.
   - **MicroBIGG-E Contigs (`8.5K`):** Show classic operons (*strA-strB-sul2*, *blaI-blaR1-blaZ*, *mecA-mecR1*) — emphasize **descriptive, non-causal** wording.
   - **GLASS-AMR Counts (`3.9K`):** Expanded 9-CSV portal export (*Acinetobacter*, *E. coli*, *K. pneumoniae*, *S. aureus*); disclose honestly that it remains a partial export (*P. aeruginosa* absent from portal).
   - **GLASS-AMU AWaRe (`2.4K`) & WHO GHO AMC (`3.6K`):** Separate consumption domain (DDD).
   - **BV-BRC FTPS (`1.2M`):** Strict parse (`duckdb_strict`, `0` quarantined); `530,901` null-phenotype MIC-only rows preserved.
   - **CARD/ARO (`6.5K`):** Composite PK `(ARO Accession, Model ID)`; reference ontology only; restricted McMaster licence terms.

3. **1:40–2:40 — AMR Trend Explorer, Pathogens & Geographic Analysis**  
   Filter NCBI AST observations (`515,577` rows) separately from national clinical surveillance; show `34,440` unmatched no-assembly AST rows retained explicitly and ISO-3 mappings (`EL→GRC`, `UK→GBR`, `LI→LIE`).

4. **2:40–3:30 — Genomic Evidence & DQ/Reliability**  
   Show **zero-hit eligible assembled isolates (`83,476`) preserved in the denominator** across `2,324,918` NCBI isolates. Show `median_mad_v1` historical review flags as investigation priorities — **never forecasts or outbreak predictions**.

5. **3:30–4:15 — Provenance, Exports & Fail-Closed Release**  
   Open **Provenance & Exports**: show checksums, licence caveats, and download a formula-safe provenance-stamped CSV (`/v1/export/{table_name}`). Explain how `publish_gold.py` blocks missing/stale/mismatched scorecards, missing required manifests, duplicate checks, and `--allow-synthetic` bypasses.

6. **4:15–5:00 — Grounded Local Evidence Assistant (`grounded_local_v1`)**  
   Open **Ask Assistant** and try:
   - `"Show top MicroBIGG-E contig co-occurrence pairs"` → live DuckDB query + citations.
   - `"ICMR India 2025 susceptibility"` → live `% Susceptible` rows + caveats.
   - `"Which antibiotic should I prescribe to treat this patient?"` → immediate refusal (`requires_human_review=true`).
   Disclose transparently: **deterministic local Gold + docs retrieval (no paid LLM API invoked).**
