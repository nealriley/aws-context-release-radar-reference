"""EventBridge entry point for the single scheduled writer."""

import json
import os
from pathlib import Path

from boto3 import client

from .__main__ import ingest
from .sources import Fetcher
from .storage import S3Archive


def handler(event, context):
    registry = json.loads(
        (Path(__file__).resolve().parents[1] / "registry/corpus.json").read_text()
    )
    counts = ingest(
        registry, Fetcher(), S3Archive(client("s3"), os.environ["DOCUMENT_BUCKET"])
    )
    print(json.dumps(dict(counts)))
    if counts["failed"] or not counts.total():
        raise RuntimeError(
            "Scheduled ingestion did not complete; see source errors in the log"
        )
    return dict(counts)
