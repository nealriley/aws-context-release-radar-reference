# Contributing

## Layout

| Path | Contents |
|---|---|
| `src/ingest`, `src/facts` | Document ingestion and structured fact loaders |
| `src/mcp_server`, `web/` | Public snapshot search tool and browser explorer |
| `src/engine` | Offline one-hop vocabulary lookup; live engine adapters remain planned |
| `src/evals`, `evals/` | Placeholders for comparative evaluation |
| `infra/` | Python CDK app and cost guardrails |
| `ontology/`, `registry/` | Ontology and source metadata |
| `tests/` | Local and CI tests |
| `.tasks/`, `docs/` | Task status, design decisions and research |

## Local setup

Install Python 3.13 or later, uv and Node.js 24. Install AWS CLI v2.43 or later for signed AWS checks using the installer that matches your architecture (`x86_64` or `aarch64`). The Codespace dev container provides these tools and installs the project dependencies and npm-managed CDK CLI during setup.

```sh
uv sync --locked
npm ci
git config --local core.hooksPath .githooks
uv run --locked ruff check .
uv run --locked pytest
npx --no-install cdk synth --no-lookups --quiet
```

These checks work offline after dependency installation and require no AWS credentials. CDK pins `us-east-1` and takes the account from `CDK_DEFAULT_ACCOUNT` when available.

## AWS SSO

Keep your AWS config in `~/.aws/config`. Review any existing config before adding the profiles. Replace the placeholders with values from your IAM Identity Center administrator.

```ini
[sso-session main]
sso_start_url = <SSO_START_URL>
sso_region = us-east-1
sso_registration_scopes = sso:account:access

[default]
sso_session = main
sso_account_id = <AWS_ACCOUNT_ID>
sso_role_name = AWSAdministratorAccess
region = us-east-1
output = json

[profile readonly]
sso_session = main
sso_account_id = <AWS_ACCOUNT_ID>
sso_role_name = AWSReadOnlyAccess
region = us-east-1
output = json
```

Run `aws sso login --use-device-code --no-browser`. Open the printed verification URL in your browser, enter the printed code and approve the request. Verify both profiles with `aws sts get-caller-identity` and `aws sts get-caller-identity --profile readonly`. Repeat sign-in when the session expires. Recreate the config and sign in again after a Codespace rebuild.

## Budget synthesis

The optional Guardrails stack adds an account-wide monthly USD cost budget with an email alert when actual spend exceeds 80% of the configured amount. Set both context values locally before synthesizing the stack.

```sh
npx --no-install cdk synth Guardrails --no-lookups --quiet \
  -c "budgetEmail=$BUDGET_EMAIL" -c "budgetUsd=$BUDGET_USD"
```

Use an approved recipient and budget limit. The generated template and CDK assembly can contain the email address, so keep them local in the ignored `cdk.out/` directory. Ask before creating any AWS resources, including CDK bootstrap resources and the budget.

## Claiming and public-repository rules

1. Check dependencies in [the task index](.tasks/INDEX.md). Set your family to `in-progress` on `main` with your harness and date in the Claimed by column. Commit and push the claim before starting.
2. Create `task/<ID>-<slug>` and add a checklist and working notes in `.tasks/<ID>-<slug>.md`. Record design decisions in `docs/decisions.md`.
3. Open a PR to `main`. Link it in the notes and mark the family `done` once its criteria are met.

For maintainer-authorized work, review the final diff and wait for CI on the latest commit before merging. Routine PRs do not require a separate check-in with the maintainer. This applies to repository changes; merging a PR does not authorize a deployment.

Follow the hard rules in [CLAUDE.md](CLAUDE.md). Keep account IDs, SSO URLs, email addresses, credentials and fetched AWS corpus content out of tracked files, commits, PRs and issues. Use placeholders in examples and keep private notes in the ignored `CLAUDE.local.md`. The hook and CI check scan file contents from the Git index, including staged changes. Review contributions for credentials and corpus content before publishing.

## Document ingestion

From the repository root, fetch the registered documents and validate the Markdown and sidecars without AWS credentials.

```sh
uv run --locked python -m ingest --dry-run
```

After obtaining deployment approval, deploy the `Storage` stack and pass its `DocumentBucketName` output to the same CLI. Use a principal with `s3:ListBucket`, `s3:GetObject`, and `s3:PutObject` on the applicable bucket and keys.

```sh
npx --no-install cdk deploy Storage
uv run --locked python -m ingest --bucket "$DOCUMENT_BUCKET"
```

Run one writer per bucket and start Bedrock sync after ingestion exits successfully. Bedrock should index only `current/`. Every document has a typed `.md.metadata.json` sidecar. The `versions/<source-id>/<sha256>.md` pair preserves each distinct content version and its first observed metadata. Unchanged pairs incur no S3 writes. Rerunning repairs an interrupted publication. The CLI reports failed source IDs and exits nonzero if any document fails.

The registry's directory and blog feeds support discovery. Their selected items, the briefing, linked Markdown docs, and in-window release notes become documents. Pricing and regional catalogs feed the structured-facts pipeline. Dates use Unix seconds. A source without a published date has no `published_at` attribute.

Bedrock string-list metadata accepts [one to ten values per attribute](https://docs.aws.amazon.com/bedrock/latest/APIReference/API_agent_MetadataAttributeValue.html). In `current/`, service associations use `services`, then `services_2`, `services_3`, etc. for overflow; an empty list is omitted. Include overflow attributes when filtering on service membership. The immutable archival sidecar retains the full list.

### Scheduled document ingestion

From the repository root, package the locked runtime dependencies and registry, then synthesize the optional `Ingestion` stack:

```sh
asset=$(scripts/package-ingestion.sh)
npx --no-install cdk synth Ingestion --no-lookups --quiet -c "ingestionAsset=$asset"
```

After deployment approval, use `cdk deploy Ingestion` with the same context option. Rebuild the asset for registry or code changes. EventBridge invokes the writer daily at 04:00 UTC. Lambda runs one invocation at a time, with a 15-minute timeout and no automatic retries. Check the function's CloudWatch logs for counts and failed source IDs. Before running the CLI against this bucket, disable the rule and confirm the scheduled writer is idle. A subsequent run repairs a partial publication.
