"""
accounts/save_activity_views.py

View for saveActivityV2 API.
Equivalent of saveActivityV2.php

Endpoint: POST /api/accounts/saveactivity/
Accepts multipart/form-data (activity data + optional image files).
"""

import logging
from drf_spectacular.utils import extend_schema
from rest_framework import permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView

from .save_activity_service import save_activity
from .schemas import SaveActivityRequestSerializer, SaveActivityResponseSerializer

logger = logging.getLogger(__name__)


class SaveActivityV2APIView(APIView):
    authentication_classes = []
    permission_classes     = [permissions.AllowAny]

    @extend_schema(
        tags=["Activity"],
        summary="Save Activity (V2)",
        description=(
            "Save a user activity (Walking, Running, Cycling, Plank, Steps, etc.).\n\n"
            "**challengeID='Myactivity'** → auto-resolves to the rider's most recently joined matching league.\n\n"
            "**League end-date check** → expired leagues fall back to foundation leagues (MAYWK0119, etc.).\n\n"
            "**GPS activities** (Walking/Running/Cycling): moving time and mavgspeed are calculated server-side.\n\n"
            "**Duplicate check**: if `aiFlag=0` and same `startedDate+activityMode` exists → `aiFlag` set to 2."
        ),
        request=SaveActivityRequestSerializer,
        responses={200: SaveActivityResponseSerializer},
    )
    def post(self, request):
        data        = request.data
        image_files = request.FILES.getlist("activityImage") if hasattr(request.FILES, "getlist") else []

        result = save_activity(data=data, image_files=image_files)
        return Response(result, status=status.HTTP_200_OK)
