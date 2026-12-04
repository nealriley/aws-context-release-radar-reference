import json
from io import BytesIO
from urllib.parse import parse_qs, urlsplit

import pytest
from botocore.exceptions import ClientError

from ingest.__main__ import ingest
from ingest.sources import Document, Fetcher
from ingest.storage import S3Archive, encode_document

ORIGIN = "https://example.invalid"
PUBLISHED = "2026-12-01T00:00:00Z"
WINDOW = {"start": "2026-11-17", "end": "2026-12-04"}


def source(path, kind, method, **extra):
    return {
        "url": ORIGIN + path,
        "type": kind,
        "fetch_method": method,
        "services": ["example"],
        **extra,
    }


def test_registry_fetches_only_selected_documents():
    directory = source("/directory?size=200&page=0", "whats_new_directory", "json")
    post = source(
        "/announcement",
        "whats_new_post",
        "whats_new_json_item",
        discovered_via="directory",
        upstream_id="wanted",
    )
    doc = source("/guide.md", "documentation", "markdown")
    pricing = source("/pricing", "price_list_offer", "json")
    registry = {
        "sources": {
            "directory": directory,
            "post": post,
            "doc": doc,
            "pricing": pricing,
        },
        "announcements": {
            "launch": {"announcement_source": "post", "release_status": "ga"}
        },
        "announcement_window": WINDOW,
    }

    def fetch(url):
        path = urlsplit(url).path
        if path == "/guide.md":
            return "\ufeff# Synthetic guide\r\n", {"ETag": '"guide-version"'}
        assert path == "/directory"
        page = parse_qs(urlsplit(url).query)["page"][0]
        return json.dumps(
            {
                "items": [
                    {
                        "item": {
                            "id": "wanted" if page == "1" else "outside-selection",
                            "dateUpdated": PUBLISHED,
                            "additionalFields": {
                                "headlineUrl": "/announcement",
                                "postBody": '<p>See the <a href="/guide.md">guide</a>.</p>',
                                "postDateTime": PUBLISHED,
                            },
                        }
                    }
                ]
            }
        ), {}

    class Capture:
        def __init__(self):
            self.documents = {}

        def write(self, identifier, body, digest, metadata):
            self.documents[identifier] = (
                body,
                json.loads(metadata)["metadataAttributes"],
            )
            return True

    archive = Capture()
    assert ingest(registry, Fetcher(fetch), archive) == {"written": 2}
    body, metadata = archive.documents["post"]
    assert body == b"See the [guide](https://example.invalid/guide.md).\n"
    assert metadata["published_at"]["value"]["numberValue"] == 1796083200
    assert metadata["release_status"]["value"]["stringValue"] == "ga"
    assert metadata["source_version"]["value"]["stringValue"] == PUBLISHED
    body, metadata = archive.documents["doc"]
    assert body == b"# Synthetic guide\n"
    assert "published_at" not in metadata
    assert metadata["source_version"]["value"]["stringValue"] == '"guide-version"'


def test_rss_and_briefing_use_their_source_metadata():
    article = source("/article", "news_blog_post", "html", discovered_via="blog-feed")
    notes = source("/notes", "docs_release_notes", "rss")
    briefing = source("/briefing", "event_briefing", "html_json_ld")
    feed = """<rss xmlns:content="http://purl.org/rss/1.0/modules/content/"><channel>
    <item><link>https://example.invalid/article</link><title>Synthetic article</title>
    <pubDate>Tue, 01 Dec 2026 00:00:00 GMT</pubDate>
    <description>A synthetic summary</description>
    <content:encoded><![CDATA[<p>Synthetic article text</p>]]></content:encoded></item>
    <item><title>Older note</title><pubDate>Tue, 03 Nov 2026 00:00:00 GMT</pubDate></item>
    </channel></rss>"""
    briefing_html = f"""<script type="application/ld+json">
    {{"datePublished":"{PUBLISHED}","dateModified":"{PUBLISHED}"}}
    </script><nav>Outside the article</nav>
    <article class="ArticlePage-mainContent"><h1>Synthetic briefing</h1></article>"""
    html = """<article class="blog-post"><h1 class="blog-post-title">Synthetic article</h1>
    <div class="blog-post-content"><p>Synthetic fallback text</p></div></article>"""
    pages = {"/notes": feed, "/briefing": briefing_html, "/article": html}
    fetcher = Fetcher(lambda url: (pages[urlsplit(url).path], {}))
    entries, _ = fetcher.feed(notes)
    from_feed = fetcher.document(
        article, feeds={"blog-feed": {article["url"]: entries[0]}}
    )
    assert "Synthetic article text" in from_feed.markdown
    assert "Synthetic fallback text" in fetcher.document(article).markdown
    release_notes = fetcher.document(notes, window=WINDOW)
    assert "A synthetic summary" in release_notes.markdown
    assert "Older note" not in release_notes.markdown
    document = fetcher.document(briefing)
    assert document.markdown == "# Synthetic briefing\n"
    assert document.source_version == PUBLISHED
    assert document.published_at == PUBLISHED


class MemoryS3:
    def __init__(self):
        self.objects = {}
        self.writes = []
        self.interrupt_at = None

    def head_object(self, *, Bucket, Key):
        if Key not in self.objects:
            raise ClientError({"Error": {"Code": "404"}}, "HeadObject")
        return {"Metadata": self.objects[Key][1]}

    def get_object(self, *, Bucket, Key):
        return {"Body": BytesIO(self.objects[Key][0])}

    def put_object(self, *, Bucket, Key, Body, ContentType, Metadata, IfNoneMatch=None):
        if Key == self.interrupt_at:
            raise RuntimeError("Simulated interruption")
        if IfNoneMatch == "*" and Key in self.objects:
            raise ClientError({"Error": {"Code": "PreconditionFailed"}}, "PutObject")
        self.objects[Key] = Body, Metadata
        self.writes.append(Key)


@pytest.mark.parametrize("size", [0, 11, 21])
def test_current_service_lists_migrate_without_changing_history(size):
    store = MemoryS3()
    archive = S3Archive(store, "example")
    services = [f"service-{i}" for i in range(size)]
    item = source("/briefing", "event_briefing", "html_json_ld", services=services)
    doc = Document("# Briefing\n", None, 100, None)
    body, digest, original = encode_document(item, doc)
    key = "current/briefing.md.metadata.json"
    assert archive.write("briefing", body, digest, original)
    projected = store.objects[key][0]
    attributes = json.loads(projected)["metadataAttributes"]
    chunks = [
        v["value"]["stringListValue"]
        for k, v in attributes.items()
        if k.startswith("services")
    ]
    assert all(1 <= len(chunk) <= 10 for chunk in chunks)
    assert [s for chunk in chunks for s in chunk] == services
    store.objects[key] = original, store.objects[key][1]
    store.writes.clear()
    assert archive.write("briefing", body, digest, original)
    assert not archive.write("briefing", body, digest, original)
    assert store.writes == [key]
    assert store.objects[key][0] == projected
    assert store.objects[f"versions/briefing/{digest}.md.metadata.json"][0] == original


def test_s3_archive_is_idempotent_and_repairs_interrupted_publication():
    store = MemoryS3()
    archive = S3Archive(store, "example")
    guide = source("/guide.md", "documentation", "markdown")
    current = "current/guide.md"
    current_sidecar = current + ".metadata.json"
    first = encode_document(guide, Document("# First\n", None, 100, None))
    second = encode_document(
        guide, Document("# Second\n", None, 200, "upstream-version")
    )
    assert archive.write("guide", *first)
    writes = store.writes.copy()
    assert not archive.write("guide", *first)
    assert store.writes == writes

    store.interrupt_at = current
    with pytest.raises(RuntimeError, match="Simulated interruption"):
        archive.write("guide", *second)
    store.interrupt_at = None
    later_metadata = encode_document(guide, Document("# Second\n", None, 300, None))
    assert archive.write("guide", *later_metadata)
    assert store.objects[current][0] == second[0]
    assert store.objects[current_sidecar][0] == second[2]
    for body, digest, metadata in (first, second):
        key = f"versions/guide/{digest}.md"
        assert store.objects[key][0] == body
        assert store.objects[key + ".metadata.json"][0] == metadata
