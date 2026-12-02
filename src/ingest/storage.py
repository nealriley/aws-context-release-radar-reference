"""Write immutable content versions and the current Bedrock document pairs."""

import json
from datetime import UTC, datetime
from hashlib import sha256

from botocore.exceptions import ClientError

SIDECAR_SUFFIX = ".metadata.json"


def timestamp(value):
    date = datetime.fromisoformat(value)
    return int((date if date.tzinfo else date.replace(tzinfo=UTC)).timestamp())


def sidecar(source, document, digest, release_status):
    def attribute(kind, name, value):
        return {"value": {"type": kind, name: value}}

    metadata = {
        "source_url": attribute("STRING", "stringValue", source["url"]),
        "source_type": attribute("STRING", "stringValue", source["type"]),
        "retrieved_at": attribute("NUMBER", "numberValue", document.retrieved_at),
        "content_sha256": attribute("STRING", "stringValue", digest),
        "source_version": attribute(
            "STRING", "stringValue", document.source_version or digest
        ),
        "services": attribute("STRING_LIST", "stringListValue", source["services"]),
    }
    if document.published_at:
        metadata["published_at"] = attribute(
            "NUMBER", "numberValue", timestamp(document.published_at)
        )
    if release_status and release_status != "unclassified":
        metadata["release_status"] = attribute("STRING", "stringValue", release_status)
    body = json.dumps({"metadataAttributes": metadata}, separators=(",", ":")).encode()
    if len(body) > 10_240:
        raise ValueError("Sidecar exceeds the 10 KiB Bedrock limit")
    return body


class S3Archive:
    def __init__(self, client, bucket):
        self.client = client
        self.bucket = bucket

    def _matches(self, key, digest):
        try:
            response = self.client.head_object(Bucket=self.bucket, Key=key)
        except ClientError as error:
            if error.response["Error"]["Code"] in {"404", "NoSuchKey", "NotFound"}:
                return False
            raise
        return response.get("Metadata", {}).get("content-sha256") == digest

    def _put(self, key, body, digest, *, immutable=False):
        content_type = (
            "application/json" if key.endswith(SIDECAR_SUFFIX) else "text/markdown"
        )
        options = {"IfNoneMatch": "*"} if immutable else {}
        try:
            self.client.put_object(
                Bucket=self.bucket,
                Key=key,
                Body=body,
                ContentType=content_type,
                Metadata={"content-sha256": digest},
                **options,
            )
        except ClientError as error:
            if not immutable or error.response["Error"]["Code"] not in {
                "412",
                "PreconditionFailed",
            }:
                raise

    def write(self, identifier, body, digest, metadata):
        current = f"current/{identifier}.md"
        current_sidecar = current + SIDECAR_SUFFIX
        version = f"versions/{identifier}/{digest}.md"
        version_sidecar = version + SIDECAR_SUFFIX
        if self._matches(current, digest) and self._matches(current_sidecar, digest):
            return False

        self._put(version_sidecar, metadata, digest, immutable=True)
        self._put(version, body, digest, immutable=True)
        # Publish the complete archived pair. A rerun repairs interruption between the writes.
        response = self.client.get_object(Bucket=self.bucket, Key=version_sidecar)
        with response["Body"] as stream:
            archived_metadata = stream.read()
        self._put(current_sidecar, archived_metadata, digest)
        self._put(current, body, digest)
        return True


def encode_document(source, document, release_status=None):
    body = document.markdown.encode("utf-8")
    digest = sha256(body).hexdigest()
    return body, digest, sidecar(source, document, digest, release_status)
