from django.conf import settings
from rest_framework import serializers
from .models import SMSConfig,EmailConfig,GeneralConfigure, NotificationConfigure,S3bucketConfigure

from .utils import get_s3_client_from_db
class SMSConfigSerializer(serializers.ModelSerializer):
    class Meta:
        model = SMSConfig
        fields = "__all__"


class EmailConfigSerializer(serializers.ModelSerializer):
    class Meta:
        model = EmailConfig
        fields = '__all__'


class GeneralConfigureSerializer(serializers.ModelSerializer):
    certificate_url = serializers.SerializerMethodField()

    class Meta:
        model = GeneralConfigure
        fields = [
            "id",
            "otp_seconds",
            "force_logout",
            "certificate",
            "map_key",
            "certificate_url",
        ]

    def get_certificate_url(self, obj):
        if not obj.certificate:
            return None

        try:
            s3, s3_config = get_s3_client_from_db()

            return s3.generate_presigned_url(
                "get_object",
                Params={
                    "Bucket": s3_config.s3_bucket_name,
                    "Key": obj.certificate,
                },
                ExpiresIn=3600,
            )

        except Exception as e:
            print("❌ Presigned URL error:", e)
            return None





 

class NotificationConfigureSerializer(serializers.ModelSerializer):
    class Meta:
        model = NotificationConfigure
        fields = '__all__'

        
class S3bucketConfigureSerializer(serializers.ModelSerializer):

    class Meta:
        model = S3bucketConfigure
        fields = [
            'id',
            's3_bucket_name',
            's3_access_key_id',
            's3_secret_access_key',
            's3_region_name',
            's3_base_url',
            'is_active',
            'whichapp',
            'created_at',
            'updated_at',
        ]