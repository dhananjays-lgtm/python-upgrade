"""
accounts/total_activities_views.py
Equivalent of follow/myTotalActivitiesNew.php
POST /api/accounts/totalactivities/
"""
import logging
from django.db import connection
from drf_spectacular.utils import extend_schema
from rest_framework import permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView
from .schemas import TotalActivitiesRequestSerializer

logger = logging.getLogger(__name__)

ACTIVITY_ARRAY = [
    "Walking", "Running", "Cycling", "Stair Climbing", "Plank",
    "Flat Foot Squat", "Surya Namaskar", "Push-Ups", "Rubik's Cube",
    "Ashta Chamma", "Steps",
]

PLANK_MODES = (
    "'Plank','Elbow Plank','Basic Plank','Elevated Side Plank',"
    "'Plank Leg Raise','Plank Arm Reach','Side Plank',"
    "'Side Plank Knee Tuck(1)','Side Plank Leg Lift',"
    "'Side Plank Knee Tuck(2)','Reverse Plank'"
)

PLANK_LIST = {
    "Plank", "Elbow Plank", "Basic Plank", "Elevated Side Plank",
    "Plank Leg Raise", "Plank Arm Reach", "Side Plank",
    "Side Plank Knee Tuck(1)", "Side Plank Leg Lift",
    "Side Plank Knee Tuck(2)", "Reverse Plank",
}


def _q(sql, params):
    try:
        with connection.cursor() as cursor:
            cursor.execute(sql, params)
            cols = [c[0] for c in cursor.description]
            rows = cursor.fetchall()
        return [dict(zip(cols, r)) for r in rows]
    except Exception as exc:
        logger.error("_q error: %s", exc)
        return []


def _get_whichapp(rider_id):
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT whichApp FROM registrations WHERE rider_id=%s AND status=1 LIMIT 1",
                [rider_id],
            )
            row = cursor.fetchone()
        return (row[0] or "").strip() if row else ""
    except Exception as exc:
        logger.warning("_get_whichapp: %s", exc)
        return ""


def _swagraam_stats(rider_id):
    """Mirrors PHP swagraam block."""
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT count(*) AS posts, category FROM SWG_tagged_posts "
                "WHERE memberID=%s AND status=1 GROUP BY category",
                [rider_id],
            )
            rows = cursor.fetchall()
    except Exception as exc:
        logger.error("_swagraam_stats: %s", exc)
        return []

    if not rows:
        return []

    text_story = miv_posts = 0
    for count, cat in rows:
        if cat == "textStory":
            text_story = int(count or 0)
        elif cat == "mivPosts":
            miv_posts = int(count or 0)

    # Likes for mivPosts
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT count(id) FROM mivFeedActivities WHERE status=1 AND activityID IN "
                "(SELECT activityID FROM SWG_tagged_posts WHERE memberID=%s AND status=1 AND category='mivPosts')",
                [rider_id],
            )
            row = cursor.fetchone()
        miv_likes = int(row[0]) if row else 0
    except Exception:
        miv_likes = 0

    total_likes = miv_likes  # PHP adds mivLikeCount + textStoryCount but uses same query for both

    result = [
        {"title": "Text-Stories",        "value": text_story},
        {"title": "Image_Video Stories",  "value": miv_posts},
        {"title": "Total Posts",          "value": text_story + miv_posts},
        {"title": "Total Likes",          "value": total_likes},
    ]
    return result


def _activity_stats(rider_id):
    """Mirrors PHP default activity stats loop."""
    result = []
    for activity in ACTIVITY_ARRAY:
        if activity == "Ashta Chamma":
            sql = (
                "SELECT rider_id, matches, wins FROM leaderboardCB "
                "WHERE status=1 AND matches>0 ORDER BY wins DESC, points DESC"
            )
            params = []
        elif activity == "Rubik's Cube":
            base = (
                "SELECT DISTINCT(a.rider_id), ROUND(SUM(a.distance),2) AS distance, "
                "SEC_TO_TIME(SUM(TIME_TO_SEC(a.elapsedTime))) AS duration, "
                "CONCAT(FLOOR(MIN(TIME_TO_SEC(a.elapsedTime))/60),':',LPAD(MIN(TIME_TO_SEC(a.elapsedTime))%60,2,0)) AS bestDuration "
                "FROM one50activites AS a LEFT JOIN registrations AS r ON a.rider_id=r.rider_id "
                "WHERE a.status=1 AND r.status=1 AND a.activityMode=%s GROUP BY a.rider_id ORDER BY bestDuration ASC"
            )
            sql    = base
            params = [activity]
        else:
            base = (
                "SELECT DISTINCT(a.rider_id), ROUND(SUM(a.distance),2) AS distance, "
                "SEC_TO_TIME(SUM(TIME_TO_SEC(a.elapsedTime))) AS duration, "
                "SUM(a.sets) AS sets, SUM(pedoCount) AS steps "
                "FROM one50activites AS a LEFT JOIN registrations AS r ON a.rider_id=r.rider_id "
                "WHERE a.status=1 AND a.aiFlag=0 AND r.status=1"
            )
            if activity == "Walking":
                cond = " AND a.activityMode IN ('Walking','histogram')"
                order = " GROUP BY a.rider_id ORDER BY distance DESC"
            elif activity == "Plank":
                cond  = f" AND a.activityMode IN ({PLANK_MODES})"
                order = " GROUP BY a.rider_id ORDER BY duration DESC"
            elif activity in ("Surya Namaskar", "Push-Ups"):
                cond  = " AND a.activityMode=%s"
                order = " GROUP BY a.rider_id ORDER BY sets DESC"
            elif activity == "Steps":
                cond  = " AND a.activityMode=%s"
                order = " GROUP BY a.rider_id ORDER BY steps ASC"
            elif activity in PLANK_LIST:
                cond  = " AND a.activityMode=%s"
                order = " GROUP BY a.rider_id ORDER BY duration DESC"
            else:
                cond  = " AND a.activityMode=%s"
                order = " GROUP BY a.rider_id ORDER BY distance DESC"

            sql    = base + cond + order
            params = [activity] if "%s" in cond else []

        try:
            with connection.cursor() as cursor:
                cursor.execute(sql, params)
                cols = [c[0] for c in cursor.description]
                rows = cursor.fetchall()
        except Exception as exc:
            logger.error("activity stats query error for %s: %s", activity, exc)
            continue

        for i, row in enumerate(rows, 1):
            row_dict = dict(zip(cols, row))
            if str(row_dict.get("rider_id", "")) == str(rider_id):
                entry = {
                    "rank":          str(i),
                    "level":         "1",
                    "activity":      activity,
                    "totalDuration": str(row_dict.get("duration") or "0"),
                    "totalDistance": str(row_dict.get("distance") or "0"),
                    "totalSets":     str(row_dict.get("sets") or "0"),
                    "totalSteps":    str(row_dict.get("steps") or "0"),
                    "totalMatches":  str(row_dict.get("matches") or "0"),
                    "totalWins":     str(row_dict.get("wins") or "0"),
                }
                result.append(entry)
                break

    return result


class MyTotalActivitiesAPIView(APIView):
    authentication_classes = []
    permission_classes     = [permissions.AllowAny]

    @extend_schema(
        tags=["Activity"],
        summary="My Total Activities & Rankings",
        description=(
            "Returns per-activity stats and global rank for the rider.\n\n"
            "**swagraam:** Returns post counts (Text-Stories, Image_Video Stories, Total Posts, Total Likes)\n\n"
            "**All other apps:** Returns rank + stats for 11 activity types:\n"
            "Walking, Running, Cycling, Stair Climbing, Plank, Flat Foot Squat, "
            "Surya Namaskar, Push-Ups, Rubik's Cube, Ashta Chamma, Steps"
        ),
        request=TotalActivitiesRequestSerializer,
        responses={200: None},
    )
    def post(self, request):
        rider_id = str(request.data.get("rider_id", "") or "").strip()
        if not rider_id:
            return Response({"myActivity": [], "message": "No data found"})

        whichapp = _get_whichapp(rider_id)

        if whichapp == "swagraam":
            data = _swagraam_stats(rider_id)
            return Response(data)
        else:
            activities = _activity_stats(rider_id)
            return Response({
                "myActivity": activities,
                "message":    "No data found" if not activities else "",
            })
