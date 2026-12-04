"""Check cited AWS landing pages without following any links in their content."""

import argparse
import csv
import json
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urldefrag, urljoin, urlsplit
from urllib.request import Request, urlopen

from bs4 import BeautifulSoup, SoupStrainer


def check(url):
    try:
        with urlopen(
            Request(url, headers={"User-Agent": "AWS-Context-Release-Radar/0.1"}),
            timeout=15,
        ) as response:
            final = response.geturl()
            head = BeautifulSoup(
                response.read(192 * 1024),
                "html.parser",
                parse_only=SoupStrainer("link"),
            )
            tag = head.select_one('link[rel~="canonical"][href]')
            canonical = urljoin(final, tag["href"]) if tag else final
            same = url.rstrip("/") == canonical.rstrip("/") == final.rstrip("/")
            return (
                url,
                "reachable" if same else "review_redirect",
                canonical,
                response.status,
            )
    except HTTPError as error:
        return url, "http_error", "", error.code
    except (URLError, TimeoutError, OSError):
        return url, "unavailable", "", ""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--index", type=Path, default=Path("registry/vocabulary.jsonl"))
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    urls = set()
    for line in args.index.read_text().splitlines():
        row = json.loads(line)
        for candidates in [*row["service_hubs"].values(), *row["mentions"].values()]:
            urls.update(
                url
                for url in candidates
                if url.startswith("https://docs.aws.amazon.com/")
            )
        for ref in row["references"]:
            if ref["role"] in {
                "product_page_candidate",
                "partner_program",
                "documentation_hub",
                "concept_overview",
            }:
                url = urldefrag(ref["url"]).url
                if urlsplit(url).netloc not in {
                    "aws.amazon.com",
                    "docs.aws.amazon.com",
                    "docs.aws.eu",
                    "www.aws.eu",
                }:
                    raise ValueError("Unexpected landing host")
                urls.add(url)
    observed = datetime.now(UTC).date()
    with (
        ThreadPoolExecutor(max_workers=4) as pool,
        args.output.open("w", newline="") as stream,
    ):
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(
            (
                "linked_page",
                "status",
                "canonical_or_final",
                "http_status",
                "observed_on",
            )
        )
        for result in pool.map(check, sorted(urls)):
            writer.writerow((*result, observed))


if __name__ == "__main__":
    main()
