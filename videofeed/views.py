"""
videofeed/views.py

Converted from PHP:
  - videoFeed/juryQuestions.php    -> JuryQuestionsAPIView    POST /api/videofeed/juryquestions/
  - videoFeed/juryResultSubmit.php -> JuryResultSubmitAPIView POST /api/videofeed/jurysubmit/
"""
import logging
from django.db import connection
from django.utils import timezone
from drf_spectacular.utils import extend_schema
from rest_framework import permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView

logger = logging.getLogger(__name__)


class JuryQuestionsAPIView(APIView):
    authentication_classes = []
    permission_classes = [permissions.AllowAny]

    @extend_schema(
        tags=["Video Feed"],
        summary="Jury Questions",
        description=(
            "Returns jury evaluation questions for a given event/challenge.\n\n"
            "Equivalent of `videoFeed/juryQuestions.php`\n\n"
            "Params: `eventID`, `departmentID`, `riderID`"
        ),
        request=None,
        responses={200: None},
    )
    def post(self, request):
        d = request.data
        event_id      = str(d.get("eventID", "") or "").strip()
        department_id = str(d.get("departmentID", "") or "").strip()
        rider_id      = str(d.get("riderID", "") or "").strip()

        if not event_id:
            return Response({"response": "false", "resultStatus": "eventID is required"}, status=status.HTTP_400_BAD_REQUEST)

        try:
            with connection.cursor() as cursor:
                cursor.execute(
                    "SELECT id, question, questionType, options FROM juryQuestions WHERE eventID=%s AND status=1 ORDER BY id ASC",
                    [event_id],
                )
                cols = [c[0] for c in cursor.description]
                rows = cursor.fetchall()
        except Exception as exc:
            logger.error("juryQuestions error: %s", exc)
            return Response({"response": "false", "resultStatus": "Sorry! no questions found"})

        if not rows:
            return Response({"response": "false", "resultStatus": "Sorry! no questions found"})

        data = [dict(zip(cols, row)) for row in rows]
        return Response({"response": "true", "resultStatus": data, "count": len(data)})


class JuryResultSubmitAPIView(APIView):
    authentication_classes = []
    permission_classes = [permissions.AllowAny]

    @extend_schema(
        tags=["Video Feed"],
        summary="Jury Result Submit",
        description=(
            "Submits jury evaluation results for a video feed entry.\n\n"
            "Equivalent of `videoFeed/juryResultSubmit.php`\n\n"
            "Params: `eventID`, `departmentID`, `riderID`, `imageID`, `answers` (JSON array)"
        ),
        request=None,
        responses={200: None},
    )
    def post(self, request):
        d = request.data
        event_id      = str(d.get("eventID", "") or "").strip()
        department_id = str(d.get("departmentID", "") or "").strip()
        rider_id      = str(d.get("riderID", "") or "").strip()
        image_id      = str(d.get("imageID", "") or "").strip()
        answers       = d.get("answers", [])
        current_date  = timezone.now().strftime("%Y-%m-%d %H:%M:%S")

        if not event_id or not rider_id or not image_id:
            return Response({"resultStatus": "false", "reportStatus": "eventID, riderID and imageID are required"}, status=status.HTTP_400_BAD_REQUEST)

        try:
            import json
            if isinstance(answers, str):
                answers = json.loads(answers)

            with connection.cursor() as cursor:
                for answer in answers:
                    question_id = answer.get("questionID", "")
                    answer_val  = answer.get("answer", "")
                    cursor.execute(
                        "INSERT INTO juryResults(eventID,departmentID,riderID,imageID,questionID,answer,createdDate,status) "
                        "VALUES(%s,%s,%s,%s,%s,%s,%s,1)",
                        [event_id, department_id, rider_id, image_id, question_id, answer_val, current_date],
                    )
            return Response({"resultStatus": "true", "reportStatus": "Jury result submitted successfully"})
        except Exception as exc:
            logger.error("juryResultSubmit error: %s", exc)
            return Response({"resultStatus": "false", "reportStatus": "Failed to submit jury result"})
