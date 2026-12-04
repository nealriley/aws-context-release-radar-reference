"""Build the public POC assets from registered facts and matching provenance only."""

import argparse
import csv
import json
import shutil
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
    root = Path("build/public-poc")
    snapshot = json.dumps(rows, separators=(",", ":"))
    sources = [
        json.loads(line)
        for line in Path("registry/vocabulary.jsonl").read_text().splitlines()
    ]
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
    print(f"Built {len(rows)} cited announcements")


if __name__ == "__main__":
    main()
