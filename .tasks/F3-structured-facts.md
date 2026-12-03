# F3 structured facts

- [x] Extract positive regional-table observations for registered services. Run `uv run --locked python -m facts.regional` to stream JSON Lines; keep output out of git.
- [x] Extract public SSM service-region parameters with `uv run --locked python -m facts.ssm`.
- [x] Stream USD price dimensions one registered offer at a time: `uv run --locked python -m facts.pricing --offer AWSContext`.
- [x] Emit the registry's curated announcement status and region observations with the matching document provenance: `uv run --locked python -m facts.announcements --bucket "$DOCUMENT_BUCKET"`.
- [x] Define the `Facts` CDK stack: a retained table bucket, `release_radar` namespace and six Iceberg tables.
- [x] Deploy `Facts` in `us-east-1`. On 2026-12-03 CloudFormation reported `CREATE_COMPLETE`; the S3 Tables API listed all six expected tables under `release_radar` and confirmed `ICEBERG` format and `project=managed-context` on each.
- [x] Implement a bounded Athena insert-only `MERGE` loader sharing the CDK table schemas. Smoke-tested SQL generation with the live AWSContext price offer.
- [x] Configure bucket-scoped Glue access and managed Athena results; verify live price insertion, replay and cited price SQL.
- [ ] Produce registry dimension rows, load the remaining facts, and verify availability and conflict SQL.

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
