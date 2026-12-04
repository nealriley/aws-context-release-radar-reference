# F5 knowledge layer

- [x] Define and synthesize the `Knowledge` stack: Bedrock Managed KB, managed embeddings, read-only S3 service role and managed S3 connector over `current/`.
- [x] Deploy `Knowledge`, run the initial sync and verify provenance on a live managed `Retrieve`.
- [x] Repair the briefing sidecar and verify complete index coverage: 121 of 121 documents indexed.
- [x] Connect the KB and the project Glue catalog to a private AWS Context graph, map the published seed and configure review for merges and grounding.
- [x] Verify document citations, graph search and traversal, application-role SQL, and teardown/recreation of the dedicated graph.
- [ ] Measure billed units per operation.

The [managed connector](https://docs.aws.amazon.com/bedrock/latest/userguide/kb-managed-ds-s3.html) uses `MANAGED_KNOWLEDGE_BASE_CONNECTOR` with S3 `connectorParameters`. It discovers adjacent `.metadata.json` files. The role can list the corpus bucket but can read objects only in `current/`. Sync is explicit so that the reader does not race an incomplete F2 publication.

Preflight on 2026-12-03 found 121 Markdown documents and 121 sidecars totaling 943,201 bytes. At the researched $5/GB-month rate, that raw size corresponds to approximately $0.005/month before any minimums or other charges. One managed `Retrieve` is about $0.001. This estimate excludes the later AWS Context graph and its operations.

On 2026-12-04 CloudFormation reported `CREATE_COMPLETE`. The first sync reported `COMPLETE` with 121 documents and 121 metadata files scanned, 120 indexed, and one failed. Comparing the paginated Bedrock document inventory with S3 isolated the briefing. Its Markdown object and metadata sidecar both exist; the job returned only a generic crawl failure, so the cause is not verified.

One managed retrieval asking about AWS Context GA regions returned four hits, led by the registered GA announcement. All four matched their S3 sidecars on URL, retrieval time, version and normalized-content SHA-256. Three included matching publication times; the fourth was an undated documentation page, with the field absent from both sources. No text from the retrieved chunks is stored in this repository.

The briefing sidecar contained 11 services in one `STRING_LIST`; Bedrock accepts at most 10 per attribute. The deployed writer now splits the current sidecar's list without changing immutable versions. After repairing only that sidecar, one incremental sync scanned all 121 document pairs, indexed one new document and reported zero failures. Bedrock's paginated inventory independently showed 121 `INDEXED` documents, including the briefing.

### Context connection preflight (2026-12-04)

The two ingestion roles in `Knowledge` are distinct from the KB's S3 reader. Bedrock sends entities from this KB; Glue sends metadata from the `managed-context-facts` catalog. Neither role grants table queries or document retrieval. Start with the signed caller's own permissions for private smoke tests. See the [KB ingestion role](https://docs.aws.amazon.com/context/latest/userguide/unstructured-connect-kb.html) and [Glue ingestion role and discovery prerequisite](https://docs.aws.amazon.com/context/latest/userguide/glue-data-catalog-source.html).

`glue get-catalog-discovery` reported `OPTED_OUT` in `us-east-1`, and `context list-agent-contexts` returned no contexts. Glue's `PutCatalogDiscovery` accepts only a mode, not a bucket or catalog selector: enabling it is an account-level decision in the region. This is separate from restricting the Context connection to the project catalog. Do not silently substitute the root catalog if Context rejects the project's direct federated catalog ARN.

### Live connection setup (2026-12-04)

Enabled Glue discovery in `us-east-1` and verified `OPTED_IN`. Deployed both ingestion roles. The private `release-radar-documents` connection is `ACTIVE` with caller-based query permissions. No agent context exists yet.

Context rejected the working Athena catalog `catalog/managed-context-facts`: its API accepts only the root Glue catalog or `catalog/s3tablescatalog/<bucket>`. Neither the canonical parent nor the bucket child exists. No root-catalog connection was created. The [canonical S3 Tables integration](https://docs.aws.amazon.com/AmazonS3/latest/userguide/s3-tables-integrating-aws.html) uses a regional parent over `bucket/*`; enabling it exposes metadata for other table buckets to Glue subject to IAM. This is wider than the direct F3 catalog. Obtain approval before enabling that integration, then scope Context and the Glue ingestion role to the canonical project bucket ARN. Reuse the active document connection; create the agent context only after both connections are verified.

### Private graph verification (2026-12-04)

After approval, `uv run python scripts/configure_facts_catalog.py --regional-integration` registered the canonical parent in `us-east-1`. The child `s3tablescatalog/managed-context-facts` exposed exactly six tables. Updated the Glue ingestion role's source restriction to that child. Reused the active document connection and created `release-radar-facts` for only the child catalog.

`GetAgentContext` reported `release-radar` **ACTIVE** with both mappings. The KB uses the published Release Radar seed. Glue uses the full AWS-managed ontology ARN returned by `GetOntology(ontologyId="data")`; the short ID `data` was incorrectly treated as a custom ontology in `CreateAgentContext`. The default policy holds grounding and trace proposals. Attached a separate Cedar `forbid ... PublishChangeSet` rule for `ENTITY_RESOLUTION`, verified both policies, then enabled entity resolution. No resource-sharing policy was created.

An initial keyword search returned zero hits. Started a KB sync after binding the two sources. `ExecuteSql` passed request validation with `query.sql.tables=[{"glueTableArn": ...}]` (the pinned SDK does not accept the documentation's `tableArnList`), but Context denied the call before querying Glue. Caller-based Glue access does not support this IAM Identity Center session's legacy trusted identity propagation. No account sign-in setting was changed. The SQL and agentic retrieval acceptance checks remain open.
The post-binding sync completed with 121 document/metadata pairs scanned, no changes and zero failures. A subsequent `SearchAgentContext` for `AWS Context` using `AUTO` returned three hits without an authorization challenge. This verifies graph search, not SQL or claim-level citation correctness.

### Scoped SQL role experiment (2026-12-04)

Deployed the `Facts` stack's `ContextQueryRoleArn` and created `release-radar-facts-reader` with that role in `accessConfig.iamRole.roleArn`. Glue table reads are limited to the six named project tables and their catalog ancestors; S3 Tables data reads use the six actual table ARNs. The role trusts the Context service in this account/region and supports `sts:SetContext`. `lakeformation:GetDataAccess` requires a wildcard resource.

Replaced only the structured graph mapping, verified the `ACTIVE` context still references the document connection and the new facts connection, and removed the superseded connection after checking it was unmapped. Re-read the replacement's access configuration and confirmed it references the deployed role. A bounded price query **still** returned the legacy IAM Identity Center trusted-identity-propagation denial before reading Glue. This path is not verified for workforce SSO callers; changing the connection role is insufficient. No account-wide identity settings were changed.

### Service-to-service SQL verification (2026-12-04)

A temporary Lambda execution role with only `context:ExecuteSql` on `release-radar` invoked the same bounded `eu-west-1` price query once through `release-radar-facts-reader`. It returned the two expected paid dimensions, each with its Price List source URL, source version, publication and observation timestamps, and normalized-content SHA-256. The function, inline policy and execution role were deleted after the invocation. This verifies application access through the connection's read-only data role. The legacy workforce SSO restriction still applies to direct calls.

### Retrieval smoke and isolation blocker (2026-12-04)

Search returned ten hits and a one-hop traversal returned one item. Three of four agentic questions directly cited the expected announcement document. The C9gd response did not pass direct-document citation verification; a diagnostic response cited graph nodes. Agentic requests did not expose billed unit counts in the response. A cited `documentId` is an internal S3 location, not a consumer-facing URL: obtain official provenance from the matching sidecar.

Graph search also returned node identifiers outside the registered corpus bucket. Read-only inventory confirmed that the deployed KB contains the expected connector **and one additional connector**. No outside document was opened to diagnose this. The graph is not verified corpus-isolated. Do not expose it or reuse it as a public graph. The smoke runner now checks KB connector inventory before retrieval. A clean KB and graph with verified source isolation are required before resuming; do not delete another workload's connector. Removing a source alone would not prove previously ingested graph nodes are gone.

### Dedicated replacement (2026-12-04)

Deployed `CorpusKnowledge` separately from `Knowledge`. The new S3 connector accepts only the existing `current/` prefix. Before ingestion the S3 key inventory matched exactly the 121 registry documents and their sidecars. The new graph uses the dedicated document connection and the existing read-only project facts connection. The original KB, graph and unrelated connector were not changed.

`scripts/verify_context_retrieval.py` targets the replacement. Before any retrieval it verifies the graph's two source ARNs, the KB's single connector and the exact set and status of indexed documents. A document citation can be a direct S3 identifier or an encoded document node: the latter must resolve under the dedicated KB and connector before its S3 URI is compared with the registry allowlist.
The replacement's initial sync indexed 121 new documents with zero failures or skips. The live smoke test verified both mappings, one connector and an exact 121-document inventory. Search returned ten hits and traversal one item. All four agentic questions cited their expected registered announcement; each citation resolved to the official URL, publication and retrieval timestamps, source version and normalized-content hash. This checks citation identity, not full answer accuracy or billed units.

### Graph lifecycle rehearsal (2026-12-04)

`uv run --locked python scripts/corpus_graph.py inspect` verifies project ownership, the dedicated KB connector, both active connections, and the ontology mappings. `create` reconciles the graph over those existing dependencies, with entity resolution enabled only after attaching the merge-review policy. Running both against the live replacement returned the same active graph. Neither operation starts a KB sync.

`delete --confirm-id <verified-graph-id>` removes only that graph and waits for its disappearance. It preserves the KB, documents, tables, connections, policies, and original graph. **A real delete/recreate was not performed in this rehearsal.** After an approved rebuild, run a KB sync after binding, verify the exact indexed inventory, and rerun the citation smoke before switching callers to the new graph ID.

The `AWS/Context` CloudWatch namespace listed no metrics in the deployment region on this check. Per-operation billed agent units are still unverified; timing and example pricing are not measurements of consumption.

### Live recovery (2026-12-04)

Deleted only the dedicated project graph after confirming its exact ID, then recreated it with a different ID over the existing isolated KB and facts connection. After resync (121 document pairs, zero failures), source and ontology checks passed, search returned ten hits, one-hop traversal returned two items, and all four expected announcement citations resolved with provenance. Original shared resources remained intact.
