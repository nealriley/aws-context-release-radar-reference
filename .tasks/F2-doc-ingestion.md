# F2 Document ingestion pipeline

[Pull request #3](https://github.com/nealriley/aws-context-release-radar-reference/pull/3)
- [x] Fetch and normalize registered documents.
- [x] Store current Markdown and provenance alongside immutable versions.
- [x] Add a private storage bucket, CLI, and synthetic tests.
- [x] Verify a full run and an unchanged rerun against deployed S3 in `us-east-1`.
- [x] Import 121 live documents through the S3 SDK against an emulator and verify that all 121 are unchanged on rerun.
- [x] Implement and synthesize the optional daily EventBridge-to-Lambda ingestion stack.
- [x] Deploy the schedule and verify its Lambda writer against the live corpus.

The synthetic tests cover changed content and recovery after an interrupted current-pair update. CDK synthesis confirmed versioning, encryption, public access blocks, and lifecycle rules.

### Live S3 verification, 2026-12-02

[Pull request #5](https://github.com/nealriley/aws-context-release-radar-reference/pull/5)

Bootstrapped CDK and deployed `Storage` in `us-east-1`. All passes used the same `DocumentBucketName` output.

| Pass | Written | Unchanged | Failed |
|---|---:|---:|---:|
| Initial import | 73 | 0 | 48 |
| Recovery | 48 | 73 | 0 |
| Immediate rerun | 0 | 121 | 0 |

The local DNS resolver failed to resolve `docs.aws.amazon.com` during the initial import. For recovery and verification, the ingestion process used a DNS-over-HTTPS lookup for that hostname; the source URLs and HTTPS verification stayed unchanged. No bucket reset was needed.

[Pull request #6](https://github.com/nealriley/aws-context-release-radar-reference/pull/6) deployed the `Ingestion` stack in `us-east-1`. EventBridge reported the daily 04:00 UTC rule enabled with one target. A direct invocation of the deployed Lambda returned `{"unchanged": 121}` with no function error. Timer-triggered delivery was not observed during this check.
