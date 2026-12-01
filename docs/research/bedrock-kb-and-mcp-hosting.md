# Bedrock Knowledge Bases, public MCP hosting, and comparators

**Researched:** 2026-12-01 from official AWS docs and pricing pages. **[UNVERIFIED]** marks anything not confirmed.

## A. Bedrock Knowledge Bases

### Two kinds of KB now
- **Bedrock Managed Knowledge Base** (GA 2026-06-17). AWS runs the datastore, embeddings, hybrid
  search, reranking and agentic retrieval (`AgenticRetrieveStream`). It integrates natively with **AgentCore Gateway**
  and **AWS Context**.
  [Docs](https://docs.aws.amazon.com/bedrock/latest/userguide/kb-build-managed.html) ·
  [What's New](https://aws.amazon.com/about-aws/whats-new/2026/06/amazon-bedrock-managed-knowledge-base/)
- **Customer-managed KB**: the classic bring-your-own-vector-store model. From **2026-09-30**, new Web Crawler,
  Confluence, SharePoint and Salesforce connectors can't be created on it. Existing ones keep working.

### Data sources
- **Managed KB:** S3, Web Crawler, Confluence, SharePoint, OneDrive, Google Drive, Box, Dropbox, Salesforce,
  ServiceNow, Zendesk, Custom.
  [Docs](https://docs.aws.amazon.com/bedrock/latest/userguide/kb-managed-create.html)
- **Managed web crawler:**
  - up to 10 seeds or 3 sitemaps; depth 0–10; 1–300 URLs/min
  - scoping and regex filters; JS rendering; honours robots.txt
  - incremental and scheduled sync
  - **[UNVERIFIED]** whether it can attach custom metadata, and its page cap

### Metadata (our provenance requirement)
- **Sidecar:** each document gets a `<file>.metadata.json` of at most 10 KB. Types: STRING, NUMBER, BOOLEAN, STRING_LIST.
- **Filters:** eq/ne/gt/gte/lt/lte/in/notIn/listContains, combined with andAll/orAll. Managed KB lacks
  `startsWith`/`stringContains`, and its reserved fields are underscore-prefixed (e.g. `_source_uri`).
- **Implicit filtering:** a model generates filters from a supplied metadata schema.
- **Decision input:** to keep full provenance, fetch documents ourselves and use the **S3 connector with sidecars**
  rather than the crawler. Store dates as NUMBER (epoch or YYYYMMDD) so range filters work, and version as STRING.

### Vector stores (customer-managed)
- **Options:** OpenSearch Serverless/Managed, S3 Vectors, Aurora PostgreSQL, Neptune Analytics (GraphRAG), Pinecone,
  Redis, MongoDB.
- **S3 Vectors:**
  - 1 KB metadata and 35 keys per vector; semantic search only (no hybrid)
  - about $11/month for AWS's 10M-vector, 1M-query example
- **GraphRAG via Neptune Analytics:** still supported. **[UNVERIFIED]** Neptune pricing.

### Pricing
- **Managed KB** ([Bedrock pricing](https://aws.amazon.com/bedrock/pricing/)):
  - $5.00/GB raw data per month
  - parsing, embeddings and reranking are $0
  - **Retrieve is $1.00 per 1,000**
  - **agentic retrieval is $4.00 per 1,000**, plus the underlying Retrieves
- **Customer-managed:** you pay for the vector store, embedding tokens, parser (BDA $0.010/page, or FM tokens) and rerank
  (Cohere Rerank 3.5 is $2/1,000). **[UNVERIFIED]** whether there's a per-call Retrieve fee.

### Regions and quotas
- **Managed KB regions:** us-east-1, us-west-2, eu-west-1, eu-west-2, eu-central-1, ap-northeast-1, ap-south-1,
  ap-southeast-1, ap-southeast-2, sa-east-1, us-gov-west-1.
- **Retrieve quota:** 600/min per KB (burst 25 RPS), adjustable.

## B. Hosting a public, credential-free MCP endpoint

| Option | Anonymous? | Notes |
|---|---|---|
| **AgentCore Gateway** | ✅ `authorizerType=NONE` | AWS: use only for intentionally public gateways, with throttling; not for sensitive targets. Custom domain via CloudFront. **A Managed KB can be a gateway target exposing `Retrieve` and `AgenticRetrieveStream` as MCP tools.** Built-in rate limits (preview). WAF attaches directly. $0.005 per 1k invocations. |
| AgentCore Runtime | ❌ IAM or JWT is mandatory | Put a NONE-auth Gateway in front. MCP on `0.0.0.0:8000/mcp`, streamable HTTP. MCP spec 2026-07-28 is stateless (Python SDK `mcp>=2.3`). $0.1276/vCPU-h, $0.0169/GB-h (arm). |
| Lambda function URL | ✅ `AuthType NONE` | Needs both `lambda:InvokeFunctionUrl` and `lambda:InvokeFunction`. WAF can't attach directly, so front it with CloudFront. |
| API Gateway REST | ✅ | Usage-plan throttling is "best effort", so use WAF. |
| ECS/Fargate + ALB | ✅ | Standard approach; WAF on the ALB. |

**Abuse protection:** WAF rate-based rules keyed on IP or custom keys. **[UNVERIFIED]** whether Gateway rate limits can key on
caller IP for anonymous callers.

Links: [gateway inbound auth](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/gateway-inbound-auth.html) ·
[KB as gateway target](https://docs.aws.amazon.com/bedrock/latest/userguide/kb-gateway-target.html) ·
[runtime MCP](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/runtime-mcp.html) ·
[AgentCore pricing](https://aws.amazon.com/bedrock/agentcore/pricing/)

## C. Comparators (the baseline we must beat)

| Server | Auth | Covers | Gaps relative to this project |
|---|---|---|---|
| **AWS Knowledge MCP Server**, `https://knowledge-mcp.global.api.aws` (GA Oct 2025) | None | Docs, API refs, What's New, blogs, Well-Architected, regional availability (`get_regional_availability`), skills | No pricing; no re:Invent curation; no per-claim provenance or versions; no graph; no contradiction tracking |
| AWS Documentation MCP (local) | None | Docs search/read | Same |
| AWS Pricing MCP (local) | **AWS credentials** | Price List API | Not anonymous; not joined to announcements or availability |
| AWS MCP Server, `aws-mcp.us-east-1.api.aws/mcp` (GA May 2026) | SigV4 | `call_aws` across 15k+ APIs, plus docs | Credentialed, operational; not a maintained knowledge layer |

**Where we add value:**
- anonymous, joined-up **announcement + availability + price** answers
- release status (preview vs GA)
- explicit sources and claims, with dates and versions
- disagreement detection
- a customer-specific overlay

The Knowledge MCP Server is also a **retrieval baseline** for M2 evaluation.
