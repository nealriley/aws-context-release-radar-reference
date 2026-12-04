import os
from math import isfinite

from aws_cdk import App, CfnOutput, Duration, Environment, Stack, Tags, aws_s3
from budget import MonthlyBudget
from fact_storage import add_fact_storage
from knowledge import add_document_knowledge_base
from public_poc import add_public_poc
from scheduled_ingestion import add_ingestion_schedule


def main():
    app = App()
    environment = Environment(account=os.getenv("CDK_DEFAULT_ACCOUNT"), region="us-east-1")
    storage = Stack(app, "Storage", env=environment)
    bucket = aws_s3.Bucket(
        storage,
        "DocumentCorpus",
        encryption=aws_s3.BucketEncryption.S3_MANAGED,
        block_public_access=aws_s3.BlockPublicAccess.BLOCK_ALL,
        enforce_ssl=True,
        versioned=True,
        lifecycle_rules=[
            aws_s3.LifecycleRule(
                abort_incomplete_multipart_upload_after=Duration.days(7),
            ),
            aws_s3.LifecycleRule(
                prefix="current/",
                noncurrent_version_expiration=Duration.days(90),
            ),
        ],
    )
    CfnOutput(storage, "DocumentBucketName", value=bucket.bucket_name)
    add_fact_storage(Stack(app, "Facts", env=environment))
    add_document_knowledge_base(Stack(app, "Knowledge", env=environment), bucket)
    add_document_knowledge_base(Stack(app, "CorpusKnowledge", env=environment), bucket, kb_name="release-radar-corpus")
    for name in ("Service", "Edge"):
        Stack(app, name, env=environment)

    if asset := app.node.try_get_context("ingestionAsset"):
        add_ingestion_schedule(Stack(app, "Ingestion", env=environment), bucket, asset)

    if public_asset := app.node.try_get_context("publicAsset"):
        add_public_poc(Stack(app, "PublicRadar", env=environment), public_asset)

    email = app.node.try_get_context("budgetEmail")
    amount = app.node.try_get_context("budgetUsd")
    if email is not None or amount is not None:
        if not isinstance(email, str) or not email.strip() or amount is None:
            raise ValueError("Set both budgetEmail and budgetUsd in CDK context")
        try:
            limit = float(amount)
        except (TypeError, ValueError, OverflowError) as error:
            raise ValueError("budgetUsd must be a positive dollar amount") from error
        if not isfinite(limit) or limit <= 0:
            raise ValueError("budgetUsd must be a positive dollar amount")
        stack = Stack(app, "Guardrails", env=environment)
        MonthlyBudget(stack, "MonthlyBudget", email=email.strip(), limit=limit)

    Tags.of(app).add("project", "managed-context")
    app.synth()


if __name__ == "__main__":
    main()
