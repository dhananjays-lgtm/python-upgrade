"""
accounts/step_profile_views.py
Equivalent of stepProfileReqs.php
POST /api/accounts/stepprofile/
"""
import logging
from django.db import connection
from drf_spectacular.utils import extend_schema
from rest_framework import permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView
from .schemas import StepProfileRequestSerializer, SuccessTrueSerializer, SuccessFalseSerializer

logger = logging.getLogger(__name__)


class StepProfileReqsAPIView(APIView):
    authentication_classes = []
    permission_classes     = [permissions.AllowAny]

    @extend_schema(
        tags=["Profile"],
        summary="Step Profile Update (gender + height only)",
        description="Minimal profile update — updates only `gender` and `height` in the profile table. Used during onboarding step.",
        request=StepProfileRequestSerializer,
        responses={200: SuccessTrueSerializer},
    )
    def post(self, request):
        d        = request.data
        rider_id = str(d.get("rider_id", "") or "").strip()
        height   = str(d.get("height", "") or "")
        gender   = str(d.get("gender", "") or "")

        if not rider_id:
            return Response({"resultStatus": "false", "reportStatus": "User ID is missing.."},
                            status=status.HTTP_200_OK)
        try:
            with connection.cursor() as cursor:
                cursor.execute(
                    "UPDATE profile SET gender = %s, height = %s WHERE rider_id = %s",
                    [gender, height, rider_id],
                )
                affected = cursor.rowcount

            if affected >= 0:
                return Response({"resultStatus": "true", "reportStatus": "Data Updated succesfully"})
            return Response({"resultStatus": "false", "reportStatus": "Data Update Issue"})
        except Exception as exc:
            logger.error("stepProfile error: %s", exc)
            return Response({"resultStatus": "false", "reportStatus": "Data Update Issue"})
