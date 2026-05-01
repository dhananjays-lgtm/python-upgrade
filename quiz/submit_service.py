"""
quiz/submit_service.py

Business logic for submitQuizMCQ API.
Mirrors app/lifeCykul/webservice/quiz/submitQuizMCQ.php

Flow:
  1. Fetch timelineCard from challenges150.rewards
  2. For each question in quiz array:
     a. Duplicate check via quizPoints
     b. Fetch correct answer + points + category from quiz table
     c. Insert into quizPoints (with points if correct, 0 if wrong)
     d. Accumulate totalPoints
  3. Get next activityID from one50activites
  4. If totalPoints > 0:
     - Determine timelineCard by category or specific eventID
     - INSERT into one50activites as quizResult
     - Return success message
  5. Else return "Oops" message
"""

import json
import logging

from django.db import connection
from django.utils import timezone

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

# Old IP-based URL that should be skipped (mirrors PHP condition)
SKIP_TIMELINE_URL = "http://13.126.20.47/app/lifeCykul/rewards.php"

# Category -> timeline card image map
CATEGORY_TIMELINE_CARDS = {
    "Sports":    "https://cykul.in/app/lifeCykul/images/timelinePOSTS/Circle_Icon_Sports_Quiz_Result_TLCard.JPG",
    "CA":        "https://cykul.in/app/lifeCykul/images/timelinePOSTS/Circle_Icon_Current_Affairs_Quiz_Result_TLCard.JPG",
    "Geography": "https://cykul.in/app/lifeCykul/images/timelinePOSTS/Circle_Icon_Geography_Quiz_Result_TLCard.JPG",
    "Festival":  "https://cykul.in/app/lifeCykul/images/timelinePOSTS/Circle_Icon_Indian_Festivals_Quiz_Result_TLCard.JPG",
    "AIML":      "https://cykul.in/app/lifeCykul/images/timelinePOSTS/AI_Quiz_Results_Card_V1.jpg",
}

# Specific eventID -> timeline card overrides
EVENT_TIMELINE_CARDS = {
    "XPAAS69220316035719":  "https://cykul.in/app/lifeCykul/images/timelinePOSTS/IWD-Post-Activity-Timeline-Card-Blank-Card(784x500).jpg",
    "XPAAS79230224032209":  "https://cykul.in/app/lifeCykul/images/timelinePOSTS/Movie_Mania_Timelinecard.jpg",
    "CARELON79231207052443":"https://cykul.in/app/lifeCykul/images/timelinePOSTS/Carelon_Trivia.png",
}

DEFAULT_TIMELINE_CARD = "https://cykul.in/app/lifeCykul/images/timelinePOSTS/Quiz_result_card.jpg"

SUCCESS_MESSAGE = (
    "Congrats! Check the timeline for your score card & the leaderboard for your rank. "
    "Keep up the good work!"
)

FAIL_MESSAGE = (
    "Oops, the time's up and looks like you missed answering any question OR you have answered "
    "all wrong. You won't get a result card on this one, but you can always comeback for the "
    "next Quiz. Good luck!"
)


# ---------------------------------------------------------------------------
# DB helpers
# ---------------------------------------------------------------------------

def _get_timeline_card_from_challenges(event_id: str) -> str:
    """
    Fetch rewards field from challenges150 as timelineCard.
    Skip if it matches the old IP URL.
    Mirrors PHP $fetchTImage query.
    """
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT rewards FROM challenges150 WHERE challengeID = %s AND status = 1 LIMIT 1",
                [event_id],
            )
            row = cursor.fetchone()
        if row and row[0] and row[0] != SKIP_TIMELINE_URL:
            return row[0]
    except Exception as exc:
        logger.warning("_get_timeline_card_from_challenges error: %s", exc)
    return ""


def _is_already_answered(rider_id: int, event_id: str, question_id: int) -> bool:
    """
    Check if rider already submitted this question.
    Mirrors PHP $checkSql duplicate check.
    """
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT COUNT(questionID) FROM quizPoints
                WHERE riderID = %s AND eventID = %s AND status = 1 AND questionID = %s
                """,
                [rider_id, event_id, question_id],
            )
            row = cursor.fetchone()
        return bool(row and int(row[0]) >= 1)
    except Exception as exc:
        logger.warning("_is_already_answered error: %s", exc)
        return False


def _get_question_answer(question_id: int) -> dict:
    """
    Fetch correct answer, points, category from quiz table.
    Mirrors PHP $fetchQuizPoints query.
    """
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT answer, points, category FROM quiz WHERE questionID = %s AND status = 1 LIMIT 1",
                [question_id],
            )
            row = cursor.fetchone()
        if row:
            return {
                "answer":   row[0] or "",
                "points":   int(row[1] or 0),
                "category": row[2] or "",
            }
    except Exception as exc:
        logger.error("_get_question_answer error: %s", exc)
    return {"answer": "", "points": 0, "category": ""}


def _insert_quiz_point(
    event_id: str, rider_id: int, department_id: str,
    question_id: int, user_answer: str, points: int,
    current_date: str, duration: str,
) -> bool:
    """
    Insert a quiz answer record into quizPoints.
    Mirrors PHP INSERT INTO quizPoints.
    """
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                INSERT INTO quizPoints
                    (eventID, riderID, departmentID, questionID, yourOption,
                     points, created_date, duration)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                """,
                [event_id, rider_id, department_id, question_id,
                 user_answer, points, current_date, duration],
            )
        return True
    except Exception as exc:
        logger.error("_insert_quiz_point error: %s", exc)
        return False


def _get_next_activity_id() -> int:
    """SELECT MAX(activityID+1) FROM one50activites."""
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT MAX(activityID+1) FROM one50activites")
            row = cursor.fetchone()
        return int(row[0]) if row and row[0] else 1
    except Exception as exc:
        logger.error("_get_next_activity_id error: %s", exc)
        return 1


def _insert_timeline_activity(
    event_id: str, activity_id: int, rider_id: int,
    timeline_card: str, total_points: int,
    category: str, duration: str, current_date: str,
) -> bool:
    """
    INSERT into one50activites as quizResult.
    Mirrors PHP $timeline INSERT.
    """
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                INSERT INTO one50activites
                    (challengeID, activityID, rider_id, activityMode, timelineCardType,
                     status, activityDate, actualDate, accessType, description,
                     activityName, activityImage, visibilityType, matchResult,
                     myScore, remarks, elapsedTime)
                VALUES (%s, %s, %s, 'quizResult', 'quizResult',
                        '1', %s, %s, 'public', 'Quiz Result',
                        %s, %s, %s, 'Quiz Result',
                        %s, %s, %s)
                """,
                [
                    event_id, activity_id, rider_id,
                    current_date, current_date,
                    event_id, timeline_card, event_id,
                    str(total_points), category, duration,
                ],
            )
        return True
    except Exception as exc:
        logger.error("_insert_timeline_activity error: %s", exc)
        return False


def _resolve_timeline_card(category: str, event_id: str, fallback_card: str) -> str:
    """
    Determine the timeline card image based on category or specific eventID.
    Mirrors PHP if-else chain for timelineCard.
    """
    # Category-based
    if category in CATEGORY_TIMELINE_CARDS:
        return CATEGORY_TIMELINE_CARDS[category]

    # Specific event override
    if event_id in EVENT_TIMELINE_CARDS:
        return EVENT_TIMELINE_CARDS[event_id]

    # Use fallback from challenges150 if available, else default
    return fallback_card if fallback_card else DEFAULT_TIMELINE_CARD


# ---------------------------------------------------------------------------
# Main service entry point
# ---------------------------------------------------------------------------

def submit_quiz_mcq(
    event_id: str,
    department_id: str,
    rider_id: int,
    quiz_json: str,
    duration: str,
) -> dict:
    """
    Main orchestrator for submitQuizMCQ.
    Returns full response dict.
    """
    current_date = timezone.now().strftime("%Y-%m-%d %H:%M:%S")

    # Parse quiz answers
    try:
        quiz_answers = json.loads(quiz_json) if isinstance(quiz_json, str) else quiz_json
        if not isinstance(quiz_answers, list):
            quiz_answers = []
    except (ValueError, TypeError):
        quiz_answers = []

    # Fetch timelineCard from challenges150
    fallback_card = _get_timeline_card_from_challenges(event_id)

    total_points = 0
    last_category = ""
    already_answered_flag = False

    # Process each question
    for item in quiz_answers:
        try:
            question_id = int(item.get("questionID") or 0)
            user_answer = str(item.get("answer", "") or "")
        except (ValueError, TypeError, AttributeError):
            continue

        if not question_id:
            continue

        # Duplicate check
        if _is_already_answered(rider_id, event_id, question_id):
            already_answered_flag = True
            continue

        # Fetch correct answer + points + category
        q_data = _get_question_answer(question_id)
        correct_answer = q_data["answer"]
        points         = q_data["points"]
        category       = q_data["category"]
        last_category  = category

        # Insert answer — correct or wrong
        awarded_points = points if user_answer == correct_answer else 0
        _insert_quiz_point(
            event_id=event_id,
            rider_id=rider_id,
            department_id=department_id,
            question_id=question_id,
            user_answer=user_answer,
            points=awarded_points,
            current_date=current_date,
            duration=duration,
        )

        total_points += awarded_points

    # Build response
    response = {"result_status": "true"}

    if already_answered_flag and total_points == 0:
        response["result_status"] = "false"
        response["report_status"] = "Stay tuned for the next question!"
        return response

    if total_points > 0:
        # Resolve timeline card
        timeline_card = _resolve_timeline_card(last_category, event_id, fallback_card)

        # Get next activityID and insert timeline record
        activity_id = _get_next_activity_id()
        _insert_timeline_activity(
            event_id=event_id,
            activity_id=activity_id,
            rider_id=rider_id,
            timeline_card=timeline_card,
            total_points=total_points,
            category=last_category,
            duration=duration,
            current_date=current_date,
        )

        response["report_status"] = SUCCESS_MESSAGE
        response["message"]       = SUCCESS_MESSAGE
    else:
        response["report_status"] = FAIL_MESSAGE

    return response
