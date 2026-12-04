# F7 web POC

`PublicRadar` hosts the static browser explorer on CloudFront, with a private S3 origin. The MCP endpoint is an AgentCore Gateway with no inbound authentication, a regional WAF association, and one bounded-concurrency Lambda target. Snapshot builds explicitly allowlist public fields. The website exposes the Gateway endpoint in `connection.json`; no raw Context endpoints are published. Refresh the snapshot and redeploy to publish changes.
