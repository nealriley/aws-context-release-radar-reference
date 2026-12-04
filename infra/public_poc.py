from pathlib import Path

from aws_cdk import CfnOutput, Duration
from aws_cdk import aws_bedrockagentcore as agentcore
from aws_cdk import aws_cloudfront as cloudfront
from aws_cdk import aws_cloudfront_origins as origins
from aws_cdk import aws_iam as iam
from aws_cdk import aws_lambda as lambda_
from aws_cdk import aws_s3 as s3
from aws_cdk import aws_s3_deployment as deployment
from aws_cdk import aws_wafv2 as waf


def add_public_poc(stack, asset):
    root = Path(asset)
    # CDK uploads entire directories. Reject stale or unexpected build output
    # rather than publishing it (or silently deleting someone's local files).
    for folder, expected in (
        (
            "site",
            {"index.html", "vocabulary.html", "announcements.json", "vocabulary.json"},
        ),
        ("tool", {"handler.py", "engine", "announcements.json", "vocabulary.json"}),
        ("tool/engine", {"vocabulary.py"}),
    ):
        directory = root / folder
        entries = list(directory.iterdir())
        if (
            directory.is_symlink()
            or {p.name for p in entries} != expected
            or any(
                p.is_symlink()
                or not (p.is_dir() if p == root / "tool/engine" else p.is_file())
                for p in entries
            )
        ):
            raise ValueError(
                f"{directory} must contain only {sorted(expected)} as regular files"
            )
    for filename in ("announcements.json", "vocabulary.json"):
        if (root / "site" / filename).read_bytes() != (
            root / "tool" / filename
        ).read_bytes():
            raise ValueError(
                "Browser and MCP snapshots differ; rebuild before publishing"
            )
    target = lambda_.Function(
        stack,
        "Search",
        runtime=lambda_.Runtime.PYTHON_3_13,
        handler="handler.handler",
        code=lambda_.Code.from_asset(str(root / "tool")),
        timeout=Duration.seconds(5),
        memory_size=128,
        reserved_concurrent_executions=3,
    )
    role = iam.Role(
        stack,
        "GatewayRole",
        assumed_by=iam.ServicePrincipal(
            "bedrock-agentcore.amazonaws.com"
        ).with_conditions({"StringEquals": {"aws:SourceAccount": stack.account}}),
    )
    grant = target.grant_invoke(role)
    gateway = agentcore.CfnGateway(
        stack,
        "Gateway",
        name="release-radar-public",
        protocol_type="MCP",
        authorizer_type="NONE",
        role_arn=role.role_arn,
    )
    tool = agentcore.CfnGatewayTarget(
        stack,
        "SearchTarget",
        name="radar",
        gateway_identifier=gateway.attr_gateway_identifier,
        credential_provider_configurations=[
            {"credentialProviderType": "GATEWAY_IAM_ROLE"}
        ],
        target_configuration={
            "mcp": {
                "lambda": {
                    "lambdaArn": target.function_arn,
                    "toolSchema": {
                        "inlinePayload": [
                            {
                                "name": "search_announcements",
                                "description": "Search all official AWS What's New announcements in the Nov 17–Dec 4 2026 UTC inventory. Empty query lists all. Pass next_offset as offset to continue. Curated facts are distinguished from directory-only entries.",
                                "inputSchema": {
                                    "type": "object",
                                    "properties": {
                                        "query": {
                                            "type": "string",
                                            "description": "Search words, e.g. Athena preview",
                                        },
                                        "offset": {
                                            "type": "integer",
                                            "description": "Nonnegative result offset; defaults to zero.",
                                        },
                                    },
                                    "required": ["query"],
                                },
                            },
                            {
                                "name": "search_vocabulary",
                                "description": "Search source vocabulary, cited guides, feature and service pages, and landing checks. Returns one citing record; pass next_offset to continue. Mentions are discovery leads.",
                                "inputSchema": {
                                    "type": "object",
                                    "properties": {
                                        "topic": {
                                            "type": "string",
                                            "description": "Search words, e.g. Aurora PostgreSQL S3 Tables",
                                        },
                                        "offset": {
                                            "type": "integer",
                                            "description": "Nonnegative result offset (default zero)",
                                        },
                                    },
                                    "required": ["topic"],
                                },
                            },
                        ]
                    },
                }
            }
        },
    )
    grant.apply_before(tool)
    acl = waf.CfnWebACL(
        stack,
        "GatewayAcl",
        scope="REGIONAL",
        default_action={"allow": {}},
        visibility_config={
            "cloudWatchMetricsEnabled": True,
            "metricName": "ReleaseRadarGateway",
            "sampledRequestsEnabled": False,
        },
        rules=[
            {
                "name": "PerIpLimit",
                "priority": 0,
                "action": {"block": {}},
                "statement": {
                    "rateBasedStatement": {
                        "limit": 120,
                        "aggregateKeyType": "IP",
                        "evaluationWindowSec": 60,
                    }
                },
                "visibilityConfig": {
                    "cloudWatchMetricsEnabled": True,
                    "metricName": "ReleaseRadarIpLimit",
                    "sampledRequestsEnabled": False,
                },
            }
        ],
    )
    association = waf.CfnWebACLAssociation(
        stack,
        "ProtectGateway",
        resource_arn=gateway.attr_gateway_arn,
        web_acl_arn=acl.attr_arn,
    )
    tool.add_resource_dependency(association)
    bucket = s3.Bucket(
        stack,
        "PublicSnapshotOrigin",
        block_public_access=s3.BlockPublicAccess.BLOCK_ALL,
        enforce_ssl=True,
    )
    site = cloudfront.Distribution(
        stack,
        "Website",
        default_root_object="index.html",
        default_behavior=cloudfront.BehaviorOptions(
            origin=origins.S3BucketOrigin.with_origin_access_control(bucket),
            viewer_protocol_policy=cloudfront.ViewerProtocolPolicy.REDIRECT_TO_HTTPS,
            response_headers_policy=cloudfront.ResponseHeadersPolicy.SECURITY_HEADERS,
        ),
    )
    deployment.BucketDeployment(
        stack,
        "SiteFiles",
        destination_bucket=bucket,
        sources=[
            deployment.Source.asset(str(root / "site")),
            deployment.Source.json_data(
                "connection.json", {"url": gateway.attr_gateway_url}
            ),
        ],
        distribution=site,
        distribution_paths=["/*"],
    )
    CfnOutput(stack, "WebsiteUrl", value=f"https://{site.distribution_domain_name}")
    CfnOutput(stack, "McpUrl", value=gateway.attr_gateway_url)
