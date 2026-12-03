import json

import pytest

from facts.announcements import statements
from ingest.sources import Document
from ingest.storage import encode_document


def test_announcement_provenance_and_scope():
    source = {
        "url": "https://example.org",
        "upstream_version": "2026-01-01T00:00:00Z",
        "type": "whats_new_post",
        "services": ["demo"],
    }
    announcement = {
        "services": ["demo"],
        "release_status": "mixed",
        "region_examples": ["example-1"],
    }
    document = Document(
        "Example",
        "2026-01-01",
        retrieved_at=123,
        source_version="2026-01-01T00:00:00+0000",
    )
    _, digest, sidecar = encode_document(source, document, "mixed")
    rows = list(statements("demo", announcement, source, json.loads(sidecar)))
    assert [(r["kind"], r["value"]) for r in rows] == [
        ("release_status", "mixed"),
        ("region_example", "example-1"),
    ]
    assert all(r["content_sha256"] == digest for r in rows)
    source["upstream_version"] = "2026-01-02T00:00:00Z"
    with pytest.raises(ValueError, match="versions differ"):
        list(statements("demo", announcement, source, json.loads(sidecar)))
