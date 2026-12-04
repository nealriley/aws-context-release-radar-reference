import csv
import json
from pathlib import Path

from engine.vocabulary import lookup, reference, search_records


def test_paged_vocabulary_search_reaches_every_matching_source():
    rows = [
        {
            "source_url": url,
            "topics": ["aurora"],
            "mentions": {},
            "service_hubs": {},
            "references": [],
        }
        for url in ("https://example.org/b", "https://example.org/a")
    ]
    first, total = search_records("aurora", rows, {}, 1)
    second, _ = search_records("aurora", rows, {}, 1, 1)
    assert total == 2
    assert first[0]["source_url"].endswith("/a")
    assert second[0]["source_url"].endswith("/b")
    assert search_records("aurora", rows, {}, 1, 2) == ([], 2)


def test_route_by_document_type_and_preserve_locator():
    base = "https://docs.aws.amazon.com/demo/latest/APIReference/start.html"
    assert reference(base, "API_CreateExample.html?tracking=1#Request") == (
        "api_reference",
        "https://docs.aws.amazon.com/demo/latest/APIReference/API_CreateExample.html#Request",
    )
    assert reference(base, "#Request") is None
    assert reference(base, "https://console.aws.amazon.com/demo") is None
    assert reference(base, "https://duckdb.org/")[0] == "project_reference"
    assert reference(base, "https://aws.amazon.com/athena/pricing/")[0] == "pricing"


def test_vocabulary_covers_inventory_and_all_registered_documents():
    from ingest.sources import DOCUMENT_TYPES

    root = Path("registry")
    rows = [
        json.loads(line)
        for line in (root / "vocabulary.jsonl").read_text().splitlines()
    ]
    with (root / "release-window.csv").open() as stream:
        inventory = {row["announcement_url"] for row in csv.DictReader(stream)}
    assert inventory == {
        row["source_url"] for row in rows if row["source_type"] == "whats_new_post"
    }
    sources = json.loads((root / "corpus.json").read_text())["sources"]
    assert {k for k, v in sources.items() if v["type"] in DOCUMENT_TYPES} == {
        row["registry_source"] for row in rows if "registry_source" in row
    }
    assert len({row["source_url"] for row in rows}) == len(rows)


def test_feature_query_distinguishes_guide_from_service_landing():
    result = next(
        row
        for row in lookup("Aurora PostgreSQL S3 Tables", 20)
        if "/aurora-postgresql-s3-tables-preview/" in row["source_url"]
    )
    assert any(
        ref["role"] == "technical_guide" and "s3tables-integration" in ref["url"]
        for ref in result["references"]
    )
    assert (
        "https://aws.amazon.com/s3/features/tables/"
        in result["mentions"]["amazon s3 tables"]
    )
    assert any(
        check["linked_page"] == "https://aws.amazon.com/s3/features/tables/"
        for check in result["landing_checks"]
    )
