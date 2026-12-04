"""Build the public POC assets from registered facts and matching provenance only."""

import argparse
import csv
import json
import shutil
from datetime import UTC, datetime
from pathlib import Path

import boto3

from facts.announcements import citation_from_sidecar, matching_sidecar


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--verification",
        type=Path,
        help="JSON Lines from a successful verify_context_retrieval.py run",
    )
    args = parser.parse_args()
    verified = {}
    if args.verification:
        for line in args.verification.read_text().splitlines():
            report = json.loads(line)
            if report.get("expected_document_cited"):
                verified[report["question"]] = report
    registry = json.loads(Path("registry/corpus.json").read_text())
    session = boto3.Session(region_name="us-east-1")
    outputs = session.client("cloudformation").describe_stacks(StackName="Storage")[
        "Stacks"
    ][0]["Outputs"]
    bucket = next(
        o["OutputValue"] for o in outputs if o["OutputKey"] == "DocumentBucketName"
    )
    s3 = session.client("s3")
    rows = []
    for identifier, announcement in sorted(registry["announcements"].items()):
        key = announcement["announcement_source"]
        source = registry["sources"][key]
        citation = citation_from_sidecar(matching_sidecar(s3, bucket, key, source))
        report = verified.get(identifier)
        rows.append(
            {
                "id": identifier,
                "services": announcement["services"],
                "status": announcement["release_status"],
                "regions": announcement["region_examples"],
                "citation": citation,
                "graph_citation_verified": bool(
                    report and all(report.get(k) == v for k, v in citation.items())
                ),
            }
        )
    sources = [
        json.loads(line)
        for line in Path("registry/vocabulary.jsonl").read_text().splitlines()
    ]
    curated = {row["id"]: row for row in rows}
    directory = {
        row["source_url"]: row
        for row in sources
        if row["source_type"] == "whats_new_post"
    }
    catalog = []
    with Path("registry/release-window.csv").open(newline="") as stream:
        for item in csv.DictReader(stream):
            url = item["announcement_url"]
            source = directory.pop(url)
            if (
                not item["official_title"]
                or source["source_version"] != item["directory_updated_at"]
                or source["published_at"] != item["published_at"]
            ):
                raise ValueError(
                    f"Refresh the matching directory and vocabulary snapshots: {url}"
                )
            published = int(datetime.fromisoformat(item["published_at"]).timestamp())
            if identifier := item["registry_id"]:
                row = curated.pop(identifier)
                if row["citation"]["source_url"].rstrip("/") != url.rstrip("/"):
                    raise ValueError(f"Curated citation mismatch: {identifier}")
            else:
                row = {
                    "id": url.rstrip("/").rsplit("/", 1)[1],
                    "services": source["topics"],
                    "status": "unclassified",
                    "regions": [],
                    "graph_citation_verified": False,
                    "citation": {
                        "source_url": url,
                        "source_version": source["source_version"],
                        "content_sha256": source["content_digest"].removeprefix(
                            "sha256:"
                        ),
                        "published_at": published,
                        "retrieved_at": int(
                            datetime.fromisoformat(source["retrieved_at"])
                            .replace(tzinfo=UTC)
                            .timestamp()
                        ),
                    },
                }
            catalog.append(
                {
                    **row,
                    "title": item["official_title"],
                    "directory_published_at": item["published_at"],
                    "disposition": item["disposition"],
                    "hash_input": "registered_markdown_bytes"
                    if identifier
                    else source["hash_input"],
                }
            )
    if directory or curated or len({r["id"] for r in catalog}) != len(catalog):
        raise ValueError("Catalog is incomplete or announcement IDs collide")
    catalog.sort(key=lambda row: row["directory_published_at"], reverse=True)
    root = Path("build/public-poc")
    snapshot = json.dumps(catalog, separators=(",", ":"))
    with Path("registry/vocabulary-landings.csv").open(newline="") as stream:
        checks = {row["linked_page"]: row for row in csv.DictReader(stream)}
    vocabulary = json.dumps(
        {"sources": sources, "landings": checks}, separators=(",", ":")
    )
    for name in ("site", "tool"):
        (root / name).mkdir(parents=True, exist_ok=True)
        (root / name / "announcements.json").write_text(snapshot)
        (root / name / "vocabulary.json").write_text(vocabulary)
    (root / "tool/engine").mkdir(exist_ok=True)
    shutil.copyfile("src/engine/vocabulary.py", root / "tool/engine/vocabulary.py")
    shutil.copyfile("web/vocabulary.html", root / "site/vocabulary.html")
    shutil.copyfile("src/mcp_server/public_search.py", root / "tool/handler.py")
    shutil.copyfile("web/index.html", root / "site/index.html")
    print(
        f"Built {len(catalog)} directory announcements including {len(rows)} curated records"
    )


if __name__ == "__main__":
    main()
