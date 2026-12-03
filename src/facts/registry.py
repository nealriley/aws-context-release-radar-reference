"""Emit fact dimensions from the committed public registry snapshot."""

import argparse
import hashlib
import json
import subprocess
from datetime import UTC, datetime


def dimensions(registry, table):
    if table == "services":
        for service, entry in registry["services"].items():
            yield {
                "service": service,
                **{
                    k: entry.get(k)
                    for k in (
                        "pricing_offer",
                        "regional_service_code",
                        "regional_table_name",
                    )
                },
            }
    elif table == "announcements":
        for announcement, entry in registry["announcements"].items():
            for service in entry["services"]:
                yield {
                    "announcement": announcement,
                    "service": service,
                    "announcement_source": entry["announcement_source"],
                }
    elif table == "sources":
        for source, entry in registry["sources"].items():
            yield {
                "source_id": source,
                "source_type": entry["type"],
                "license_class": entry["license_class"],
                "fetch_method": entry["fetch_method"],
                "registered_url": entry["url"],
            }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--table", required=True, choices=("services", "announcements", "sources")
    )
    args = parser.parse_args()
    path = "registry/corpus.json"
    version = subprocess.check_output(
        ["git", "log", "-1", "--format=%H", "HEAD", "--", path], text=True
    ).strip()
    registry = json.loads(subprocess.check_output(["git", "show", f"{version}:{path}"]))
    normalized = json.dumps(registry, sort_keys=True, separators=(",", ":")).encode()
    provenance = {
        "source_version": version,
        "source_url": f"https://github.com/nealriley/aws-context-release-radar-reference/blob/{version}/{path}",
        "content_sha256": hashlib.sha256(normalized).hexdigest(),
        "published_at": None,
        "observed_at": datetime.now(UTC).isoformat(),
    }
    for row in dimensions(registry, args.table):
        key = json.dumps([args.table, version, row], sort_keys=True).encode()
        print(
            json.dumps(
                {**row, **provenance, "statement_id": hashlib.sha256(key).hexdigest()}
            )
        )


if __name__ == "__main__":
    main()
