# AWS Context: API surface and availability

**Observed:** 2026-12-01, AWS CLI v2.43.1, from a test account signed in through IAM Identity Center.
**Method:** CLI service model (`aws context help`, `--generate-cli-skeleton`) and live `ListAgentContexts` calls.
This file covers what the API itself shows. Pricing, launch status and documentation claims are in
[aws-context-service.md](aws-context-service.md).

## What it is (from the service model)

> AWS Context connects to your data where it already lives and builds an *agent context* that maps
> your business — what terms mean, how numbers are calculated, which rules apply.

Core resources:

| Resource | Purpose |
|---|---|
| **Connection** | A link to a data source, with an optional sync schedule (`HOURLY`/cron) and an ingestion role |
| **Agent context** | A graph built over one or more connections, each mapped to ontologies, with data filters and extraction depth |
| **Ontology** | Node and edge types. Created from **OWL (Turtle)**, or *induced* from PDF / TXT / Markdown documents with an optional seed ontology and prompt. Induced drafts are published in the console. |
| **Curation policy / proposal** | Governs which changes are held for human review rather than applied automatically, with optional auto-reject timeout |
| **Change set** | A recorded, reviewable set of changes to an agent context |
| **Task** | Async import of data dictionaries, verified queries (CSV) or ontologies into a context |
| **Resource policy** | A resource-based policy on an agent context that grants **other AWS accounts** access to its operations |
| **Trace** | `PutTrace` takes agent execution traces (OTEL) so Context can learn reusable knowledge and skills |

### Data source types (`create-connection --data-source type`)

- `GLUE_DATA_CATALOG`: the Glue catalog, or a Glue connection that fronts a federated AWS source
- `BEDROCK_KNOWLEDGE_BASE`: an Amazon Bedrock knowledge base
- `DATABRICKS`, `SNOWFLAKE`: third-party catalogs through Glue connections

There's **no direct S3 or web source**. Unstructured documents arrive through a Bedrock Knowledge Base,
and structured data through Glue tables.

If a KB is encrypted with a customer managed KMS key, the caller must acknowledge
`CUSTOMER_MANAGED_KEY`: Context stores ingested data under **AWS owned keys**. This matters for the
data-sovereignty pitch in customer-owned deployments.

### Retrieval operations

| Operation | Behaviour |
|---|---|
| `SearchAgentContext` | Ranked entities. `searchType`: `KEYWORD` (BM25), `SEMANTIC` (vectors) or `AUTO` (keyword first, then semantic). Metadata filters support eq/ne/gt/lt/in/and. |
| `TraverseAgentContext` | Neighbours of a seed node by edge type, direction and max depth, with hop distance and connecting edges |
| `AgenticRetrieve` | Natural-language question → ranked `retrievedContext`. Context searches and traverses iteratively up to `maxIterations`. A streaming variant (`AgenticRetrieveStream`) also returns a generated answer. |
| `ExecuteSql` | One read-only SQL query over a connection's Glue tables. Results larger than 5 MiB fail. |

### Agent-context features worth noting

- `entityResolutionConfig`: built-in entity resolution, so services named differently across sources can resolve to one entity
- `trustedIdentitySources` / `workforceSignInConfig`: Identity Center integration for end-user identity
- `accessControlConfig` on tasks and traces: per-principal ALLOW lists, i.e. document-level permissions
- `dataFilter` per connection: include/exclude tags, `createdAfter`/`updatedAfter`, file type, max document size

## Regional availability (live probe, this account)

| Region | Result |
|---|---|
| us-east-1 | ✅ Works |
| us-west-2 | ✅ Works |
| eu-west-1 | ✅ Works |
| eu-west-2, eu-central-1, ap-southeast-2, ap-northeast-1 | ⚠️ Endpoint exists; returns "AWS Context is not enabled for this account" |
| us-east-2, eu-north-1 | ❌ No endpoint |

**Open question:** is the "not enabled" response an opt-in, an allowlist, or a staged rollout?
**Implication:** us-east-1 is the primary region. eu-west-1 is the EU option.

## Pricing (AWS Price List Query API, service code `AWSContext`)

Retrieved 2026-12-01 with `aws pricing get-products --service-code AWSContext`. Price list entries exist **only** for
us-east-1, us-west-2 and eu-west-1, which matches the live probe. Identical in all three:

| Dimension | Tier | Price |
|---|---|---|
| Agent Operation | Trial | $0.00 / Agent Unit |
| Agent Operation | Included | $0.00 / Agent Unit |
| Agent Operation | Paid | **$0.04 / Agent Unit** |
| Graph Storage | Included | $0.00 / GB-month |
| Graph Storage | Paid | **$5.00 / GB-month** |

The price list `group` attribute is **"Quick Suite"**, so Context appears to be billed alongside or inside Amazon Quick Suite.

**Still open (spec §12, Q1):**
- What one *Agent Unit* is: per operation? per iteration of `AgenticRetrieve`? token-weighted?
- What the Trial and Included allowances are, and what triggers "Included" (a Quick Suite subscription?).
- Whether underlying Bedrock KB retrieval, model inference and Glue/Athena SQL are billed **separately** on top.
  They almost certainly are; to confirm.

Measure empirically in M1/M2: run fixed question sets and reconcile against Cost Explorer usage types
(`*-AWS-Context:Consumption-based:Agent-Operation:*`).

## Implications for this architecture

1. **Unstructured path:** source documents → S3 → Bedrock Knowledge Base → Context connection (`BEDROCK_KNOWLEDGE_BASE`).
2. **Structured path:** pricing and regional availability as Parquet/CSV in S3 → Glue tables → Context connection
   (`GLUE_DATA_CATALOG`) → `ExecuteSql` for exact answers ("what's the price per unit in eu-west-1").
3. **Ontology:** author a seed ontology in Turtle (Service, Feature, Announcement, Release status, Price,
   Region, Source, Claim), then use induction over the corpus to propose extensions, with curation policies as the review gate.
4. **Public access:** there's no anonymous access. Resource policies only grant *AWS accounts*. A public,
   credential-free MCP endpoint therefore needs our own front door that calls Context with a service role.
5. **Federation (spec §3, §12):** cross-account resource policies give one natural pattern: a customer-account
   agent calls the public context in the provider account *and* its own private context. Query-time
   federation then happens in our service layer, not inside Context. No native multi-context query has been seen in the API.
6. **Provenance (spec §9):** sources as first-class entities, and announcement vs. confirmed availability vs. price
   vs. claim, are ontology design work. Change sets and curation proposals are a candidate mechanism for
   "record contradictions rather than overwrite".
