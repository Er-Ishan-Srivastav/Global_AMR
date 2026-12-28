
from pathlib import Path

import pyarrow.parquet as pq

FILE = Path("data/raw/ncbi/ncbi_isolates_phase0_50k.parquet")

pf = pq.ParquetFile(FILE)
table = pf.read()

print("\n=== PARQUET SCHEMA ===")
print(table.schema)

print("\n=== AMR_GENOTYPES ARROW TYPE ===")
field = table.schema.field("AMR_genotypes")
print(field)

print("\n=== RAW ARROW VALUES ===")
column = table.column("AMR_genotypes")
for i in range(min(10, len(column))):
    print(f"Row {i}: {column[i].as_py()!r}")

df = table.to_pandas()

print("\n=== PANDAS VALUE TYPES ===")
for i, value in enumerate(df["AMR_genotypes"].head(10)):
    print(i, type(value).__name__, repr(value)[:1000])

print("\n=== NUMBER_AMR_GENES DISTRIBUTION ===")
print(df["number_amr_genes"].describe())
print(df["number_amr_genes"].value_counts(dropna=False).head(20))

print("\n=== SAMPLE ISOLATE RECORDS ===")
columns = [
    "taxgroup_name",
    "asm_acc",
    "number_amr_genes",
    "AMR_genotypes",
]
print(df[columns].head(5).to_string(index=False))
