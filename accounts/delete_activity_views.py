"""
accounts/delete_activity_views.py

View for deleteActivity API.
Equivalent of deleteActivity.php

Endpoint: POST /api/accounts/deleteactivity/
"""

import logging
from drf_spectacular.utils import extend_schema
from rest_framework import permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView

from .delete_activity_service import delete_activity
from .schemas import DeleteActivityRequestSerializer, SuccessTrueSerializer, SuccessFalseSerializer

logger = logging.getLogger(__name__)


class DeleteActivityAPIView(APIView):
    authentication_classes = []
    permission_classes     = [permissions.AllowAny]

    @extend_schema(
        tags=["Activity"],
        summary="Delete Activity (soft delete)",
        description=(
            "Soft-deletes an activity by setting `status=0`.\n\n"
            "**Routing by activityMode:**\n"
            "- `textStory` → UPDATE SWG_Text_Stories + SWG_tagged_posts\n"
            "- `mivPosts` → swagraam: SWG_tagged_posts | others: posts\n"
            "- `wordGames` → UPDATE wridlResult (bullsnbears) or wordGames table + one50activites\n"
            "- all others → UPDATE one50activites"
        ),
        request=DeleteActivityRequestSerializer,
        responses={200: SuccessTrueSerializer, 400: SuccessFalseSerializer},
    )
    def post(self, request):
        data = request.data

        activity_id   = data.get("activityID", "")
        activity_mode = str(data.get("activityMode", "") or "").strip()
        whichapp      = str(data.get("whichapp", "") or "").strip()
        rider_id      = data.get("rider_id", 0)

        if not activity_id:
            return Response(
                {"resultStatus": "false", "reportStatus": "activityID is required"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        result = delete_activity(
            activity_id=activity_id,
            whichapp=whichapp,
            rider_id=rider_id,
            activity_mode=activity_mode,
        )

        return Response(result, status=status.HTTP_200_OK)
