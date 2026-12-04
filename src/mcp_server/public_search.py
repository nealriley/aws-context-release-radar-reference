"""Read-only AgentCore Gateway Lambda target. No AWS data-plane permissions."""

import json
from pathlib import Path

from engine.vocabulary import search_records


def search(rows, query, offset=0):
    if not isinstance(query, str) or len(query) > 160:
        raise ValueError("query must be a string of at most 160 characters")
    if type(offset) is not int or offset < 0:
        raise ValueError("offset must be a nonnegative integer")
    terms = query.casefold().replace("-", " ").split()
    matches = []
    for row in rows:
        text = (
            " ".join(
                [
                    row["id"],
                    row.get("title", ""),
                    row["status"],
                    *row["services"],
                    *row["regions"],
                ]
            )
            .replace("-", " ")
            .casefold()
        )
        if all(term in text for term in terms):
            matches.append(row)
    return {
        "matched": len(matches),
        "results": matches[offset : offset + 10],
        "next_offset": offset + 10 if offset + 10 < len(matches) else None,
    }


def handler(event, context):
    if "topic" in event:
        topic = event["topic"]
        offset = event.get("offset", 0)
        if not isinstance(topic, str) or len(topic) > 160 or type(offset) is not int:
            raise ValueError(
                "Provide a topic up to 160 characters and an integer offset"
            )
        payload = json.loads(Path(__file__).with_name("vocabulary.json").read_text())
        results, matched = search_records(
            topic, payload["sources"], payload["landings"], 1, offset
        )
        return {
            "source_count": len(payload["sources"]),
            "matched": matched,
            "results": results,
            "next_offset": offset + 1 if offset + 1 < matched else None,
        }
    rows = json.loads(Path(__file__).with_name("announcements.json").read_text())
    return search(rows, event.get("query", ""), event.get("offset", 0))
