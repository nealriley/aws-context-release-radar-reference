"""Read-only AgentCore Gateway Lambda target. No AWS data-plane permissions."""

import json
from pathlib import Path


def search(rows, query):
    if not isinstance(query, str) or len(query) > 160:
        raise ValueError("query must be a string of at most 160 characters")
    terms = query.casefold().replace("-", " ").split()
    matches = []
    for row in rows:
        text = (
            " ".join([row["id"], row["status"], *row["services"], *row["regions"]])
            .replace("-", " ")
            .casefold()
        )
        if all(term in text for term in terms):
            matches.append(row)
    return {"matched": len(matches), "results": matches[:10]}


def handler(event, context):
    rows = json.loads(Path(__file__).with_name("announcements.json").read_text())
    return search(rows, event.get("query", ""))
