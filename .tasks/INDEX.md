# Task index: public MCP proof of concept

**Goal:** a working POC that any MCP-compatible agent can read **without AWS credentials**, answering questions about AWS
re:Invent 2026 announcements from knowledge stored and related in **AWS Context**, with citations to official sources.

This is milestones **M1–M3** of [docs/spec.md](../docs/spec.md). M4–M6 are listed as a backlog at the end.

**POC "done" means all of these:**
1. 50–100 re:Invent 2026 announcements, plus linked docs, pricing and regional availability, are ingested with full provenance.
2. An AWS Context agent context, with our ontology, is built over them through a Managed KB (documents) and S3 Tables (facts).
3. A curated, read-only MCP server is reachable at a public URL through AgentCore Gateway (no auth), protected by WAF,
   rate limits and a budget breaker.
4. The demo questions (spec §8) are answered with citations, and measured against a plain-RAG baseline for accuracy, latency and cost.
5. Someone else can deploy it from the README.

---

## How to use this file (multi-harness protocol)

- **Claim before you start.** Set the family's status to `in-progress` and fill in `Claimed by` (harness/environment
  and date). Commit and push that change *before* doing the work, so other environments can see it.
- **Branch per family:** `task/<ID>-<slug>`, e.g. `task/F2-doc-ingestion`. Merge to `main` through a PR.
- **Working notes** for a family go in `.tasks/<ID>-<slug>.md`: sub-task checklist, findings, decisions, open questions.
  Create it when you claim the family. Keep this INDEX short.
- **Don't start a family whose dependencies aren't done** unless its entry says partial work can start early.
- **Mark done** only when every done criterion is met. Link the PR in the notes file.
- **Decisions:** record them in [docs/decisions.md](../docs/decisions.md), not just in task notes.
- The hard rules in [CLAUDE.md](../CLAUDE.md) apply everywhere. In particular: no account IDs or corpus text in git,
  provenance on everything, and ask before creating billable AWS resources.

Status values: `todo` · `in-progress` · `blocked` · `done`

## Status board

| ID | Family | Depends on | Status | Claimed by |
|---|---|---|---|---|
| F0 | Foundations: repo tooling, IaC skeleton, guardrails | — | done | Codespace, 2026-12-01 |
| F1 | Source registry and corpus scoping | F0 | done | Codespace, 2026-12-01 |
| F2 | Document ingestion pipeline (to S3) | F0, F1 | done | OpenCode (local), 2026-12-02 |
| F3 | Structured facts: pricing, regions, status (to S3 Tables) | F0, F1 | done | OpenCode (local), 2026-12-02 |
| F4 | Ontology | F0 (can start now) | done | OpenCode (local), 2026-12-03 |
| F5 | Knowledge layer: Managed KB and AWS Context | F2, F3, F4 | in-progress | OpenCode (local), 2026-12-03 |
| F6 | Service layer: curated MCP server | F0 (mock engine); F5 for real | in-progress | OpenCode (local), 2026-12-04 |
| F7 | Public hosting: AgentCore Gateway, WAF, budget | F6 | in-progress | OpenCode (local), 2026-12-04 |
| F8 | Evaluation and unit economics | F1 (questions); F5–F6 (runs) | todo | |
| F9 | Documentation and publishing | all | todo | |

## Critical path and parallel lanes

```
F0 ──► F1 ──┬──► F2 ──┐
            └──► F3 ──┼──► F5 ──► (F6 real engine) ──► F7 ──► F9
F4 ───────────────────┘
F0 ──► F6 (mock engine) ─────────────────────────────┘
F1 ──► F8 (question set) ─────── F8 (runs, after F5/F6)
```

These can run in parallel once F0 lands: **F1**, **F4**, **F6 (mock)** and **F8 (question set)**. After F1: **F2** and **F3** in parallel.

---

## F0. Foundations
**Outcome:** a repo anyone can clone, test and deploy from, with cost and safety rails in place before anything billable exists.

- [x] Confirm D8 (language and IaC). Default: Python 3.13+, `uv`, `ruff`, `pytest`; AWS CDK (Python).
- [x] Repo layout: `src/` (packages: `ingest`, `facts`, `engine`, `mcp_server`, `evals`), `infra/` (CDK app), `ontology/`,
      `registry/`, `evals/`, `tests/`.
- [x] CDK app skeleton with stacks: `Storage`, `Knowledge`, `Service`, `Edge`. Config via context or env; **no account IDs in code**.
- [x] Tag everything `project=managed-context`. Pin the region to us-east-1 (D2).
- [x] AWS Budget construct with an email alert. Add a Context agent-unit usage alarm if a service metric can be verified.
- [x] GitHub Actions: lint, test, `cdk synth`. Secret scanning or a pre-commit check for 12-digit account IDs and emails.

**Done when:** `uv run pytest` and `cdk synth` pass in CI, the budget alert is verified in the synthesized template, and CONTRIBUTING notes cover the layout.

## F1. Source registry and corpus scoping
**Outcome:** a committed, machine-readable registry defining exactly which sources and announcements are in the POC corpus.

- [x] Registry schema (YAML/JSON): source type, URL, fetch method, licence class, version signal, linked service(s).
      Sources are first-class entities (spec §9).
- [x] Seed it from the re:Invent 2026 news briefing (aboutamazon), What's New `whats-new-v2` for the re:Invent window,
      and the News Blog re:Invent category feed.
- [x] Select 50–100 announcements. Selection criteria: mix of GA and preview; EU and non-EU; priced and unpriced; at least
      5 with known source disagreements (e.g. AWS Context, AWS Assurance).
- [x] For each announcement, link the docs pages (`.md`), pricing offer code and regional-availability service code where they exist.
- [x] Check the "Top announcements of re:Invent 2026" roundup post and record its status. Add it on a refresh once published.

**Done when:** `registry/` validates against its schema in CI and lists 50–100 announcements with links. It contains **URLs and metadata only, no content.**

## F2. Document ingestion pipeline
**Outcome:** a repeatable pipeline that fetches every registered document into S3 as normalised markdown with provenance sidecars and version history.

- [x] Fetchers: What's New JSON, blog RSS/HTML, aboutamazon (respect `Crawl-delay: 10`), docs `.md`, docs release-notes RSS.
- [x] Normalise to markdown. SHA-256 of the normalised content is the version. Skip unchanged documents; keep prior versions (S3 versioning plus a version key).
- [x] `.metadata.json` sidecar per document: `source_url`, `source_type`, `published_at` (NUMBER), `retrieved_at` (NUMBER),
      `content_sha256`, `source_version` (ETag/dateUpdated), `services` (STRING_LIST), `release_status` if known. Stay within KB limits.
- [x] S3 layout and a CDK storage stack (versioned, encrypted, private; lifecycle rules).
- [x] Run as a local CLI first. Add a scheduled run (EventBridge to Lambda or Step Functions) once stable.
- [x] Tests with recorded fixtures. **Fixtures must not include AWS marketing text in git**: use synthetic samples.

**Done when:** one command fetches the full registry into S3, a re-run is idempotent, and a changed source produces a new version without overwriting the old one.

## F3. Structured facts
**Outcome:** exact, queryable facts in S3 Tables that AWS Context graphs **for free** and can answer with `ExecuteSql`.

- [x] Tables (Iceberg on S3 Tables, in the Glue catalog):
  - `services`
  - `announcements`
  - `availability_statements` (service, region, status, source, observed_at)
  - `price_statements` (service, sku, unit, usd, region, source, effective_date)
  - `release_status_statements`
  - `sources`
- [x] Loaders:
  - Price List Bulk API for the registered offer codes
  - the regional table JSON, plus SSM global-infrastructure parameters
  - region and status statements extracted from What's New `postBody`, for launches the other sources don't cover yet
- [x] **Statements are append-only** (D7). A disagreement between sources is visible as conflicting rows, never resolved by overwriting.
- [x] A view or query that lists conflicts: same service and region with different status, or a missing price.

**Done when:** tables exist and load repeatably, and sample SQL answers "which corpus services are GA in eu-west-1" and "what's the unit price of X", with the source of each row.

## F4. Ontology
**Outcome:** a published AWS Context ontology that models services, announcements, sources and claims well enough to answer the demo questions.

- [x] Seed `ontology/release-radar.ttl` (OWL/Turtle). Classes:
  - Service, Feature, Announcement, Region
  - ReleaseStatus (Preview/GA), PricingDimension
  - Source (with type)
  - AvailabilityStatement, PriceStatement, PerformanceClaim, IndependentMeasurement
- [x] Relationships: `announces`, `availableIn`, `pricedBy`, `supportedBy` (Source), `contradicts`, `dependsOn`, `partOf`.
- [x] Stay within KB-extraction limits (≤128 classes, ≤49 properties per class). Validate the Turtle in CI.
- [x] Experiment: run ontology **induction** over about 10 corpus documents with the seed, and compare the proposed draft to the seed.
- [x] Publish (published means immutable). Iterate while it's a draft.

**Done when:** the ontology is published in the dev account, its TTL is in git, and the design rationale is in the F4 notes file.

## F5. Knowledge layer: Managed KB and AWS Context
**Outcome:** a live agent context over both ingestion paths that answers search, traverse, agentic-retrieve and SQL queries with provenance.

- [x] CDK `Knowledge` stack (or scripted, where CDK/CloudFormation support lags):
  - Bedrock **Managed** KB with an S3 connector over the F2 bucket, and sync
  - IAM roles: ingestion and access
- [x] Context connections:
  - `BEDROCK_KNOWLEDGE_BASE` (documents)
  - `GLUE_DATA_CATALOG` (F3 tables)
- [x] Agent context: ontology mapping (F4), entity resolution on, and a curation policy. Auto-apply ingestion; hold merges and grounding for review at first.
- [ ] Verify each retrieval operation. Record agent-unit usage per operation type (feeds F8).
- [x] Confirm the provenance metadata survives into Context results, and how citations come back.
- [x] Teardown script (graph storage bills hourly).

**Done when:** a scripted smoke test answers 5 demo questions through `AgenticRetrieve` and `ExecuteSql` with source URLs, and teardown and recreate works.

## F6. Service layer: curated MCP server
**Outcome:** a read-only MCP server with a small, well-described tool set that is independent of the engine behind it (D1).

- [ ] `engine` adapter interface, with implementations for AWS Context and Managed KB (baseline), plus a **mock** for offline development and tests.
- [ ] Tools (draft):
  - `search_announcements`
  - `get_service` (status, regions, prices, sources)
  - `get_pricing`
  - `get_regional_availability`
  - `find_source_conflicts`
  - `ask` (agentic retrieve with citations)
- [ ] Every response carries citations: URL, published, retrieved, version.
- [ ] Python MCP SDK v2, stateless streamable HTTP (MCP 2026-07-28), and `/mcp` on port 8000 for AgentCore Runtime compatibility.
- [ ] Response cache (question, then normalised result) with a TTL tied to the ingestion cadence.
- [ ] Usage instrumentation per tool call: latency, engine, agent-units used, cache hit.
- [ ] Local run instructions; tested with Claude Code and the MCP Inspector.

**Done when:** it runs locally against the mock and against the real engine (once F5 is done), and the tool contract is documented in `docs/mcp-tools.md`.

## F7. Public hosting
**Outcome:** a public, credential-free MCP URL that's safe to leave running.

- [x] Decide the runtime: AgentCore Runtime (behind the Gateway) or Lambda. Record it as a decision.
- [x] AgentCore Gateway with `authorizerType=NONE`, our server as the only target. **Never** expose the raw `context___*` tools.
- [ ] WAF on the Gateway: IP rate-based rules and managed rule groups. Gateway rate limits.
- [ ] Budget circuit breaker: when daily agent-units or spend pass a threshold, `ask` is disabled and cached/SQL tools still work.
- [ ] Logs and metrics dashboard (requests, errors, units, cost per answered question).
- [ ] Optional: custom domain through CloudFront.
- [ ] **Before announcing a public hosted demo:** review the AWS Site Terms implications of serving excerpts (see `docs/research/sources.md`).

**Done when:** a fresh Claude Code (or another harness) connects to the public URL with no credentials and answers demo questions, and abuse and budget controls are tested.

## F8. Evaluation and unit economics
**Outcome:** evidence for whether graph-assisted retrieval beats plain RAG, and what an answered question costs.

- [ ] `evals/questions.yaml`: spec §8 demo questions plus about 30 variants, with expected answers and the sources that should be cited. This can start right after F1.
- [ ] Runners for three configurations:
  - (a) Managed KB Retrieve only
  - (b) AWS Context (agentic, search+traverse, SQL)
  - (c) AWS Knowledge MCP Server as an external baseline
- [ ] Metrics: answer accuracy, citation correctness, freshness, latency, **cost per successfully answered question** (spec §10).
- [ ] Reconcile measured agent-units and KB calls against Cost Explorer usage types.

**Done when:** `docs/evaluation.md` reports results for all three configurations, with the method and raw numbers reproducible.

## F9. Documentation and publishing
**Outcome:** the repo works as a reference architecture someone can understand and deploy.

- [ ] README quickstart (deploy into your own account), architecture diagram, cost estimate.
- [ ] "Connect your agent" guide: Claude Code, Claude Agent SDK, Strands, Cursor/Kiro.
- [ ] Update the research notes with anything learned while building, and re-verify the AWS facts.
- [ ] Update the milestone table in the README.

**Done when:** a teammate deploys from scratch using only the README.

---

## Backlog after the POC (not needed for the public MCP)

| ID | Family | Milestone |
|---|---|---|
| F10 | Customer sandbox account: read-only role; Config, CUR 2.0 and Compute Optimizer data into S3 Tables (free graph); private agent context; cross-account read of the public context; service-layer federation | M4 |
| F11 | Customer-owned deployment: installable stack, control plane for public-knowledge updates, offboarding and portability | M5 |
| F12 | Commercial packaging from F8 unit economics | M6 |

## Open decisions blocking or shaping work

| Decision | Blocks | Default if nobody objects |
|---|---|---|
| F7 runtime | F7 | AgentCore Runtime behind the Gateway |
| Public hosted demo vs. deploy-it-yourself only | F7 announcement | Deploy-it-yourself; hosted demo after terms review |
| Corpus time window | F1 | re:Invent 2026 week (Nov 30 – Dec 4), plus pre:Invent launches from Nov 17 |
