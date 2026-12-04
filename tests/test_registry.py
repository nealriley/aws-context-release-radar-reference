import csv
import json
import re
from datetime import date
from pathlib import Path

from jsonschema import Draft202012Validator, FormatChecker

REGISTRY_DIR = Path(__file__).resolve().parents[1] / "registry"


def test_window_dispositions_and_pilot_sources():
    corpus = json.loads((REGISTRY_DIR / "corpus.json").read_text())
    known = {
        corpus["sources"][a["announcement_source"]]["url"].rstrip("/"): key
        for key, a in corpus["announcements"].items()
    }
    with (REGISTRY_DIR / "release-window.csv").open(newline="") as stream:
        rows = list(csv.DictReader(stream))
    urls = {r["announcement_url"].rstrip("/") for r in rows}
    assert len(urls) == len(rows)
    assert known.keys() <= urls
    for row in rows:
        key = known.get(row["announcement_url"].rstrip("/"), "")
        assert row["registry_id"] == key
        assert row["disposition"] == ("registered" if key else "needs_event_review")
        assert (
            corpus["announcement_window"]["start"]
            <= row["published_at"][:10]
            <= corpus["announcement_window"]["end"]
        )
    pilot = json.loads((REGISTRY_DIR / "evidence-pilot.json").read_text())
    for packet in pilot["packets"]:
        announcement = corpus["announcements"][packet["announcement"]]
        assert packet["technical_source"] in announcement["docs"]
        assert re.fullmatch("[0-9a-f]{64}", packet["technical_source_bytes_sha256"])
        assert packet["claim_source"] in {"announcement_source", "technical_source"}


def test_submitted_release_reconciliation():
    def read_csv(name):
        with (REGISTRY_DIR / name).open(newline="") as stream:
            return list(csv.DictReader(stream))

    inventory = {row["announcement_url"]: row for row in read_csv("release-window.csv")}
    submissions = read_csv("submitted-release-links.csv")
    assert len({row["url"] for row in submissions}) == len(submissions)
    matched = set()
    for row in submissions:
        if row["directory_match"] == "matched":
            assert row["registry_id"] == inventory[row["url"]]["registry_id"]
            assert row["event_mention_in_directory_body"] in {"true", "false"}
            matched.add(row["url"])
        else:
            assert row["directory_match"] == "redirect_mismatch"
            assert row["url"] not in inventory and not row["registry_id"]
    leads = read_csv("submitted-source-leads.csv")
    assert len({(r["announcement_url"], r["linked_url"]) for r in leads}) == len(leads)
    for lead in leads:
        assert lead["announcement_url"] in matched
        assert lead["source_role_candidate"] in {"technical_docs", "blog", "pricing"}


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
