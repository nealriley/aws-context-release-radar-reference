"""Classify one-hop public references and query their source evidence."""

import argparse
import csv
import json
import re
from pathlib import Path
from urllib.parse import urljoin, urlsplit, urlunsplit

SUPPLEMENTAL_HOSTS = {
    "github.com",
    "aws.github.io",
    "docs.opensearch.org",
    "duckdb.org",
    "dev.mysql.com",
    "www.postgresql.org",
    "spiffe.io",
    "strandsagents.com",
    "kiro.dev",
    "datatracker.ietf.org",
    "extenddb.org",
    "docs.powertools.aws.dev",
}


def reference(base, href):
    """Route by publisher and page type, preserving section locators and path case."""
    if not href or href.startswith("#"):
        return None
    p = urlsplit(urljoin(base, href))
    if p.scheme not in {
        "http",
        "https",
    } or p.netloc.lower() not in SUPPLEMENTAL_HOSTS | {
        "aws.amazon.com",
        "docs.aws.amazon.com",
        "www.aboutamazon.com",
        "www.aws.eu",
        "docs.aws.eu",
        "builder.aws.com",
    }:
        return None
    path = p.path
    parts = path.strip("/").split("/")
    if (not parts[0] and p.hostname not in SUPPLEMENTAL_HOSTS) or path.lower().endswith(
        (".png", ".jpg", ".svg", ".zip")
    ):
        return None
    if p.hostname in SUPPLEMENTAL_HOSTS:
        role = "project_reference"
    elif p.hostname == "builder.aws.com":
        role = "community"
    elif p.hostname in {"docs.aws.amazon.com", "docs.aws.eu"}:
        if len(parts) == 1:
            role = "documentation_hub"
        elif any(
            x.lower().startswith("api_") or x.lower() == "apireference" for x in parts
        ):
            role = "api_reference"
        elif re.search(
            r"(release[-_]?notes|doc(?:ument)?[-_]?history)", path, re.IGNORECASE
        ):
            role = "release_history"
        else:
            role = "technical_guide"
    elif p.hostname == "www.aboutamazon.com":
        if not path.startswith("/news/aws/"):
            return None
        role = "editorial"
    elif parts[0] == "blogs":
        role = "blog"
    elif "pricing" in parts:
        role = "pricing"
    elif path.startswith("/about-aws/whats-new/"):
        role = "announcement"
    elif parts[0] == "what-is":
        role = "concept_overview"
    elif "faqs" in parts:
        role = "faq"
    elif parts[0] == "partners":
        role = "partner_program"
    elif parts[0] in {
        "about-aws",
        "awscontactus",
        "contact-us",
        "legal",
        "service-terms",
        "start-here",
        "profile",
        "terms",
        "free",
        "registration",
        "training",
        "events",
        "resources",
        "premiumsupport",
    }:
        return None
    else:
        role = "product_page_candidate"
    url = urlunsplit(("https", p.hostname, path, "", p.fragment))
    if url.split("#")[0].rstrip("/") == base.split("#")[0].rstrip("/"):
        return None
    return role, url


def lookup(topic, limit=10, registry=Path("registry")):
    """Return citing records with matching references and observed landing status."""
    with (registry / "vocabulary.jsonl").open() as stream:
        rows = [json.loads(line) for line in stream]
    with (registry / "vocabulary-landings.csv").open(newline="") as stream:
        landings = {r["linked_page"]: r for r in csv.DictReader(stream)}
    results, _ = search_records(topic, rows, landings, limit)
    return results


def search_records(topic, rows, landings, limit, offset=0):
    terms = re.findall(r"\w+", topic.casefold())
    if not terms or limit < 1 or offset < 0:
        raise ValueError(
            "provide search words, a positive limit and a nonnegative offset"
        )
    hits = []
    for row in rows:
        context = [row["source_url"], *row["topics"], *row["mentions"]]
        refs = []
        for ref in row["references"]:
            text = " ".join([ref["url"], *ref["terms"]]).casefold()
            if all(t in text for t in terms):
                refs.append(ref)
        source_match = all(t in " ".join(context).casefold() for t in terms)
        if source_match or refs:
            hits.append(
                (
                    not source_match,
                    row["source_url"],
                    {**row, "references": refs or row["references"]},
                )
            )
    results = []
    for _, _, row in sorted(hits, key=lambda hit: hit[:2])[offset : offset + limit]:
        urls = {r["url"] for r in row["references"]}
        for pages in [*row["mentions"].values(), *row["service_hubs"].values()]:
            urls.update(pages)
        keys = {url.split("#")[0] for url in urls}
        results.append(
            {
                **row,
                "landing_checks": [landings[k] for k in sorted(keys & landings.keys())],
            }
        )
    return results, len(hits)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("topic")
    parser.add_argument("--registry", type=Path, default=Path("registry"))
    parser.add_argument("--limit", type=int, default=10)
    args = parser.parse_args()
    for row in lookup(args.topic, args.limit, args.registry):
        print(json.dumps(row, ensure_ascii=False))


if __name__ == "__main__":
    main()
