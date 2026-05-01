"""
quiz/services.py

Business logic for loadQuizMCQ API.
Mirrors app/lifeCykul/webservice/quiz/loadQuizMCQ.php

Flow:
  1. Validate riderID and eventID
  2. Fetch open quiz event IDs from quizConditions (category='open', status=1)
  3. Two query paths:
     a. eventID is in open list -> fetch questions from all open events
     b. eventID is specific     -> fetch by eventID + departmentID + enableDateTime <= now
  4. For each question: check if rider already answered (quizPoints table)
     - Not answered -> add to response with non-empty options
     - Already answered -> result_status=false, "Stay tuned for next question"
  5. Return questions[], timer, quizColorStyle, message, exitMessage, result_status, report_status
"""

import logging
from datetime import date, datetime

from django.db import connection
from django.utils import timezone

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Constants (mirrors PHP hardcoded values)
# ---------------------------------------------------------------------------

QUIZ_COLOR_STYLE = {
    "themeColor":        "#5009B5",
    "questionBGColor":   "#293778",
    "questionTextColor": "#ffffff",
}

QUIZ_START_MESSAGE = (
    "Your Quiz Timer will start once you press OK. "
    "Do not press back button once you start. Enjoy the quiz!"
)

QUIZ_EXIT_MESSAGE = (
    "Are you sure you want to exit? "
    "If you exit, you will not be able to take this quiz again for the day!"
)


# ---------------------------------------------------------------------------
# DB helpers
# ---------------------------------------------------------------------------

def _get_open_event_ids() -> list:
    """
    Fetch all open quiz event IDs from quizConditions.
    Mirrors PHP: SELECT eventID FROM quizConditions WHERE status=1 AND category='open'
    """
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT eventID FROM quizConditions WHERE status = 1 AND category = 'open'"
            )
            rows = cursor.fetchall()
        return [row[0] for row in rows if row[0]]
    except Exception as exc:
        logger.error("_get_open_event_ids error: %s", exc)
        return []


def _fetch_open_questions(open_event_ids: list, today: str) -> list:
    """
    Fetch questions for open events (disableDateTime >= today).
    Mirrors PHP open-event query.
    """
    if not open_event_ids:
        return []
    try:
        placeholders = ",".join(["%s"] * len(open_event_ids))
        with connection.cursor() as cursor:
            cursor.execute(
                f"""
                SELECT questionID, questionContent, option1, option2, option3, option4,
                       timer, quesType
                FROM quiz
                WHERE DATE(disableDateTime) >= %s
                  AND status = '1'
                  AND eventID IN ({placeholders})
                ORDER BY enableDateTime ASC
                """,
                [today] + open_event_ids,
            )
            cols = [c[0] for c in cursor.description]
            rows = cursor.fetchall()
        return [dict(zip(cols, row)) for row in rows]
    except Exception as exc:
        logger.error("_fetch_open_questions error: %s", exc)
        return []


def _fetch_specific_questions(event_id: str, department_id: str, current_date: str) -> list:
    """
    Fetch questions for a specific event + department where enableDateTime <= now.
    Mirrors PHP specific-event query.
    """
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT questionID, questionContent, option1, option2, option3, option4,
                       timer, quesType
                FROM quiz
                WHERE status = 1
                  AND eventID = %s
                  AND TIMESTAMP(enableDateTime) <= %s
                  AND departmentID = %s
                ORDER BY TIMESTAMP(enableDateTime) ASC
                """,
                [event_id, current_date, department_id],
            )
            cols = [c[0] for c in cursor.description]
            rows = cursor.fetchall()
        return [dict(zip(cols, row)) for row in rows]
    except Exception as exc:
        logger.error("_fetch_specific_questions error: %s", exc)
        return []


def _has_rider_answered(rider_id: int, event_id: str, question_id: int) -> bool:
    """
    Check if rider already answered this question.
    Mirrors PHP: SELECT status FROM quizPoints WHERE riderID=? AND eventID=? AND status=1 AND questionID=?
    Returns True if already answered (count > 0).
    """
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT COUNT(*) FROM quizPoints
                WHERE riderID = %s AND eventID = %s AND status = 1 AND questionID = %s
                """,
                [rider_id, event_id, question_id],
            )
            row = cursor.fetchone()
        return bool(row and int(row[0]) > 0)
    except Exception as exc:
        logger.warning("_has_rider_answered error: %s", exc)
        return False


def _build_question_entry(q: dict) -> dict:
    """
    Build a single question dict for the response.
    Mirrors PHP option-building logic — skip empty options.
    """
    options = []
    ques_type = q.get("quesType", "") or ""

    if ques_type == "smiley":
        # Smiley type: only option1
        if q.get("option1"):
            options.append(q["option1"])
    else:
        for key in ("option1", "option2", "option3", "option4"):
            val = q.get(key, "") or ""
            if len(val) > 0:
                options.append(val)

    return {
        "questionID":   q["questionID"],
        "question":     q["questionContent"],
        "questionType": "radio",
        "options":      options,
    }


# ---------------------------------------------------------------------------
# Main service entry point
# ---------------------------------------------------------------------------

def load_quiz_mcq(event_id: str, department_id: str, rider_id: int) -> dict:
    """
    Main orchestrator for loadQuizMCQ.
    Returns full response dict.
    """
    # Guard: riderID required
    if not rider_id:
        return {
            "result_status": "false",
            "report_status": "Sorry Something went Wrong! You are not a valid employee",
        }

    # Guard: eventID required
    if not event_id or event_id in ("", "null"):
        return {
            "result_status": "false",
            "report_status": "Invalid Event Code 2!",
        }

    today        = date.today().strftime("%Y-%m-%d")
    current_date = timezone.now().strftime("%Y-%m-%d %H:%M:%S")

    # Step 1: Get open event IDs
    open_event_ids = _get_open_event_ids()

    # Step 2: Choose query path
    if event_id in open_event_ids:
        questions_raw = _fetch_open_questions(open_event_ids, today)
    else:
        questions_raw = _fetch_specific_questions(event_id, department_id, current_date)

    # Step 3: No questions found
    if not questions_raw:
        return {
            "questions":     [{}],
            "result_status": "false",
            "report_status": "Quiz is yet to start. Stay tuned!!",
        }

    # Step 4: Build question list — skip already-answered questions
    questions    = []
    timer        = 0
    already_done = False

    for q in questions_raw:
        question_id = q["questionID"]
        timer       = int(q.get("timer") or 0)

        if _has_rider_answered(rider_id, event_id, question_id):
            already_done = True
            continue

        questions.append(_build_question_entry(q))

    # Step 5: Build response
    response = {
        "timer":          "0" if timer <= 0 else str(timer),
        "quizColorStyle": QUIZ_COLOR_STYLE,
        "message":        QUIZ_START_MESSAGE,
        "exitMessage":    QUIZ_EXIT_MESSAGE,
    }

    if questions:
        response["questions"]     = questions
        response["result_status"] = "true"
        response["report_status"] = "Questions found"
    else:
        response["questions"]     = [{}]
        response["result_status"] = "false"
        response["report_status"] = "Stay tuned for the next question!"

    return response
