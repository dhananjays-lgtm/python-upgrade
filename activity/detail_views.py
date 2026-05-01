"""
activity/detail_views.py
Activity details, token update, rides update, search views.
"""
import logging
from datetime import timedelta, date as _date
from drf_spectacular.utils import extend_schema
from rest_framework import permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView

from .utils import db_fetch_one, db_fetch_all, db_execute, format_date

logger = logging.getLogger(__name__)

NON_GPS_MODES = {
    "Plank", "Surya Namaskar", "Flat Foot Squat", "Push-Ups", "Rubik's Cube",
    "Elbow Plank", "Basic Plank", "Elevated Side Plank", "Plank Leg Raise",
    "Plank Arm Reach", "Side Plank", "Side Plank Knee Tuck(1)", "Side Plank Leg Lift",
    "Side Plank Knee Tuck(2)", "Reverse Plank", "Yoga", "Workout", "Skipping",
    "Indoor Sports", "Cardio", "Steps", "Meditation", "Swimming",
}


class ActivityDetailsAPIView(APIView):
    authentication_classes = []
    permission_classes = [permissions.AllowAny]

    @extend_schema(
        tags=["Activity"],
        summary="Activity Details (Map + Analytics)",
        description=(
            "Returns full activity details including GPS map data, analytics, and 7-day weekly trend.\n\n"
            "- `activityID` < 2147632766 → reads from `riderslocation`\n"
            "- `activityID` >= 2147632766 → reads from `riderslocationDetails`\n"
            "- Non-GPS modes return `mapStatus=true` with empty lat/lng arrays"
        ),
        request=None,
        responses={200: None},
    )
    def post(self, request):
        d = request.data
        challenge_id = str(d.get("challengeID", "") or "").strip()
        activity_id  = str(d.get("activityID", "") or "").strip()

        if not activity_id:
            return Response({"status": "false", "mapStatus": "false",
                             "resultStatus": "activityID is required", "thisweek": []})

        crow = db_fetch_one("SELECT rideName, finished FROM challenges150 WHERE challengeID=%s LIMIT 1", [challenge_id])
        challenge_name = crow[0] if crow else ""
        finished = crow[1] if crow else 0

        arow = db_fetch_one(
            "SELECT rider_id,activityID,challengeID,activityMode,elapsedTime,movingTime,"
            "IF(mavgspeed>0,mavgspeed,avgspeed) as avgspeed,startedDate,endDate,avgCadence,"
            "matchID,analysisDuration,analysisDistance,analysisSpeed,analysisTime,"
            "sets,pace,pedoCount,syncType FROM one50activites WHERE activityID=%s AND status=1",
            [activity_id],
        )
        if not arow:
            return Response({"status": "false", "mapStatus": "false",
                             "resultStatus": "Sorry! no activity details found", "thisweek": []})

        cols = ["rider_id","activityID","challengeID","activityMode","elapsedTime","movingTime",
                "avgspeed","startedDate","endDate","avgCadence","matchID","analysisDuration",
                "analysisDistance","analysisSpeed","analysisTime","sets","pace","pedoCount","syncType"]
        act = dict(zip(cols, arow))

        act_array = {
            "enableAnalysis": 1,
            **{k: act[k] for k in ["rider_id","activityID","challengeID","activityMode",
                                    "elapsedTime","movingTime","avgspeed","avgCadence",
                                    "analysisDuration","analysisDistance","analysisSpeed",
                                    "analysisTime","sets","pace","syncType"]},
            "startedDate": str(act["startedDate"]) if act["startedDate"] else "",
            "endDate":     str(act["endDate"]) if act["endDate"] else "",
            "pedSteps":    act["pedoCount"],
            "challengeName": challenge_name,
            "finished":    finished,
            "analysisDuration2": (act["analysisDuration"] or "").split(","),
            "analysisDistance2": (act["analysisDistance"] or "").split(","),
            "analysisSpeed2":    (act["analysisSpeed"] or "").split(","),
            "analysisTime2":     (act["analysisTime"] or "").split(","),
        }

        table = "riderslocation" if int(activity_id) < 2147632766 else "riderslocationDetails"
        loc_row = db_fetch_one(
            f"SELECT COUNT(*) as count,latitude,longitude,altitude,speed,locTime,pauseTime "
            f"FROM {table} WHERE activityID=%s AND status=1", [activity_id]
        )
        response_data = {}
        if loc_row and loc_row[0] and int(loc_row[0]) > 0:
            response_data["mapStatus"] = "true"
            act_array.update({
                "lat": (loc_row[1] or "").split(","), "lng": (loc_row[2] or "").split(","),
                "alt": (loc_row[3] or "").split(","), "spd": (loc_row[4] or "").split(","),
                "locTime": (loc_row[5] or "").split(","), "pauseTime": (loc_row[6] or "").split(","),
                "analyticsData": [],
            })
        else:
            act_array.update({"lat": [], "lng": [], "alt": [], "spd": [], "pauseTime": [], "analyticsData": []})
            response_data["mapStatus"] = "true" if act["activityMode"] in NON_GPS_MODES else "false"

        # 7-day weekly trend
        week_data = []
        today = _date.today()
        for i in range(6, -1, -1):
            day = today - timedelta(days=i)
            wrow = db_fetch_one(
                "SELECT SUM(distance) FROM one50activites WHERE activityMode=%s AND DATE(activityDate)=%s AND status=1 AND rider_id=%s",
                [act["activityMode"], day.strftime("%Y-%m-%d"), act["rider_id"]],
            )
            week_data.append({str(day.day): float(wrow[0] or 0) if wrow else 0.0})

        response_data.update({
            "status": "true", "resultStatus": act_array, "thisweek": week_data,
            "message": "Map view is not available for this imported activity." if act["syncType"] else "Sorry! map data not available",
        })
        return Response(response_data)


class UpdateTokenAPIView(APIView):
    authentication_classes = []
    permission_classes = [permissions.AllowAny]

    @extend_schema(
        tags=["Activity"],
        summary="Update Device Push Token",
        description="Updates the device push token (tokenID) and OS for a mobile number.",
        request=None,
        responses={200: None},
    )
    def post(self, request):
        d = request.data
        mobile = str(d.get("mobileNumber", "") or "").strip()
        token  = str(d.get("token", "") or "").strip()
        os_val = str(d.get("os", "") or "").strip()

        if not mobile:
            return Response({"resultStatus": "false", "reportStatus": "mobileNumber is required"},
                            status=status.HTTP_400_BAD_REQUEST)

        affected = db_execute("UPDATE registrations SET tokenID=%s, os=%s WHERE mobileNumber=%s", [token, os_val, mobile])
        if affected >= 0:
            return Response({"resultStatus": "true", "reportStatus": "Token Updated Successfully"})
        return Response({"resultStatus": "false", "reportStatus": "Insert Issue"})


class UpdateActivityImageAPIView(APIView):
    authentication_classes = []
    permission_classes = [permissions.AllowAny]

    @extend_schema(
        tags=["Activity"],
        summary="Update Activity With Multiple Images",
        description="Updates an existing activity record. Equivalent of `updateActivityWithMultiImage.php`",
        request=None,
        responses={200: None},
    )
    def post(self, request):
        d = request.data
        activity_id   = str(d.get("activityID", "") or "").strip()
        rider_id      = str(d.get("rider_id", "") or "").strip()
        activity_name = str(d.get("activityName", "") or "").strip()
        description   = str(d.get("description", "") or "").strip()

        if not activity_id or not rider_id:
            return Response({"resultStatus": "false", "reportStatus": "activityID and rider_id are required"},
                            status=status.HTTP_400_BAD_REQUEST)

        affected = db_execute(
            "UPDATE one50activites SET activityName=%s, description=%s WHERE activityID=%s AND rider_id=%s",
            [activity_name, description, activity_id, rider_id],
        )
        if affected >= 0:
            return Response({"resultStatus": "true", "reportStatus": "Activity updated successfully"})
        return Response({"resultStatus": "false", "reportStatus": "Failed to update activity"})


class MyRidesUpdateAPIView(APIView):
    authentication_classes = []
    permission_classes = [permissions.AllowAny]

    @extend_schema(
        tags=["Activity"],
        summary="Update My Rides",
        description="Updates ride data fields for an existing activity. Equivalent of `myridesUpdate.php`",
        request=None,
        responses={200: None},
    )
    def post(self, request):
        d = request.data
        activity_id   = str(d.get("activityID", "") or "").strip()
        rider_id      = str(d.get("rider_id", "") or "").strip()
        activity_name = str(d.get("activityName", "") or "").strip()
        description   = str(d.get("description", "") or "").strip()
        challenge_id  = str(d.get("challengeID", "") or "").strip()

        if not activity_id:
            return Response({"resultStatus": "false", "reportStatus": "activityID is required"},
                            status=status.HTTP_400_BAD_REQUEST)

        db_execute(
            "UPDATE one50activites SET activityName=%s, description=%s, challengeID=%s WHERE activityID=%s AND rider_id=%s",
            [activity_name, description, challenge_id, activity_id, rider_id],
        )
        return Response({"resultStatus": "true", "reportStatus": "Ride updated successfully"})


class SearchActivityDynamicAPIView(APIView):
    authentication_classes = []
    permission_classes = [permissions.AllowAny]

    @extend_schema(
        tags=["Activity"],
        summary="Search Activity Dynamic",
        description="Searches activities dynamically by rider name, activity mode, or challenge.",
        request=None,
        responses={200: None},
    )
    def post(self, request):
        d = request.data
        challenge_id  = str(d.get("challengeID", "") or "").strip()
        activity_mode = str(d.get("activityMode", "") or "").strip()
        search_value  = str(d.get("searchValue", "") or "").strip()
        try:
            page  = int(d.get("page") or 1)
            start = 0 if page <= 1 else (page - 1) * 20
        except (ValueError, TypeError):
            start = 0

        conditions = ["a.status=1", "r.status=1"]
        params = []
        if challenge_id:
            conditions.append("a.challengeID=%s")
            params.append(challenge_id)
        if activity_mode:
            conditions.append("a.activityMode=%s")
            params.append(activity_mode)
        if search_value:
            conditions.append("(r.firstName LIKE %s OR r.lastName LIKE %s OR a.activityName LIKE %s)")
            like_val = f"%{search_value}%"
            params.extend([like_val, like_val, like_val])

        where = " AND ".join(conditions)
        sql = (
            f"SELECT a.activityID,a.rider_id,a.activityMode,a.distance,a.elapsedTime,"
            f"a.activityDate,r.firstName,r.lastName,r.mobileNumber "
            f"FROM one50activites AS a LEFT JOIN registrations AS r ON a.rider_id=r.rider_id "
            f"WHERE {where} ORDER BY a.id DESC LIMIT 20 OFFSET {start}"
        )
        data = db_fetch_all(sql, params)
        if not data:
            return Response({"resultStatus": "false", "reportStatus": "No activities found"})
        return Response({"resultStatus": "true", "reportStatus": data, "count": len(data)})
