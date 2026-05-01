"""
stairclimbing/views.py

Converted from PHP:
  - stairclimbing/login.php                    -> StairClimbingLoginAPIView
  - stairclimbing/createChallengeandupdate.php -> StairClimbingChallengeAPIView
  - stairclimbing/updatefloorandqr.php         -> StairClimbingUpdateFloorAPIView
"""
import logging
from django.db import connection
from django.utils import timezone
from drf_spectacular.utils import extend_schema
from rest_framework import permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView

logger = logging.getLogger(__name__)


class StairClimbingLoginAPIView(APIView):
    authentication_classes = []
    permission_classes = [permissions.AllowAny]

    @extend_schema(
        tags=["Stair Climbing"],
        summary="Stair Climbing Login",
        description="Validates rider credentials for the stair climbing module.\n\nEquivalent of `stairclimbing/login.php`",
        request=None,
        responses={200: None},
    )
    def post(self, request):
        d = request.data
        mobile = str(d.get("mobileNumber", "") or "").strip()
        event_id = str(d.get("eventID", "") or "").strip()

        if not mobile:
            return Response({"resultStatus": "false", "reportStatus": "mobileNumber is required"}, status=status.HTTP_400_BAD_REQUEST)

        try:
            with connection.cursor() as cursor:
                cursor.execute(
                    "SELECT rider_id, firstName, lastName FROM registrations WHERE mobileNumber=%s AND status=1 LIMIT 1",
                    [mobile],
                )
                row = cursor.fetchone()
        except Exception as exc:
            logger.error("stairClimbingLogin error: %s", exc)
            return Response({"resultStatus": "false", "reportStatus": "Login failed"})

        if not row:
            return Response({"resultStatus": "false", "reportStatus": "Mobile number not registered"})

        return Response({
            "resultStatus": "true",
            "reportStatus": "Login successful",
            "rider_id": row[0],
            "firstName": row[1],
            "lastName": row[2],
        })


class StairClimbingChallengeAPIView(APIView):
    authentication_classes = []
    permission_classes = [permissions.AllowAny]

    @extend_schema(
        tags=["Stair Climbing"],
        summary="Create / Update Stair Climbing Challenge",
        description="Creates or updates a stair climbing challenge entry.\n\nEquivalent of `stairclimbing/createChallengeandupdate.php`",
        request=None,
        responses={200: None},
    )
    def post(self, request):
        d = request.data
        rider_id   = str(d.get("riderID", "") or "").strip()
        event_id   = str(d.get("eventID", "") or "").strip()
        floors     = str(d.get("floors", "0") or "0").strip()
        current_date = timezone.now().strftime("%Y-%m-%d %H:%M:%S")

        if not rider_id or not event_id:
            return Response({"resultStatus": "false", "reportStatus": "riderID and eventID are required"}, status=status.HTTP_400_BAD_REQUEST)

        try:
            with connection.cursor() as cursor:
                cursor.execute(
                    "SELECT id FROM stairClimbingData WHERE riderID=%s AND eventID=%s AND status=1 LIMIT 1",
                    [rider_id, event_id],
                )
                existing = cursor.fetchone()

            if existing:
                with connection.cursor() as cursor:
                    cursor.execute(
                        "UPDATE stairClimbingData SET floors=%s, updatedDate=%s WHERE riderID=%s AND eventID=%s AND status=1",
                        [floors, current_date, rider_id, event_id],
                    )
                return Response({"resultStatus": "true", "reportStatus": "Challenge updated successfully"})
            else:
                with connection.cursor() as cursor:
                    cursor.execute(
                        "INSERT INTO stairClimbingData(riderID,eventID,floors,createdDate,status) VALUES(%s,%s,%s,%s,1)",
                        [rider_id, event_id, floors, current_date],
                    )
                return Response({"resultStatus": "true", "reportStatus": "Challenge created successfully"})
        except Exception as exc:
            logger.error("stairClimbingChallenge error: %s", exc)
            return Response({"resultStatus": "false", "reportStatus": "Operation failed"})


class StairClimbingUpdateFloorAPIView(APIView):
    authentication_classes = []
    permission_classes = [permissions.AllowAny]

    @extend_schema(
        tags=["Stair Climbing"],
        summary="Update Floor and QR Code",
        description="Updates floor count and QR code data for a stair climbing session.\n\nEquivalent of `stairclimbing/updatefloorandqr.php`",
        request=None,
        responses={200: None},
    )
    def post(self, request):
        d = request.data
        rider_id  = str(d.get("riderID", "") or "").strip()
        event_id  = str(d.get("eventID", "") or "").strip()
        floor_no  = str(d.get("floorNo", "0") or "0").strip()
        qr_code   = str(d.get("qrCode", "") or "").strip()
        current_date = timezone.now().strftime("%Y-%m-%d %H:%M:%S")

        if not rider_id or not event_id:
            return Response({"resultStatus": "false", "reportStatus": "riderID and eventID are required"}, status=status.HTTP_400_BAD_REQUEST)

        try:
            with connection.cursor() as cursor:
                cursor.execute(
                    "UPDATE stairClimbingData SET floorNo=%s, qrCode=%s, updatedDate=%s WHERE riderID=%s AND eventID=%s AND status=1",
                    [floor_no, qr_code, current_date, rider_id, event_id],
                )
                affected = cursor.rowcount
            if affected > 0:
                return Response({"resultStatus": "true", "reportStatus": "Floor and QR updated successfully"})
            return Response({"resultStatus": "false", "reportStatus": "No record found to update"})
        except Exception as exc:
            logger.error("stairClimbingUpdateFloor error: %s", exc)
            return Response({"resultStatus": "false", "reportStatus": "Update failed"})
