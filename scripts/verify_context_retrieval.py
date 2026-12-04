"""Run a bounded private graph smoke test without printing corpus text or internal URIs."""

import argparse
import json
from pathlib import Path
from time import monotonic
from urllib.parse import unquote

import boto3
from botocore.config import Config

from ingest.sources import DOCUMENT_TYPES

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
        if item["name"] == "release-radar-corpus"
    ]
    graph = context["id"]
    knowledge = {
        o["OutputKey"]: o["OutputValue"]
        for o in session.client("cloudformation").describe_stacks(
            StackName="CorpusKnowledge"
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
    agent = session.client("bedrock-agent")
    kb_id = knowledge["KnowledgeBaseId"]
    ds_id = knowledge["DocumentDataSourceId"]
    kb_arn = agent.get_knowledge_base(knowledgeBaseId=kb_id)["knowledgeBase"][
        "knowledgeBaseArn"
    ]
    graph_mappings = client.get_agent_context(agentContextId=graph)[
        "connectionMappings"
    ]
    mapped = [
        client.get_connection(connectionId=m["connectionId"].split("/")[-1])[
            "dataSource"
        ]
        for m in graph_mappings
    ]
    catalog_arn = session.client("glue").get_catalog(
        CatalogId="s3tablescatalog/managed-context-facts"
    )["Catalog"]["ResourceArn"]
    if sorted(s["location"]["arn"] for s in mapped) != sorted([kb_arn, catalog_arn]):
        raise RuntimeError(
            "Graph mappings do not match the dedicated KB and facts catalog"
        )
    allowed = {
        f"s3://{bucket}/current/{i}.md"
        for i, v in registry["sources"].items()
        if v["type"] in DOCUMENT_TYPES
    }
    documents = [
        d
        for page in agent.get_paginator("list_knowledge_base_documents").paginate(
            knowledgeBaseId=kb_id, dataSourceId=ds_id
        )
        for d in page["documentDetails"]
    ]
    if {d["identifier"]["s3"]["uri"] for d in documents} != allowed or any(
        d["status"] != "INDEXED" for d in documents
    ):
        raise RuntimeError("Indexed inventory does not match the registered documents")

    def document_uri(item):
        uri = item.get("documentId")
        node = item.get("nodeId", "")
        if node.startswith("document:"):
            prefix = f"{kb_id}:{ds_id}:"
            decoded = unquote(node.removeprefix("document:"))
            if not decoded.startswith(prefix):
                raise RuntimeError(
                    "Graph document node is outside the dedicated connector"
                )
            uri = decoded.removeprefix(prefix)
        if uri is not None and uri not in allowed:
            raise RuntimeError("Unregistered graph document reference")
        return uri

    hits = client.search_agent_context(
        agentContextId=graph, query="AWS Context", searchType="AUTO", maxResults=10
    )
    for hit in hits["items"]:
        document_uri(hit)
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
    for hit in neighbors["items"]:
        document_uri(hit)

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
            document_uri(ref)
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
