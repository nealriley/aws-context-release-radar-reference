from aws_cdk import CfnOutput, RemovalPolicy, aws_athena, aws_s3tables
from aws_cdk import aws_iam as iam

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
    table_arns = []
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
        table_arns.append(table.attr_table_arn)
    principal = iam.ServicePrincipal("context.amazonaws.com")
    conditions = {
        "StringEquals": {"aws:SourceAccount": stack.account},
        "ArnLike": {"aws:SourceArn": stack.format_arn(service="context", resource="*")},
    }
    reader = iam.Role(
        stack, "ContextQueryReader", assumed_by=principal.with_conditions(conditions)
    )
    reader.assume_role_policy.add_statements(
        iam.PolicyStatement(
            actions=["sts:SetContext"], principals=[principal], conditions=conditions
        )
    )
    catalog = stack.format_arn(service="glue", resource="catalog")
    path = f"s3tablescatalog/{bucket.table_bucket_name}"
    database_path = f"{path}/{namespace.namespace}"
    reader.add_to_policy(
        iam.PolicyStatement(
            actions=["glue:GetTable"],
            resources=[
                catalog,
                f"{catalog}/s3tablescatalog",
                f"{catalog}/{path}",
                stack.format_arn(
                    service="glue", resource="database", resource_name=database_path
                ),
                *[
                    stack.format_arn(
                        service="glue",
                        resource="table",
                        resource_name=f"{database_path}/{name}",
                    )
                    for name in FIELDS
                ],
            ],
        )
    )
    reader.add_to_policy(
        iam.PolicyStatement(
            actions=["s3tables:GetTableBucket", "s3tables:GetNamespace"],
            resources=[bucket.attr_table_bucket_arn],
        )
    )
    reader.add_to_policy(
        iam.PolicyStatement(
            actions=[
                "s3tables:GetTable",
                "s3tables:GetTableMetadataLocation",
                "s3tables:GetTableData",
            ],
            resources=table_arns,
        )
    )
    reader.add_to_policy(
        iam.PolicyStatement(actions=["lakeformation:GetDataAccess"], resources=["*"])
    )
    CfnOutput(stack, "ContextQueryRoleArn", value=reader.role_arn)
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
