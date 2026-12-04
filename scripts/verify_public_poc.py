"""Verify browser assets and anonymous MCP discovery/search at a deployed HTTPS site."""

import argparse
import json
from urllib.request import Request, urlopen


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("site")
    args = parser.parse_args()
    site = args.site.rstrip("/")
    if not site.startswith("https://"):
        parser.error("supply the deployed HTTPS site URL")
    with urlopen(site, timeout=30) as response:
        if b"AWS Release Radar" not in response.read():
            raise RuntimeError("Missing Release Radar page")
    with urlopen(site + "/announcements.json", timeout=30) as response:
        rows = json.load(response)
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
    if names != ["radar___search_announcements"]:
        raise RuntimeError("Gateway tool inventory does not match the public contract")
    result = rpc(
        3, "tools/call", {"name": names[0], "arguments": {"query": "athena preview"}}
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
    print(
        f"{len(rows)} announcements; {len(tools)} public tool; {len(data['results'])} matching cited results"
    )


if __name__ == "__main__":
    main()
