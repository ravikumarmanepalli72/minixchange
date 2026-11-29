"""S3 helpers: a client for AWS S3 or an S3-compatible store (RustFS), and bucket setup."""
import logging

import boto3
from botocore.client import Config
from botocore.exceptions import ClientError

from include import settings

log = logging.getLogger(__name__)


def get_client():
    return boto3.client(
        "s3",
        endpoint_url=settings.S3_ENDPOINT or None,
        region_name=settings.S3_REGION,
        aws_access_key_id=settings.S3_ACCESS_KEY or None,
        aws_secret_access_key=settings.S3_SECRET_KEY or None,
        # path-style addressing works with a local endpoint, where bucket.localhost does not resolve
        config=Config(s3={"addressing_style": "path" if settings.S3_ENDPOINT else "auto"}),
    )


def ensure_bucket(prefix: str, days: int) -> None:
    """Create the bucket if it is missing and expire objects under `prefix` after `days` days."""
    s3, bucket = get_client(), settings.S3_BUCKET
    try:
        s3.head_bucket(Bucket=bucket)
    except ClientError as err:
        if err.response["Error"]["Code"] not in ("404", "NoSuchBucket", "NotFound"):
            raise
        args = {"Bucket": bucket}
        if settings.S3_REGION != "us-east-1":  # AWS rejects a LocationConstraint for us-east-1
            args["CreateBucketConfiguration"] = {"LocationConstraint": settings.S3_REGION}
        s3.create_bucket(**args)
        log.info("Created bucket %s", bucket)
    try:
        s3.put_bucket_lifecycle_configuration(Bucket=bucket, LifecycleConfiguration={"Rules": [{
            "ID": "expire-backups", "Status": "Enabled", "Filter": {"Prefix": prefix},
            "Expiration": {"Days": days}}]})
    except ClientError as err:  # a store without lifecycle support still works, it just keeps everything
        log.warning("Could not set the %d-day expiry rule on %s: %s", days, bucket, err)
