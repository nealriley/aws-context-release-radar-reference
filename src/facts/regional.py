"""Emit registered service availability statements from the AWS regional table as JSON Lines."""

import argparse
import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path
from urllib.request import urlopen


def statements(registry, catalog, headers, observed_at):
    source = registry["sources"]["regional-table"]
    names = {}
    for service, entry in registry["services"].items():
        if name := entry.get("regional_table_name"):
            names.setdefault(name, []).append(service)

    normalized = json.dumps(catalog, sort_keys=True, separators=(",", ":")).encode()
    digest = hashlib.sha256(normalized).hexdigest()
    version = headers.get("Last-Modified") or digest
    matches = set()
    for entry in catalog["prices"]:
        attributes = entry["attributes"]
        for service in names.get(attributes["aws:serviceName"], []):
            matches.add((service, attributes["aws:region"]))

    for service, region in sorted(matches):
        key = ["regional-table", source["url"], version, digest, service, region]
        yield {
            "statement_id": hashlib.sha256(json.dumps(key).encode()).hexdigest(),
            "service": service,
            "region": region,
            "status": "listed",
            "source_url": source["url"],
            "source_version": version,
            "content_sha256": digest,
            "published_at": None,
            "observed_at": observed_at,
        }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--registry", type=Path, default=Path("registry/corpus.json"))
    args = parser.parse_args()
    registry = json.loads(args.registry.read_text())
    with urlopen(registry["sources"]["regional-table"]["url"], timeout=60) as response:
        catalog = json.load(response)
        observed_at = datetime.now(UTC).isoformat()
        for row in statements(registry, catalog, response.headers, observed_at):
            print(json.dumps(row))


if __name__ == "__main__":
    main()
