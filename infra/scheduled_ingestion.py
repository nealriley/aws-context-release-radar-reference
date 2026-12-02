from aws_cdk import (
    Duration,
)
from aws_cdk import (
    aws_events as events,
)
from aws_cdk import (
    aws_events_targets as targets,
)
from aws_cdk import (
    aws_iam as iam,
)
from aws_cdk import (
    aws_lambda as lambda_,
)
from aws_cdk import (
    aws_logs as logs,
)


def add_ingestion_schedule(stack, bucket, asset):
    log_group = logs.LogGroup(
        stack, "IngestionLogs", retention=logs.RetentionDays.TWO_WEEKS
    )
    writer = lambda_.Function(
        stack,
        "DocumentWriter",
        runtime=lambda_.Runtime.PYTHON_3_13,
        handler="ingest.scheduled.handler",
        code=lambda_.Code.from_asset(asset, exclude=["__pycache__", "*.pyc"]),
        environment={"DOCUMENT_BUCKET": bucket.bucket_name},
        memory_size=512,
        timeout=Duration.minutes(15),
        reserved_concurrent_executions=1,
        retry_attempts=0,
        log_group=log_group,
    )
    writer.add_to_role_policy(
        iam.PolicyStatement(actions=["s3:ListBucket"], resources=[bucket.bucket_arn])
    )
    writer.add_to_role_policy(
        iam.PolicyStatement(
            actions=["s3:GetObject", "s3:PutObject"],
            resources=[
                bucket.arn_for_objects(prefix) for prefix in ("current/*", "versions/*")
            ],
        )
    )
    events.Rule(
        stack,
        "DailyIngestion",
        schedule=events.Schedule.cron(hour="4", minute="0"),
        targets=[targets.LambdaFunction(writer, retry_attempts=0)],
    )
