# F0 Foundations

- [x] Accept D8 and scaffold the Python packages, tests and project directories.
- [x] Synthesize Storage, Knowledge, Service and Edge in us-east-1.
- [x] Synthesize the tagged monthly budget with an email subscriber.
- [x] Check whether AWS publishes an agent-unit metric.
- [x] Set up Codespace tooling, CI, the pre-commit hook and contributor instructions.
- [ ] Verify the GitHub Actions checks and link the pull request.

## Findings and follow-up

- Both SSO roles authenticated. AWS Context and Bedrock returned empty listings in us-east-1, and Pricing recognized AWSContext.
- CloudWatch metric discovery in us-east-1 returned no Context metrics. TODO Before enabling the usage alarm, confirm the AWS Context agent-unit metric namespace, name and dimensions after usage is available.
- Guardrails is an optional stack with an account-wide monthly USD budget and an email alert at 80% of actual spend. CI synthesizes it with synthetic input and verifies the notification and project tag.
- Bootstrap and deployment are deferred until explicitly approved. No AWS resources were created.
- After F0 lands, F1 and F6 (mock) can start and F4 can continue. F8 question authoring can start after F1 defines the source scope.
