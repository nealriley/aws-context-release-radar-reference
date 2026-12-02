import json
from datetime import date
from pathlib import Path

from jsonschema import Draft202012Validator, FormatChecker

REGISTRY_DIR = Path(__file__).resolve().parents[1] / "registry"


def test_registry():
    schema = json.loads((REGISTRY_DIR / "schema.json").read_text())
    corpus = json.loads((REGISTRY_DIR / "corpus.json").read_text())
    Draft202012Validator.check_schema(schema)
    Draft202012Validator(schema, format_checker=FormatChecker()).validate(corpus)

    services = corpus["services"]
    sources = corpus["sources"]
    announcements = corpus["announcements"]
    window = corpus["announcement_window"]
    assert window["start"] <= corpus["snapshot_date"] <= window["end"]
    assert len({source["url"] for source in sources.values()}) == len(sources)

    for identifier, source in sources.items():
        assert set(source["services"]) <= services.keys(), identifier
        if parent := source.get("discovered_via"):
            assert parent != identifier and parent in sources

    for identifier, service in services.items():
        if pricing_source := service.get("pricing_source"):
            source = sources[pricing_source]
            assert source["type"] == "price_list_offer"
            assert identifier in source["services"]

    announcement_sources = set()
    for identifier, announcement in announcements.items():
        source_id = announcement["announcement_source"]
        assert source_id not in announcement_sources, identifier
        announcement_sources.add(source_id)
        source = sources[source_id]
        assert source["type"] == "whats_new_post"
        assert announcement["services"] == source["services"]
        published = date.fromisoformat(source["published_at"][:10])
        assert date.fromisoformat(window["start"]) <= published
        assert published <= date.fromisoformat(corpus["snapshot_date"])
        for doc_id in announcement["docs"]:
            assert sources[doc_id]["type"] == "documentation"
            assert set(announcement["services"]) & set(sources[doc_id]["services"])

    for disagreement in corpus["source_disagreements"].values():
        announcement = announcements[disagreement["announcement"]]
        assert disagreement["service"] in announcement["services"]
        evidence_sources = {entry["source"] for entry in disagreement["evidence"]}
        assert len(evidence_sources) >= 2
        assert evidence_sources <= sources.keys()

    assert {record["release_status"] for record in announcements.values()} >= {
        "ga",
        "preview",
    }
    assert {record["pricing_signal"] for record in announcements.values()} >= {
        "explicit_charges",
        "explicit_no_additional_charge",
    }
    examples = {
        region
        for record in announcements.values()
        for region in record["region_examples"]
    }
    assert any(region.startswith("eu-") for region in examples)
    assert any(region.startswith("us-") for region in examples)

    roundup = corpus["roundup_watch"]
    if source_id := roundup.get("source"):
        assert sources[source_id]["type"] == "news_blog_post"
        assert sources[source_id]["url"] == roundup["url"]
