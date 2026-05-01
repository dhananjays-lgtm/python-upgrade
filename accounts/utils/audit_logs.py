from accounts.serializers import AdminUsersSerializer
from college.models import College
from department.models import Department
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status, permissions
from rest_framework_simplejwt.tokens import RefreshToken, TokenError
from rest_framework_simplejwt.authentication import JWTAuthentication

from django.utils import timezone
from setting.model import AptsAuditLogs, Role
from university.models import University

import random
import hashlib
from datetime import datetime, timedelta


def create_audit_log(
    admin_user=None,
    action="",
    details="",
    whichapp="Apts"
):
    """
    Common function to create audit logs across modules
    """
    try:
        AptsAuditLogs.objects.create(
            id_adminuser=admin_user,
            action=action,
            details=details,
            login=timezone.now(),
            whichapp=whichapp
        )
    except Exception as e:
        # Optional: log this to file / sentry
        print("Audit log error:", e)
