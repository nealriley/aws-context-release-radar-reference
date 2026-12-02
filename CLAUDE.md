# CLAUDE.md

A public reference architecture for **managed context-as-a-service**. The first demonstrator is an AWS re:Invent 2026
knowledge graph built on AWS Context, Bedrock Managed Knowledge Base, S3 Tables and AgentCore Gateway.

## Read first
- `docs/spec.md`: the product spec (source of truth for intent).
- `docs/research/README.md`: verified facts, answers to the spec's open questions, constraints.
- `docs/decisions.md`: decision log. Add or update entries when a design choice is made.

## Hard rules
- **Public repo.** Never commit AWS account IDs, SSO URLs, emails, ARNs containing account IDs, or credentials. Use
  placeholders like `123456789012`. Private local details go in `CLAUDE.local.md` (gitignored).
- **Never commit corpus content** (What's New, blog or pricing text). It's restricted by the AWS Site Terms. Commit only
  code, the source registry (URLs and metadata), the ontology and evaluation sets. See D4.
- **Provenance is mandatory.** Every stored document and every answer carries source URL, publication date, retrieval
  date and content version (and a SHA-256 of the normalised content).
- **Never overwrite facts.** Changed or conflicting information becomes a new statement linked to its source (D7).
- **The public interface is read-only and curated.** Never expose Context's write, curation, changeset or PutTrace tools
  publicly (D5).
- **Customer data never enters the public graph or the provider account** (D6).
- Keep the consumer interface independent of the knowledge engine (D1).

## AWS facts that bite (verified 2026-12-01; re-check, things move fast)
- AWS Context: us-east-1, us-west-2, eu-west-1 only. No cross-Region sources. 20 contexts per account. **2 concurrent
  ExecuteSql per account.** Quotas are raised through Support.
- Context documents come only through **Bedrock *Managed* KBs**. Structured sources via Glue/S3 Tables are free to graph.
- Ontologies: OWL/Turtle; published = immutable; KB extraction ≤ 128 classes / 49 properties per class.
- Costs: Context $0.04/agent-unit (~$0.033 per agentic retrieval); Managed KB $1 per 1k Retrieve. **Don't run
  unbounded loops against paid APIs.** Estimate the cost before bulk operations.
- CLI: `aws context …` is available in AWS CLI v2.43+. Context MCP endpoint: `https://context-mcp.<region>.api.aws/mcp` (SigV4).

## Working conventions
- Region `us-east-1` unless told otherwise. Use the default AWS profile; `readonly` exists for safe exploration.
- Python for code. Use AWS CDK in Python for infrastructure (see D8).
- Ask before creating billable AWS resources, and tag everything with `project=managed-context`.

## Session handoff

- Read [NEXT_PROMPT.md](NEXT_PROMPT.md) at the start of each session. If it contains a handoff, verify the current state and resume the pending work, subject to the user's latest instructions and any required approvals.
- Keep `NEXT_PROMPT.md` empty by default. When work must continue in another session, record the last verified milestone, the next action, and any blocker. Keep sign-in links, device codes, credentials, and other private details out of the file.
- Clear the file when the pending work is complete or the user cancels it. Keep the empty file tracked.
