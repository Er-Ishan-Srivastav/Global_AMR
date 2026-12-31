# Extraction Note: `ecdc_earsnet_20261231`

- **Source:** ECDC Surveillance Atlas of Infectious Diseases (`https://atlas.ecdc.europa.eu/public/index.aspx`)
- **Retrieved:** `2026-12-31` (public bulk CSV export, no login/CAPTCHA)
- **Licence:** ECDC Open Data / Copyright Notice (EU/EEA Surveillance Atlas)
- **Local Raw Artifact (gitignored):** `data/raw/earsnet/ecdc_earsnet_20261231.csv`
- **File Size / Rows:** `13,858,455` bytes (`94,867` data rows)
- **SHA-256:** `faf19e1999147e901a71b40b45f0880d888156dd400d169d765f7cec624763de`

## Coverage Verified

- **Years:** `2000–2025`
- **Countries:** `31` EU/EEA reporting countries (incl. `EL`→`GRC` Greece and historical `UK`→`GBR`)
- **All 8 EARS-Net invasive pathogens:** *Acinetobacter spp.*, *Enterococcus faecalis*, *Enterococcus faecium*, *Escherichia coli*, *Klebsiella pneumoniae*, *Pseudomonas aeruginosa*, *Staphylococcus aureus*, *Streptococcus pneumoniae*
- **Indicators:** `Total tested isolates`, `R - resistant isolates`, `I - 'susceptible, increased exposure' isolates`, `S - susceptible isolates`, `R - resistant isolates, percentage`, `Completeness age`, `Completeness gender`, `Penicillin non-wild-type isolates, percentage`
- **Processed Gold table:** `data/gold/gold_benchmark_earsnet.parquet` (separate grain from NCBI AST & WHO GLASS)
