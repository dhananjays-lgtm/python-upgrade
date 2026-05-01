"""
timeline_helpers.py
Reusable DB helper functions for the timeline API.
Mirrors PHP helper functions: getNameImage(), getMobileNo(),
getfollowingMobileNo(), findRiderID() and inline query helpers.
"""

import logging
from django.db import connection

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Input sanitisation  (mirrors PHP test_input)
# ---------------------------------------------------------------------------

def sanitize(value) -> str:
    if not isinstance(value, str):
        value = str(value) if value is not None else ""
    return value.strip().replace("<", "").replace(">", "")


def get_domain(email: str) -> str:
    parts = email.split("@")
    return parts[-1].lower() if len(parts) >= 2 else ""


# ---------------------------------------------------------------------------
# Time helpers
# ---------------------------------------------------------------------------

def timeformat(seconds: int) -> str:
    """Mirrors PHP timeformat() — converts seconds to HH:MM:SS."""
    seconds = int(seconds or 0)
    h = seconds // 3600
    m = (seconds % 3600) // 60
    s = seconds % 60
    return f"{h:02d}:{m:02d}:{s:02d}"


def elapsed_to_seconds(elapsed: str) -> int:
    """Parse HH:MM:SS or MM:SS string to total seconds."""
    if not elapsed:
        return 0
    parts = str(elapsed).split(":")
    try:
        if len(parts) == 3:
            return int(parts[0]) * 3600 + int(parts[1]) * 60 + int(parts[2])
        elif len(parts) == 2:
            return int(parts[0]) * 60 + int(parts[1])
    except (ValueError, TypeError):
        pass
    return 0


# ---------------------------------------------------------------------------
# Rider profile lookup  (mirrors PHP getNameImage())
# ---------------------------------------------------------------------------

def get_name_image(rider_id: int) -> dict:
    """
    Returns firstName, lastName, profileUrl, mobileNumber, organization
    for a given rider_id from the registrations table.
    """
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT firstName, lastName, profileUrl, mobileNumber, organization
                FROM registrations
                WHERE rider_id = %s AND status = 1
                LIMIT 1
                """,
                [rider_id],
            )
            row = cursor.fetchone()
        if row:
            return {
                "firstName":    row[0] or "",
                "lastName":     row[1] or "",
                "profileUrl":   row[2] or "",
                "mobileNumber": row[3] or "",
                "organization": row[4] or "",
            }
    except Exception as exc:
        logger.warning("get_name_image error for rider %s: %s", rider_id, exc)
    return {"firstName": "", "lastName": "", "profileUrl": "", "mobileNumber": "", "organization": ""}


# ---------------------------------------------------------------------------
# Rider info (email, age, countryCode)
# ---------------------------------------------------------------------------

def get_rider_info(rider_id: int) -> dict:
    """
    Fetch emailID, age (TIMESTAMPDIFF), countryCode for a rider.
    Mirrors PHP join of registrations + profile.
    """
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT r.emailID,
                       TIMESTAMPDIFF(YEAR, p.dob, CURDATE()) AS age,
                       r.countryCode
                FROM registrations AS r
                LEFT JOIN profile AS p ON r.rider_id = p.rider_id
                WHERE r.rider_id = %s AND r.status = 1
                LIMIT 1
                """,
                [rider_id],
            )
            row = cursor.fetchone()
        if row:
            return {
                "emailID":     (row[0] or "").lower(),
                "age":         row[1],
                "countryCode": row[2] or "",
            }
    except Exception as exc:
        logger.warning("get_rider_info error for rider %s: %s", rider_id, exc)
    return {"emailID": "", "age": None, "countryCode": ""}


# ---------------------------------------------------------------------------
# Like / comment / report counts
# ---------------------------------------------------------------------------

def get_like_count(activity_id) -> int:
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT COUNT(DISTINCT rider_id) FROM likes WHERE activity_id = %s AND activity_id != '' AND status = 1",
                [activity_id],
            )
            row = cursor.fetchone()
        return int(row[0]) if row else 0
    except Exception as exc:
        logger.warning("get_like_count error: %s", exc)
        return 0


def get_liked_by_user(activity_id, user_id) -> int:
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT COUNT(DISTINCT rider_id) FROM likes WHERE activity_id = %s AND activity_id != '' AND rider_id = %s AND status = 1",
                [activity_id, user_id],
            )
            row = cursor.fetchone()
        return 1 if row and int(row[0]) > 0 else 0
    except Exception as exc:
        logger.warning("get_liked_by_user error: %s", exc)
        return 0


def get_comment_count(activity_id) -> int:
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT COUNT(rider_id) FROM comment WHERE activity_id = %s AND status = 1",
                [activity_id],
            )
            row = cursor.fetchone()
        return int(row[0]) if row else 0
    except Exception as exc:
        logger.warning("get_comment_count error: %s", exc)
        return 0


def get_report_count(activity_id) -> int:
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT COUNT(*) FROM report WHERE activity_id = %s AND status = 1",
                [activity_id],
            )
            row = cursor.fetchone()
        return int(row[0]) if row else 0
    except Exception as exc:
        logger.warning("get_report_count error: %s", exc)
        return 0


# ---------------------------------------------------------------------------
# Challenge name lookup
# ---------------------------------------------------------------------------

def get_challenge_name(challenge_id: str) -> dict:
    """Returns rideName, rideBanner, rideLogo, masterLeague for a challengeID."""
    if not challenge_id:
        return {"rideName": "", "rideBanner": "", "rideLogo": "", "masterLeague": ""}
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT rideName, rideBanner, rideLogo, masterLeague FROM challenges150 WHERE challengeID = %s LIMIT 1",
                [challenge_id],
            )
            row = cursor.fetchone()
        if row:
            return {
                "rideName":     row[0] or "",
                "rideBanner":   row[1] or "",
                "rideLogo":     row[2] or "",
                "masterLeague": row[3] or "",
            }
    except Exception as exc:
        logger.warning("get_challenge_name error: %s", exc)
    return {"rideName": "", "rideBanner": "", "rideLogo": "", "masterLeague": ""}


def get_word_game_stats(rider_id: int, activity_date: str, game_type: str) -> dict:
    """
    Fetches real successRate from wridlResult or wordGames table.
    Mirrors PHP wordGames/wridlResult DB query.
    """
    try:
        with connection.cursor() as cursor:
            if game_type == "bullsnbears":
                cursor.execute(
                    """
                    SELECT COUNT(id) AS wordsPlayed, SUM(points) AS points,
                           SUM(attempts) AS totalAttempts, SUM(result) AS totalWins
                    FROM wridlResult
                    WHERE riderID = %s AND status = 1 AND DATE(enteredDate) = %s
                    """,
                    [rider_id, activity_date],
                )
            else:
                cursor.execute(
                    """
                    SELECT COUNT(id) AS wordsPlayed, SUM(points) AS points,
                           SUM(attempts) AS totalAttempts, SUM(result) AS totalWins
                    FROM wordGames
                    WHERE riderID = %s AND status = 1 AND DATE(enteredDate) = %s AND gameType = %s
                    """,
                    [rider_id, activity_date, game_type],
                )
            row = cursor.fetchone()
        if row:
            words_played   = int(row[0] or 0)
            total_attempts = int(row[2] or 0)
            total_wins     = int(row[3] or 0)
            if words_played > 0:
                success_rate = round(total_wins / words_played, 2) * 100
            else:
                success_rate = 0
            return {
                "wordsPlayed":  words_played,
                "totalAttempts": total_attempts,
                "totalWins":    total_wins,
                "successRate":  f"{int(success_rate)}%",
            }
    except Exception as exc:
        logger.warning("get_word_game_stats error: %s", exc)
    return {"wordsPlayed": 0, "totalAttempts": 0, "totalWins": 0, "successRate": "0%"}


# ---------------------------------------------------------------------------
# Department date range lookup
# ---------------------------------------------------------------------------

def get_department_dates(department_id: str) -> dict:
    """Returns stateDate and endDate for a departmentID."""
    if not department_id:
        return {"stateDate": None, "endDate": None}
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT activity, stateDate, endDate FROM departments WHERE departmentID = %s AND status = 1 LIMIT 1",
                [department_id],
            )
            row = cursor.fetchone()
        if row:
            return {"activity": row[0] or "", "stateDate": row[1], "endDate": row[2]}
    except Exception as exc:
        logger.warning("get_department_dates error: %s", exc)
    return {"activity": "", "stateDate": None, "endDate": None}


# ---------------------------------------------------------------------------
# Following helpers  (mirrors PHP getMobileNo / getfollowingMobileNo / findRiderID)
# ---------------------------------------------------------------------------

def get_mobile_no(rider_id: int) -> str:
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT mobileNumber FROM registrations WHERE rider_id = %s AND status = 1 LIMIT 1",
                [rider_id],
            )
            row = cursor.fetchone()
        return row[0] if row else ""
    except Exception as exc:
        logger.warning("get_mobile_no error: %s", exc)
        return ""


def get_following_mobile_nos(mobile_no: str, whichapp: str) -> str:
    """Returns comma-separated mobile numbers that rider_mobile follows."""
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT GROUP_CONCAT(followingMobileNo) as mobiles
                FROM following
                WHERE mobileNo = %s AND whichApp = %s AND status = 1
                """,
                [mobile_no, whichapp],
            )
            row = cursor.fetchone()
        return row[0] if row and row[0] else ""
    except Exception as exc:
        logger.warning("get_following_mobile_nos error: %s", exc)
        return ""


def find_rider_ids(mobile_nos_csv: str, whichapp: str) -> list:
    """Returns list of rider_ids for given comma-separated mobile numbers."""
    if not mobile_nos_csv:
        return []
    mobiles = [m.strip() for m in mobile_nos_csv.split(",") if m.strip()]
    if not mobiles:
        return []
    try:
        placeholders = ",".join(["%s"] * len(mobiles))
        with connection.cursor() as cursor:
            cursor.execute(
                f"SELECT rider_id FROM registrations WHERE mobileNumber IN ({placeholders}) AND whichApp = %s AND status = 1",
                mobiles + [whichapp],
            )
            rows = cursor.fetchall()
        return [row[0] for row in rows]
    except Exception as exc:
        logger.warning("find_rider_ids error: %s", exc)
        return []


# ---------------------------------------------------------------------------
# Recently joined challenges
# ---------------------------------------------------------------------------

def get_recent_joined_challenges(rider_id: int, whichapp: str) -> list:
    """
    Returns list of challengeIDs the rider recently joined.
    Mirrors PHP $recjoined query with carelon special case.
    """
    try:
        with connection.cursor() as cursor:
            if whichapp == "carelon":
                cursor.execute(
                    """
                    SELECT DISTINCT m.challengeID
                    FROM mychallenges AS m
                    JOIN challenges150 AS c ON c.challengeID = m.challengeID
                    WHERE m.rider_id = %s AND m.status = 1
                      AND DATE(m.joinDate) >= DATE('2022-05-01')
                      AND c.status = 1
                      AND c.masterLeague != 'CARELONPASTLEAGUES'
                    """,
                    [rider_id],
                )
            else:
                cursor.execute(
                    """
                    SELECT DISTINCT challengeID FROM mychallenges
                    WHERE rider_id = %s AND status = 1
                      AND DATE(joinDate) >= DATE('2023-05-01')
                    """,
                    [rider_id],
                )
            rows = cursor.fetchall()
        return [row[0] for row in rows]
    except Exception as exc:
        logger.warning("get_recent_joined_challenges error: %s", exc)
        return []
