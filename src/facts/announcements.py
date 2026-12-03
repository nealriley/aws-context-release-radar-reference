"""Emit curated announcement observations grounded in matching F2 document versions."""

import argparse
import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path

import boto3


def matches(source, sidecar):
    attrs = sidecar["metadataAttributes"]
    url = attrs["source_url"]["value"]["stringValue"]
    version = attrs["source_version"]["value"]["stringValue"]
    return url == source["url"] and datetime.fromisoformat(
        version
    ) == datetime.fromisoformat(source["upstream_version"])


def read_sidecar(s3, bucket, key):
    with s3.get_object(Bucket=bucket, Key=key)["Body"] as stream:
        return json.load(stream)


def matching_sidecar(s3, bucket, source_id, source):
    current = read_sidecar(s3, bucket, f"current/{source_id}.md.metadata.json")
    if matches(source, current):
        return current
    pages = s3.get_paginator("list_objects_v2").paginate(
        Bucket=bucket, Prefix=f"versions/{source_id}/"
    )
    for page in pages:
        for obj in page.get("Contents", []):
            if obj["Key"].endswith(".md.metadata.json"):
                archived = read_sidecar(s3, bucket, obj["Key"])
                if matches(source, archived):
                    return archived
    raise ValueError(f"{source_id}: no stored version matches registry")


def statements(identifier, announcement, source, sidecar):
    if not matches(source, sidecar):
        raise ValueError(f"{identifier}: document and registry versions differ")
    attrs = sidecar["metadataAttributes"]
    digest = attrs["content_sha256"]["value"]["stringValue"]
    base = {
        "announcement": identifier,
        "services": sorted(announcement["services"]),
        "source_url": source["url"],
        "source_version": attrs["source_version"]["value"]["stringValue"],
        "content_sha256": digest,
    }
    claims = []
    if announcement["release_status"] != "unclassified":
        claims.append(("release_status", announcement["release_status"]))
    claims.extend(
        ("region_example", region)
        for region in sorted(set(announcement["region_examples"]))
    )
    for kind, value in claims:
        row = {**base, "kind": kind, "value": value}
        normalized = json.dumps(row, sort_keys=True, separators=(",", ":")).encode()
        row["statement_id"] = hashlib.sha256(normalized).hexdigest()
        for attribute, field in (
            ("retrieved_at", "observed_at"),
            ("published_at", "published_at"),
        ):
            seconds = attrs[attribute]["value"]["numberValue"]
            row[field] = datetime.fromtimestamp(seconds, UTC).isoformat()
        yield row


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--registry", type=Path, default=Path("registry/corpus.json"))
    parser.add_argument("--bucket", required=True, help="Deployed F2 document bucket")
    args = parser.parse_args()
    registry = json.loads(args.registry.read_text())
    s3 = boto3.client("s3", region_name="us-east-1")
    for identifier, announcement in registry["announcements"].items():
        source_id = announcement["announcement_source"]
        source = registry["sources"][source_id]
        metadata = matching_sidecar(s3, args.bucket, source_id, source)
        for row in statements(identifier, announcement, source, metadata):
            print(json.dumps(row))


if __name__ == "__main__":
    main()
