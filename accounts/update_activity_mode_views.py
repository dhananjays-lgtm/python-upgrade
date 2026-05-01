"""
accounts/update_activity_mode_views.py

View for updateActivityMode API.
Equivalent of V3.1.2/updateActivityMode.php

Endpoint: POST /api/accounts/updateactivitymode/

Simple single-field UPDATE on one50activites.
"""

import logging
from django.db import connection
from drf_spectacular.utils import extend_schema
from rest_framework import permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView
from .schemas import UpdateActivityModeRequestSerializer, SuccessTrueSerializer, SuccessFalseSerializer

logger = logging.getLogger(__name__)


class UpdateActivityModeAPIView(APIView):
    authentication_classes = []
    permission_classes     = [permissions.AllowAny]

    @extend_schema(
        tags=["Activity"],
        summary="Update Activity Mode",
        description="Change the `activityMode` field on an existing activity in `one50activites`.",
        request=UpdateActivityModeRequestSerializer,
        responses={200: SuccessTrueSerializer, 400: SuccessFalseSerializer},
    )
    def post(self, request):
        data = request.data

        rider_id      = data.get("rider_id", "")
        activity_id   = data.get("activityID", "")
        activity_mode = str(data.get("activityMode", "") or "").strip()

        # Basic validation
        if not rider_id or not activity_id:
            return Response(
                {
                    "resultStatus": "false",
                    "reportStatus": "rider_id and activityID are required",
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    UPDATE one50activites
                    SET activityMode = %s
                    WHERE activityID = %s AND rider_id = %s
                    """,
                    [activity_mode, activity_id, rider_id],
                )
                affected = cursor.rowcount

            if affected > 0:
                return Response(
                    {
                        "resultStatus": "true",
                        "reportStatus": "Activity Mode has been changed successfully",
                    },
                    status=status.HTTP_200_OK,
                )
            else:
                return Response(
                    {
                        "resultStatus": "false",
                        "reportStatus": "Failed to modifying the activity, Please try again after sometime.",
                    },
                    status=status.HTTP_200_OK,
                )

        except Exception as exc:
            logger.error("updateActivityMode error: %s", exc)
            return Response(
                {
                    "resultStatus": "false",
                    "reportStatus": "Failed to modifying the activity, Please try again after sometime.",
                },
                status=status.HTTP_200_OK,
            )
