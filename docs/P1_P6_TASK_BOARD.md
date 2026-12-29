# P1–P6 Workstream Planning Board

This board defines ownership and acceptance planning. Tasks are not marked complete merely because a scaffold or mock exists.

| Named owner | Day-0 / pre-build responsibility | Wave 1 implementation responsibility | Required hand-off | Reviewer |
|---|---|---|---|---|
| P1 | Freeze runtime, Compose topology, API/publication boundaries, CI and repository governance | SeaweedFS/Iceberg platform, fail-closed Hugging Face publisher, read-only FastAPI, release management | Environment contract, release layout, OpenAPI and deployment runbook | P6 |
| P2 | Confirm WHO GLASS-AMR/AMC release, licence, formats, dimensions and source access; scope optional ARMD/NCDC | GLASS acquisition, provenance, mapping and canonical clinical/AMC outputs | Source manifest, source profile, Silver contract and reconciliation | P3 |
| P3 | Confirm NCBI Pathogen Detection/BigQuery access, query feasibility, assembly eligibility and CARD/ARO release | Isolates + MicroBIGG-E extraction, CARD/ARO mappings and genomic canonical outputs | Query text, extraction manifest, isolate universe, finding contract and denominator proof | P2 |
| P4 | Freeze medallion table layout, schema evolution, quarantine envelope, DQ thresholds and Gold model inventory | Spark Bronze/Silver/quarantine, Iceberg writes, Great Expectations and dbt Gold marts | Table schemas, DQ scorecards, dbt docs/tests and release artifact list | P5 |
| P5 | Freeze numerator/denominator, interval and confidence-tier definitions; anomaly eligibility and evaluation plan | Wilson intervals, confidence labels, Median/MAD + CUSUM and evaluated ML anomaly extensions | Formula tests, methodology notes, evaluation report and model card | P4 |
| P6 | Freeze sitemap, page-to-endpoint mapping, interaction inventory, accessibility and export requirements | React/ECharts/TanStack hub; integrate API and validate provenance display | UI/API matrix, screenshots, QA report and demo runbook | P1 |

## Day-0 completion per member

Each member must provide:
- owned components and files;
- upstream inputs and source assumptions;
- output contract and grain;
- downstream consumers;
- acceptance tests/evidence;
- reviewer acknowledgement;
- known blockers and cuttable items.

## Integration pairs

- P2 ↔ P3: source identifiers, dimensions and terminology.
- P4 ↔ P5: analytical definitions, denominators and model input semantics.
- P1 ↔ P6: release-to-API-to-frontend boundary.

## Build-start rule

Named role mapping: P1 Ishan Srivastav; P2 Rutik Bhupal Dhere; P3 Siddhi Sandip Patil; P4 Kshitij Dhiraj Jaiswal; P5 Ankita Rajendra Hiwale; P6 Harshavardhan Tarachand Dhole. Review pairs remain P1↔P6, P2↔P3 and P4↔P5. Streaming is a conditional later-wave extension; P3's Wave 1 accountability is genomic/reference ingestion.\n\nNo implementation story starts until the architecture freeze, requirements traceability, source feasibility assignments, contract ownership and two-branch repository policy are approved.