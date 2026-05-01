"""
league/follow_views.py
Follow-related views — search people, follow requests, request tile
"""
import logging
from drf_spectacular.utils import extend_schema
from rest_framework import permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView

from .schemas import (
    FollowRequestTileRequestSerializer,
    SearchPeopleRequestSerializer,
    FetchFollowRequestsSerializer,
)

logger = logging.getLogger(__name__)


class FollowRequestTileAPIView(APIView):
    authentication_classes = []
    permission_classes = [permissions.AllowAny]

    @extend_schema(
        tags=["League - Follow"],
        summary="Follow Request Tile",
        description=(
            "Returns members of a challenge with their follow/block/request status.\n\n"
            "Returns `resultStatus=false` if follower mobile number is ≤5 chars."
        ),
        request=FollowRequestTileRequestSerializer,
        responses={200: None},
    )
    def post(self, request):
        data = request.data
        follower     = str(data.get("follower", "") or "").strip()
        challenge_id = str(data.get("challengeID", "") or "").strip()
        whichapp     = str(data.get("whichapp", "") or "").strip() or "Lifecykul"
        try:
            rider_id = int(data.get("rider_id") or 0)
        except (ValueError, TypeError):
            rider_id = 0

        from .follow_service import get_follow_request_tile
        return Response(get_follow_request_tile(follower=follower, rider_id=rider_id,
                        challenge_id=challenge_id, whichapp=whichapp))


class SearchPeopleV2APIView(APIView):
    authentication_classes = []
    permission_classes = [permissions.AllowAny]

    @extend_schema(
        tags=["League - Follow"],
        summary="Search People V2",
        description=(
            "Searches for people who share challenges with the given follower.\n\n"
            "- `youthforseva`/`campuslife` → shared challenges (last 2 years)\n"
            "- `swagraam` → shared challenges via tagged posts (from 2020+)\n"
            "- All others → mychallenges self-join (shared leagues, last 1 year)"
        ),
        request=SearchPeopleRequestSerializer,
        responses={200: None},
    )
    def post(self, request):
        data = request.data
        mobile_numbers = str(data.get("mobileNumbers", "") or "").strip()
        follower       = str(data.get("follower", "") or "").strip()
        whichapp       = str(data.get("whichapp", "") or "").strip() or "Lifecykul"

        from .follow_service import search_people
        return Response(search_people(mobile_numbers=mobile_numbers, follower=follower, whichapp=whichapp))


class FetchFollowRequestsAPIView(APIView):
    authentication_classes = []
    permission_classes = [permissions.AllowAny]

    @extend_schema(
        tags=["League - Follow"],
        summary="Fetch Follow Requests",
        description=(
            "Returns pending follow requests for the given mobile number.\n\n"
            "Supported `whichapp`: `campuslife2`, `carelon2`, `swagraam`.\n\n"
            "All other values return `resultStatus=false`."
        ),
        request=FetchFollowRequestsSerializer,
        responses={200: None},
    )
    def post(self, request):
        data = request.data
        following_raw = str(data.get("following", "") or "").strip()
        whichapp      = str(data.get("whichapp", "") or "").strip() or "Lifecykul"

        if not following_raw:
            return Response({"resultStatus": "false", "reportStatus": "Mobile Numbers has not found."})

        from .follow_service import fetch_follow_requests
        return Response(fetch_follow_requests(following_raw=following_raw, whichapp=whichapp))
