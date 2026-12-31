# Extraction Note: ICMR AMRSN Annual Reports (2018–2025 — Complete 8-Year Archive)

- **Source:** Indian Council of Medical Research (ICMR) AMRSN Annual Reports (`https://www.icmr.gov.in/reports`)
- **Retrieved:** `2026-12-31`
- **Licence / Reuse:** Copyright Indian Council of Medical Research — All Rights Reserved (**citation only; keep raw PDFs local, do NOT commit or redistribute**).

## Downloaded Files (Local, Gitignored, `%PDF-` Verified)

| Source ID | Local Path | Bytes | Pages | SHA-256 |
|---|---|---:|---:|---|
| `icmr_amrsn_report_2025` | `data/raw/india_reports/icmr_amrsn_2025.pdf` | `4,024,995` | `247` | `12e5c6b4b6ebe08408dd5e053786e461a5210b21dc333a3b07f9496426b73d2c` |
| `icmr_amrsn_report_2024` | `data/raw/india_reports/icmr_amrsn_2024.pdf` | `6,967,921` | `206` | `9a078ba24e7dc052a1bf4b0f623ab5ea3e5bad8d4787c584d96008b55d24d852` |
| `icmr_amrsn_report_2023` | `data/raw/india_reports/icmr_amrsn_2023.pdf` | `13,008,773` | `244` | `09c5afde7a7d1401d275993f60e97ae4b5f12630ba29497331429fa09430dbdc` |
| `icmr_amrsn_report_2022` | `data/raw/india_reports/icmr_amrsn_2022.pdf` | `41,801,377` | `223` | `cf669d2a8193cdd28987f1e88b983c4474fbeb2ead08ca9352f831f39b272482` |
| `icmr_amrsn_report_2021` | `data/raw/india_reports/icmr_amrsn_2021.pdf` | `7,991,387` | `207` | `267eb96a8814b19fbc772d637adef18fc61e30c7862dcf73da1b194032014500` |
| `icmr_amrsn_report_2020` | `data/raw/india_reports/icmr_amrsn_2020.pdf` | `9,530,303` | `188` | `345a560cf8bcc361996f251a81adedc5ac0e95cb38d7c06857b3c8b1b203ed97` |
| `icmr_amrsn_report_2019` | `data/raw/india_reports/icmr_amrsn_2019.pdf` | `5,060,629` | `138` | `58d2c5fa3cde7a973db0004df45c0332abe256cf88b3da685c710bcf3009f4f5` |
| `icmr_amrsn_report_2018` | `data/raw/india_reports/icmr_amrsn_2018.pdf` | `12,811,516` | `98` | `9f3dbce7f54933d663cdc9d69161c3bfd25f0201b7b3ff798792ed1694b5bd8c` |

## Structured Extraction (`src/amr_platform/transforms/icmr_parser.py`)

- **Parsed:** **16 / 16** multi-year (2017–2025) susceptibility trend tables from `icmr_amrsn_2025.pdf` → **`1,287` unique rows** (`0` duplicates).
- **Metric direction preserved:** `metric_direction = "percent_susceptible"` (**% Susceptible, S%** — never silently inverted to % Resistant because `100 - S%` includes intermediate isolates).
- **Small-denominator suppression preserved:** `59` cells marked `*` or `<30` tested keep `low_denominator_suppressed = true` and `reported_susceptible_pct = NULL`.
- **Arithmetic accuracy:** `0` rows exceed `±1.0 pp`; maximum difference across all 1,287 rows is **`0.095 pp`**.
- **Outputs:** `data/silver/icmr_amrsn/icmr_2025_trends.parquet` and `data/gold/gold_india_icmr_summary.parquet` (served at `GET /v1/gold/india-icmr`).

## Remaining Follow-Up

- **NCDC NARS-Net PDFs:** Official `ncdc.mohfw.gov.in` reports portal returned HTTP 404 at retrieval time; keep as a documented external follow-up.
- **Additional ICMR years (2018–2021) & regional tables:** Listed on `https://www.icmr.gov.in/reports` if deeper regional stratification is needed.
