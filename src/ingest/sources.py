"""Fetch and normalize the document sources in the corpus registry."""

import json
import re
import time
from dataclasses import dataclass
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime
from urllib.parse import parse_qsl, urlencode, urljoin, urlsplit, urlunsplit
from urllib.request import Request, urlopen

from bs4 import BeautifulSoup
from defusedxml.ElementTree import fromstring
from markdownify import MarkdownConverter

DOCUMENT_TYPES = {
    "documentation",
    "docs_release_notes",
    "event_briefing",
    "news_blog_post",
    "whats_new_post",
}
MAX_RESPONSE = 16 * 1024 * 1024


@dataclass(frozen=True)
class Document:
    markdown: str
    published_at: str | None
    retrieved_at: int
    source_version: str | None


def html_markdown(html, url, selector=None):
    soup = BeautifulSoup(html, "html.parser")
    content = soup.select_one(selector) if selector else soup
    if content is None:
        raise ValueError(f"Article content not found at {url}")
    for element in content.select("script, style, nav, footer, noscript, button"):
        element.decompose()
    for element in content.select("a[href], img[src]"):
        attr = "href" if element.name == "a" else "src"
        element[attr] = urljoin(url, element[attr])
        if urlsplit(element[attr]).scheme not in {"https", "http", "mailto"}:
            del element[attr]
    return MarkdownConverter(heading_style="ATX", bullets="-").convert_soup(content)


def normalize(markdown):
    text = markdown.removeprefix("\ufeff").replace("\r\n", "\n").replace("\r", "\n")
    normalized = text.strip("\n")
    if not normalized.strip():
        raise ValueError("Source produced empty Markdown")
    return normalized + "\n"


def rss_date(value):
    if value:
        return parsedate_to_datetime(value).isoformat()
    return None


def article_metadata(soup):
    for script in soup.select('script[type="application/ld+json"]'):
        try:
            decoded = json.loads(script.get_text())
        except json.JSONDecodeError:
            continue
        if isinstance(decoded, dict) and (
            decoded.get("datePublished") or decoded.get("dateModified")
        ):
            return decoded
    return {}


class Fetcher:
    def __init__(self, fetch=None):
        self.fetch = fetch or self._http
        self.last_request = {}

    @staticmethod
    def _http(url):
        request = Request(url, headers={"User-Agent": "AWS-Context-Release-Radar/0.1"})
        with urlopen(request, timeout=30) as response:
            body = response.read(MAX_RESPONSE + 1)
            if len(body) > MAX_RESPONSE:
                raise ValueError(f"Response too large at {url}")
            return body.decode(
                response.headers.get_content_charset() or "utf-8"
            ), response.headers

    def get(self, source, url=None):
        url = url or source["url"]
        host = urlsplit(url).hostname
        if urlsplit(url).scheme != "https":
            raise ValueError("Document sources must use HTTPS")
        delay = source.get("minimum_fetch_interval_seconds", 0)
        if host == "aboutamazon.com" or (host and host.endswith(".aboutamazon.com")):
            delay = max(delay, 10)
        remaining = (
            self.last_request.get(host, float("-inf")) + delay - time.monotonic()
        )
        if remaining > 0:
            time.sleep(remaining)
        self.last_request[host] = time.monotonic()
        return self.fetch(url)

    def whats_new(self, directory, ids, window_start):
        """Read the shared feed once, stopping once the registered items are found."""
        wanted = set(ids)
        found = {}
        parts = urlsplit(directory["url"])
        query = dict(parse_qsl(parts.query))
        for page in range(120):
            query["page"] = str(page)
            url = urlunsplit(parts._replace(query=urlencode(query)))
            raw, _ = self.get(directory, url)
            items = json.loads(raw)["items"]
            for wrapped in items:
                item = wrapped["item"]
                if item["id"] in wanted:
                    found.setdefault(item["id"], (item, int(time.time())))
            if wanted <= found.keys() or not items:
                break
            if any(
                row["item"]["additionalFields"].get("postDateTime", "")[:10]
                < window_start
                for row in items
                if row["item"]["additionalFields"].get("postDateTime")
            ):
                break
        return found

    def feed(self, source):
        raw, headers = self.get(source)
        return fromstring(raw).findall("channel/item"), headers

    def document(self, source, *, whats_new=None, feeds=None, window=None):
        url = source["url"]
        published = source.get("published_at")
        method = source["fetch_method"]
        if method == "whats_new_json_item":
            entry = (whats_new or {}).get(source["upstream_id"])
            if entry is None:
                raise ValueError(
                    "Registered What's New item missing from the directory"
                )
            item, retrieved_at = entry
            fields = item["additionalFields"]
            if urljoin(url, fields["headlineUrl"]).rstrip("/") != url.rstrip("/"):
                raise ValueError("What's New item URL differs from the registry")
            markdown = html_markdown(fields["postBody"], url)
            return Document(
                normalize(markdown),
                fields.get("postDateTime") or published,
                retrieved_at,
                item.get("dateUpdated"),
            )

        if source["type"] == "news_blog_post":
            entry = (
                (feeds or {}).get(source.get("discovered_via"), {}).get(url.rstrip("/"))
            )
            if entry is not None:
                encoded = entry.findtext(
                    "{http://purl.org/rss/1.0/modules/content/}encoded"
                )
                if encoded and encoded.strip():
                    title = entry.findtext("title")
                    markdown = f"# {title}\n\n" if title else ""
                    markdown += html_markdown(encoded, url)
                    published = rss_date(entry.findtext("pubDate")) or published
                    return Document(
                        normalize(markdown), published, int(time.time()), None
                    )

        if method == "rss":
            items, headers = self.feed(source)
            notes = []
            dates = []
            for item in items:
                date = rss_date(item.findtext("pubDate"))
                if not date or not window["start"] <= date[:10] <= window["end"]:
                    continue
                link = urljoin(url, item.findtext("link", ""))
                title = item.findtext("title", "Release note")
                summary = html_markdown(item.findtext("description", ""), link)
                notes.append(f"## [{title}]({link})\n\n{date}\n\n{summary}")
                dates.append(date)
            markdown = "\n\n".join(notes)
            published = max(dates, key=datetime.fromisoformat, default=published)
            version = published or headers.get("Last-Modified")
        else:
            body, headers = self.get(source)
            version = headers.get("ETag") or headers.get("Last-Modified")
            if method == "markdown":
                if re.match(r"\s*<(?:!doctype\s+html|html\b)", body, re.IGNORECASE):
                    raise ValueError("Expected Markdown but received HTML")
                markdown = body
            elif method in {"html", "html_json_ld"}:
                soup = BeautifulSoup(body, "html.parser")
                metadata = article_metadata(soup)
                published = metadata.get("datePublished") or published
                version = metadata.get("dateModified") or version
                if method == "html_json_ld":
                    markdown = html_markdown(
                        body, url, "article.ArticlePage-mainContent"
                    )
                else:
                    title = soup.select_one(".blog-post-title")
                    markdown = f"# {title.get_text(strip=True)}\n\n" if title else ""
                    markdown += html_markdown(body, url, ".blog-post-content")
            else:
                raise ValueError(f"Unsupported document fetch method {method}")
        return Document(
            normalize(markdown), published, int(datetime.now(UTC).timestamp()), version
        )
