from scripts.download_bvbrc_genome_amr import build_query, parse_records


def test_build_query_uses_unique_key_sort_and_bounded_page():
    query = build_query(fields=("id", "genome_id", "antibiotic"), limit=5000, start=10000)
    assert "sort(+id)" in query
    assert "limit(5000,10000)" in query
    assert "select(id,genome_id,antibiotic)" in query


def test_build_query_rejects_unsafe_fields_and_limits():
    import pytest

    with pytest.raises(ValueError):
        build_query(fields=("id", "bad field"), limit=10, start=0)
    with pytest.raises(ValueError):
        build_query(fields=("id",), limit=25001, start=0)


def test_parse_records_accepts_array_and_solr_envelope():
    rows = [{"id": "a"}, {"id": "b"}]
    assert parse_records(rows) == rows
    assert parse_records({"response": {"docs": rows}}) == rows
    assert parse_records({"items": rows}) == rows


def test_parse_records_rejects_unexpected_shapes():
    import pytest

    with pytest.raises(ValueError):
        parse_records({"message": "bad response"})
    with pytest.raises(ValueError):
        parse_records([{"id": "a"}, "not-a-record"])
