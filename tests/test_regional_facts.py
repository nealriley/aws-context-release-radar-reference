from facts.regional import statements


def test_regional_observations_are_positive_deduplicated_and_versioned():
    registry = {
        "services": {"demo": {"regional_table_name": "Demo"}, "absent": {}},
        "sources": {"regional-table": {"url": "https://example.org/catalog"}},
    }
    entry = {"attributes": {"aws:serviceName": "Demo", "aws:region": "example-1"}}
    catalog = {"prices": [entry, entry]}
    (first,) = statements(registry, catalog, {}, "first")
    (rerun,) = statements(registry, catalog, {}, "second")
    assert first["statement_id"] == rerun["statement_id"]
    assert rerun["observed_at"] == "second"
    assert (first["service"], first["region"], first["status"]) == (
        "demo",
        "example-1",
        "listed",
    )
    entry["attributes"]["aws:region"] = "example-2"
    (changed,) = statements(registry, catalog, {}, "third")
    assert first["statement_id"] != changed["statement_id"]
