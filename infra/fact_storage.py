from aws_cdk import CfnOutput, RemovalPolicy, aws_athena, aws_s3tables

from facts.schema import FIELDS, PROVENANCE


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
    aws_athena.CfnWorkGroup(
        stack,
        "FactQueries",
        name="managed-context-facts",
        work_group_configuration=aws_athena.CfnWorkGroup.WorkGroupConfigurationProperty(
            enforce_work_group_configuration=True,
            bytes_scanned_cutoff_per_query=100 * 1024 * 1024,
            managed_query_results_configuration=aws_athena.CfnWorkGroup.ManagedQueryResultsConfigurationProperty(
                enabled=True
            ),
        ),
    )
