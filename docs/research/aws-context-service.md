# AWS Context: service facts (docs, pricing, launch)

**Researched:** 2026-12-01.

**Labels:**
- **[C]** confirmed in official AWS docs or pricing pages
- **[CL]** claimed in marketing or blogs
- **[U]** unknown

The API-level view and live probe results are in [aws-context-api.md](aws-context-api.md).

## Status
- Teased as "coming soon" at AWS Summit New York, June 2026 **[CL]**
  ([ML Blog](https://aws.amazon.com/blogs/machine-learning/context-intelligence-for-your-data-and-ai-agents-at-scale/)).
- **GA on 2026-12-01** **[C]** ([What's New](https://aws.amazon.com/about-aws/whats-new/2026/12/aws-context-is-now-generally-available/)).
  - **Still in preview:** ontologies, learning from agent feedback, and SageMaker AI / streaming / Databricks / Snowflake connections.
  - "Context for code" is due early 2027 **[CL]**
    ([aboutamazon](https://www.aboutamazon.com/news/aws/aws-context-launches-free-context-graph-creation)).
- The graph is stored in **Neptune Analytics**, which AWS manages **[C]**.
  - It indexes metadata and documents without moving source data.
  - It queries sources live when an answer needs the actual data.

## Regions [C]
- us-east-1, us-west-2, eu-west-1. This matches our live probe and the Price List API.
- **No cross-Region access.** Sources, Glue connections and KBs must be in the same Region as the Agent Context.

## Pricing and metering [C] ([pricing](https://aws.amazon.com/data/context/pricing/))

**Agentic operations: $0.04 per agent-unit**
- One meter covers creation, curation, retrieval and feedback agents, plus search and traversal.
- **Model inference is bundled** into the unit.
- Consumption depends on the "response mode".

**Approximate units per call** (from AWS's worked example):

| Operation | Agent-units/call | Cost/call |
|---|---|---|
| AgenticRetrieve | ~0.83 | ~$0.033 |
| Search | ~0.19 | ~$0.0076 |
| Traverse | ~0.03 | ~$0.0012 |

**Graph storage (in-memory): $5 per GB-month**, metered hourly.

**Free:**
- Graph creation and storage from first-party structured sources, with no node limit: Aurora, RDS, DynamoDB, Redshift,
  Athena, **S3 general purpose and table buckets**, "and more".
- **Not free:** graphs built from documents (e.g. via a KB) use agent-units, and their storage is billed.

**Trial:** a one-time 3,750 agent-units (about $150) in the first 30 days. AWS equates this to roughly 2,700 agentic retrievals,
20k searches or 125k traversals.

**Budgets** in agent-units are "coming soon".

**The pricing page contradicts itself:**
- It says both "billed per second" and "billed per agentic operation".
- One example says "10 free agent units" while elsewhere the trial is 3,750.

**[U]:**
- an ExecuteSql price
- whether underlying Athena scans, Redshift compute or KB retrieval are billed separately (very likely yes for KB Retrieve
  at $1/1k on Managed KB; to measure)

## Data sources [C]

**Queryable structured sources:**
- Glue Data Catalog tables, S3 Tables
- Redshift, DynamoDB, Aurora PG, RDS Oracle (through Glue connections)
- Databricks, Snowflake (preview)

**Metadata-only sources:**
- Athena workgroups
- S3 general purpose buckets (bucket level only)
- SageMaker, Schema Registry, MSK, Kinesis, Firehose
- RDS MySQL/PG/MariaDB/SQL Server

**Unstructured sources:**
- Only through **Bedrock Managed Knowledge Bases**.
- Ingestion uses **ontology-guided extraction**, and document ACLs are copied onto graph nodes.

**Limits:**
- 20 connections per Agent Context
- **20 Agent Contexts per account**
- ExecuteSql reads only Glue/S3/S3 Tables/Hive in the same account

## Ontology [C] (the ontology feature is in preview)

**Format:** OWL in Turtle. RDFS, SKOS, SHACL (rules) and Dublin Core are allowed. There are three built-in ontologies:
Data, Enterprise, Business Process.

**Lifecycle:**
- Draft → Published (1.0.0, **immutable**) → Deleted.
- Changing a published ontology means a new ontology, not a new version.

**Induction:**
- Inputs: documents, plus an optional published seed ontology and a prompt.
- Output: always a new DRAFT, which a person reviews and publishes.
- It can't extend a built-in ontology.

**Grounding** proposes `MAPPED_TO` links from classes to Glue tables and columns.

**Entity resolution** proposes merges into canonical nodes.

**Curation:**
- Every change is a changeset: ingestion, grounding, entity resolution, API edits, feedback.
- Policies auto-apply, hold or discard each one. By default grounding is held.

**Limits:**
- 2 MB / 2,048 classes / 200k triples per ontology; 400 ontologies per account.
- **For KB extraction: 400 KB, 128 classes, 49 properties per class.** Our ontology has to stay within this.

## Access and sharing [C]

**Cross-account consumption:**
- Granted by a **resource policy** on the Agent Context.
- Grantable actions: Search, Traverse, GetAgentContextData/Statistics, AgenticRetrieve(Stream), ExecuteSql.
- The caller also needs an identity policy in its own account.
- No NotAction/NotResource.

**Cross-account sourcing** is supported (same Region).

**Public or anonymous access: not documented [U].** Every query is evaluated under the caller's IAM and Lake Formation permissions.
Trusted identity propagation, IdC, Okta and Entra SSO are supported. Catalog metadata is *not* filtered per user; KB nodes are.

**Federation across Agent Contexts: not documented [U].**
- Connections, ontologies and curation policies can be *reused* across contexts.
- Each query names a single `agentContextId`.
- So **federation has to be done in our service layer.**

## Agent integrations [C]

**AWS-hosted MCP endpoint:** `https://context-mcp.<region>.api.aws/mcp`
- Streamable HTTP, **SigV4** (service `context-mcp`, through `mcp-proxy-for-aws`); optional IdP OAuth.
- Tools are `context___*`: search, traverse, agentic retrieve, ExecuteSql, RetrieveKnowledgeBase, changesets, curation
  proposals, PutTrace.
- `tools/list` is paginated (4 tools on page 1).

**Other integrations:**
- An Agent Context can be an **AgentCore Gateway target**.
- Strands via MCPClient.
- Configs documented for Claude Code, Claude Agent SDK, Kiro and Cursor.

## Quotas [C] (not in Service Quotas yet; raise them through Support)

| Operation | Limits |
|---|---|
| Search | maxResults 50; 30 s |
| Traverse | depth 1–3; 1,000 results; 10 s |
| AgenticRetrieve | 2–50 iterations; 100 s budget; stream closes at 300 s |
| ExecuteSql | 1–10 tables; 50k rows (silently truncated); 5 MiB; 30 s; **2 concurrent queries per account** |
| MCP request body | 1 MiB |

## Design consequences

1. **Structured data is free to graph.** Load pricing and regional availability into **S3 Tables** (or Glue/Athena), so
   price and region facts cost nothing to graph and are exact through ExecuteSql.
2. **Documents cost money to graph.** Announcements, blogs and docs go into a **Managed KB**, and ingestion uses agent-units.
   Keep the corpus bounded (50–100 announcements) and measure.
3. **Ontology limits for KB extraction (128 classes, 49 properties per class)** are generous for our domain but need to be designed
   for. Ontologies are immutable once published, so iterate in Draft.
4. **A public MCP has to be our own front door:** AgentCore Gateway with `authorizerType=NONE` in front of a curated tool
   surface, *not* the raw `context___*` tool set. That set includes changeset, curation and PutTrace tools, which must never be public.
   - Cost exposure: ~$0.033 per anonymous agentic retrieval. That needs WAF rate limits, a per-day budget circuit breaker,
     and caching.
5. **Throughput limits rule out ExecuteSql on the public hot path.** 2 concurrent queries per account means caching or
   precomputed answers there. A public context may need its own account.
6. **Federation (spec §3)** works as a cross-account resource policy, so customer accounts can read the public context, plus
   query-time merging in our service layer. **Customer data never touches the public account**, which satisfies the spec's isolation rule.
7. **20 Agent Contexts per account** limits vendor-hosted multi-tenancy on a single account. That favours account-per-tenant or the
   customer-owned deployment model.
