import pytest

from mcp_server.public_search import search


def test_bounded_search_matches_across_fields_without_losing_citations():
    row = {
        "id": "example-feature",
        "services": ["demo"],
        "regions": ["eu-west-1"],
        "status": "ga",
        "citation": {"source_url": "https://example.org/"},
    }
    result = search([row] * 12, "GA eu-west-1 demo")
    assert result == {"matched": 12, "results": [row] * 10, "next_offset": 10}
    assert search([row] * 12, "", 10) == {
        "matched": 12,
        "results": [row] * 2,
        "next_offset": None,
    }
    assert search([row], "unknown")["matched"] == 0
    with pytest.raises(ValueError):
        search([row], "x" * 161)
