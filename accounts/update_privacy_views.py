"""
accounts/update_privacy_views.py
Equivalent of updatePrivacyStatus.php
POST /api/accounts/updateprivacy/
"""
import logging
from django.db import connection
from drf_spectacular.utils import extend_schema
from rest_framework import permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView
from .schemas import UpdatePrivacyRequestSerializer, SuccessTrueSerializer, SuccessFalseSerializer

logger = logging.getLogger(__name__)


def _sanitize(v):
    return str(v or "").strip().replace("<", "").replace(">", "")


class UpdatePrivacyStatusAPIView(APIView):
    authentication_classes = []
    permission_classes     = [permissions.AllowAny]

    @extend_schema(
        tags=["Activity"],
        summary="Update Activity Privacy / Settings",
        description=(
            "Update `mapRestrict`, `dataRestrict`, `activityName`, `description` on an activity.\n\n"
            "**flagDuplicate:**\n"
            "- `0` → normal update, only aiFlag set\n"
            "- `1` → reset challengeID to 'Myactivity', aiFlag=1, activityName='Duplicate activity'\n"
            "- `2` → reset challengeID to 'Myactivity', aiFlag=2, activityName='Duplicate activity'"
        ),
        request=UpdatePrivacyRequestSerializer,
        responses={200: SuccessTrueSerializer, 400: SuccessFalseSerializer},
    )
    def post(self, request):
        d = request.data
        activity_id    = str(d.get("activityID", "") or "")
        map_access     = _sanitize(d.get("mapRestrict", ""))
        data_access    = _sanitize(d.get("dataRestrict", ""))
        activity_name  = _sanitize(d.get("activityName", ""))
        description    = _sanitize(d.get("description", ""))
        flag_duplicate = str(d.get("flagDuplicate", "0") or "0").strip()

        if not activity_id:
            return Response({"resultStatus": "false", "reportStatus": "activityID is required"},
                            status=status.HTTP_400_BAD_REQUEST)

        # Build extra SET clause based on flagDuplicate
        if flag_duplicate == "1":
            extra_sql   = ", challengeID = 'Myactivity', aiFlag = %s"
            extra_params = [flag_duplicate]
            activity_name = "Duplicate activity"
        elif flag_duplicate == "2":
            extra_sql   = ", challengeID = 'Myactivity', aiFlag = %s"
            extra_params = [flag_duplicate]
            activity_name = "Duplicate activity"
        else:
            extra_sql   = ", aiFlag = %s"
            extra_params = [flag_duplicate]

        try:
            with connection.cursor() as cursor:
                cursor.execute(
                    f"UPDATE one50activites SET mapRestrict = %s, dataRestrict = %s, "
                    f"activityName = %s, description = %s {extra_sql} WHERE activityID = %s",
                    [map_access, data_access, activity_name, description] + extra_params + [activity_id],
                )
                affected = cursor.rowcount

            if affected >= 0:  # mirrors PHP: any successful query = true
                return Response({"resultStatus": "true", "reportStatus": "Settings saved successfully"})
            return Response({"resultStatus": "false", "reportStatus": "Failed to save settings"})
        except Exception as exc:
            logger.error("updatePrivacy error: %s", exc)
            return Response({"resultStatus": "false", "reportStatus": "Failed to save settings"})
