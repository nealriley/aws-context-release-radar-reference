import pytest

from facts.load import literal, merge_sql, project


def test_insert_only_merge_retains_first_observation_and_quotes_data():
    row = {
        "statement_id": "one",
        "content_sha256": "digest",
        "source_version": "v1",
        "source_url": "https://example.org/it's",
        "observed_at": "2026-12-01T03:00:00+03:00",
        "service": "demo",
        "region": "example-1",
        "status": "listed",
    }
    sql = merge_sql(
        "availability_statements", [row, {**row, "observed_at": "2026-12-02"}]
    )
    assert sql.count("'one'") == 1
    assert "WHEN NOT MATCHED THEN INSERT" in sql
    assert "WHEN MATCHED" not in sql
    assert "'https://example.org/it''s'" in sql
    assert "TIMESTAMP '2026-12-01 00:00:00.000'" in sql
    assert "2026-12-02" not in sql


def test_announcement_scope_and_exact_decimal():
    table, row = project(
        {"announcement": "a", "kind": "region_example", "value": "r", "services": ["s"]}
    )
    assert table == "availability_statements"
    assert row == {"announcement": "a", "region": "r", "status": "region_example"}
    assert (
        literal("0.0000000001", "decimal(38,18)")
        == "CAST('0.0000000001' AS decimal(38,18))"
    )
    with pytest.raises(ValueError):
        literal("1.0000000000000000001", "decimal(38,18)")
