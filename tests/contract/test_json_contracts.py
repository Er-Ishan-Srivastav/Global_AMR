import csv
from pathlib import Path

from amr_platform.contract_validation import CONTRACT_SPECS, validate_all_contract_fixtures
from scripts.generate_mock_data import CLASSES, COUNTRIES, ORGANISMS


def test_all_contract_groups_and_sample_csvs_validate():
    checks = validate_all_contract_fixtures(Path(__file__).resolve().parents[2])
    assert len(checks) == 14


def test_every_required_schema_is_exercised():
    required = {
        "who_glass.schema.json",
        "ncbi_isolates.schema.json",
        "ncbi_amr_findings.schema.json",
        "gold_tables.schema.json",
        "gold_anomaly_signals.schema.json",
        "gold_forecast.schema.json",
        "optional_wastewater_association.schema.json",
        "gold_gene_sharing.schema.json",
        "gold_contig_cooccurrence.schema.json",
    }
    assert {schema for schema, _, _ in CONTRACT_SPECS} == required


def test_source_manifest_has_required_provenance_columns():
    manifest = Path(__file__).resolve().parents[2] / "docs" / "source_manifest.csv"
    header = manifest.read_text(encoding="utf-8").splitlines()[0].split(",")
    assert {
        "source_id",
        "source_url",
        "release_version",
        "retrieval_date",
        "licence",
        "sha256",
    }.issubset(header)


def test_pilot_dimension_tables_share_expected_keys():
    root = Path(__file__).resolve().parents[2]
    assert (root / "config" / "dim_country_iso3.csv").is_file()
    assert (root / "config" / "dim_organism_taxonomy.csv").is_file()
    assert (root / "config" / "dim_antibiotic_class.csv").is_file()


def test_canonical_dimensions_match_mock_generator_keys():
    root = Path(__file__).resolve().parents[2]

    def rows(filename: str):
        with (root / "config" / filename).open(encoding="utf-8", newline="") as handle:
            return list(csv.DictReader(handle))

    countries = {row["country_iso3"]: row["country_name"] for row in rows("dim_country_iso3.csv")}
    organisms = {
        row["organism_id"]: row["organism_name"]
        for row in rows("dim_organism_taxonomy.csv")
    }
    classes = {
        row["antibiotic_class_id"]: row["antibiotic_class_name"]
        for row in rows("dim_antibiotic_class.csv")
    }

    assert countries == dict(COUNTRIES)
    assert organisms == dict(ORGANISMS)
    assert classes == dict(CLASSES)
