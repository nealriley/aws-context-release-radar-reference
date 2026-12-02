# F2 Document ingestion pipeline

[Pull request #3](https://github.com/nealriley/aws-context-release-radar-reference/pull/3)
- [x] Fetch and normalize registered documents.
- [x] Store current Markdown and provenance alongside immutable versions.
- [x] Add a private storage bucket, CLI, and synthetic tests.
- [ ] Verify a full run and an unchanged rerun against S3 after deployment approval.
- [x] Import 121 live documents through the S3 SDK against an emulator and verify that all 121 are unchanged on rerun.
- [ ] Add scheduled ingestion after the deployed run is stable.

The synthetic tests cover changed content and recovery after an interrupted current-pair update. CDK synthesis confirmed versioning, encryption, public access blocks, and lifecycle rules. The deployed S3 smoke test requires approval to create AWS resources.
