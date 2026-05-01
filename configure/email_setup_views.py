from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import permissions
from .models import EmailConfig
from .serializers import EmailConfigSerializer  # You need to create this serializer


# =========================================
# 1️⃣ ADD / UPDATE EMAIL CONFIG
# =========================================
class EmailConfigCreateUpdateAPIView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        data = request.data

        # --- Field-level validations ---
        if not data.get('email_host'):
            return Response({'status': 'error', 'message': 'Email host is required'}, status=400)
        if not data.get('email_port'):
            return Response({'status': 'error', 'message': 'Email port is required'}, status=400)
        if not data.get('email_host_user'):
            return Response({'status': 'error', 'message': 'Email host user is required'}, status=400)
        if not data.get('email_host_password'):
            return Response({'status': 'error', 'message': 'Email host password is required'}, status=400)
        if not data.get('default_from_email'):
            return Response({'status': 'error', 'message': 'Default from email is required'}, status=400)

        config_id = data.get('id')
        if config_id:  # Update existing
            try:
                email_obj = EmailConfig.objects.get(id=config_id)
            except EmailConfig.DoesNotExist:
                return Response({'status': 'error', 'message': 'Email configuration not found'}, status=404)
            serializer = EmailConfigSerializer(email_obj, data=data, partial=True)
        else:  # Create new
            serializer = EmailConfigSerializer(data=data)

        if serializer.is_valid():
            serializer.save()
            return Response({
                'status': 'success',
                'message': 'Email configuration saved successfully',
                'data': serializer.data
            })
        return Response({'status': 'error', 'errors': serializer.errors}, status=400)


# =========================================
# 2️⃣ GET EMAIL CONFIG LIST
# =========================================
class EmailConfigListAPIView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        email_list = EmailConfig.objects.all().order_by('-id')
        serializer = EmailConfigSerializer(email_list, many=True)
        return Response({'status': 'success', 'data': serializer.data})
