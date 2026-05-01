"""
league/reward_views.py
Reward and trophy views
"""
import logging
from django.db import connection
from drf_spectacular.utils import extend_schema
from rest_framework import permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView

from .schemas import FetchRewardRequestSerializer, MyTrophiesRequestSerializer
from .utils import format_date

logger = logging.getLogger(__name__)


class FetchRewardDataAPIView(APIView):
    authentication_classes = []
    permission_classes = [permissions.AllowAny]

    @extend_schema(
        tags=["League"],
        summary="Fetch Reward Data",
        description=(
            "Returns reward items (gifts, vouchers, trophies) for a rider.\n\n"
            "`category` filter: `all` | `voucher` | `amount` | any category string.\n\n"
            "Filter rules:\n"
            "- `claimed=1` → shown only if `category=voucher` OR gift value > 0\n"
            "- `claimed=0` → always shown"
        ),
        request=FetchRewardRequestSerializer,
        responses={200: None, 400: None},
    )
    def post(self, request):
        data = request.data
        try:
            rider_id = int(data.get("riderID") or 0)
        except (ValueError, TypeError):
            rider_id = 0

        if not rider_id:
            return Response(
                {"resultStatus": "false", "reportStatus": "riderID is required", "totalGift": "0", "bannerText": ""},
                status=status.HTTP_400_BAD_REQUEST,
            )

        category = str(data.get("category", "") or "").strip() or "all"
        from .reward_service import fetch_reward_data
        return Response(fetch_reward_data(rider_id=rider_id, category=category))


class MyTrophiesAPIView(APIView):
    authentication_classes = []
    permission_classes = [permissions.AllowAny]

    CERT_URL = "http://cykul.in/app/lifeCykul/webservice/Vfinal/eCertificate.php"

    @extend_schema(
        tags=["League"],
        summary="My Trophies",
        description="Returns trophy rewards earned by the rider with E-Certificate link.",
        request=MyTrophiesRequestSerializer,
        responses={200: None},
    )
    def post(self, request):
        rider_id = str(request.data.get("rider_id", "") or "").strip()
        if not rider_id:
            return Response({"resultStatus": "false", "message": "rider_id is required",
                             "challenges": [], "heading": "Trophies"})

        try:
            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT c.rideName AS challengeName, c.challengeID,
                           c.rideLogo AS imageUrl, w.trophyImage, w.createdDate,
                           w.medalImage, w.badges, w.message
                    FROM rewardWinners AS w
                    LEFT JOIN challenges150 AS c ON c.challengeID = w.challengeID
                    WHERE w.category = 'trophy' AND w.status = 1 AND w.riderID = %s
                    """,
                    [rider_id],
                )
                cols = [c[0] for c in cursor.description]
                rows = cursor.fetchall()
        except Exception as exc:
            logger.error("myTrophies error: %s", exc)
            rows = []

        challenges = []
        for row in rows:
            item = dict(zip(cols, row))
            month = ""
            try:
                created = item.get("createdDate")
                month = created.strftime("%B").upper() if hasattr(created, "strftime") else ""
            except Exception:
                pass
            msg = item.get("message", "") or ""
            item["text"] = msg if len(msg) > 5 else (
                f"Congratualations! you have successfully completed {month} month challenge. "
                "Click on below button to view and download your E-Certificate."
            )
            item["completed"] = "yes"
            challenges.append(item)

        if challenges:
            return Response({
                "resultStatus": "true", "heading": "Trophies", "challenges": challenges,
                "message": "", "certWEBview": self.CERT_URL, "certWEBviewType": "webview",
            })
        return Response({"resultStatus": "false", "heading": "Trophies",
                         "challenges": "No Rewards found", "message": "No Rewards found"})
