# F3 structured facts

- [x] Extract positive regional-table observations for registered services. Run `uv run --locked python -m facts.regional` to stream JSON Lines; keep output out of git.
- [ ] Add SSM, Price List and announcement-derived observations.
- [ ] Define and deploy the S3 Tables schemas, implement append-only loading and verify the sample SQL and conflict view.

The live regional table on 2026-12-02 yielded 687 distinct statements for 22 registered services across 37 regions. `listed` means the service appears in the catalog, not that a specific feature is generally available. Missing catalog rows emit no negative claims. The catalog does not supply a publication date for each listing. The statement ID is stable across repeated observations of the same source version so a loader can preserve the first observation.
