"""Write immutable content versions and the current Bedrock document pairs."""

import json
from datetime import UTC, datetime
from hashlib import sha256

from botocore.exceptions import ClientError

SIDECAR_SUFFIX = ".metadata.json"
MAX_LIST_ITEMS = 10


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


def current_metadata(body):
    """Project the immutable service list into Bedrock's bounded list attributes."""
    sidecar = json.loads(body)
    attributes = sidecar["metadataAttributes"]
    if "services" not in attributes:
        return body
    services = attributes["services"]["value"]["stringListValue"]
    if 0 < len(services) <= MAX_LIST_ITEMS:
        return body
    del attributes["services"]
    for start in range(0, len(services), MAX_LIST_ITEMS):
        key = "services" if start == 0 else f"services_{start // MAX_LIST_ITEMS + 1}"
        attributes[key] = {
            "value": {
                "type": "STRING_LIST",
                "stringListValue": services[start : start + MAX_LIST_ITEMS],
            }
        }
    projected = json.dumps(sidecar, separators=(",", ":")).encode()
    if len(projected) > 10_240:
        raise ValueError("Projected sidecar exceeds the 10 KiB Bedrock limit")
    return projected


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
            if current_metadata(metadata) != metadata:
                # Migrate legacy current sidecars without replacing their first observation.
                with self.client.get_object(Bucket=self.bucket, Key=current_sidecar)[
                    "Body"
                ] as stream:
                    existing = stream.read()
                projected = current_metadata(existing)
                if existing != projected:
                    self._put(current_sidecar, projected, digest)
                    return True
            return False

        self._put(version_sidecar, metadata, digest, immutable=True)
        self._put(version, body, digest, immutable=True)
        # Publish the complete archived pair. A rerun repairs interruption between the writes.
        response = self.client.get_object(Bucket=self.bucket, Key=version_sidecar)
        with response["Body"] as stream:
            archived_metadata = stream.read()
        self._put(current_sidecar, current_metadata(archived_metadata), digest)
        self._put(current, body, digest)
        return True


def encode_document(source, document, release_status=None):
    body = document.markdown.encode("utf-8")
    digest = sha256(body).hexdigest()
    return body, digest, sidecar(source, document, digest, release_status)
