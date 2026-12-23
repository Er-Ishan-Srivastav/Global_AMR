# Five-minute demo script — updated architecture

1. **0:00–0:40 — P1:** Explain the decoupled architecture: local lakehouse for heavy processing, cloud serving for read-only access, separate branch/CI and deployment boundaries.
2. **0:40–1:20 — P2:** Explain WHO GLASS-AMR/AMC clinical aggregates, source snapshot manifests, tested-isolate denominator and coverage limitations.
3. **1:20–2:00 — P3:** Explain NCBI isolates + MicroBIGG-E gene findings, CARD/ARO reference mappings, assembled-isolate eligibility and genotype/phenotype distinction.
4. **2:00–2:50 — P4:** Show Bronze immutable snapshots, Silver canonicalization/DQ/quarantine and separate Gold marts. Do not claim real Spark/Iceberg execution unless the pilot has passed.
5. **2:50–3:35 — P5:** Explain Median/MAD + CUSUM and optional Isolation Forest/XGBoost/SHAP. Show an anomaly as a review signal, never an outbreak prediction.
6. **3:35–4:25 — P6:** Show React + ECharts explorer, FastAPI endpoints, source-specific filters and denominator labels.
7. **4:25–5:00 — All:** Demonstrate Ask Global AMR in mock mode, disclose that live RAG/LLM is future work, then summarize provenance, source-grain separation and no-PHI safeguards.

Use synthetic values only when explicitly labelled as synthetic fixtures. Do not imply that mock results are real surveillance findings.
