import boto3
from django.forms import ValidationError
from .models import S3bucketConfigure

def get_s3_client_from_db():
    s3_config = (
        S3bucketConfigure.objects
        .filter(is_active=True,whichapp='campuslife')
        .order_by("-id")
        .first()
    )

    if not s3_config:
        raise ValidationError("Active S3 configuration not found")

    s3 = boto3.client(
        "s3",
        aws_access_key_id=s3_config.s3_access_key_id,
        aws_secret_access_key=s3_config.s3_secret_access_key,
        region_name=s3_config.s3_region_name,
    )

    return s3, s3_config
