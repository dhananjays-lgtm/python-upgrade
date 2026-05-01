"""
activity/social_views.py
Like, comment, liked names views.
"""
import html
import logging
from django.utils import timezone
from drf_spectacular.utils import extend_schema
from rest_framework import permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView

from .utils import db_fetch_one, db_fetch_all, db_execute

logger = logging.getLogger(__name__)


class LikeAndCommentAPIView(APIView):
    authentication_classes = []
    permission_classes = [permissions.AllowAny]

    @extend_schema(
        tags=["Activity"],
        summary="Like / Unlike / Comment / Report Activity",
        description=(
            "Handles like, unlike, comment, and report on an activity.\n\n"
            "- `like=1` → insert like\n"
            "- `like=0` → remove like\n"
            "- `comment` (non-empty) → insert comment\n"
            "- `report=1` → insert report"
        ),
        request=None,
        responses={200: None},
    )
    def post(self, request):
        d = request.data
        rider_id      = str(d.get("rider_id", "") or "").strip()
        like          = str(d.get("like", "0") or "0").strip()
        activity_id   = str(d.get("activityID", "") or "").strip()
        comment       = str(d.get("comment", "") or "").strip()
        report        = str(d.get("report", "0") or "0").strip()
        report_text   = str(d.get("reportText", "") or "").strip()
        activity_mode = str(d.get("activityMode", "") or "").strip()
        tagged_ids    = str(d.get("taggedIDS", "") or "").strip()
        tagged_names  = str(d.get("taggedNames", "") or "").strip()
        event_id      = str(d.get("eventID", "") or "").strip()
        now           = timezone.now().strftime("%Y-%m-%d %H:%M:%S")

        response_data = {}
        try:
            if like == "1":
                db_execute("INSERT INTO likes(activity_id,rider_id,likes,createdDate,status) VALUES(%s,%s,%s,%s,'1')",
                           [activity_id, rider_id, like, now])
                response_data = {"resultStatus": "true", "reportStatus": "Liked successfully"}
            elif like == "0":
                db_execute("UPDATE likes SET status='0' WHERE activity_id=%s AND rider_id=%s", [activity_id, rider_id])
                response_data = {"resultStatus": "true", "reportStatus": "Liked successfully"}

            if report and int(report) > 0:
                db_execute("INSERT INTO report(activity_id,rider_id,report,reportText,createdDate,status) VALUES(%s,%s,%s,%s,%s,'1')",
                           [activity_id, rider_id, report, report_text, now])
                response_data = {"resultStatus": "true", "reportStatus": "Your Report has been successfully submitted"}

            if comment:
                db_execute(
                    "INSERT INTO comment(activity_id,rider_id,comment,createdDate,status,taggedIDS,taggedNames,eventID,activityMode) "
                    "VALUES(%s,%s,%s,%s,'1',%s,%s,%s,%s)",
                    [activity_id, rider_id, comment, now, tagged_ids, tagged_names, event_id, activity_mode],
                )
                response_data = {"resultStatus": "true", "reportStatus": "Commented successfully"}

        except Exception as exc:
            logger.error("likeandComment error: %s", exc)
            response_data = {"resultStatus": "false", "reportStatus": "Something went wrong. Please try again."}

        return Response(response_data)


class CommentsAPIView(APIView):
    authentication_classes = []
    permission_classes = [permissions.AllowAny]

    @extend_schema(
        tags=["Activity"],
        summary="Fetch Comments for an Activity",
        description=(
            "Returns all comments for a given `activityID`.\n\n"
            "- `type=aggregatecardsWG` → word game aggregate cards\n"
            "- `activityMode` (length > 5) → filters by activityMode + eventID"
        ),
        request=None,
        responses={200: None},
    )
    def post(self, request):
        d = request.data
        activity_id   = str(d.get("activityID", "") or "").strip()
        activity_mode = str(d.get("activityMode", "") or "").strip()
        req_type      = str(d.get("type", "") or "").strip()

        if not activity_id:
            return Response({"response": "false", "resultStatus": "activityID is required"},
                            status=status.HTTP_400_BAD_REQUEST)

        base = "SELECT id,rider_id,activity_id,comment,createdDate,status,taggedIDS,taggedNames FROM comment"
        if req_type == "aggregatecardsWG":
            rows = db_fetch_all(f"{base} WHERE activity_id IN (%s) AND status=1 ORDER BY createdDate ASC", [activity_id])
        elif len(activity_mode) > 5:
            row = db_fetch_one("SELECT eventID FROM comment WHERE activity_id=%s AND activityMode=%s AND status=1 LIMIT 1",
                               [activity_id, activity_mode])
            challenge_id = row[0] if row else ""
            rows = db_fetch_all(
                f"{base} WHERE activity_id=%s AND activityMode=%s AND status=1 AND eventID=%s ORDER BY createdDate ASC",
                [activity_id, activity_mode, challenge_id],
            )
        else:
            rows = db_fetch_all(f"{base} WHERE activity_id=%s AND status=1 ORDER BY createdDate ASC", [activity_id])

        if not rows:
            return Response({"response": "false", "resultStatus": "Sorry! no comments found"})

        for item in rows:
            rid = item.get("rider_id")
            nrow = db_fetch_one("SELECT firstName,lastName,mobileNumber FROM registrations WHERE rider_id=%s AND status=1 LIMIT 1", [rid])
            item["name"] = f"{nrow[0] or ''} {nrow[1] or ''}".strip() if nrow else ""
            item["mobileNumber"] = nrow[2] if nrow else ""
            if item.get("comment"):
                item["comment"] = html.unescape(str(item["comment"]))

        return Response({"response": "true", "resultStatus": rows})


class LikedNamesAPIView(APIView):
    authentication_classes = []
    permission_classes = [permissions.AllowAny]

    @extend_schema(
        tags=["Activity"],
        summary="Fetch Names Who Liked an Activity",
        description="Returns list of riders who liked a given activity with follow/request status.",
        request=None,
        responses={200: None},
    )
    def post(self, request):
        d = request.data
        user_id     = str(d.get("user_id", "") or "").strip()
        rider_id    = str(d.get("rider_id", "") or user_id).strip()
        activity_id = str(d.get("activityID", "") or "").strip()
        req_type    = str(d.get("type", "") or "").strip()

        if not activity_id:
            return Response({"response": "false", "resultStatus": "activityID is required"},
                            status=status.HTTP_400_BAD_REQUEST)

        my_mobile = ""
        row = db_fetch_one("SELECT mobileNumber FROM registrations WHERE rider_id=%s AND status=1 ORDER BY id DESC LIMIT 1",
                           [user_id or rider_id])
        if row:
            my_mobile = row[0] or ""

        sql = ("SELECT DISTINCT rider_id FROM likes WHERE activity_id IN (%s) AND status=1"
               if req_type == "aggregatecardsWG"
               else "SELECT DISTINCT rider_id FROM likes WHERE activity_id=%s AND status=1")
        rows = db_fetch_all(sql, [activity_id])

        if not rows:
            return Response({"response": "false", "resultStatus": "Sorry! no likes found"})

        result = []
        for row in rows:
            rid = row.get("rider_id")
            nrow = db_fetch_one("SELECT firstName,lastName,mobileNumber FROM registrations WHERE rider_id=%s AND status=1 ORDER BY id DESC LIMIT 1", [rid])
            if not nrow:
                continue
            mobile = nrow[2] or ""
            item = {
                "rider_id": rid,
                "name": f"{nrow[0] or ''} {nrow[1] or ''}".strip(),
                "mobileNumber": mobile,
                "lcmember": "1" if mobile else "0",
                "following": "0",
                "requestsent": "0",
            }
            if mobile and my_mobile:
                if db_fetch_one("SELECT id FROM follows WHERE mobileNumber=%s AND status=1 AND FIND_IN_SET(%s,following)", [my_mobile, mobile]):
                    item["following"] = "1"
                if db_fetch_one("SELECT id FROM followActivities WHERE follower=%s AND status=2 AND following=%s LIMIT 1", [my_mobile, mobile]):
                    item["requestsent"] = "1"
            result.append(item)

        return Response({"response": "true", "resultStatus": result})
