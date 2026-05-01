from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import permissions
from .models import S3bucketConfigure
from .serializers import S3bucketConfigureSerializer

# =========================================
# Create / Update S3 Bucket Configuration
# =========================================
class S3bucketConfigureCreateUpdateAPIView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        data = request.data
        config_id = data.get('id')

        # --- Field validations ---
        if not data.get('s3_bucket_name'):
            return Response({'status': 'error', 'message': 'bucket_name is required'}, status=400)
        if not data.get('s3_access_key_id'):
            return Response({'status': 'error', 'message': 'access_key_id is required'}, status=400)
        if not data.get('s3_secret_access_key'):
            return Response({'status': 'error', 'message': 'secret_access_key is required'}, status=400)
        if not data.get('s3_region_name'):
            return Response({'status': 'error', 'message': 'region_name is required'}, status=400)

        if 'is_active' not in data:
            data['is_active'] = True  # default to True if not provided

        # --- Update existing or create new ---
        if config_id:
            try:
                config_obj = S3bucketConfigure.objects.get(id=config_id)
            except S3bucketConfigure.DoesNotExist:
                return Response({'status': 'error', 'message': 'S3 bucket configuration not found'}, status=404)
            serializer = S3bucketConfigureSerializer(config_obj, data={
                's3_bucket_name': data.get('s3_bucket_name'),
                's3_access_key_id': data.get('s3_access_key_id'),
                's3_secret_access_key': data.get('s3_secret_access_key'),
                's3_region_name': data.get('s3_region_name'),
                'is_active': data.get('is_active')
            }, partial=True)
        else:
            serializer = S3bucketConfigureSerializer(data={
                's3_bucket_name': data.get('s3_bucket_name'),
                's3_access_key_id': data.get('s3_access_key_id'),
                's3_secret_access_key': data.get('s3_secret_access_key'),
                's3_region_name': data.get('s3_region_name'),
                'is_active': data.get('is_active')
            })

        if serializer.is_valid():
            serializer.save()
            return Response({
                'status': 'success',
                'message': 'S3 bucket configuration saved successfully',
                'data': serializer.data
            })
        return Response({'status': 'error', 'errors': serializer.errors}, status=400)


# =========================================
# Get S3 Bucket Configurations List
# =========================================
class S3bucketConfigureListAPIView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        config = (
            S3bucketConfigure.objects
            .filter(is_active=True,whichapp='campuslife')
            .order_by("-id")
            .first()
        )

        if not config:
            return Response(
                {
                    "status": "error",
                    "message": "No active S3 configuration found"
                },
                status=404
            )

        serializer = S3bucketConfigureSerializer(config)

        return Response({
            "status": "success",
            "data": serializer.data
        })
