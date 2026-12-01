# Research summary (2026-12-01)

Findings that shape the design. Detail and citations are in:
- [aws-context-api.md](aws-context-api.md): API surface, live region probe, Price List entries
- [aws-context-service.md](aws-context-service.md): docs, pricing, quotas, access model
- [bedrock-kb-and-mcp-hosting.md](bedrock-kb-and-mcp-hosting.md): Managed KB, public MCP hosting, comparators
- [sources.md](sources.md): machine-readable AWS sources, freshness gaps, licensing

## Headline findings

1. **AWS Context went GA today** (re:Invent, 2026-12-01) in **us-east-1, us-west-2 and eu-west-1**. Ontologies, feedback
   learning and some connectors are still in preview. A live probe from our account matched exactly.
2. **Context ingests data in two ways:**
   - **Structured** data through Glue / S3 Tables / databases. Graphing it is **free**, and it can be queried exactly with `ExecuteSql`.
   - **Unstructured** documents only through a **Bedrock Managed Knowledge Base**. Graphing documents costs agent-units.
3. **Pricing:**
   - **Context:** $0.04 per agent-unit. Roughly $0.033 per agentic retrieval, $0.008 per search, $0.001 per traverse. Graph storage is $5/GB-month.
     Inference is bundled. The trial gives 3,750 units once. The "free" headline applies to first-party structured sources only.
   - **Managed KB:** $5/GB-month, $1 per 1k Retrieve, $4 per 1k agentic retrieve.
4. **There's no anonymous access to Context.** Its hosted MCP endpoint needs SigV4.
   - **AgentCore Gateway supports `authorizerType=NONE`**, with WAF and rate limits, and accepts Agent Contexts and Managed KBs as
     targets. That's our public front door.
   - **But:** the raw tool set includes write/curation tools, so we expose a curated tool surface instead.
5. **No native multi-context federation.** Cross-account resource policies let a customer account read the public context.
   Merging happens in our service layer.
6. **AWS's free Knowledge MCP Server is the baseline to beat.** It has no auth and covers docs, What's New and regional availability.
   It lacks pricing, curated re:Invent scope, claim-level provenance, a graph, and contradiction tracking.
7. **Official sources disagree on launch day.**
   - Context is in the Price List API but not the regional table or SSM.
   - Assurance is in neither.
   - This is the demo's strongest material for "where do sources disagree?".
8. **Licensing:** docs are CC-BY-SA-4.0. What's New, blog and pricing text is under restrictive Site Terms. **The corpus is never
   committed.** The repo holds code, the registry and the ontology.

## Spec §12: outstanding questions, current answers

| Question | Answer so far | Status |
|---|---|---|
| What's metered when a Context query runs? | Agent-units ($0.04), with inference included. Search ≈0.19, traverse ≈0.03, agentic ≈0.83 units. Underlying KB Retrieve ($1/1k) is probably separate. | Partly answered; **measure in M1/M2** |
| Which regions/accounts support it? | us-east-1, us-west-2, eu-west-1. Our account works in all three. Other regions answer "not enabled for this account". | Answered |
| Native public↔private federation? | No. Cross-account resource policy plus service-layer merge. | Answered (no) |
| What needs custom infrastructure? | Source discovery and fetching, normalisation, provenance sidecars, versioning and contradiction records, the structured-table loader, the public MCP tool layer, caching, abuse and budget controls, evaluation | Draft |
| How do customer-owned deployments get public updates? | Option A: cross-account read of the provider's public context. Option B: replicate the registry and corpus snapshots into the customer's S3 and re-ingest. | Open: decide in M5 |
| Minimum customer permissions? | Read-only: Config/Resource Explorer, CUR 2.0 data exports, Compute Optimizer. TBD. | Open: M4 |
| Offboarding and portability? | Customer-owned: they keep everything. Vendor-hosted: export S3 corpus, ontology (TTL), change sets. | Open |
| Value of graph over plain RAG? | Unknown. This is M2's evaluation question. | Open: M2 |

## Constraints to design around
- **20 Agent Contexts per account** and **2 concurrent `ExecuteSql` per account.** Quotas are raised through Support only.
- KB-extraction ontology ≤ 128 classes / 49 properties per class. Published ontologies are immutable.
- Context stores KB-ingested data under **AWS owned keys**, even if the KB uses a CMK. This affects the sovereignty pitch.
- No cross-Region sources.
