
from pathlib import Path

import pyarrow.parquet as pq
from google.cloud import bigquery

PROJECT_ID = "sixth-embassy-425013-t4"
TABLE_ID = (
    "sixth-embassy-425013-t4."
    "global_amr_phase0.ncbi_isolates_50k"
)

OUTPUT_DIR = Path("data/raw/ncbi")
OUTPUT_FILE = OUTPUT_DIR / "ncbi_isolates_phase0_50k.parquet"

def main():
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    client = bigquery.Client(project=PROJECT_ID)

    table = client.get_table(TABLE_ID)
    print(f"Source table: {TABLE_ID}")
    print(f"BigQuery row count: {table.num_rows:,}")

    if table.num_rows != 50_000:
        raise RuntimeError(
            f"Expected 50,000 rows, found {table.num_rows:,}"
        )

    print("Downloading complete table...")
    rows = client.list_rows(table)

    arrow_table = rows.to_arrow(
        create_bqstorage_client=False
    )

    print(f"Downloaded: {arrow_table.num_rows:,} rows")

    if arrow_table.num_rows != 50_000:
        raise RuntimeError("Downloaded row count mismatch")

    pq.write_table(
        arrow_table,
        OUTPUT_FILE,
        compression="snappy"
    )

    # Verify the written Parquet file.
    parquet_file = pq.ParquetFile(OUTPUT_FILE)
    downloaded_rows = parquet_file.metadata.num_rows

    if downloaded_rows != 50_000:
        raise RuntimeError("Parquet verification failed")

    print("\nDOWNLOAD SUCCESSFUL")
    print(f"Records: {downloaded_rows:,}")
    print(f"Columns: {len(arrow_table.column_names)}")
    print(f"File: {OUTPUT_FILE.resolve()}")
    print(
        f"Size: {OUTPUT_FILE.stat().st_size / (1024**2):.2f} MB"
    )

if __name__ == "__main__":
    main()
