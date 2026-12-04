from aws_cdk import CfnOutput
from aws_cdk import aws_bedrock as bedrock
from aws_cdk import aws_iam as iam


def add_document_knowledge_base(stack, bucket, kb_name="release-radar"):
    role = iam.Role(
        stack,
        "DocumentReader",
        assumed_by=iam.ServicePrincipal("bedrock.amazonaws.com").with_conditions(
            {
                "StringEquals": {"aws:SourceAccount": stack.account},
                "ArnLike": {
                    "aws:SourceArn": stack.format_arn(
                        service="bedrock", resource="knowledge-base", resource_name="*"
                    )
                },
            }
        ),
        inline_policies={
            "ReadCorpus": iam.PolicyDocument(
                statements=[
                    iam.PolicyStatement(
                        actions=["s3:ListBucket"], resources=[bucket.bucket_arn]
                    ),
                    iam.PolicyStatement(
                        actions=["s3:GetObject"],
                        resources=[bucket.arn_for_objects("current/*")],
                    ),
                ]
            )
        },
    )
    kb = bedrock.CfnKnowledgeBase(
        stack,
        "ReleaseRadar",
        name=kb_name,
        role_arn=role.role_arn,
        knowledge_base_configuration=bedrock.CfnKnowledgeBase.KnowledgeBaseConfigurationProperty(
            type="MANAGED",
            managed_knowledge_base_configuration=bedrock.CfnKnowledgeBase.ManagedKnowledgeBaseConfigurationProperty(
                embedding_model_type="MANAGED"
            ),
        ),
    )
    source = bedrock.CfnDataSource(
        stack,
        "CurrentDocuments",
        name=f"{kb_name}-current",
        knowledge_base_id=kb.attr_knowledge_base_id,
        data_deletion_policy="DELETE",
        data_source_configuration=bedrock.CfnDataSource.DataSourceConfigurationProperty(
            type="MANAGED_KNOWLEDGE_BASE_CONNECTOR",
            managed_knowledge_base_connector_configuration=bedrock.CfnDataSource.ManagedKnowledgeBaseConnectorConfigurationProperty(
                connector_parameters={
                    "type": "S3",
                    "version": "1",
                    "connectionConfiguration": {
                        "bucketName": bucket.bucket_name,
                        "bucketOwnerAccountId": stack.account,
                    },
                    "filterConfiguration": {"inclusionPrefixes": ["current/"]},
                },
            ),
        ),
    )
    CfnOutput(stack, "KnowledgeBaseId", value=kb.attr_knowledge_base_id)
    CfnOutput(stack, "DocumentDataSourceId", value=source.attr_data_source_id)
    catalog_root = stack.format_arn(service="glue", resource="catalog")
    facts_catalog = f"{catalog_root}/s3tablescatalog/managed-context-facts"
    for name, principal, source_arn, send_action, send_resources in (
        (
            "DocumentConnection",
            "bedrock",
            kb.attr_knowledge_base_arn,
            "bedrock:SendKnowledgeBaseEntities",
            [kb.attr_knowledge_base_arn],
        ),
        (
            "FactConnection",
            "glue",
            facts_catalog,
            "glue:SendMetadata",
            [catalog_root, facts_catalog],
        ),
    ):
        ingestion_role = iam.Role(
            stack,
            f"{name}Ingestion",
            assumed_by=iam.ServicePrincipal(
                f"{principal}.amazonaws.com"
            ).with_conditions(
                {
                    "StringEquals": {"aws:SourceAccount": stack.account},
                    "ArnEquals": {"aws:SourceArn": source_arn},
                }
            ),
            inline_policies={
                "Ingest": iam.PolicyDocument(
                    statements=[
                        iam.PolicyStatement(
                            actions=["context:IngestAgentContext"],
                            resources=["*"],
                            conditions={
                                "ArnEquals": {"context:SourceArn": source_arn},
                                "StringEquals": {"aws:ResourceAccount": stack.account},
                            },
                        ),
                        iam.PolicyStatement(
                            actions=[send_action], resources=send_resources
                        ),
                    ]
                )
            },
        )
        CfnOutput(stack, f"{name}RoleArn", value=ingestion_role.role_arn)
