"""Copies stored files out of and back into the object store, for the server backups.

    python -m app.modules.storage.backup list   # one "etag key" line per object
    python -m app.modules.storage.backup pack   # such lines on stdin -> tar on stdout
    python -m app.modules.storage.backup load   # tar on stdin -> object store

It goes through the S3 API, so it works the same for the bundled store and an outside one.
"""

import shutil
import sys
import tarfile
from collections.abc import Iterable
from tempfile import SpooledTemporaryFile
from typing import IO, Any

import boto3
from botocore.config import Config
from botocore.exceptions import ClientError

from app.core.config import get_settings

CONTENT_TYPE_HEADER = "CHEMLAB.content_type"
SPOOL_BYTES = 16 * 1024 * 1024


def list_objects(client: Any, bucket: str) -> Iterable[str]:
    try:
        for page in client.get_paginator("list_objects_v2").paginate(Bucket=bucket):
            for item in page.get("Contents", []):
                etag = item["ETag"].strip('"')
                yield f"{etag} {item['Key']}"
    except ClientError as exc:
        # The bundled store creates the bucket on the first upload.
        if exc.response.get("Error", {}).get("Code") != "NoSuchBucket":
            raise


def pack(client: Any, bucket: str, lines: Iterable[str], out: IO[bytes]) -> None:
    with tarfile.open(fileobj=out, mode="w|", format=tarfile.PAX_FORMAT) as tar:
        for line in lines:
            key = line.rstrip("\n").split(" ", 1)[1]
            try:
                response = client.get_object(Bucket=bucket, Key=key)
            except ClientError as exc:
                if exc.response.get("Error", {}).get("Code") != "NoSuchKey":
                    raise
                # The cleanup removed it after it was listed.
                print(f"Skipped, no longer stored: {key}", file=sys.stderr)
                continue
            member = tarfile.TarInfo(key)
            member.size = response["ContentLength"]
            member.pax_headers = {CONTENT_TYPE_HEADER: response["ContentType"]}
            tar.addfile(member, response["Body"])


def load(client: Any, bucket: str, source: IO[bytes]) -> int:
    count = 0
    with tarfile.open(fileobj=source, mode="r|") as tar:
        for member in tar:
            data = tar.extractfile(member)
            if data is None:
                continue
            # put_object needs a seekable body, which a tar read from a pipe is not.
            with SpooledTemporaryFile(max_size=SPOOL_BYTES) as body:
                shutil.copyfileobj(data, body)
                body.seek(0)
                client.put_object(
                    Bucket=bucket,
                    Key=member.name,
                    Body=body,
                    ContentType=member.pax_headers.get(
                        CONTENT_TYPE_HEADER, "application/octet-stream"
                    ),
                )
            count += 1
    return count


def main(argv: list[str]) -> None:
    if argv not in (["list"], ["pack"], ["load"]):
        raise SystemExit("usage: python -m app.modules.storage.backup list|pack|load")
    settings = get_settings()
    client = boto3.client(
        "s3",
        endpoint_url=settings.s3_endpoint_url or None,
        region_name=settings.s3_region,
        aws_access_key_id=settings.s3_access_key,
        aws_secret_access_key=settings.s3_secret_key,
        config=Config(
            signature_version="s3v4",
            s3={"addressing_style": settings.s3_addressing_style},
            request_checksum_calculation="when_required",
            response_checksum_validation="when_required",
        ),
    )
    bucket = settings.s3_bucket
    if argv == ["list"]:
        for line in list_objects(client, bucket):
            print(line)
    elif argv == ["pack"]:
        pack(client, bucket, sys.stdin, sys.stdout.buffer)
    else:
        print(f"Files put back: {load(client, bucket, sys.stdin.buffer)}", file=sys.stderr)


if __name__ == "__main__":
    main(sys.argv[1:])
