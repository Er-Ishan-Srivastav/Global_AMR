# Global AMR Data Hub — Frozen Architecture Diagram

The diagram is the target architecture, not a representation of currently completed services. The authoritative specification is docs/PHASE0_ARCHITECTURE_FREEZE.md.

~~~mermaid
flowchart LR
  subgraph SOURCES["Wave 1 sources"]
    GLASS["WHO GLASS-AMR / AMC"]
    NCBI["NCBI Isolates + MicroBIGG-E"]
    CARD["CARD / ARO reference"]
  end

  subgraph LOCAL["Zone A — Local workstation Lakehouse"]
    ADAPTER["P2 / P3 source adapters"]
    BRONZE["Bronze: immutable snapshots"]
    SILVER["Silver: canonical typed records"]
    QUAR["Quarantine: invalid / unmapped"]
    GOLD["Gold: separate-grain marts"]
    DQ["Great Expectations DQ gates"]
    SPARK["PySpark 3.5.7"]
    MINIO["MinIO S3"]
    ICEBERG["Iceberg REST Catalog"]
    DBT["dbt-duckdb"]
    STATS["Wilson CI + confidence tiers"]
    ANOM["Median/MAD + CUSUM + evaluated anomaly ML"]
    GLASS --> ADAPTER
    NCBI --> ADAPTER
    CARD --> ADAPTER
    ADAPTER --> BRONZE --> SILVER
    SILVER --> QUAR
    SILVER --> GOLD
    DQ -. gates .-> SILVER
    DQ -. gates .-> GOLD
    SPARK --- BRONZE
    SPARK --- SILVER
    MINIO --- ICEBERG
    ICEBERG --- BRONZE
    ICEBERG --- SILVER
    DBT --> GOLD
    GOLD --> STATS
    GOLD --> ANOM
  end

  subgraph PUBLISH["Controlled publish bridge"]
    RELEASE["Release validation + manifest"]
    R2["Cloudflare R2: approved Gold only"]
    GOLD --> RELEASE --> R2
  end

  subgraph CLOUD["Zone B — Online read-only serving"]
    DUCK["DuckDB 2.0 LTS read-only"]
    API["FastAPI + OpenAPI + slowapi"]
    WEB["React 19 + ECharts + TanStack"]
    ASSIST["Pydantic AI v2 assistant — Wave 2"]
    R2 --> DUCK --> API
    API --> WEB
    API --> ASSIST
  end

  subgraph OPTIONAL["Conditional later waves"]
    ARMD["ARMD hospital benchmark — Wave 2 optional"]
    KAFKA["Kafka 4.4 KRaft — Wave 3"]
    AIRFLOW["Airflow 3.4 — Wave 3"]
    NCDC["NCDC / MAHASAR PDFs — Wave 3"]
  end
~~~

## Measurement boundaries

- WHO clinical AMR prevalence uses resistant isolates / tested isolates.
- NCBI genomic gene-hit frequency uses isolates with the finding / eligible assembled isolates, including eligible zero-hit isolates.
- Optional ARMD hospital rates retain their own site/ward/period denominator.
- AMC is a consumption indicator with its own units and population denominator; it is not an AMR prevalence rate.
- Gene-sharing and same-contig co-occurrence are descriptive, non-causal signals.
- Historical anomaly review is not future resistance forecasting or outbreak prediction.

## Deployment boundary

Raw and intermediate source data remain in the local governed Lakehouse. Only release-approved Gold artifacts, manifests and DQ scorecards are published to R2. R2 and the public API must never expose raw data, PHI, credentials or arbitrary SQL.