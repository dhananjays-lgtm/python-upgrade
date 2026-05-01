from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import permissions
from .models import NotificationConfigure
from .serializers import NotificationConfigureSerializer  # create this serializer


# =========================================
# 1️⃣ ADD / UPDATE NOTIFICATION CONFIG
# =========================================
class NotificationConfigureCreateUpdateAPIView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        data = request.data
        config_id = data.get('id')

        # --- Field-level validations ---
        if not data.get('notify_app_id'):
            return Response({'status': 'error', 'message': 'notify_app_id is required'}, status=400)
        if not data.get('notify_rest_api_key'):
            return Response({'status': 'error', 'message': 'notify_rest_api_key is required'}, status=400)
        # notify_user_auth_key is optional
        if 'is_active' not in data:
            return Response({'status': 'error', 'message': 'is_active is required'}, status=400)
        if not isinstance(data.get('is_active'), bool) and not str(data.get('is_active')) in ['0', '1']:
            return Response({'status': 'error', 'message': 'is_active must be boolean or 0/1'}, status=400)

        # --- Create or Update ---
        if config_id:  # Update existing
            try:
                config_obj = NotificationConfigure.objects.get(id=config_id)
            except NotificationConfigure.DoesNotExist:
                return Response({'status': 'error', 'message': 'Notification configuration not found'}, status=404)
            serializer = NotificationConfigureSerializer(config_obj, data=data, partial=True)
        else:  # Create new
            serializer = NotificationConfigureSerializer(data=data)

        if serializer.is_valid():
            serializer.save()
            return Response({
                'status': 'success',
                'message': 'Notification configuration saved successfully',
                'data': serializer.data
            })
        return Response({'status': 'error', 'errors': serializer.errors}, status=400)


# =========================================
# 2️⃣ GET NOTIFICATION CONFIG LIST
# =========================================
class NotificationConfigureListAPIView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        notif_list = NotificationConfigure.objects.all().order_by('-id')
        serializer = NotificationConfigureSerializer(notif_list, many=True)
        return Response({'status': 'success', 'data': serializer.data})
