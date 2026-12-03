"""Emit positive service-region observations from the public SSM catalog as JSON Lines."""

import argparse
import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path

import boto3


def statements(registry, client, observed_at):
    source = registry["sources"]["ssm-service-catalog"]
    services = {}
    for service, entry in registry["services"].items():
        if code := entry.get("regional_service_code"):
            services.setdefault(code, []).append(service)

    paginator = client.get_paginator("get_parameters_by_path")
    for code, aliases in sorted(services.items()):
        path = f"{source['parameter_path']}/{code}/regions"
        seen = set()
        for page in paginator.paginate(Path=path, Recursive=False):
            for parameter in page["Parameters"]:
                region = parameter["Value"]
                name = parameter["Name"]
                if not region or name != f"{path}/{region}":
                    raise ValueError(f"Unexpected service-region mapping: {name}")
                version = str(parameter["Version"])
                digest = hashlib.sha256(region.encode()).hexdigest()
                for service in aliases:
                    key = [source["url"], name, version, digest, service]
                    identifier = hashlib.sha256(json.dumps(key).encode()).hexdigest()
                    if identifier in seen:
                        continue
                    seen.add(identifier)
                    yield {
                        "statement_id": identifier,
                        "service": service,
                        "region": region,
                        "status": "listed",
                        "source_url": source["url"],
                        "source_parameter": name,
                        "source_version": version,
                        "content_sha256": digest,
                        "published_at": None,
                        "source_modified_at": parameter["LastModifiedDate"]
                        .astimezone(UTC)
                        .isoformat(),
                        "observed_at": observed_at,
                    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--registry", type=Path, default=Path("registry/corpus.json"))
    args = parser.parse_args()
    registry = json.loads(args.registry.read_text())
    client = boto3.client("ssm", region_name="us-east-1")
    for row in statements(registry, client, datetime.now(UTC).isoformat()):
        print(json.dumps(row))


if __name__ == "__main__":
    main()
