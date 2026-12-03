"""Stream USD price dimensions from a registered AWS Price List bulk offer."""

import argparse
import csv
import hashlib
import io
import json
from datetime import UTC, datetime
from itertools import islice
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


def fetch_offer(offer, source, limit):
    base, extension = source["url"].rsplit(".", 1)
    if extension != "json" or source["type"] != "price_list_offer":
        raise ValueError("Expected a registered bulk JSON offer URL")
    url = base + ".csv"
    with (
        urlopen(url, timeout=60) as response,
        io.TextIOWrapper(response, encoding="utf-8-sig", newline="") as lines,
    ):
        yield from islice(
            statements(lines, offer, url, datetime.now(UTC).isoformat()), limit
        )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--registry", type=Path, default=Path("registry/corpus.json"))
    selection = parser.add_mutually_exclusive_group(required=True)
    selection.add_argument("--offer", help="Registered pricing offer code")
    selection.add_argument(
        "--all-offers", action="store_true", help="Sample every registered offer once"
    )
    parser.add_argument(
        "--limit-per-offer", type=int, help="Maximum USD rows in source order"
    )
    args = parser.parse_args()
    if args.limit_per_offer is not None and args.limit_per_offer < 1:
        parser.error("--limit-per-offer must be positive")
    if args.all_offers and args.limit_per_offer is None:
        parser.error("--all-offers requires --limit-per-offer")
    registry = json.loads(args.registry.read_text())
    offers = {
        service["pricing_offer"]: service["pricing_source"]
        for service in registry["services"].values()
        if service.get("pricing_offer")
    }
    if args.offer and args.offer not in offers:
        parser.error(f"Unregistered pricing offer: {args.offer}")
    for offer in [args.offer] if args.offer else sorted(offers):
        for row in fetch_offer(
            offer, registry["sources"][offers[offer]], args.limit_per_offer
        ):
            print(json.dumps(row))


if __name__ == "__main__":
    main()
