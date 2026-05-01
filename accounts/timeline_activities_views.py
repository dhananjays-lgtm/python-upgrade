"""
timeline_activities_views.py
Main APIView — thin router that delegates to service modules.
Equivalent of timelineActivitiesV20.php

Endpoint: POST /api/accounts/timelineactivities/

POST params:
    rider_id      (int)  – user rider ID (required)
    challengeID   (str)  – challenge/league ID
    activity      (str)  – Walking | Running | Cycling | Plank | Steps | All | ""
    key           (str)  – myActivities | leaderBoard | menu | following
    user_id       (int)  – logged-in user ID (for like-by-me check)
    departmentID  (str)  – department ID for date-range filter
    whichapp      (str)  – app identifier (default: Lifecykul)
    page          (int)  – page number (default: 1)
"""

import logging

from drf_spectacular.utils import extend_schema
from rest_framework import permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView

from .timeline_constants import SHARE_RESTRICTED_DOMAINS
from .timeline_helpers import get_rider_info, get_domain, sanitize
from .timeline_menu_service import build_menu_data
from .timeline_activity_service import get_activity_list
from .schemas import TimelineActivitiesRequestSerializer

logger = logging.getLogger(__name__)

DEFAULT_WHICHAPP = "Lifecykul"

# Empty response when rider_id is missing / zero
_EMPTY_RESPONSE = {
    "followcount":        0,
    "followresultStatus": [],
    "followrespText":     "Sorry! no activities found.",
    "count":              0,
    "resultStatus":       [],
    "respText":           "Sorry! no activities found.",
    "count2":             0,
    "weekData":           [],
}


class TimelineActivitiesAPIView(APIView):
    """
    POST /api/accounts/timelineactivities/
    """
    authentication_classes = []
    permission_classes = [permissions.AllowAny]

    @extend_schema(
        tags=["Timeline"],
        summary="Activity Timeline Feed",
        description=(
            "Returns the activity feed for a rider.\n\n"
            "**key values:**\n"
            "- `myActivities` — paginated activity list (10/page)\n"
            "- `leaderBoard` — all activities without aggregate grouping\n"
            "- `menu` — per-activity summary counts (walkingCount, runCount, etc.)\n"
            "- `following` — following feed (not yet implemented)\n\n"
            "**activity filter:** Walking | Running | Cycling | Plank | Steps | All | (empty=all)\n\n"
            "**Share flags** (Deloitte/Legato domains): disableShare, disableImageShare, disableVideoShare"
        ),
        request=TimelineActivitiesRequestSerializer,
        responses={200: None},
    )
    def post(self, request):
        data = request.data

        # --- Parse inputs ---
        try:
            rider_id = int(data.get("rider_id") or 0)
        except (ValueError, TypeError):
            rider_id = 0

        try:
            user_id = int(data.get("user_id") or 0)
        except (ValueError, TypeError):
            user_id = 0

        try:
            page = int(data.get("page") or 1)
        except (ValueError, TypeError):
            page = 1

        challenge_id  = sanitize(data.get("challengeID", ""))
        activity      = data.get("activity", "")          # not sanitized — may contain spaces
        key           = sanitize(data.get("key", ""))
        department_id = sanitize(data.get("departmentID", ""))
        whichapp      = sanitize(data.get("whichapp", "")) or DEFAULT_WHICHAPP

        # --- Guard: rider_id required ---
        if not rider_id:
            return Response(_EMPTY_RESPONSE, status=status.HTTP_200_OK)

        # --- Fetch rider info (email, age, countryCode) ---
        rider_info   = get_rider_info(rider_id)
        email_id     = rider_info.get("emailID", "")
        age          = rider_info.get("age")
        country_code = rider_info.get("countryCode", "")
        domain       = get_domain(email_id)

        # --- Age group (used by onerupee) ---
        if age is not None:
            if age <= 30:
                age_group = "2030"
            elif age <= 50:
                age_group = "3050"
            else:
                age_group = "50PLUS"
        else:
            age_group = ""

        # --- Share flags (mirrors PHP domain check) ---
        if domain in SHARE_RESTRICTED_DOMAINS:
            disable_share = disable_image_share = disable_video_share = 1
        else:
            disable_share = disable_image_share = disable_video_share = 0

        # carelon overrides
        if whichapp == "carelon":
            disable_image_share = 0
            disable_video_share = 1
            disable_share       = 1

        response_data = {
            "disableShare":      disable_share,
            "disableImageShare": disable_image_share,
            "disableVideoShare": disable_video_share,
            "count2":            0,
            "weekData":          [],
        }

        # --- key = menu ---
        if key == "menu":
            menu_data = build_menu_data(rider_id)
            response_data.update(menu_data)
            # Also run myActivities list for the menu key
            activity_data = get_activity_list(
                rider_id=rider_id,
                activity=activity,
                department_id=department_id,
                page=page,
                user_id=user_id,
                key=key,
            )
            response_data.update(activity_data)

        # --- key = myActivities | leaderBoard ---
        elif key in ("myActivities", "leaderBoard"):
            # Zero out menu-only fields
            response_data.update({
                "walkingCount":  0,
                "runCount":      0,
                "cyclingCount":  0,
                "stairCount":    0,
                "ashtaCount":    0,
                "ashtaWonCount": 0,
                "activityData":  [],
            })
            activity_data = get_activity_list(
                rider_id=rider_id,
                activity=activity,
                department_id=department_id,
                page=page,
                user_id=user_id,
                key=key,
            )
            response_data.update(activity_data)

        # --- key = following ---
        elif key == "following":
            # following feed is complex (UNION of multiple tables).
            # Return empty for now — extend in a dedicated following service.
            response_data.update({
                "count":        0,
                "resultStatus": [],
                "respText":     "Sorry! no activities found.",
                "followcount":        0,
                "followresultStatus": [],
                "followrespText":     "Sorry! no activities found.",
            })

        else:
            response_data.update({
                "count":        0,
                "resultStatus": [],
                "respText":     "Sorry! no activities found.",
            })

        return Response(response_data, status=status.HTTP_200_OK)
