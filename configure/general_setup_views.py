import os
import boto3

from django.forms import ValidationError
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import permissions

from botocore.exceptions import ClientError

from .models import GeneralConfigure, S3bucketConfigure
from .serializers import GeneralConfigureSerializer
from .utils import get_s3_client_from_db

# =====================================================
# S3 CLIENT FROM DB
# =====================================================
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


# =====================================================
# CREATE / UPDATE GENERAL CONFIGURE
# =====================================================
class GeneralConfigureCreateUpdateAPIView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        data = request.data
        config_id = data.get("id")
        certificate_file = request.FILES.get("certificate")

        # ---------- Validation ----------
        if "otp_seconds" not in data:
            return Response({"status": "error", "message": "otp_seconds is required"}, status=400)

        if "force_logout" not in data:
            return Response({"status": "error", "message": "force_logout is required"}, status=400)

        # ---------- Get or Create ----------
        if config_id:
            try:
                config = GeneralConfigure.objects.get(id=config_id)
            except GeneralConfigure.DoesNotExist:
                return Response({"status": "error", "message": "Configuration not found"}, status=404)
        else:
            config = GeneralConfigure()

        s3 = bucket = None

        # ---------- Upload Certificate to S3 ----------
        if certificate_file:
            try:
                s3, s3_config = get_s3_client_from_db()
                bucket = s3_config.s3_bucket_name

                ext = os.path.splitext(certificate_file.name)[1]
                key = f"collegecertificate/default/certificate{ext}"

                s3.upload_fileobj(
                    certificate_file,
                    bucket,
                    key,
                    ExtraArgs={"ContentType": certificate_file.content_type}
                )

                # ✅ SAVE ONLY S3 KEY
                config.certificate = key

            except ClientError:
                return Response(
                    {"status": "error", "message": "Failed to upload certificate to S3"},
                    status=500
                )

        # ---------- Save Fields ----------
        config.otp_seconds = data.get("otp_seconds")
        config.force_logout = data.get("force_logout")
        config.save()

        # ---------- Generate Readable URL ----------
        presigned_url = None
        if config.certificate:
            if not s3:
                s3, s3_config = get_s3_client_from_db()
                bucket = s3_config.s3_bucket_name

            try:
                presigned_url = s3.generate_presigned_url(
                    "get_object",
                    Params={"Bucket": bucket, "Key": config.certificate},
                    ExpiresIn=3600,  # 1 hour
                )
            except ClientError:
                presigned_url = None

        serializer = GeneralConfigureSerializer(config)
        response_data = serializer.data
        response_data["certificate_url"] = presigned_url

        return Response({
            "status": "success",
            "message": "General configuration saved successfully",
            "data": response_data
        })
# =====================================================
# LIST GENERAL CONFIGURE
# =====================================================
class GeneralConfigureListAPIView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        config = GeneralConfigure.objects.order_by("-id").first()

        if not config:
            return Response({"status": "success", "data": None})

        serializer = GeneralConfigureSerializer(config)

        return Response({
            "status": "success",
            "data": serializer.data
        })

