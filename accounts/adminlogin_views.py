from accounts.serializers import AdminUsersSerializer
from college.models import College
from department.models import Department
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status, permissions
from rest_framework_simplejwt.tokens import RefreshToken, TokenError
from rest_framework_simplejwt.authentication import JWTAuthentication
from drf_spectacular.utils import extend_schema, OpenApiExample, OpenApiResponse

from django.utils import timezone
from setting.model import AptsAuditLogs, Role
from university.models import University
from .models import OTP, AdminUsers
from .utils.sms_setup import send_sms
from .utils.email_setup import send_email
import random
import hashlib
from datetime import datetime, timedelta
from .utils.audit_logs import create_audit_log
from rest_framework.permissions import AllowAny
from .schemas import (
    AdminLoginRequestSerializer, AdminLoginResponseSerializer,
    AdminLogoutRequestSerializer, OTPRequestSerializer,
    ResendOTPRequestSerializer, UpdatePasswordRequestSerializer,
    SuccessTrueSerializer, SuccessFalseSerializer,
)


# ----------------------
# Helper: generate JWT token
# ----------------------
def get_tokens_for_user(user):
    refresh = RefreshToken.for_user(user)
    access_token = refresh.access_token
    from datetime import datetime, timezone
    access_expire_timestamp = access_token['exp']
    refresh_expire_timestamp = refresh['exp']

    access_expire_time = datetime.fromtimestamp(access_expire_timestamp, tz=timezone.utc).isoformat()
    refresh_expire_time = datetime.fromtimestamp(refresh_expire_timestamp, tz=timezone.utc).isoformat()

    return {
        'refresh': str(refresh),
        'access': str(access_token),
        'token_expiretime': {
            'access_expires_at': access_expire_time,
            'refresh_expires_at': refresh_expire_time,
            'access_expires_in_seconds': access_expire_timestamp - int(datetime.now(timezone.utc).timestamp()),
            'refresh_expires_in_seconds': refresh_expire_timestamp - int(datetime.now(timezone.utc).timestamp())
        }
    }

class AdminLoginAPIView(APIView):
    authentication_classes = []
    permission_classes = [permissions.AllowAny]

    @extend_schema(
        tags=["Auth"],
        summary="Admin Login",
        description="Authenticate admin user with email and password. Returns JWT access + refresh tokens.",
        request=AdminLoginRequestSerializer,
        responses={200: AdminLoginResponseSerializer, 400: SuccessFalseSerializer, 401: SuccessFalseSerializer},
        examples=[OpenApiExample("Login", value={"username": "admin@example.com", "password": "secret123"}, request_only=True)],
    )
    def post(self, request):
        username = request.data.get('username', '').strip()
        password = request.data.get('password', '')

        if not username:
            return Response({'error': 'Email Id is required'}, status=status.HTTP_400_BAD_REQUEST)
        if not password:
            return Response({'error': 'Password is required'}, status=status.HTTP_400_BAD_REQUEST)

        try:
            user = AdminUsers.objects.get(email=username, is_deleted=False)
        except AdminUsers.DoesNotExist:
            return Response({'error': 'Invalid Email Id'}, status=status.HTTP_401_UNAUTHORIZED)

        print(user.is_active)

        # ❌ If user is inactive → block
        if not user.is_active:
            return Response({'error': 'User account is inactive'}, status=status.HTTP_403_FORBIDDEN)

        print("hiii")

        # ❌ If user has role and role is inactive → block
        if user.id_role and not user.id_role.is_active:
            return Response(
                {'error': 'Your role is inactive. Please contact the administrator.'},
                status=status.HTTP_403_FORBIDDEN
            )

        print(user.id_role.is_active)

        # Validate Password
        hashed_password = hashlib.md5(password.encode()).hexdigest()
        if hashed_password != user.password:
            return Response({'error': 'Invalid password'}, status=status.HTTP_401_UNAUTHORIZED)

        role_name = user.id_role.name if user.id_role else "Admin"
        message = f"{role_name} Logged in Successfully"


        # ✅ CLEAN OLD LOGS
        max_logs = 10000
        total_logs = AptsAuditLogs.objects.count()

        if total_logs >= max_logs:
            cutoff_id = AptsAuditLogs.objects.order_by('-id') \
                .values_list('id', flat=True)[max_logs-1]

            AptsAuditLogs.objects.filter(id__lt=cutoff_id).delete()


        # 🎯 INSERT INTO apts_auditlogs
        create_audit_log(admin_user=user,action="LOGIN",details=message,whichapp="Apts")
        
        token = get_tokens_for_user(user)
        user_data = AdminUsersSerializer(user).data

        return Response({
            'message': 'Login successful',
            'token': token,
            'user': user_data
        }, status=200)


# =========================
# Admin Logout
# =========================
class AdminLogoutAPIView(APIView):
    permission_classes = [permissions.IsAuthenticated]
    authentication_classes = [JWTAuthentication]

    @extend_schema(
        tags=["Auth"],
        summary="Admin Logout",
        description="Blacklist the refresh token to log out. Requires Bearer token in Authorization header.",
        request=AdminLogoutRequestSerializer,
        responses={200: SuccessTrueSerializer, 400: SuccessFalseSerializer},
        examples=[OpenApiExample("Logout", value={"refresh": "eyJ0eXAiOiJKV1QiLCJhbGciOiJIUzI1NiJ9..."}, request_only=True)],
    )
    def post(self, request):
        refresh_token = request.data.get('refresh')
        if not refresh_token:
            return Response(
                {'error': 'Refresh token is required'},
                status=status.HTTP_400_BAD_REQUEST
            )

        try:
            token = RefreshToken(refresh_token)
            token.blacklist()

            user = request.user
       
            role_name = user.id_role.name if user.id_role else "Admin"
            message = f"{role_name} OTP Verified Successfully"

            create_audit_log(
                admin_user=user,
                action="VERIFY_OTP",
                details=message,
                whichapp="apts"
            )


            return Response(
                {'status': 'success', 'message': message},
                status=status.HTTP_200_OK
            )

        except TokenError:
            return Response(
                {'error': 'Invalid or expired token'},
                status=status.HTTP_400_BAD_REQUEST
            )



# =========================
# Verify OTP
# =========================
class AdminVerifyOTPAPIView(APIView):
    authentication_classes = []
    permission_classes = [permissions.AllowAny]

    @extend_schema(
        tags=["Auth"],
        summary="Verify Admin OTP (Forgot Password)",
        description="Verify the 6-digit OTP sent to admin email for password reset.",
        request=OTPRequestSerializer,
        responses={200: SuccessTrueSerializer, 400: SuccessFalseSerializer, 404: SuccessFalseSerializer},
        examples=[OpenApiExample("Verify OTP", value={"email": "admin@example.com", "otp": "123456"}, request_only=True)],
    )
    def post(self, request):
        email = request.data.get("email")
        otp_input = request.data.get("otp")

        if not email or not otp_input:
            return Response({"error": "Email and OTP are required"}, status=400)

        try:
            user = AdminUsers.objects.get(email=email, is_deleted=False)
        except AdminUsers.DoesNotExist:
            return Response({"error": "Invalid Email"}, status=404)
        print(user)
        otp_obj = OTP.objects.filter(
            admin_user=user,
            purpose="Forget_Password",
            is_used=False
        ).order_by('-created_at').first()

        if not otp_obj:
            return Response({"error": "OTP not found, please request again"}, status=404)

        if otp_obj.is_expired():
            return Response({"error": "OTP expired"}, status=400)

        if otp_obj.otp_code != str(otp_input):
            return Response({"error": "Invalid OTP"}, status=400)

        otp_obj.is_verify = True
        otp_obj.mark_used()
        role_name = user.id_role.name if user.id_role else "Admin"
        message = f"{role_name} OTP Verified Successfully"

        create_audit_log(
            admin_user=user,
            action="VERIFY_OTP",
            details=message,
            whichapp="apts"
        )

        return Response({"message": "OTP verified"}, status=200)

class AdminResendOTPAPIView(APIView):
    """Resend OTP to admin user"""
    authentication_classes = []
    permission_classes = [permissions.AllowAny]

    @extend_schema(
        tags=["Auth"],
        summary="Resend Admin OTP",
        description="Generate and resend a new 6-digit OTP to the admin's email. Valid for 3 minutes.",
        request=ResendOTPRequestSerializer,
        responses={200: SuccessTrueSerializer, 400: SuccessFalseSerializer, 404: SuccessFalseSerializer},
        examples=[OpenApiExample("Resend OTP", value={"email": "admin@example.com"}, request_only=True)],
    )
    def post(self, request):
        email = request.data.get("email", "").strip()
        if not email:
            return Response({"error": "Email is required"}, status=status.HTTP_400_BAD_REQUEST)

        try:
            user = AdminUsers.objects.get(email=email, is_deleted=False)
        except AdminUsers.DoesNotExist:
            return Response({"error": "Admin user not found"}, status=status.HTTP_404_NOT_FOUND)

        otp_code = f"{random.randint(100000, 999999):06d}"
        expires_at = timezone.now() + timedelta(minutes=3)

        # ✅ Do NOT pass id=0
        OTP.objects.create(
            admin_user=user,
            otp_code=otp_code,
            purpose="Forget_Password",
            sent_to=user.email,
            whichapp="apts",
            expires_at=expires_at
        )

        send_email(
            to_email=user.email,
            subject="OTP Resend",
            message=f"Hello {user.first_name}, your OTP is {otp_code}. It is valid for 3 minutes."
        )

        role_name = user.id_role.name if user.id_role else "Admin"
        message = f"{role_name} OTP Resent Successfully"

        create_audit_log(
            admin_user=user,
            action="RESEND_OTP",
            details=message,
            whichapp="apts"
        )


        return Response({"message": "OTP sent successfully"}, status=200)
    


class AdminUpdatePasswordAPIView(APIView):
    """Reset admin password directly (email + password)"""
    authentication_classes = []
    permission_classes = [AllowAny]

    @extend_schema(
        tags=["Auth"],
        summary="Reset Admin Password",
        description="Reset admin password using email + new password. OTP must be verified first.",
        request=UpdatePasswordRequestSerializer,
        responses={200: SuccessTrueSerializer, 400: SuccessFalseSerializer, 404: SuccessFalseSerializer},
        examples=[OpenApiExample("Reset Password", value={"email": "admin@example.com", "password": "newSecret123"}, request_only=True)],
    )
    def post(self, request):
        email = request.data.get("email", "").strip()
        password = request.data.get("password", "").strip()

        if not email:
            return Response(
                {"error": "Email is required"},
                status=status.HTTP_400_BAD_REQUEST
            )

        if not password:
            return Response(
                {"error": "Password is required"},
                status=status.HTTP_400_BAD_REQUEST
            )

        try:
            user = AdminUsers.objects.get(email=email, is_deleted=False)
        except AdminUsers.DoesNotExist:
            return Response(
                {"error": "Admin user not found"},
                status=status.HTTP_404_NOT_FOUND
            )

        # Reset password
        user.password = hashlib.md5(password.encode()).hexdigest()
        user.save(update_fields=["password"])

        role_name = user.id_role.name if user.id_role else "Admin"
        message = f"{role_name} Password Reset Successfully"

        create_audit_log(
            admin_user=user,
            action="RESET_PASSWORD",
            details=message,
            whichapp="apts"
        )

        return Response(
            {"message": "Password reset successfully"},
            status=status.HTTP_200_OK
        )