# Managed Context — AWS reference architecture

> **POC:** a browser-based release explorer and a credential-free MCP search tool share a curated announcement snapshot. The private AWS Context graph is used for citation verification.

A reference architecture for **managed context infrastructure**: a continuously maintained, source-grounded,
permission-aware knowledge layer that any MCP-compatible agent can consume, whichever agent harness it runs in.

The first demonstrator turns the fragmented stream of **AWS re:Invent 2026** announcements, docs, pricing and regional
availability into a coherent context graph, built on **AWS Context**, **Amazon Bedrock Managed Knowledge Bases**,
**S3 Tables** and **Amazon Bedrock AgentCore Gateway**.

It's built to answer questions like:
- Which services announced at re:Invent are generally available today, and which are in European regions?
- What do they actually cost, and in what pricing units?
- What official sources support that, and where do those sources disagree?
- Which of these announcements are relevant to *my* AWS estate?

The product is the maintained context, not the MCP endpoint. MCP is just the interface. See [docs/spec.md](docs/spec.md).

### Open the public explorer

[Open the live AWS Release Radar](https://d354agpjg3pb79.cloudfront.net/). For your own deployment, use the `WebsiteUrl` output of `PublicRadar`. Search by service, release status or region; expand a card to inspect the original source and provenance. The **Graph citation verified** filter selects announcements whose source version and hash matched a successful private graph retrieval. Open **Connect an MCP client** for the public streamable HTTP endpoint. The public search reads the published snapshot rather than exposing a raw Context tool or generating an answer on every request.

To publish from an existing deployment, run from the repository root:

```sh
mkdir -p build
uv run --locked python scripts/verify_context_retrieval.py > build/verified-questions.jsonl &&
uv run --locked python scripts/build_public_snapshot.py --verification build/verified-questions.jsonl &&
npx --no-install cdk deploy PublicRadar -c publicAsset=build/public-poc
```

The build reads the registered announcements and their matching S3 sidecars. Only the curated fields and official source links go into the public assets. Run `uv run --locked python scripts/verify_public_poc.py "$WEBSITE_URL"` to check the deployed page, MCP discovery and a cited search without AWS credentials.

## Architecture (proposed)

```
Sources                Ingestion                 Storage              Knowledge                 Service / Consumption
─────────              ─────────                 ───────              ─────────                 ─────────────────────
What's New JSON  ┐                               S3 (versioned)       Bedrock Managed KB ──┐
News Blog RSS    ├──► fetch → normalise →  ──►   markdown + .metadata ──► (documents)       │
re:Invent brief  │    dedupe → version            sidecars                                  ├─► AWS Context ─► our MCP server ─► AgentCore Gateway ─► any agent
Docs (.md)       ┘                                                                          │   agent context    (curated,        (no-auth + WAF,
Price List API   ┐                               S3 Tables  ────────────► Glue catalog ─────┘   + ontology       read-only,        rate limits)
Regional table   ├──► load structured facts ──►  (prices, regions,       (free to graph,                         citations)
SSM params       ┘                                status, sources)        ExecuteSql)
```

| Layer | Implementation |
|---|---|
| Sources | AWS What's New, News Blog, re:Invent briefing, docs (markdown), Price List API, regional table, SSM |
| Ingestion | Python pipeline: discovery, fetch, normalise, dedupe, content hashing, provenance sidecars |
| Storage | S3 (documents, versioned) and S3 Tables (structured facts) |
| Knowledge | Bedrock Managed Knowledge Base and AWS Context (graph, ontology, curation) |
| Service | Engine-independent tool layer, cross-account federation, caching, budget controls |
| Consumption | Public read-only MCP via AgentCore Gateway; private MCP for customer deployments |

Design decisions are in [docs/decisions.md](docs/decisions.md). Research and citations are in [docs/research/](docs/research/).

See [document ingestion](CONTRIBUTING.md#document-ingestion) to validate the corpus locally or write it to an approved S3 bucket.

## Milestones

| | Deliverable | Status |
|---|---|---|
| M1 | Verified AWS service access, pricing, working ingestion | 🟡 Access and pricing verified; ingestion not started |
| M2 | Graph-backed retrieval with a conventional retrieval baseline | ⚪ |
| M3 | Public MCP demonstrator with citations and usage instrumentation | ⚪ |
| M4 | Private sandbox-account graph and customer-specific queries | ⚪ |
| M5 | Repeatable customer-account deployment and lifecycle | ⚪ |
| M6 | Commercial packaging from measured unit economics | ⚪ |

## Content and licensing note

This repository holds **code, the source registry, the ontology and evaluation sets only**. It doesn't redistribute AWS
content. Each deployment fetches its own corpus into its own S3 bucket. AWS documentation is CC-BY-SA-4.0. Other AWS
web content is subject to the [AWS Site Terms](https://aws.amazon.com/terms/).

AWS service behaviour and prices described here were observed on the dates shown in each research note, and may have
changed since.
