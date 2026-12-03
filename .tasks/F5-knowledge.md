# F5 knowledge layer

- [x] Define and synthesize the `Knowledge` stack: Bedrock Managed KB, managed embeddings, read-only S3 service role and managed S3 connector over `current/`.
- [ ] Deploy the stack, start one ingestion job after successful F2 publication, and verify `Retrieve` returns provenance sidecars with the indexed text.
- [ ] Connect the KB and the project Glue catalog to AWS Context, map the published ontology and configure review for merges and grounding.
- [ ] Verify all retrieval operations, source citations, usage and teardown/recreation.

The [managed connector](https://docs.aws.amazon.com/bedrock/latest/userguide/kb-managed-ds-s3.html) uses `MANAGED_KNOWLEDGE_BASE_CONNECTOR` with S3 `connectorParameters`. It discovers adjacent `.metadata.json` files. The role can list the corpus bucket but can read objects only in `current/`. Sync is explicit so that the reader does not race an incomplete F2 publication.

Preflight on 2026-12-03 found 121 Markdown documents and 121 sidecars totaling 943,201 bytes. At the researched $5/GB-month rate, that raw size corresponds to approximately $0.005/month before any minimums or other charges. One managed `Retrieve` is about $0.001. This estimate excludes the later AWS Context graph and its operations.
