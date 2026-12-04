"""Inspect, recreate or remove only the private release-radar-corpus agent context."""

import argparse
import time

import boto3

NAME = "release-radar-corpus"
PROJECT = "managed-context"


def items(client, operation, **kwargs):
    for page in client.get_paginator(operation).paginate(**kwargs):
        yield from page["items"]


def unique(records, name):
    matches = [r for r in records if r["name"] == name]
    if len(matches) != 1:
        raise RuntimeError(f"Expected one {name}, found {len(matches)}")
    return matches[0]


def expected_mappings(session, client):
    outputs = session.client("cloudformation").describe_stacks(
        StackName="CorpusKnowledge"
    )["Stacks"][0]["Outputs"]
    outputs = {o["OutputKey"]: o["OutputValue"] for o in outputs}
    kb = session.client("bedrock-agent")
    kb_id = outputs["KnowledgeBaseId"]
    sources = [
        s["dataSourceId"]
        for page in kb.get_paginator("list_data_sources").paginate(
            knowledgeBaseId=kb_id
        )
        for s in page["dataSourceSummaries"]
    ]
    if sources != [outputs["DocumentDataSourceId"]]:
        raise RuntimeError("Dedicated KB connector inventory changed")
    kb_arn = kb.get_knowledge_base(knowledgeBaseId=kb_id)["knowledgeBase"][
        "knowledgeBaseArn"
    ]
    catalog = session.client("glue").get_catalog(
        CatalogId="s3tablescatalog/managed-context-facts"
    )["Catalog"]["ResourceArn"]
    seed = unique(items(client, "list_ontologies"), "Release Radar seed")
    if seed["status"] != "PUBLISHED":
        raise RuntimeError("Release Radar seed is not published")
    connections = list(items(client, "list_connections"))
    mappings = []
    for name, arn, ontology in (
        ("release-radar-corpus-documents", kb_arn, seed["arn"]),
        (
            "release-radar-facts-reader",
            catalog,
            client.get_ontology(ontologyId="data")["arn"],
        ),
    ):
        connection = unique(connections, name)
        if (
            connection["status"] != "ACTIVE"
            or connection["dataSource"]["location"]["arn"] != arn
        ):
            raise RuntimeError(f"{name}: unexpected source or status")
        mappings.append(
            {
                "connectionId": connection["id"],
                "ontologyMappings": [{"ontologyId": ontology}],
            }
        )
    return mappings


def mapping_keys(mappings):
    return sorted(
        (m["connectionId"].split("/")[-1], o["ontologyId"].split("/")[-1])
        for m in mappings
        for o in m["ontologyMappings"]
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "action", choices=("inspect", "create", "delete"), default="inspect", nargs="?"
    )
    parser.add_argument(
        "--confirm-id", help="Exact graph ID printed by inspect; required for deletion"
    )
    args = parser.parse_args()
    session = boto3.Session(region_name="us-east-1")
    client = session.client("context")
    mappings = expected_mappings(session, client)
    graphs = [g for g in items(client, "list_agent_contexts") if g["name"] == NAME]
    if len(graphs) > 1:
        raise RuntimeError("Ambiguous corpus graph name")
    if not graphs:
        if args.action != "create":
            print("Corpus graph absent")
            return
        graph = client.create_agent_context(
            name=NAME,
            description="Isolated public-source release radar corpus",
            connectionMappings=mappings,
            entityResolutionConfig={"status": "DISABLED"},
            traceAnalysisConfig={"status": "DISABLED"},
            tags={"project": PROJECT},
        )
    else:
        graph = graphs[0]
    graph_id = graph["id"]
    for _ in range(60):
        graph = client.get_agent_context(agentContextId=graph_id)
        if graph["status"] != "CREATING":
            break
        time.sleep(5)
    tags = client.list_tags_for_resource(resourceArn=graph["arn"])["tags"]
    if (
        graph["status"] != "ACTIVE"
        or tags.get("project") != PROJECT
        or mapping_keys(graph["connectionMappings"]) != mapping_keys(mappings)
    ):
        raise RuntimeError("Graph status, ownership or mappings differ from expected")
    if args.action == "delete":
        if args.confirm_id != graph_id:
            parser.error("Deletion requires the exact verified --confirm-id")
        client.delete_agent_context(agentContextId=graph_id)
        for _ in range(60):
            try:
                client.get_agent_context(agentContextId=graph_id)
            except client.exceptions.ResourceNotFoundException:
                print("Corpus graph deleted")
                return
            time.sleep(5)
        raise RuntimeError("Deletion requested; disappearance not yet verified")
    policies = {
        p["name"]
        for p in items(client, "list_curation_policies", agentContextId=graph_id)
    }
    if args.action == "create":
        if "Review-trace-and-grounding-changes" not in policies:
            raise RuntimeError("Missing grounding review policy")
        review = "Review-release-radar-entity-merges"
        if review not in policies:
            policy = unique(items(client, "list_curation_policies"), review)
            client.associate_curation_policy(
                agentContextId=graph_id, curationPolicyId=policy["id"]
            )
            if review not in {
                p["name"]
                for p in items(
                    client, "list_curation_policies", agentContextId=graph_id
                )
            }:
                raise RuntimeError("Entity merge review policy not attached")
        if graph["entityResolutionConfig"]["status"] != "ENABLED":
            client.update_agent_context(
                agentContextId=graph_id, entityResolutionConfig={"status": "ENABLED"}
            )
    print(f"ACTIVE {NAME} {graph_id}; verified both source mappings")


if __name__ == "__main__":
    main()
