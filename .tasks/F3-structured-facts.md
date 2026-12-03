# F3 structured facts

- [x] Extract positive regional-table observations for registered services. Run `uv run --locked python -m facts.regional` to stream JSON Lines; keep output out of git.
- [x] Extract public SSM service-region parameters with `uv run --locked python -m facts.ssm`.
- [x] Stream USD price dimensions one registered offer at a time: `uv run --locked python -m facts.pricing --offer AWSContext`.
- [x] Emit the registry's curated announcement status and region observations with the matching document provenance: `uv run --locked python -m facts.announcements --bucket "$DOCUMENT_BUCKET"`.
- [x] Define the `Facts` CDK stack: a retained table bucket, `release_radar` namespace and six Iceberg tables.
- [x] Deploy `Facts` in `us-east-1`. On 2026-12-03 CloudFormation reported `CREATE_COMPLETE`; the S3 Tables API listed all six expected tables under `release_radar` and confirmed `ICEBERG` format and `project=managed-context` on each.
- [x] Implement a bounded Athena insert-only `MERGE` loader sharing the CDK table schemas. Smoke-tested SQL generation with the live AWSContext price offer.
- [x] Configure bucket-scoped Glue access and managed Athena results; verify live price insertion, replay and cited price SQL.
- [x] Load registry dimensions, both regional catalogs and curated announcement claims; verify cited availability and catalog-gap SQL.
- [x] Verify live price coverage for every distinct registered offer.

### Registered-offer price coverage (2026-12-03)

`uv run --locked python -m facts.pricing --all-offers --limit-per-offer 100` reads up to the first 100 USD dimensions per registered offer in CSV order. This is an offer-coverage sample, not a full inventory of SKUs, regions or tiers. Use `--offer CODE` without a limit for the complete single-offer stream. The EC2 offer is shared by EC2 and EBS and is fetched once.

The sample contained 1,841 distinct statement IDs across all 24 offers. Ten insert-only merges added 1,826 rows; the 15 AWSContext statements already existed. Athena's per-offer row and distinct-ID counts matched the extracted sample. [`missing_offer_price.sql`](../src/facts/sql/missing_offer_price.sql) found one service without a registered offer (`assurance`) and no registered offer without a loaded price. This reports a coverage gap, not a zero-dollar price.

Replaying the same materialized file executed ten merges, each reporting zero inserted rows.

### Live registry and availability milestone (2026-12-03)

`python -m facts.registry --table services` (also `announcements` and `sources`) reads the committed registry from Git and cites the immutable revision. Materialize its JSON Lines and the `facts.announcements`, `facts.regional` and `facts.ssm` outputs before loading. Thirteen insert-only merges loaded 1,752 rows. Across all six live tables the counts matched the distinct statement IDs: 26 services, 65 announcement/service associations, 150 sources, 1,455 availability observations, 56 release statuses and 15 price dimensions.

[`ga_region_examples.sql`](../src/facts/sql/ga_region_examples.sql) returned the AWS Context GA and EC2 C9gd additional-regions announcements for `eu-west-1`, with citations. Those are announcement-level observations from the same document version, not a blanket GA determination for every EC2 feature.

[`catalog_gaps.sql`](../src/facts/sql/catalog_gaps.sql) compared the initial complete regional-table and SSM extracts, using Athena execution parameters `TIMESTAMP '2026-12-03 04:26:32.754'` and `TIMESTAMP '2026-12-03 04:26:33.021'` respectively. It found 68 service/region pairs listed only by SSM and 13 only by the regional table in the registered corpus. The parameters identify the first loads, not arbitrary refreshes: unchanged statements preserve their first observation time. Tracking membership in subsequent complete snapshots requires separate snapshot membership records.

### First live Athena milestone (2026-12-03)

Deploy `Facts`, then run `uv run --locked python scripts/configure_facts_catalog.py`. The `managed-context-facts` Glue catalog exposes the project table bucket directly; the like-named Athena workgroup enforces managed results and a 100 MiB per-query scan limit. The `primary` workgroup is unchanged.

Four Athena queries verified the price path. The first merge inserted 15 rows from one AWSContext offer snapshot; replaying the same file inserted zero. A count returned 15 rows and 15 distinct statement IDs. The following query returned two paid dimensions with their source URLs:

```sql
SELECT sku, usd, unit, source_url
FROM release_radar.price_statements
WHERE offer_code = 'AWSContext' AND region = 'eu-west-1' AND usd > 0
ORDER BY sku;
```

To preview a load without submitting queries:

```sh
uv run --locked python -m facts.pricing --offer AWSContext |
  uv run --locked python -m facts.load --table price_statements
```

Pass `--table announcement_claims` for the mixed output of `facts.announcements`, or `--table availability_statements` for either regional catalog. For live runs, first materialize and validate the complete extractor output outside git, then redirect that file to the loader. Use one writer per table. Add `--execute --catalog "$CATALOG" --workgroup "$WORKGROUP" --max-queries N` after reviewing the planned query count. Each batch commits separately; rerun the input after a failure to fill missing rows. The match key is `statement_id` and there is no update clause. An interrupted client can leave its last query running; check the printed execution ID before replay.

Read-only preflight found only the `primary` Athena workgroup, using engine v3 without managed results or an output location. Configure a project-specific workgroup rather than changing the account default.

The live regional table on 2026-12-02 yielded 687 distinct statements for 22 registered services across 37 regions. `listed` means the service appears in the catalog, not that a specific feature is generally available. Missing catalog rows emit no negative claims. The catalog does not supply a publication date for each listing. The statement ID is stable across repeated observations of the same source version so a loader can preserve the first observation.

The live SSM run on 2026-12-03 yielded 742 distinct statements for 22 registered services across 39 regions. Each observation cites the catalog and exact parameter path, version, modification time, and hash of the region value. A parameter modification time is not a launch date. The two catalogs were observed on different days; their aggregate counts alone do not establish a conflict.

Live bulk CSV checks for AWSContext and AmazonAthena returned 15 and 86 distinct USD price dimensions respectively. Each statement retains its offer, SKU, rate, term, tier bounds, exact decimal price, unit and effective date. Offer membership alone does not assign a SKU to a particular feature: EC2 and EBS, for example, share a registered offer. Large offers are opt-in and processed row by row; the full registry was not downloaded in this check.

The 2026-12-03 live announcement check matched F2 source versions for all 60 registered announcements and emitted 56 release-status statements and 26 region examples. Current documents can be newer than the registry; the extractor then uses a matching immutable sidecar. Region examples are partial and do not assign a release status to every feature in the named region.

Synthesize the table schemas offline with `npx --no-install cdk synth Facts --no-lookups --quiet`. All six tables require statement identity, source URL, content version, normalized-content hash and observation time; publication time is nullable. Announcement-to-service associations belong in `announcements`, allowing feature claims to stay scoped to their announcement. Catalog listings instead identify the service directly. The `Facts` stack does not configure account-wide Lake Formation permissions. A read-only preflight in `us-east-1` found neither the proposed bucket nor the Glue `s3tablescatalog` catalog.
