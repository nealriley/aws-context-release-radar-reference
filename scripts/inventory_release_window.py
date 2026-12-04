"""Write official What's New discovery metadata, without collecting article bodies."""

import argparse
import csv
import json
import sys
from datetime import UTC, datetime
from pathlib import Path
from urllib.parse import parse_qsl, urlencode, urljoin, urlsplit, urlunsplit
from urllib.request import urlopen

from bs4 import BeautifulSoup


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--registry", type=Path, default=Path("registry/corpus.json"))
    args = parser.parse_args()
    registry = json.loads(args.registry.read_text())
    window = registry["announcement_window"]
    directory = urlsplit(registry["sources"]["whats-new-directory"]["url"])
    query = dict(parse_qsl(directory.query))
    known = {
        registry["sources"][a["announcement_source"]]["url"].rstrip("/"): k
        for k, a in registry["announcements"].items()
    }
    rows = {}
    previous = None
    for page in range(100):
        query["page"] = str(page)
        url = urlunsplit(directory._replace(query=urlencode(query)))
        with urlopen(url, timeout=30) as response:
            items = json.load(response)["items"]
        for item in items:
            record = item["item"]
            fields = record["additionalFields"]
            published = datetime.fromisoformat(fields["postDateTime"]).astimezone(UTC)
            if previous and published > previous:
                raise ValueError("Directory ordering changed; retry the inventory")
            previous = published
            if not window["start"] <= published.date().isoformat() <= window["end"]:
                continue
            anchor = urljoin("https://aws.amazon.com", fields["headlineUrl"])
            if not anchor.startswith("https://aws.amazon.com/about-aws/whats-new/"):
                raise ValueError("Unexpected announcement URL")
            key = anchor.rstrip("/")
            identifier = known.get(key, "")
            row = (
                anchor,
                fields["postDateTime"],
                record["dateUpdated"],
                identifier,
                "registered" if identifier else "needs_event_review",
                " ".join(
                    BeautifulSoup(fields["headline"], "html.parser")
                    .get_text(" ", strip=True)
                    .replace("\u200b", "")
                    .split()
                ),
            )
            if key in rows and rows[key] != row:
                raise ValueError(f"Conflicting directory entries: {anchor}")
            rows[key] = row
        if (
            len(items) < int(query["size"])
            or previous.date().isoformat() < window["start"]
        ):
            break
    else:
        raise RuntimeError("Pagination limit reached before window start")
    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow(
        (
            "announcement_url",
            "published_at",
            "directory_updated_at",
            "registry_id",
            "disposition",
            "official_title",
        )
    )
    writer.writerows(sorted(rows.values(), key=lambda r: (r[1], r[0])))


if __name__ == "__main__":
    main()
