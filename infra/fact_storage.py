from aws_cdk import CfnOutput, RemovalPolicy, aws_s3tables

# Field IDs are persistent Iceberg identities. Append new fields; never reorder
# or reuse an existing position. All source dates are normalized to UTC on load.
PROVENANCE = (
    ("statement_id", "string"),
    ("source_url", "string"),
    ("source_version", "string"),
    ("content_sha256", "string"),
    ("published_at", "timestamp"),
    ("observed_at", "timestamp"),
)
FIELDS = {
    "services": (
        ("service", "string"),
        ("pricing_offer", "string"),
        ("regional_service_code", "string"),
        ("regional_table_name", "string"),
    ),
    "announcements": (
        ("announcement", "string"),
        ("service", "string"),
        ("announcement_source", "string"),
    ),
    "sources": (
        ("source_id", "string"),
        ("source_type", "string"),
        ("license_class", "string"),
        ("fetch_method", "string"),
        ("registered_url", "string"),
    ),
    "availability_statements": (
        ("service", "string"),
        ("announcement", "string"),
        ("region", "string"),
        ("status", "string"),
        ("source_parameter", "string"),
        ("source_modified_at", "timestamp"),
    ),
    "release_status_statements": (("announcement", "string"), ("status", "string")),
    "price_statements": (
        ("offer_code", "string"),
        ("sku", "string"),
        ("rate_code", "string"),
        ("offer_term_code", "string"),
        ("term_type", "string"),
        ("region", "string"),
        ("usage_type", "string"),
        ("operation", "string"),
        ("unit", "string"),
        ("usd", "decimal(38,18)"),
        ("starting_range", "string"),
        ("ending_range", "string"),
        ("effective_at", "timestamp"),
    ),
}


def add_fact_storage(stack):
    bucket = aws_s3tables.CfnTableBucket(
        stack, "FactBucket", table_bucket_name="managed-context-facts"
    )
    bucket.apply_removal_policy(RemovalPolicy.RETAIN)
    namespace = aws_s3tables.CfnNamespace(
        stack,
        "FactNamespace",
        namespace="release_radar",
        table_bucket_arn=bucket.attr_table_bucket_arn,
    )
    namespace.apply_removal_policy(RemovalPolicy.RETAIN)
    for name, fields in FIELDS.items():
        columns = [
            aws_s3tables.CfnTable.SchemaFieldProperty(
                id=index,
                name=field,
                type=kind,
                required=field
                in {
                    "statement_id",
                    "source_url",
                    "source_version",
                    "content_sha256",
                    "observed_at",
                },
            )
            for index, (field, kind) in enumerate(PROVENANCE + fields, start=1)
        ]
        table = aws_s3tables.CfnTable(
            stack,
            name,
            table_name=name,
            table_bucket_arn=bucket.attr_table_bucket_arn,
            namespace=namespace.namespace,
            open_table_format="ICEBERG",
            iceberg_metadata=aws_s3tables.CfnTable.IcebergMetadataProperty(
                iceberg_schema=aws_s3tables.CfnTable.IcebergSchemaProperty(
                    schema_field_list=columns
                )
            ),
        )
        table.add_resource_dependency(namespace)
        table.apply_removal_policy(RemovalPolicy.RETAIN)
    CfnOutput(stack, "FactTableBucketArn", value=bucket.attr_table_bucket_arn)
