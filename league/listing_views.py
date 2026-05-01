"""
league/listing_views.py
League listing views — POST /api/league/listing/
"""
import logging
from drf_spectacular.utils import extend_schema
from rest_framework import permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView

from .helpers import LC_TEAM_IDS, resolve_whichapp, resolve_rider_id, get_recent_joined_challenges, get_lc_team_flag
from .banner_service import get_scrolling_banners
from .league_service import get_my_leagues
from .schemas import LeagueListingRequestSerializer

logger = logging.getLogger(__name__)
PAGE_LIMIT = 20


class LeagueListingAPIView(APIView):
    authentication_classes = []
    permission_classes = [permissions.AllowAny]

    @extend_schema(
        tags=["League"],
        summary="League Listing Screen",
        description=(
            "Returns scrolling banners + joined active leagues for the rider.\n\n"
            "Auto-routes to sub-app handler based on `whichapp` or email domain:\n"
            "- `carelon.com` email → carelon handler\n"
            "- `whichapp=carelon` → `/listing/carelon/`\n"
            "- `whichapp=ontropi` → `/listing/ontropi/`\n"
            "- `whichapp=campuslife` → `/listing/campuslife/`\n\n"
            "**Deloitte/Nagarro members** get all banners + createLeague tiles prepended on page 1."
        ),
        request=LeagueListingRequestSerializer,
        responses={200: None},
    )
    def post(self, request):
        data = request.data
        mobile_number = str(data.get("mobileNumber", "") or "").strip()
        rider_id_raw  = data.get("rider_id", "")
        whichapp      = str(data.get("whichapp", "") or "").strip() or "Lifecykul"
        try:
            page = int(data.get("page") or 1)
        except (ValueError, TypeError):
            page = 1

        whichapp = resolve_whichapp(mobile_number, whichapp)

        if whichapp == "carelon":
            return LeagueListingCarelonAPIView().post(request)
        if whichapp == "ontropi":
            return LeagueListingOntropiAPIView().post(request)
        if whichapp == "campuslife":
            return LeagueListingCampuslifeAPIView().post(request)

        rider_id = resolve_rider_id(mobile_number, rider_id_raw, whichapp)
        recent_joined = get_recent_joined_challenges(rider_id) if rider_id else []
        lc_team = get_lc_team_flag(rider_id) if rider_id else "0"

        banners = get_scrolling_banners(rider_id, whichapp, recent_joined)
        league_data = get_my_leagues(
            rider_id=rider_id, whichapp=whichapp, page=page,
            lc_team=lc_team, recent_joined=recent_joined, limit=PAGE_LIMIT,
        )
        return Response({**banners, "lcTeam": lc_team, "Data": league_data}, status=status.HTTP_200_OK)


class LeagueListingCarelonAPIView(APIView):
    authentication_classes = []
    permission_classes = [permissions.AllowAny]

    @extend_schema(tags=["League"], summary="League Listing - Carelon", request=LeagueListingRequestSerializer, responses={200: None})
    def post(self, request):
        return _listing_post(request, "carelon")


class LeagueListingOntropiAPIView(APIView):
    authentication_classes = []
    permission_classes = [permissions.AllowAny]

    @extend_schema(tags=["League"], summary="League Listing - Ontropi", request=LeagueListingRequestSerializer, responses={200: None})
    def post(self, request):
        return _listing_post(request, "ontropi")


class LeagueListingCampuslifeAPIView(APIView):
    authentication_classes = []
    permission_classes = [permissions.AllowAny]

    @extend_schema(
        tags=["League"], summary="League Listing - Campuslife",
        description="Returns scrolling banners + joined active leagues for Campuslife app riders.",
        request=LeagueListingRequestSerializer, responses={200: None},
    )
    def post(self, request):
        return _listing_post(request, "campuslife")


def _listing_post(request, whichapp: str):
    """Shared logic for all sub-app listing views."""
    data = request.data
    mobile_number = str(data.get("mobileNumber", "") or "").strip()
    rider_id_raw  = data.get("rider_id", "")
    try:
        page = int(data.get("page") or 1)
    except (ValueError, TypeError):
        page = 1

    rider_id = resolve_rider_id(mobile_number, rider_id_raw, whichapp)
    recent_joined = get_recent_joined_challenges(rider_id) if rider_id else []
    lc_team = get_lc_team_flag(rider_id) if rider_id else "0"

    banners = get_scrolling_banners(rider_id, whichapp, recent_joined)
    league_data = get_my_leagues(
        rider_id=rider_id, whichapp=whichapp, page=page,
        lc_team=lc_team, recent_joined=recent_joined, limit=PAGE_LIMIT,
    )
    return Response({**banners, "lcTeam": lc_team, "Data": league_data}, status=status.HTTP_200_OK)
