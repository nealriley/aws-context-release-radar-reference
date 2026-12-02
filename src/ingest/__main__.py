"""Run the registry document ingestion pipeline."""

import argparse
import json
import re
import sys
from collections import Counter
from pathlib import Path
from xml.etree.ElementTree import ParseError

from boto3 import client
from botocore.exceptions import BotoCoreError, ClientError
from defusedxml.common import DefusedXmlException

from .sources import DOCUMENT_TYPES, Fetcher
from .storage import S3Archive, encode_document

SOURCE_ERRORS = (
    OSError,
    KeyError,
    TypeError,
    ValueError,
    ParseError,
    DefusedXmlException,
)


def ingest(registry, fetcher, archive):
    sources = registry["sources"]
    statuses = {
        announcement["announcement_source"]: announcement["release_status"]
        for announcement in registry["announcements"].values()
    }
    window = registry["announcement_window"]
    by_directory = {}
    for source in sources.values():
        if source["fetch_method"] == "whats_new_json_item":
            by_directory.setdefault(source["discovered_via"], []).append(
                source["upstream_id"]
            )

    counts = Counter()
    whats_new = {}
    for identifier, ids in by_directory.items():
        try:
            whats_new.update(
                fetcher.whats_new(sources[identifier], ids, window["start"])
            )
        except SOURCE_ERRORS as error:
            print(f"{identifier}: {error}", file=sys.stderr)

    feeds = {}
    for identifier, source in sources.items():
        if source["type"] == "news_blog_feed":
            try:
                entries, _ = fetcher.feed(source)
                feeds[identifier] = {
                    link.rstrip("/"): entry
                    for entry in entries
                    if (link := entry.findtext("link"))
                }
            except SOURCE_ERRORS as error:
                print(
                    f"{identifier}: {error}; using registered article URLs",
                    file=sys.stderr,
                )

    for identifier, source in sources.items():
        if source["type"] not in DOCUMENT_TYPES:
            continue
        try:
            if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", identifier):
                raise ValueError("Invalid registry source ID")
            document = fetcher.document(
                source, whats_new=whats_new, feeds=feeds, window=window
            )
            body, digest, metadata = encode_document(
                source, document, statuses.get(identifier)
            )
            if archive is None:
                counts["validated"] += 1
            elif archive.write(identifier, body, digest, metadata):
                counts["written"] += 1
            else:
                counts["unchanged"] += 1
        except (*SOURCE_ERRORS, BotoCoreError, ClientError) as error:
            counts["failed"] += 1
            print(f"{identifier}: {error}", file=sys.stderr)
    return counts


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--registry", type=Path, default=Path("registry/corpus.json"))
    destination = parser.add_mutually_exclusive_group(required=True)
    destination.add_argument("--bucket", help="Name of the deployed Storage bucket")
    destination.add_argument(
        "--dry-run", action="store_true", help="Fetch and validate without S3"
    )
    args = parser.parse_args()

    try:
        registry = json.loads(args.registry.read_text())
        archive = (
            None
            if args.dry_run
            else S3Archive(client("s3", region_name="us-east-1"), args.bucket)
        )
        counts = ingest(registry, Fetcher(), archive)
    except (*SOURCE_ERRORS, BotoCoreError, ClientError) as error:
        parser.exit(1, f"Ingestion failed: {error}\n")
    print(
        "  ".join(
            f"{name}={counts[name]}"
            for name in ("validated", "written", "unchanged", "failed")
        )
    )
    return int(bool(counts["failed"]) or not counts.total())


if __name__ == "__main__":
    sys.exit(main())
