"""S3 access for the hackathon bucket.

Every call passes ExpectedBucketOwner. Downloads are capped (NV_S3_MAX_MBPS, default 33)
and resumable at file level: a file already present with the right size is skipped.
"""
from __future__ import annotations

import os
import time
from pathlib import Path

import boto3

from .paths import BUCKET, BUCKET_OWNER, REGION, raw_path

_CHUNK = 1 << 20


def client():
    return boto3.client("s3", region_name=REGION)


def list_keys(prefix: str, s3=None) -> list[tuple[str, int]]:
    s3 = s3 or client()
    out: list[tuple[str, int]] = []
    pages = s3.get_paginator("list_objects_v2").paginate(
        Bucket=BUCKET, Prefix=prefix, ExpectedBucketOwner=BUCKET_OWNER
    )
    for page in pages:
        for obj in page.get("Contents", []):
            if not obj["Key"].endswith("/"):
                out.append((obj["Key"], obj["Size"]))
    return out


def download(key: str, size: int | None = None, s3=None, force: bool = False) -> Path:
    """Copy one object to its local path under RAW. Returns the local path."""
    s3 = s3 or client()
    dest = raw_path(key)
    if size is None:
        size = s3.head_object(Bucket=BUCKET, Key=key, ExpectedBucketOwner=BUCKET_OWNER)["ContentLength"]
    if dest.exists() and dest.stat().st_size == size and not force:
        return dest
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_name(dest.name + ".part")
    limit = float(os.environ.get("NV_S3_MAX_MBPS", "33")) * 1024 * 1024
    body = s3.get_object(Bucket=BUCKET, Key=key, ExpectedBucketOwner=BUCKET_OWNER)["Body"]
    t0, n = time.time(), 0
    with open(tmp, "wb") as fh:
        for chunk in body.iter_chunks(_CHUNK):
            fh.write(chunk)
            n += len(chunk)
            wait = n / limit - (time.time() - t0)
            if wait > 0:
                time.sleep(wait)
    if n != size:
        raise IOError(f"{key}: got {n} bytes, expected {size}")
    tmp.rename(dest)
    return dest
