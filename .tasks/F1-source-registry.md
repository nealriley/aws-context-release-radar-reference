# F1 Source registry and corpus scoping

[Pull request #2](https://github.com/nealriley/aws-context-release-radar-reference/pull/2)

- [x] Define the registry schema and validate it and its references in CI.
- [x] Seed the registry with the briefing, What's New directory and re:Invent News Blog feed.
- [x] Curate 60 announcements spanning GA, preview, European and non-European availability, and both explicit charges and no additional charges.
- [x] Verify Markdown docs and attach available pricing and regional catalog identifiers.
- [x] Record five evidence-backed differences across official sources.
- [x] Check the roundup endpoint and record its publication status.

## Findings and follow-up

- The December 1 snapshot includes 60 announcement URLs and 56 verified Markdown documentation URLs. It keeps launch coverage separate from service-level catalog entries and tracks observed region examples.
- Context, Assurance, Kiro and AgentCore GovCloud have catalog gaps. Athena has a China coverage difference between the regional table and the SSM catalog.
- The roundup returned HTTP 404 on December 1. Recheck on the next corpus refresh and attach the source once published.
- The SSM catalog was verified using a profile with read permissions for the public parameter path. No AWS resources were created.
- This launch-day selection can feed ingestion, structured facts and F8 question authoring when the PR lands.
