# Managed Context — AWS reference architecture

> **POC:** a browser-based release explorer and a credential-free MCP search tool share the official English AWS What’s New release-window inventory. The private AWS Context graph is used for citation verification.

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

The catalog covers all 421 directory entries observed for November 17–December 4, 2026 UTC. The build preserves official headlines and publication dates; 60 entries also have curated facts backed by S3 sidecars. An empty `query` to `radar___search_announcements` lists the catalog in pages of ten; pass `next_offset` as `offset` to continue. Inclusion in the date window does not establish re:Invent affiliation. Only the curated fields and official source links go into the public assets. Run `uv run --locked python scripts/verify_public_poc.py "$WEBSITE_URL"` to check the deployed page, MCP discovery and a cited search without AWS credentials.

For the broader release window, open the [source vocabulary explorer](https://d354agpjg3pb79.cloudfront.net/vocabulary.html) or call `radar___search_vocabulary` on the same MCP endpoint with `{"topic":"Aurora PostgreSQL S3 Tables"}`. It returns a citing record, related pages, source roles and landing checks. Pass `next_offset` as `offset` with the same topic for the next match. These discovery records are distinct from curated releases. The [same index](registry/README.md#explore-one-layer-of-referenced-vocabulary) also works offline.

## How the deployed POC works

| Path | Implementation |
|---|---|
| Documents | The ingestion pipeline writes normalized Markdown and provenance sidecars to S3. The dedicated Bedrock Managed KB indexes the 121 registered documents. |
| Structured facts | Six Iceberg tables hold services, announcements, sources, availability, release status and prices. Athena and the private application role can query them. Price coverage is sampled, not a complete inventory of SKUs. |
| Private graph | AWS Context maps the dedicated KB and the project’s Glue catalog. A bounded smoke test checks the source inventory and resolves graph citations against the registered documents. |
| Public snapshot | The build joins the complete directory inventory to source provenance and overlays curated records where available. Successful graph checks can mark individual citations as verified. Publishing is explicit; a private ingestion run does not update the public site. |
| Public access | CloudFront serves the browser explorer. AgentCore Gateway offers `search_announcements` and `search_vocabulary` from a single read-only Lambda over the same published data. The gateway has an IP rate rule; the public function has no graph or KB read permissions. |

Design decisions are in [docs/decisions.md](docs/decisions.md). Research and citations are in [docs/research/](docs/research/).

See [document ingestion](CONTRIBUTING.md#document-ingestion) to validate the corpus locally or write it to an approved S3 bucket.

## Milestones

| | Deliverable | Status |
|---|---|---|
| M1 | Verified AWS service access, pricing, working ingestion | Working document and structured-fact ingestion |
| M2 | Graph-backed retrieval with a conventional retrieval baseline | Private graph and managed retrieval verified; comparative evaluation pending |
| M3 | Public MCP demonstrator with citations and usage instrumentation | Public browser and MCP search live; unit-cost instrumentation pending |
| M4 | Private sandbox-account graph and customer-specific queries | ⚪ |
| M5 | Repeatable customer-account deployment and lifecycle | ⚪ |
| M6 | Commercial packaging from measured unit economics | ⚪ |

## Content and licensing note

The repository contains project code, configuration, research notes, source metadata and the ontology. It doesn't redistribute fetched AWS
content. Each deployment fetches its own corpus into its own S3 bucket. AWS documentation is CC-BY-SA-4.0. Other AWS
web content is subject to the [AWS Site Terms](https://aws.amazon.com/terms/).

AWS service behaviour and prices described here were observed on the dates shown in each research note, and may have
changed since.
