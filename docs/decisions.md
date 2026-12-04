# Architecture decisions

A lightweight decision log. Status values: **Proposed**, **Accepted** or **Superseded**.

---

## D1. The consumer interface is independent of the knowledge engine
**Status:** Accepted (from spec §4)

Consumers see our tool and API contract, never raw `context___*` or `bedrock-agent-runtime` shapes. A thin
"knowledge engine" adapter interface sits behind it. AWS Context is the first implementation, and the Managed KB and
Neptune-based alternatives must be swappable behind it.

## D2. Primary region: us-east-1, with eu-west-1 as the EU variant
**Status:** Proposed

AWS Context, Managed KB, AgentCore and the Price List API all live there. Context doesn't allow cross-Region sources, so
the whole stack for one deployment sits in a single region.

## D3. Two ingestion paths: documents through Managed KB, facts through S3 Tables
**Status:** Proposed

- **Documents** (announcements, blog posts, docs pages) are fetched by our pipeline, normalised to markdown, and written to S3
  with `.metadata.json` provenance sidecars. A Managed KB (S3 connector) feeds a Context `BEDROCK_KNOWLEDGE_BASE` connection.
- **Structured facts** (prices, regional availability, release status, source registry) are loaded into **S3 Tables**. A
  `GLUE_DATA_CATALOG` connection makes the graph free and exact through `ExecuteSql`.

The KB web crawler isn't used: it can't attach our provenance metadata.

## D4. The corpus is never committed to git
**Status:** Accepted

AWS Site Terms restrict redistributing What's New, blog and pricing text. The repo holds code, the source registry, the
ontology and evaluation question sets. Each deployer fetches the corpus into their own S3 bucket.

## D5. Public MCP: our own curated server behind AgentCore Gateway (no-auth) and WAF
**Status:** Proposed

Context's hosted MCP needs SigV4 and exposes write and curation tools, so it isn't the public interface.
Instead we run our own stateless streamable-HTTP MCP server with a small read-only tool set, behind an AgentCore Gateway with
`authorizerType=NONE`. Abuse controls:
- WAF rate-based rules
- Gateway rate limits
- response caching
- a daily agent-unit budget circuit breaker

Every tool response carries citations (source URL, publication date, retrieval date, version).

## D6. Federation happens in the service layer
**Status:** Proposed

Context has no multi-context query. A customer deployment reads the public context through a cross-account resource
policy, and queries its own private context. Our service layer merges results. Customer data never enters the provider
account.

## D7. Claims and contradictions are first-class graph entities
**Status:** Proposed (from spec §9)

The ontology separates `Announcement`, `AvailabilityStatement`, `PriceStatement`, `PerformanceClaim` and
`IndependentMeasurement`, each linked to a `Source` with dates and a version. Changed or conflicting facts become new
statements, never overwrites. Context change sets and curation policies are the review gate.

## D8. Language and IaC
**Status:** Accepted.

Use **Python** for ingestion, the MCP server and evaluation (it matches the MCP Python SDK v2 and Strands), and **AWS CDK in
Python** for infrastructure, so it's one language for contributors.

## D9. Store current documents and immutable content versions in separate prefixes

The Managed Knowledge Base connector will index `current/`. Keep each distinct normalized Markdown document and its first observed provenance in `versions/<source-id>/<sha256>.md` and its sidecar. S3 keeps the explicit history while the bucket lifecycle expires redundant noncurrent versions under `current/` after 90 days. Retain the bucket on stack deletion.

Publish a complete archival pair before updating the current pair. Use a single writer and run Bedrock sync only after successful ingestion because the two S3 objects publish separately. A rerun repairs an interrupted publication. [Managed Knowledge Base S3 connector](https://docs.aws.amazon.com/bedrock/latest/userguide/kb-managed-ds-s3.html)
## D10. Serve a curated snapshot for the first public demonstration
**Status:** Accepted for the initial web POC.

CloudFront serves the explorer from a private S3 origin. AgentCore Gateway exposes one read-only Lambda tool over the same snapshot. Public requests require no credentials, cannot submit SQL or prompts, and cause no Context agent-unit or KB retrieval charges. A regional WAF rate rule limits gateway calls by IP and Lambda concurrency is capped. CloudFront, Gateway, WAF and Lambda still have normal infrastructure charges. Site Terms review for this surface follows D4: publish structured observations, citations and hashes only; no fetched AWS excerpts or generated corpus summaries.
