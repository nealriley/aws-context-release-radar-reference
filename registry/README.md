# Source registry

[corpus.json](corpus.json) is the launch-day snapshot for the re:Invent 2026 proof of concept. The selection window runs from November 17 through December 4 UTC. The current snapshot covers announcements observed through December 1.

Each announcement references a What's New source, documented services and verified Markdown links. The About Amazon briefing and AWS News Blog category feed guided selection, and the registry includes the launch-day posts from the feed. Shared service records carry identifiers for the Price List and regional catalogs when verified. An offer or catalog entry is scoped to the service and can predate the feature in an announcement.

Release status, pricing signals and region examples are structured observations from the announcements. Region examples can be partial. A feature described as free of additional charges can still incur charges from its parent service. An unclassified field leaves the question open for ingestion and evaluation.

The five source disagreements capture the published announcement or catalog evidence and the relevant endpoint, service and region. Catalog omissions and differences in geographic coverage should be surfaced alongside the positive evidence. Keep the observed date and preserve independent statements when the catalogs change.

Run the offline validation used in CI with:

```sh
uv run --locked pytest tests/test_registry.py
```

### Release-window discovery and evidence pilot

[`release-window.csv`](release-window.csv) is a discovery ledger, separate from the ingestion registry. The December 4 directory check returned **421** English What's New URLs published in the selected UTC interval: **60** already registered and **361** needing event-scope review. Thirteen were published December 2; no December 3 or 4 publication appeared in this response. This is a time-of-check observation, not proof that a later refresh will find none. `registered` means a URL joins to the existing curated set; neither a date match nor a supplied link proves event affiliation. Reconcile incoming links by canonical URL; preserve ambiguous matches for review.

Refresh candidates with `uv run --locked python scripts/inventory_release_window.py > /tmp/release-window.csv` and review the diff before replacing the tracked ledger. The command pages the registered directory in descending publication order, preserving the publication and directory update timestamps separately. It does not ingest articles. The [official event feed](https://aws.amazon.com/blogs/aws/category/events/reinvent/feed/) also lists a [December 2 launch blog](https://aws.amazon.com/blogs/aws/aws-helps-agents-do-more-with-your-data/) beyond the original snapshot. It is a lead for topic-specific event corroboration. The watched top-announcements URL still returned 404 on December 4.

[`evidence-pilot.json`](evidence-pilot.json) records five reviewed examples. Join `announcement` to `corpus.json` to resolve the dated launch source and `technical_source` to resolve the guide. The digest fingerprints the retrieved Markdown bytes, not the normalized ingestion hash. These are editorial review records, not published ontology changes. Use the announcement for historical status or regional change, a specific guide section for behavior and relationships, and a scoped price dimension for billing. Service blogs and samples can explain usage without establishing ownership or prerequisites.

Follow links rather than predicting URL slugs: Athena links directly to a capability guide, Assurance links to a docs landing page and service blog, C9gd links to a product family page, and the Context launch points to a product page. For a new December 2 example, the [Aurora PostgreSQL launch](https://aws.amazon.com/about-aws/whats-new/2026/12/aurora-postgresql-s3-tables-preview/) links directly to an [Aurora guide on S3 Tables integration](https://docs.aws.amazon.com/AmazonRDS/latest/AuroraUserGuide/s3tables-integration.html). This is evidence of an integration, not that one service owns the other.

On a registry refresh, recheck the roundup URL in `roundup_watch`. When it publishes, add a first-class News Blog source and link it from the watch record. Commit only URLs and metadata. The fetched documents and catalog payloads belong outside Git.

### Submitted release links (December 4 review)

[`submitted-release-links.csv`](submitted-release-links.csv) reconciles 192 supplied URLs, in submission order, against the window inventory (trailing slash ignored; path case preserved). Matched rows use the directory spelling. Of 191 matches, 53 are already curated and 138 await event-scope review. Use the directory publication date, **not the URL month**: the JumpStart leaderboard and CloudFront HTTP/2 origin announcements have January-looking paths but November publication timestamps.

One exception: the supplied **Ops Agent for networking preview** URL redirected to the **Cloud WAN Policy Dry Run** announcement, whose canonical URL confirms the mismatch. Do not merge those topics. The [Ops Agent domain expertise announcement](https://aws.amazon.com/about-aws/whats-new/2026/12/aws-ops-agent-adds-domain-expertise/) independently describes networking preview; use that paragraph as feature evidence without claiming to have found a separate launch page.

[`submitted-source-leads.csv`](submitted-source-leads.csv) contains outbound links extracted from the matched directory entries' `postBody` anchors, limited to AWS documentation, AWS blogs and AWS pricing paths. Relative links are resolved against AWS, tracking queries removed, section fragments retained, and identical destinations deduplicated per announcement. These are discovery leads; they have not all been fetched or reviewed for claim scope. A missing link is not missing documentation, and a product pricing page is not a feature price. The `event_mention_in_directory_body` flag is a literal case-insensitive `re:Invent` text check, not an event-membership decision. A negative requires checking other evidence, including event blogs.
### Explore one layer of referenced vocabulary

Run `uv run --locked python -m engine.vocabulary "Aurora PostgreSQL S3 Tables" --limit 3` from the repository root, or use `engine.vocabulary.lookup(topic)`. Results identify the citing source, its version and digest, service tags, direct references, prose mentions and checked landing pages. The local engine reads the checked-in index; it makes no AWS calls. A search hit is a discovery aid, not an assertion of event membership, feature ownership, pricing or availability.

The inputs are the entire window inventory and every registered document, including the technical guides, launch blogs, release notes and event briefing. What's New items already in the document registry are indexed once. Catalog/pricing tables remain structured fact sources. The one-hop boundary is the citing document: do not recurse through a blog, SDK repository, or related technical guide just because it appears as a target.

| AWS publishing pattern | How the extractor treats it |
|---|---|
| What's New uses product taxonomy tags and inline links in the dated `postBody`. | Use the directory publication timestamp, preserve original case and fragment of each destination, and retain the tags separately. Don't parse the URL month as the date. |
| Product pages introduce offerings; feature pages or FAQs narrow the scope. The AWS Documentation homepage maps display names to service hubs, sometimes shared (Aurora uses the RDS hub). | Prefer linked feature pages for detail. Resolve a named service via the actual [AWS Documentation catalog](https://docs.aws.amazon.com/), not by adding its name to a URL template. `service_hubs` are parent-level routes only. |
| User guides organize behavior by topic and section; API references organize operations and data types; release histories track changes. | Parse Markdown links including relative URLs; classify destinations and preserve section locators. A guide remains useful when there is no standalone product landing page. |
| Pricing pages, launch blogs, community material and upstream project docs answer different questions. | Store them as separate roles. A pricing link identifies a place to check rates; it is not itself a price observation. Upstream project docs do not establish AWS support. |
| Many terms occur in prose without a hyperlink. | Match against independently observed service names, tags and short linked names using word boundaries. Keep possible destinations under `mentions`, separate from the document's own links. An empty list means no named destination was resolved. |

`vocabulary.jsonl` stores metadata, short reference labels and source fingerprints, not fetched documents. `vocabulary-landings.csv` records which AWS product/program pages and documentation hubs responded at the cited address, and where redirects or canonical changes need review. A successful HTTP check does not verify the claims on a page. Not every feature has a dedicated landing page, and an unlinked new name outside the observed vocabulary still needs editorial review.

To refresh, export **only** the registry-listed document Markdown/sidecar pairs from the dedicated corpus into a private local directory. Run `uv run --locked python scripts/build_vocabulary.py --documents "$DOCUMENTS" --output registry/vocabulary.jsonl`, then `uv run --locked python scripts/check_vocabulary_landings.py --output registry/vocabulary-landings.csv`. The builder checks the sidecar URL and content hash, reads the official directory and docs catalog, and stops if the live directory no longer covers the recorded window. For historical rebuilds use `--directory-snapshot <private raw item array> --snapshot-observed-on YYYY-MM-DD` and `--docs-home <saved catalog HTML>`. Directory hashes cover UTF-8 `postBody`; sidecar hashes cover normalized Markdown. Missing upstream publication dates are null. Review the diff before refreshing the public corpus.
