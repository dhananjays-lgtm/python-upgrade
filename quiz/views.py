"""
quiz/views.py

Views for the Quiz app.
"""

import logging

from drf_spectacular.utils import extend_schema, inline_serializer, OpenApiExample
from rest_framework import permissions, serializers, status
from rest_framework.response import Response
from rest_framework.views import APIView

from .services import load_quiz_mcq

logger = logging.getLogger(__name__)


class LoadQuizMCQAPIView(APIView):
    """
    POST /api/quiz/load/

    Equivalent of quiz/loadQuizMCQ.php
    """

    authentication_classes = []
    permission_classes     = [permissions.AllowAny]

    @extend_schema(
        tags=["Quiz"],
        summary="Load Quiz MCQ Questions",
        description=(
            "Loads unanswered MCQ questions for a rider.\n\n"
            "**Two query paths:**\n"
            "- `eventID` is in `quizConditions` (category=open) "
            "-> fetch from all open events (disableDateTime >= today)\n"
            "- `eventID` is specific "
            "-> fetch by eventID + departmentID + enableDateTime <= now\n\n"
            "**Already answered questions** (in `quizPoints`) are skipped.\n\n"
            "**Response includes:** questions[], timer, quizColorStyle, message, exitMessage"
        ),
        request=inline_serializer(
            name="LoadQuizMCQRequest",
            fields={
                "eventID":      serializers.CharField(help_text="Quiz event/challenge ID (required)"),
                "departmentID": serializers.CharField(
                    required=False, default="",
                    help_text="Department ID — used for specific event queries"
                ),
                "riderID":      serializers.IntegerField(help_text="Rider ID (required)"),
            },
        ),
        responses={
            200: inline_serializer(
                name="LoadQuizMCQResponse",
                fields={
                    "result_status":  serializers.CharField(help_text="true | false"),
                    "report_status":  serializers.CharField(),
                    "questions": serializers.ListField(
                        child=inline_serializer(
                            name="QuizQuestion",
                            fields={
                                "questionID":   serializers.IntegerField(),
                                "question":     serializers.CharField(),
                                "questionType": serializers.CharField(default="radio"),
                                "options":      serializers.ListField(child=serializers.CharField()),
                            },
                        ),
                        required=False,
                    ),
                    "timer":          serializers.CharField(help_text="Timer in seconds (0 = no timer)"),
                    "quizColorStyle": serializers.DictField(help_text="themeColor, questionBGColor, questionTextColor"),
                    "message":        serializers.CharField(help_text="Quiz start instruction"),
                    "exitMessage":    serializers.CharField(help_text="Exit confirmation message"),
                },
            ),
        },
        examples=[
            OpenApiExample(
                "Open Event Quiz",
                value={"eventID": "CAMPUSQUIZ2024", "departmentID": "", "riderID": 1001},
                request_only=True,
            ),
            OpenApiExample(
                "Specific Event Quiz",
                value={"eventID": "XPAAS79230531095712", "departmentID": "DEPT001", "riderID": 1001},
                request_only=True,
            ),
        ],
    )
    def post(self, request):
        data = request.data

        event_id      = str(data.get("eventID", "") or "").strip()
        department_id = str(data.get("departmentID", "") or "").strip()

        try:
            rider_id = int(data.get("riderID") or 0)
        except (ValueError, TypeError):
            rider_id = 0

        result = load_quiz_mcq(
            event_id=event_id,
            department_id=department_id,
            rider_id=rider_id,
        )

        return Response(result, status=status.HTTP_200_OK)


class SubmitQuizMCQAPIView(APIView):
    """
    POST /api/quiz/submit/

    Equivalent of quiz/submitQuizMCQ.php
    """

    authentication_classes = []
    permission_classes     = [permissions.AllowAny]

    @extend_schema(
        tags=["Quiz"],
        summary="Submit Quiz MCQ Answers",
        description=(
            "Submit answers for a quiz and record points.\n\n"
            "**quiz param:** JSON array of `{questionID, answer}` objects\n\n"
            "**Duplicate protection:** Already-answered questions are skipped.\n\n"
            "**Scoring:** Correct answer -> full points; Wrong answer -> 0 points\n\n"
            "**Timeline card:** If totalPoints > 0, a `quizResult` activity is inserted "
            "into `one50activites` with a category-specific or event-specific card image.\n\n"
            "**Category cards:** Sports, CA, Geography, Festival, AIML\n\n"
            "**Event overrides:** XPAAS69220316035719, XPAAS79230224032209, CARELON79231207052443"
        ),
        request=inline_serializer(
            name="SubmitQuizMCQRequest",
            fields={
                "eventID":      serializers.CharField(help_text="Quiz event/challenge ID (required)"),
                "departmentID": serializers.CharField(required=False, default=""),
                "riderID":      serializers.IntegerField(help_text="Rider ID (required)"),
                "quiz":         serializers.CharField(
                    help_text='JSON array: [{"questionID": 1, "answer": "Paris"}, ...]'
                ),
                "duration":     serializers.CharField(
                    required=False, default="0",
                    help_text="Time taken to complete quiz (seconds)"
                ),
            },
        ),
        responses={
            200: inline_serializer(
                name="SubmitQuizMCQResponse",
                fields={
                    "result_status": serializers.CharField(help_text="true | false"),
                    "report_status": serializers.CharField(),
                    "message":       serializers.CharField(required=False),
                },
            ),
        },
        examples=[
            OpenApiExample(
                "Submit Answers",
                value={
                    "eventID":      "CAMPUSQUIZ2024",
                    "departmentID": "",
                    "riderID":      1001,
                    "quiz":         '[{"questionID": 1, "answer": "Paris"}, {"questionID": 2, "answer": "4"}]',
                    "duration":     "45",
                },
                request_only=True,
            ),
        ],
    )
    def post(self, request):
        from .submit_service import submit_quiz_mcq

        data = request.data

        event_id      = str(data.get("eventID", "") or "").strip()
        department_id = str(data.get("departmentID", "") or "").strip()
        quiz_json     = data.get("quiz", "[]")
        duration      = str(data.get("duration", "0") or "0")

        try:
            rider_id = int(data.get("riderID") or 0)
        except (ValueError, TypeError):
            rider_id = 0

        if not rider_id:
            return Response(
                {"result_status": "false", "report_status": "riderID is required"},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if not event_id:
            return Response(
                {"result_status": "false", "report_status": "eventID is required"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        result = submit_quiz_mcq(
            event_id=event_id,
            department_id=department_id,
            rider_id=rider_id,
            quiz_json=quiz_json,
            duration=duration,
        )

        return Response(result, status=status.HTTP_200_OK)
