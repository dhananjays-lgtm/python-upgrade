"""
accounts/update_profile_views.py

View for updateProfile API.
Equivalent of updateProfile.php

Endpoint: POST /api/accounts/updateprofile/
"""

import logging
from drf_spectacular.utils import extend_schema
from rest_framework import permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView

from .update_profile_service import update_profile
from .schemas import UpdateProfileRequestSerializer, SuccessTrueSerializer, SuccessFalseSerializer

logger = logging.getLogger(__name__)


class UpdateProfileAPIView(APIView):
    authentication_classes = []
    permission_classes     = [permissions.AllowAny]

    @extend_schema(
        tags=["Profile"],
        summary="Update User Profile",
        description=(
            "Update rider profile and registrations tables.\n\n"
            "**Conditional restrictions** (checked via mychallenges):\n"
            "- `emailID` — blocked if rider is in DELOITTEMASTER\n"
            "- `city/otherCity` — blocked if rider is in TTEC leagues\n"
            "- `accessType` — blocked if rider is in private-mode leagues\n\n"
            "**Location normalization:**\n"
            "- `'Bengaluru Bagmane'` → city=Bengaluru, building=Bagmane\n"
            "- `'Bengaluru Manyata'` → city=Bengaluru, building=Manyata\n\n"
            "Also updates `swagraamRegistrations` if rider is registered there."
        ),
        request=UpdateProfileRequestSerializer,
        responses={200: SuccessTrueSerializer},
    )
    def post(self, request):
        result = update_profile(data=request.data)
        return Response(result, status=status.HTTP_200_OK)
