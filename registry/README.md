# Source registry

[corpus.json](corpus.json) is the launch-day snapshot for the re:Invent 2026 proof of concept. The selection window runs from November 17 through December 4 UTC. The current snapshot covers announcements observed through December 1.

Each announcement references a What's New source, documented services and verified Markdown links. The About Amazon briefing and AWS News Blog category feed guided selection, and the registry includes the launch-day posts from the feed. Shared service records carry identifiers for the Price List and regional catalogs when verified. An offer or catalog entry is scoped to the service and can predate the feature in an announcement.

Release status, pricing signals and region examples are structured observations from the announcements. Region examples can be partial. A feature described as free of additional charges can still incur charges from its parent service. An unclassified field leaves the question open for ingestion and evaluation.

The five source disagreements capture the published announcement or catalog evidence and the relevant endpoint, service and region. Catalog omissions and differences in geographic coverage should be surfaced alongside the positive evidence. Keep the observed date and preserve independent statements when the catalogs change.

Run the offline validation used in CI with:

```sh
uv run --locked pytest tests/test_registry.py
```

On a registry refresh, recheck the roundup URL in `roundup_watch`. When it publishes, add a first-class News Blog source and link it from the watch record. Commit only URLs and metadata. The fetched documents and catalog payloads belong outside Git.
