"""Stream USD price dimensions from a registered AWS Price List bulk offer."""

import argparse
import csv
import hashlib
import io
import json
from datetime import UTC, datetime
from pathlib import Path
from urllib.request import urlopen


def statements(lines, offer, url, observed_at):
    reader = csv.reader(lines)
    metadata = {}
    for fields in reader:
        if fields and fields[0] == "SKU":
            columns = fields
            break
        if len(fields) == 2:
            metadata[fields[0]] = fields[1]
    else:
        raise ValueError("Missing bulk offer column header")
    if metadata.get("OfferCode") != offer:
        raise ValueError(
            f"Expected offer {offer}, received {metadata.get('OfferCode')}"
        )
    version = metadata["Version"]
    published = metadata["Publication Date"]
    for fields in reader:
        row = dict(zip(columns, fields, strict=True))
        if row["Currency"] != "USD":
            continue
        normalized = json.dumps(row, sort_keys=True, separators=(",", ":")).encode()
        digest = hashlib.sha256(normalized).hexdigest()
        key = [url, version, digest]
        yield {
            "statement_id": hashlib.sha256(json.dumps(key).encode()).hexdigest(),
            "offer_code": offer,
            "sku": row["SKU"],
            "rate_code": row["RateCode"],
            "offer_term_code": row["OfferTermCode"],
            "term_type": row["TermType"],
            "region": row.get("Region Code") or None,
            "usage_type": row.get("usageType") or None,
            "operation": row.get("operation") or None,
            "unit": row["Unit"],
            "usd": row["PricePerUnit"],
            "starting_range": row["StartingRange"],
            "ending_range": row["EndingRange"],
            "effective_at": row["EffectiveDate"],
            "source_url": url,
            "source_version": version,
            "content_sha256": digest,
            "published_at": published,
            "observed_at": observed_at,
        }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--registry", type=Path, default=Path("registry/corpus.json"))
    parser.add_argument("--offer", required=True, help="Registered pricing offer code")
    args = parser.parse_args()
    registry = json.loads(args.registry.read_text())
    for service in registry["services"].values():
        if service.get("pricing_offer") == args.offer:
            source = registry["sources"][service["pricing_source"]]
            break
    else:
        parser.error(f"Unregistered pricing offer: {args.offer}")
    base, extension = source["url"].rsplit(".", 1)
    if extension != "json" or source["type"] != "price_list_offer":
        parser.error("Expected a registered bulk JSON offer URL")
    url = base + ".csv"
    with (
        urlopen(url, timeout=60) as response,
        io.TextIOWrapper(response, encoding="utf-8-sig", newline="") as lines,
    ):
        for row in statements(lines, args.offer, url, datetime.now(UTC).isoformat()):
            print(json.dumps(row))


if __name__ == "__main__":
    main()
