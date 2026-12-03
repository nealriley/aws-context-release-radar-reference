# F3 structured facts

- [x] Extract positive regional-table observations for registered services. Run `uv run --locked python -m facts.regional` to stream JSON Lines; keep output out of git.
- [x] Extract public SSM service-region parameters with `uv run --locked python -m facts.ssm`.
- [x] Stream USD price dimensions one registered offer at a time: `uv run --locked python -m facts.pricing --offer AWSContext`.
- [x] Emit the registry's curated announcement status and region observations with the matching document provenance: `uv run --locked python -m facts.announcements --bucket "$DOCUMENT_BUCKET"`.
- [x] Define the `Facts` CDK stack: a retained table bucket, `release_radar` namespace and six Iceberg tables.
- [x] Deploy `Facts` in `us-east-1`. On 2026-12-03 CloudFormation reported `CREATE_COMPLETE`; the S3 Tables API listed all six expected tables under `release_radar` and confirmed `ICEBERG` format and `project=managed-context` on each.
- [ ] Configure Glue catalog access, implement append-only loading and verify the sample SQL and conflict view.

The live regional table on 2026-12-02 yielded 687 distinct statements for 22 registered services across 37 regions. `listed` means the service appears in the catalog, not that a specific feature is generally available. Missing catalog rows emit no negative claims. The catalog does not supply a publication date for each listing. The statement ID is stable across repeated observations of the same source version so a loader can preserve the first observation.

The live SSM run on 2026-12-03 yielded 742 distinct statements for 22 registered services across 39 regions. Each observation cites the catalog and exact parameter path, version, modification time, and hash of the region value. A parameter modification time is not a launch date. The two catalogs were observed on different days; their aggregate counts alone do not establish a conflict.

Live bulk CSV checks for AWSContext and AmazonAthena returned 15 and 86 distinct USD price dimensions respectively. Each statement retains its offer, SKU, rate, term, tier bounds, exact decimal price, unit and effective date. Offer membership alone does not assign a SKU to a particular feature: EC2 and EBS, for example, share a registered offer. Large offers are opt-in and processed row by row; the full registry was not downloaded in this check.

The 2026-12-03 live announcement check matched F2 source versions for all 60 registered announcements and emitted 56 release-status statements and 26 region examples. Current documents can be newer than the registry; the extractor then uses a matching immutable sidecar. Region examples are partial and do not assign a release status to every feature in the named region.

Synthesize the table schemas offline with `npx --no-install cdk synth Facts --no-lookups --quiet`. All six tables require statement identity, source URL, content version, normalized-content hash and observation time; publication time is nullable. Announcement-to-service associations belong in `announcements`, allowing feature claims to stay scoped to their announcement. Catalog listings instead identify the service directly. The `Facts` stack does not configure account-wide Lake Formation permissions. A read-only preflight in `us-east-1` found neither the proposed bucket nor the Glue `s3tablescatalog` catalog.
