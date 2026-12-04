"""Build one-hop vocabulary from a registry-scoped document export and the AWS directory."""

import argparse
import csv
import hashlib
import json
import re
from collections import defaultdict
from datetime import UTC, datetime
from pathlib import Path
from urllib.parse import parse_qsl, urlencode, urljoin, urlsplit, urlunsplit

from bs4 import BeautifulSoup
from markdown_it import MarkdownIt

from engine.vocabulary import reference
from ingest.sources import DOCUMENT_TYPES, Fetcher


def markdown_links(markdown):
    for block in MarkdownIt().parse(markdown):
        href = None
        label = []
        for token in block.children or []:
            if token.type == "link_open":
                href = token.attrGet("href")
                label = []
            elif token.type == "link_close" and href:
                yield href, "".join(label)
                href = None
            elif href and token.type in {"text", "code_inline"}:
                label.append(token.content)


def references(base, links):
    grouped = defaultdict(set)
    for href, label in links:
        target = reference(base, href)
        if target:
            terms = grouped[target]
            label = " ".join(label.split()).strip(" .")
            if (
                0 < len(label) <= 64
                and len(label.split()) <= 7
                and not re.match(r"https?://", label)
                and label.casefold()
                not in {
                    "here",
                    "learn more",
                    "click here",
                    "documentation",
                    "link",
                    "this page",
                }
            ):
                terms.add(label)
    return [
        {"role": role, "url": url, "terms": sorted(terms)}
        for (role, url), terms in sorted(grouped.items())
    ]


def documentation_hubs(html):
    hubs = defaultdict(set)
    for a in BeautifulSoup(html, "html.parser").select("a[href]"):
        target = urlsplit(urljoin("https://docs.aws.amazon.com/", a["href"]))
        if target.netloc != "docs.aws.amazon.com" or not re.fullmatch(
            r"/[\w-]+/", target.path
        ):
            continue
        if "icmpid=docs_homepage_" not in target.query:
            continue
        label = " ".join(a.get_text(" ", strip=True).split()).casefold()
        if label:
            url = f"https://docs.aws.amazon.com{target.path}"
            hubs[label].add(url)
    if not hubs:
        raise ValueError("No named service links found in AWS Documentation catalog")
    return hubs


def attach_mentions(rows, texts, hubs):
    # Resolve unlinked mentions only against names independently observed in a
    # product taxonomy or a product/feature page link. Keep ambiguous URLs.
    names = defaultdict(set)
    for name, urls in hubs.items():
        # The SDK catalog includes "Go". Matching the ordinary verb in release
        # prose creates spurious language relationships; keep direct links only.
        if name != "go":
            names[name].update(urls)
    for row in rows.values():
        for topic in row["topics"]:
            name = topic.replace("-", " ").casefold()
            if len(name) >= 3 and name not in {
                "new service",
                "context",
                "quick",
                "transform",
            }:
                names[name]
        for ref in row["references"]:
            if ref["role"] in {
                "product_page_candidate",
                "concept_overview",
                "project_reference",
            }:
                for term in ref["terms"]:
                    if re.search(r"\b(?:AWS|Amazon)\s+\w", term) or re.fullmatch(
                        r"[A-Z][A-Za-z0-9-]{2,30}", term
                    ):
                        name = re.sub(
                            r" (?:product page|website|page)$",
                            "",
                            term,
                            flags=re.IGNORECASE,
                        ).casefold()
                        names[name].add(ref["url"])
    pattern = re.compile(
        r"(?<!\w)(?:"
        + "|".join(re.escape(n) for n in sorted(names, key=lambda n: (-len(n), n)))
        + r")(?!\w)",
        re.IGNORECASE,
    )
    # Registry identifiers and AWS directory tags do not always use the docs
    # catalog's display names. These are parent-service routes, not feature URLs.
    catalog_alias = {
        "s3": "amazon simple storage service",
        "cloudfront": "amazon cloudfront",
        "agentcore": "amazon bedrock agentcore",
        "interconnect": "aws interconnect",
        "amazon-eks": "amazon elastic kubernetes service",
        "amazon-sagemaker-jumpstart": "amazon sagemaker ai",
        "aws-account-billing": "aws billing and cost management",
    }
    for url, row in rows.items():
        row["service_hubs"] = {
            topic: sorted(hubs[name])
            for topic in row["topics"]
            if (name := catalog_alias.get(topic, topic.replace("-", " ").casefold()))
            in hubs
        }
        row["mentions"] = {
            name: sorted(names[name])
            for name in sorted(
                {m.group().casefold() for m in pattern.finditer(texts[url])}
            )
        }


def directory_entries(source, wanted, start):
    parts = urlsplit(source["url"])
    query = dict(parse_qsl(parts.query))
    fetcher = Fetcher()
    for page in range(100):
        query["page"] = str(page)
        raw, _ = fetcher.get(source, urlunsplit(parts._replace(query=urlencode(query))))
        items = json.loads(raw)["items"]
        for entry in items:
            fields = entry["item"]["additionalFields"]
            url = urljoin(source["url"], fields["headlineUrl"])
            if url in wanted:
                yield url, entry
        if (
            not items
            or items[-1]["item"]["additionalFields"]["postDateTime"][:10] < start
        ):
            return
    raise RuntimeError("Directory paging limit reached")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--documents",
        type=Path,
        required=True,
        help="Directory of registered current/*.md and sidecars",
    )
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument(
        "--docs-home",
        type=Path,
        help="Saved AWS Documentation homepage (default: fetch once)",
    )
    parser.add_argument(
        "--directory-snapshot",
        type=Path,
        help="Private JSON array of AWS directory items from the inventory run",
    )
    parser.add_argument("--snapshot-observed-on", type=datetime.fromisoformat)
    args = parser.parse_args()
    registry = json.loads(Path("registry/corpus.json").read_text())
    with Path("registry/release-window.csv").open() as stream:
        wanted = {r["announcement_url"] for r in csv.DictReader(stream)}
    rows = {}
    texts = {}
    if bool(args.directory_snapshot) != bool(args.snapshot_observed_on):
        parser.error("supply both snapshot options together")
    entries = directory_entries(
        registry["sources"]["whats-new-directory"],
        wanted,
        registry["announcement_window"]["start"],
    )
    observed = datetime.now(UTC).date()
    if args.directory_snapshot:
        observed = args.snapshot_observed_on.date()
        entries = (
            (
                urljoin(
                    "https://aws.amazon.com",
                    e["item"]["additionalFields"]["headlineUrl"],
                ),
                e,
            )
            for e in json.loads(args.directory_snapshot.read_bytes())
        )
    for url, entry in entries:
        if url not in wanted:
            continue
        item = entry["item"]
        fields = item["additionalFields"]
        soup = BeautifulSoup(fields["postBody"], "html.parser")
        texts[url] = soup.get_text(" ", strip=True)
        rows[url] = {
            "source_url": url,
            "source_type": "whats_new_post",
            "published_at": fields["postDateTime"],
            "source_version": item["dateUpdated"],
            "retrieved_at": observed.isoformat(),
            "content_digest": "sha256:"
            + hashlib.sha256(fields["postBody"].encode()).hexdigest(),
            "hash_input": "directory_postBody_utf8",
            "topics": sorted(
                {
                    t["name"].strip()
                    for t in entry.get("tags", [])
                    if t["tagNamespaceId"].endswith("#general-products")
                }
            ),
            "references": references(
                url,
                (
                    (a["href"], a.get_text(" ", strip=True))
                    for a in soup.select("a[href]")
                ),
            ),
        }
    if rows.keys() != wanted:
        raise ValueError(
            f"Directory inventory mismatch: {len(wanted - rows.keys())} missing"
        )
    for key, source in registry["sources"].items():
        if source["type"] not in DOCUMENT_TYPES:
            continue
        url = source["url"]
        body = (args.documents / f"{key}.md").read_bytes()
        attrs = json.loads((args.documents / f"{key}.md.metadata.json").read_bytes())[
            "metadataAttributes"
        ]
        digest = hashlib.sha256(body).hexdigest()
        if (
            digest != attrs["content_sha256"]["value"]["stringValue"]
            or attrs["source_url"]["value"]["stringValue"] != url
        ):
            raise ValueError(f"{key}: document and provenance do not match")
        if source["type"] == "whats_new_post":
            # Directory HTML retains tags and original link labels. No duplicate nodes.
            match = next(u for u in rows if u.rstrip("/") == url.rstrip("/"))
            rows[match]["registry_source"] = key
            continue
        rows[url] = {
            "source_url": url,
            "source_type": source["type"],
            "registry_source": key,
            "source_version": attrs["source_version"]["value"]["stringValue"],
            "published_at": attrs.get("published_at", {})
            .get("value", {})
            .get("numberValue"),
            "retrieved_at": attrs["retrieved_at"]["value"]["numberValue"],
            "content_digest": "sha256:" + digest,
            "hash_input": "registered_markdown_bytes",
            "topics": sorted(source["services"]),
            "references": references(url, markdown_links(body.decode())),
        }
        texts[url] = " ".join(
            token.content
            for block in MarkdownIt().parse(body.decode())
            for token in block.children or []
            if token.type == "text"
        )
    home = (
        args.docs_home.read_text()
        if args.docs_home
        else Fetcher().get({"url": "https://docs.aws.amazon.com/"})[0]
    )
    attach_mentions(rows, texts, documentation_hubs(home))
    payload = "".join(
        json.dumps(rows[k], ensure_ascii=False, separators=(",", ":")) + "\n"
        for k in sorted(rows)
    )
    args.output.write_text(payload)


if __name__ == "__main__":
    main()
