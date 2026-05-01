from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status, permissions
from .models import SMSConfig
from .serializers import SMSConfigSerializer

# ================================
# 1️⃣ POST Add / Update SMS Config
# ================================
class SMSConfigCreateUpdateAPIView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        data = request.data

        # --- Field Validations ---
        if not data.get('sms_path'):
            return Response({'status': 'error', 'message': 'SMS Path is required'}, status=400)
        if not data.get('sender_id'):
            return Response({'status': 'error', 'message': 'Sender ID is required'}, status=400)
        if not data.get('api_key'):
            return Response({'status': 'error', 'message': 'API Key is required'}, status=400)
        if not data.get('user_name'):
            return Response({'status': 'error', 'message': 'Username is required'}, status=400)
        if not data.get('password'):
            return Response({'status': 'error', 'message': 'Password is required'}, status=400)

        config_id = data.get('id')
        if config_id:  # Update existing
            try:
                sms_obj = SMSConfig.objects.get(id=config_id)
            except SMSConfig.DoesNotExist:
                return Response({'status': 'error', 'message': 'SMS Configuration not found'}, status=404)
            serializer = SMSConfigSerializer(sms_obj, data=data, partial=True)
        else:  # Create new
            serializer = SMSConfigSerializer(data=data)

        if serializer.is_valid():
            serializer.save()
            return Response({'status': 'success', 'message': 'SMS Configuration saved successfully', 'data': serializer.data})
        return Response({'status': 'error', 'errors': serializer.errors}, status=400)

# ================================
# 2️⃣ GET SMS List
# ================================
class SMSConfigListAPIView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        sms_list = SMSConfig.objects.all().order_by('-id')
        serializer = SMSConfigSerializer(sms_list, many=True)
        return Response({'status': 'success', 'data': serializer.data})
