"""Verify browser assets and anonymous MCP discovery/search at a deployed HTTPS site."""

import argparse
import csv
import json
from pathlib import Path
from urllib.request import Request, urlopen


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("site")
    parser.add_argument(
        "--all-pages",
        action="store_true",
        help="Verify each announcement over MCP against the published catalog",
    )
    args = parser.parse_args()
    site = args.site.rstrip("/")
    if not site.startswith("https://"):
        parser.error("supply the deployed HTTPS site URL")
    with urlopen(site, timeout=30) as response:
        if b"AWS Release Radar" not in response.read():
            raise RuntimeError("Missing Release Radar page")
    with urlopen(site + "/announcements.json", timeout=30) as response:
        rows = json.load(response)
    with Path("registry/release-window.csv").open(newline="") as stream:
        official = {
            r["announcement_url"].rstrip("/"): r["official_title"]
            for r in csv.DictReader(stream)
        }
    if (
        len(rows) != len(official)
        or {r["citation"]["source_url"].rstrip("/"): r["title"] for r in rows}
        != official
    ):
        raise RuntimeError(
            "Website catalog differs from the official release-window inventory"
        )
    with urlopen(site + "/connection.json", timeout=30) as response:
        endpoint = json.load(response)["url"]
    headers = {
        "Content-Type": "application/json",
        "Accept": "application/json, text/event-stream",
    }

    def rpc(identifier, method, params):
        payload = {
            "jsonrpc": "2.0",
            "id": identifier,
            "method": method,
            "params": params,
        }
        request = Request(endpoint, data=json.dumps(payload).encode(), headers=headers)
        with urlopen(request, timeout=30) as response:
            if session := response.headers.get("Mcp-Session-Id"):
                headers["Mcp-Session-Id"] = session
            body = response.read().decode()
            if "text/event-stream" in response.headers.get("Content-Type", ""):
                messages = [
                    json.loads(line[5:].strip())
                    for line in body.splitlines()
                    if line.startswith("data:")
                ]
                result = next(m for m in messages if m.get("id") == identifier)
            else:
                result = json.loads(body)
        if "error" in result:
            raise RuntimeError(f"{method}: {result['error']}")
        return result["result"]

    init = rpc(
        1,
        "initialize",
        {
            "protocolVersion": "2025-03-26",
            "capabilities": {},
            "clientInfo": {"name": "radar-smoke", "version": "1"},
        },
    )
    headers["MCP-Protocol-Version"] = init["protocolVersion"]
    tools = rpc(2, "tools/list", {})["tools"]
    names = [t["name"] for t in tools]
    if sorted(names) != ["radar___search_announcements", "radar___search_vocabulary"]:
        raise RuntimeError("Gateway tool inventory does not match the public contract")
    result = rpc(
        3,
        "tools/call",
        {
            "name": "radar___search_announcements",
            "arguments": {"query": "athena preview"},
        },
    )
    if result.get("isError"):
        raise RuntimeError("Search tool failed")
    data = json.loads(result["content"][0]["text"])
    expected = [
        row for row in rows if row["id"] == "amazon-athena-now-powered-by-duckdb"
    ]
    if len(expected) != 1 or expected[0] not in data["results"]:
        raise RuntimeError(
            "Athena preview search did not return its registered announcement"
        )
    if not 1 <= len(data["results"]) <= 10 or any(
        row not in rows for row in data["results"]
    ):
        raise RuntimeError("MCP results do not match the published browser snapshot")
    with urlopen(site + "/vocabulary.json", timeout=30) as response:
        vocabulary = json.load(response)
    result = rpc(
        4,
        "tools/call",
        {
            "name": "radar___search_vocabulary",
            "arguments": {"topic": "Aurora PostgreSQL S3 Tables"},
        },
    )
    if result.get("isError"):
        raise RuntimeError("Vocabulary search failed")
    page = json.loads(result["content"][0]["text"])
    (record,) = page["results"]
    expected_source = next(
        row
        for row in vocabulary["sources"]
        if "/aurora-postgresql-s3-tables-preview/" in row["source_url"]
    )
    if (
        page["source_count"] != len(vocabulary["sources"])
        or record["content_digest"] != expected_source["content_digest"]
        or record["source_url"] != expected_source["source_url"]
        or not any("s3tables-integration" in ref["url"] for ref in record["references"])
        or not any(
            check
            == vocabulary["landings"]["https://aws.amazon.com/s3/features/tables/"]
            for check in record["landing_checks"]
        )
    ):
        raise RuntimeError(
            "Gateway vocabulary result does not match the published guide and landing evidence"
        )
    if args.all_pages:
        for offset in range(0, len(rows), 10):
            result = rpc(
                5 + offset,
                "tools/call",
                {
                    "name": "radar___search_announcements",
                    "arguments": {"query": "", "offset": offset},
                },
            )
            batch = json.loads(result["content"][0]["text"])
            following = offset + 10 if offset + 10 < len(rows) else None
            if (
                batch["results"] != rows[offset : offset + 10]
                or batch["matched"] != len(rows)
                or batch["next_offset"] != following
            ):
                raise RuntimeError(f"Catalog pagination mismatch at offset {offset}")
    print(
        f"{len(rows)} official announcements; {page['source_count']} vocabulary sources; both anonymous tools verified"
    )


if __name__ == "__main__":
    main()
