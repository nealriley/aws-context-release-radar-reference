"""Run a bounded private graph smoke test without printing corpus text or internal URIs."""

import argparse
import json
from pathlib import Path
from time import monotonic

import boto3
from botocore.config import Config

QUESTIONS = {
    "aws-context-is-now-generally-available": "Where was AWS Context generally available at launch?",
    "aws-assurance-ga": "What release status did the AWS Assurance launch announcement report?",
    "amazon-athena-now-powered-by-duckdb": "What release status did the Athena powered by DuckDB announcement report?",
    "amazon-ec2-c9gd-instances-additional-regions": "Which additional regions were named for EC2 C9gd instances?",
}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--question", choices=QUESTIONS, action="append")
    args = parser.parse_args()
    registry = json.loads(Path("registry/corpus.json").read_text())
    session = boto3.Session(region_name="us-east-1")
    client = session.client(
        "context", config=Config(read_timeout=150, retries={"total_max_attempts": 1})
    )
    (context,) = [
        item
        for page in client.get_paginator("list_agent_contexts").paginate()
        for item in page["items"]
        if item["name"] == "release-radar"
    ]
    graph = context["id"]
    knowledge = {
        o["OutputKey"]: o["OutputValue"]
        for o in session.client("cloudformation").describe_stacks(
            StackName="Knowledge"
        )["Stacks"][0]["Outputs"]
    }
    sources = {
        item["dataSourceId"]
        for page in session.client("bedrock-agent")
        .get_paginator("list_data_sources")
        .paginate(knowledgeBaseId=knowledge["KnowledgeBaseId"])
        for item in page["dataSourceSummaries"]
    }
    if sources != {knowledge["DocumentDataSourceId"]}:
        raise RuntimeError(
            "KB source inventory is not limited to the project connector"
        )
    outputs = session.client("cloudformation").describe_stacks(StackName="Storage")[
        "Stacks"
    ][0]["Outputs"]
    bucket = next(
        o["OutputValue"] for o in outputs if o["OutputKey"] == "DocumentBucketName"
    )
    s3 = session.client("s3")
    hits = client.search_agent_context(
        agentContextId=graph, query="AWS Context", searchType="AUTO", maxResults=10
    )
    node = next(hit["nodeId"] for hit in hits["items"] if hit.get("nodeId"))
    neighbors = client.traverse_agent_context(
        agentContextId=graph,
        nodeId=node,
        traversalStrategy={"direction": "BOTH", "maxDepth": 1},
        maxResults=10,
    )
    print(
        json.dumps(
            {
                "search_hits": len(hits["items"]),
                "traversal_items": len(neighbors["items"]),
            }
        )
    )
    if neighbors.get("authorizationRequired"):
        raise RuntimeError("Traversal requires additional authorization")

    failed = []
    for identifier in dict.fromkeys(args.question or QUESTIONS):
        source_id = registry["announcements"][identifier]["announcement_source"]
        key = f"current/{source_id}.md"
        started = monotonic()
        result = client.agentic_retrieve(
            agentContextId=graph,
            messages=[
                {
                    "role": "USER",
                    "content": QUESTIONS[identifier]
                    + " Use the launch announcement and cite it.",
                }
            ],
            retrievalConfiguration={"maxIterations": 4},
        )
        refs = {
            ref.get("documentId")
            for citation in result.get("citations", [])
            for ref in citation["references"]
        }
        matched = bool(result.get("answer")) and f"s3://{bucket}/{key}" in refs
        report = {
            "question": identifier,
            "expected_document_cited": matched,
            "seconds": round(monotonic() - started, 2),
        }
        if matched:
            with s3.get_object(Bucket=bucket, Key=key + ".metadata.json")[
                "Body"
            ] as body:
                attrs = json.load(body)["metadataAttributes"]
            for field in (
                "source_url",
                "source_version",
                "content_sha256",
                "retrieved_at",
                "published_at",
            ):
                value = attrs[field]["value"]
                report[field] = value.get("stringValue", value.get("numberValue"))
            if report["source_url"] != registry["sources"][source_id]["url"]:
                raise ValueError(f"{identifier}: citation URL does not match registry")
        else:
            failed.append(identifier)
        print(json.dumps(report), flush=True)
    if failed:
        raise SystemExit(f"Missing expected citations: {', '.join(failed)}")


if __name__ == "__main__":
    main()
