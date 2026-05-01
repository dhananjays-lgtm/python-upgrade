"""
league/sub_department_service.py

Business logic for the subDepartments API.
Mirrors app/lifeCykul/webservice/departments/subDepartments.php

Two main flows:
  1. masterLeague flow  — eventID is a masterLeague challenge
                          → fetch sub-challenges from challenges150
  2. subDepartment flow — eventID is a regular event
                          → fetch department tiles from departments table
                          → apply visibility / access control
"""

import logging
from django.db import connection

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

# LC internal team rider IDs that bypass the joined-only filter
LC_INTERNAL_RIDER_IDS = {9002, 9006, 1297799}

# eventID that enables the search field
SEARCH_FIELD_EVENT_ID = "CARELONPASTLEAGUES"

# eventID that triggers fotolity submit tile disable check
FOTOLITY_DISABLE_EVENT_ID = "TPS02012021"
FOTOLITY_DISABLE_DEPT_ID  = "SPCFOTOLITY"

# eventID + location that restricts a department
LOCATION_RESTRICT_EVENT_ID = "CARELONMADD010223"
LOCATION_RESTRICT_DEPT_ID  = "CARELONWORDWEAVERS"
LOCATION_RESTRICT_VALUE    = "Gurugram"

# Go Social default image
GO_SOCIAL_IMAGE = (
    "https://cykul.in/app/lifeCykul/images/GoSocial/"
    "Share-on-Social-Media-Creative[Generic](1080x1080)-V2b.jpg"
)

# Columns selected from challenges150 (mirrors PHP SELECT list)
CHALLENGE_COLS = (
    "id", "challengeID", "rideName", "category", "categorytype",
    "activityCategory", "sportType", "tabsOrder", "tileOrder", "date",
    "assignChalleges", "status", "finished", "rideLogo", "rideBanner",
    "about", "challengeInfo", "inviteText", "rewards", "header",
    "tabHeader", "countdownTime", "feedbackURL", "eventType", "eventTypes",
    "totalAmount", "amountRised", "menuItems", "challengeInfoButtons",
    "challengeInfoButtonsTwo", "leaderboard", "promo", "filter",
    "popUp", "amount", "webURL", "enableExitLeague",
)
_C_COLS = ", ".join(f"c.{col}" for col in CHALLENGE_COLS)

# Columns selected from departments (mirrors PHP SELECT list)
DEPT_COLS = (
    "departmentID", "eventID", "name", "category", "webUrl",
    "activity",      # aliased as tabsOrder in PHP
    "imageUrl", "gameTypeCategory", "activityBased",
    "enabledTime", "disabledTime", "alertMessage", "title",
    "visibilityType", "dateFilter",
    "newImageUrl",   # aliased as goSocialIMG in PHP
    "successMessage",
)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _is_master_league(event_id: str) -> bool:
    """Check if eventID is a masterLeague challenge in challenges150."""
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT COUNT(*) FROM challenges150
                WHERE challengeID = %s AND status = 1
                  AND (category = 'masterLeague' OR category = 'masterleague')
                """,
                [event_id],
            )
            row = cursor.fetchone()
        return bool(row and int(row[0]) > 0)
    except Exception as exc:
        logger.error("_is_master_league error: %s", exc)
        return False


def _get_banner_info(event_id: str) -> dict:
    """
    Fetch rideBanner (CSV → list), rideName, enableExitLeague for the event.
    Mirrors PHP $myQueryBanners.
    """
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT rideBanner, rideName, enableExitLeague
                FROM challenges150
                WHERE challengeID = %s AND status = 1 AND finished = 0
                LIMIT 1
                """,
                [event_id],
            )
            row = cursor.fetchone()
        if row:
            ride_banner_raw = row[0] or ""
            banners = [b.strip() for b in ride_banner_raw.split(",") if b.strip()]
            return {
                "banners":         banners,
                "rideName":        row[1] or "",
                "enableExitLeague": row[2],
            }
    except Exception as exc:
        logger.error("_get_banner_info error: %s", exc)
    return {"banners": [], "rideName": "", "enableExitLeague": None}


def _get_rider_location(rider_id: int) -> str:
    """Fetch rider location from profile table."""
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT location FROM profile WHERE rider_id = %s AND status = 1 LIMIT 1",
                [rider_id],
            )
            row = cursor.fetchone()
        return (row[0] or "").strip() if row else ""
    except Exception as exc:
        logger.warning("_get_rider_location error: %s", exc)
        return ""


def _get_rider_whichapp(rider_id: int) -> str:
    """Fetch whichApp from registrations for the rider."""
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT whichApp FROM registrations WHERE rider_id = %s AND status = 1 LIMIT 1",
                [rider_id],
            )
            row = cursor.fetchone()
        return (row[0] or "").strip() if row else ""
    except Exception as exc:
        logger.warning("_get_rider_whichapp error: %s", exc)
        return ""


def _is_lc_team_rider(rider_id: int) -> bool:
    """Check if rider is in teamLifeCykul table."""
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT COUNT(*) FROM teamLifeCykul WHERE status = 1 AND riderID = %s",
                [rider_id],
            )
            row = cursor.fetchone()
        return bool(row and int(row[0]) > 0)
    except Exception as exc:
        logger.warning("_is_lc_team_rider error: %s", exc)
        return False


def _has_tile_access(event_id: str, dept_id: str, rider_id: int) -> bool:
    """Check tileAccess table for specific rider access."""
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT COUNT(*) FROM tileAccess
                WHERE eventID = %s AND departmentID = %s AND status = 1 AND riderID = %s
                """,
                [event_id, dept_id, rider_id],
            )
            row = cursor.fetchone()
        return bool(row and int(row[0]) > 0)
    except Exception as exc:
        logger.warning("_has_tile_access error: %s", exc)
        return False


def _get_fotolity_disable_riders() -> set:
    """
    Fetch rider IDs that have fotolity submit tile disabled for TPS02012021.
    Mirrors PHP tileAccess query for SPCFOTOLITY.
    """
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT riderID FROM tileAccess WHERE eventID = %s AND departmentID = %s AND status = 1",
                [FOTOLITY_DISABLE_EVENT_ID, FOTOLITY_DISABLE_DEPT_ID],
            )
            rows = cursor.fetchall()
        return {int(row[0]) for row in rows}
    except Exception as exc:
        logger.warning("_get_fotolity_disable_riders error: %s", exc)
        return set()


def _get_popup(event_id: str) -> dict:
    """
    Fetch popup event for the given eventID.
    Mirrors PHP $getpopup query.
    """
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT id AS popupID, challengeID, screenCategory, category,
                       popupImage, popupText, challengeName, webUrl, status AS popup
                FROM popupEvents
                WHERE status = 1 AND challengeID = %s
                ORDER BY id DESC
                LIMIT 1
                """,
                [event_id],
            )
            columns = [col[0] for col in cursor.description]
            row     = cursor.fetchone()
        if row:
            return dict(zip(columns, row))
    except Exception as exc:
        logger.warning("_get_popup error: %s", exc)
    return {}


# ---------------------------------------------------------------------------
# Flow 1: masterLeague — fetch sub-challenges
# ---------------------------------------------------------------------------

def get_master_league_challenges(
    event_id: str, rider_id: int, whichapp: str
) -> list:
    """
    Fetches sub-challenges for a masterLeague event.
    Three query variants:
      a) LC internal team IDs → all sub-challenges (no join filter)
      b) campuslife → opentoall OR joined by rider
      c) others → only joined by rider
    """
    try:
        with connection.cursor() as cursor:
            if rider_id in LC_INTERNAL_RIDER_IDS:
                # All sub-challenges regardless of join status
                cursor.execute(
                    f"""
                    SELECT {_C_COLS}
                    FROM challenges150 AS c
                    LEFT JOIN mychallenges AS m ON m.challengeID = c.challengeID
                    WHERE c.masterLeague = %s
                      AND c.status = 1
                      AND c.finished = 0
                      AND c.subTile = 0
                    GROUP BY c.challengeID
                    ORDER BY c.tileOrder DESC
                    """,
                    [event_id],
                )
            elif whichapp == "campuslife":
                # opentoall OR joined by rider
                cursor.execute(
                    f"""
                    SELECT {_C_COLS}
                    FROM challenges150 AS c
                    WHERE c.masterLeague = %s
                      AND (
                          c.categorytype = 'opentoall'
                          OR c.challengeID IN (
                              SELECT challengeID FROM mychallenges
                              WHERE rider_id = %s AND status = 1
                          )
                      )
                      AND c.status = 1
                      AND c.finished = 0
                    GROUP BY c.challengeID
                    ORDER BY c.tileOrder DESC
                    """,
                    [event_id, rider_id],
                )
            else:
                # Only joined by rider
                cursor.execute(
                    f"""
                    SELECT {_C_COLS}
                    FROM challenges150 AS c
                    LEFT JOIN mychallenges AS m ON m.challengeID = c.challengeID
                    WHERE c.masterLeague = %s
                      AND c.status = 1
                      AND m.status = 1
                      AND m.rider_id = %s
                      AND c.finished = 0
                    GROUP BY m.challengeID
                    ORDER BY c.tileOrder DESC
                    """,
                    [event_id, rider_id],
                )

            rows = cursor.fetchall()

        result = []
        for row in rows:
            item = dict(zip(CHALLENGE_COLS, row))
            item["Joined"] = "Yes"
            result.append(item)
        return result

    except Exception as exc:
        logger.error("get_master_league_challenges error: %s", exc)
        return []


# ---------------------------------------------------------------------------
# Flow 2: subDepartment — fetch department tiles
# ---------------------------------------------------------------------------

def get_sub_department_tiles(event_id: str, rider_id: int) -> tuple:
    """
    Fetches department tiles for a regular event.
    Applies:
      - fotolity submit tile disable (TPS02012021)
      - location filter (CARELONMADD010223)
      - visibilityType access control (teamLifeCykul + tileAccess)

    Returns (tiles: list, response: str)
    """
    # Fotolity disable check
    fotolity_submit_tile_disable = False
    if event_id == FOTOLITY_DISABLE_EVENT_ID:
        disabled_riders = _get_fotolity_disable_riders()
        if rider_id in disabled_riders:
            fotolity_submit_tile_disable = True

    # Location-based department restriction
    sub_sql_condition = ""
    if event_id == LOCATION_RESTRICT_EVENT_ID:
        location = _get_rider_location(rider_id)
        if location != LOCATION_RESTRICT_VALUE:
            sub_sql_condition = f"AND departmentID != '{LOCATION_RESTRICT_DEPT_ID}'"

    try:
        with connection.cursor() as cursor:
            cursor.execute(
                f"""
                SELECT departmentID, eventID, name, category, webUrl,
                       activity AS tabsOrder, imageUrl, gameTypeCategory,
                       activityBased, enabledTime, disabledTime, alertMessage,
                       title, visibilityType, dateFilter,
                       newImageUrl AS goSocialIMG, successMessage
                FROM departments
                WHERE eventID = %s AND status = 1
                  {sub_sql_condition}
                ORDER BY listOrder ASC
                """,
                [event_id],
            )
            columns = [col[0] for col in cursor.description]
            rows    = cursor.fetchall()
    except Exception as exc:
        logger.error("get_sub_department_tiles query error: %s", exc)
        return [], "false"

    if not rows:
        return [], "false"

    tiles = []
    for row in rows:
        dept = dict(zip(columns, row))

        # Enrich with static fields
        dept["leaderbspecify"]    = ""
        dept["goSocialDefaultImage"] = GO_SOCIAL_IMAGE

        # Special leaderbspecify overrides
        if dept.get("eventID") == "RBL21092020" and dept.get("category") == "leaderboardindividual":
            dept["leaderbspecify"] = "league"
        elif dept.get("eventID") == "CYI15062020":
            dept["leaderbspecify"] = "league"

        visibility = dept.get("visibilityType")

        if visibility == 1:
            # Restricted: check teamLifeCykul first, then tileAccess
            if _is_lc_team_rider(rider_id):
                tiles.append(dept)
            elif _has_tile_access(dept["eventID"], dept["departmentID"], rider_id):
                tiles.append(dept)
            # else: no access — skip tile

        elif fotolity_submit_tile_disable and dept.get("category") == "fotolity":
            # Fotolity submit disabled for this rider — skip
            pass

        else:
            tiles.append(dept)

    return tiles, "true"


# ---------------------------------------------------------------------------
# Main service entry point
# ---------------------------------------------------------------------------

def get_sub_departments(
    event_id: str,
    rider_id: int,
    master_league_flag: int,
    whichapp: str,
) -> dict:
    """
    Main orchestrator — mirrors the full PHP response construction.

    Returns the complete response dict.
    """
    response = {
        "displaySearchField": 1 if event_id == SEARCH_FIELD_EVENT_ID else 0,
    }

    # Banner info
    banner_info = _get_banner_info(event_id)
    response.update(banner_info)

    # Determine flow
    is_master = _is_master_league(event_id) or master_league_flag == 1

    if is_master:
        # Flow 1: masterLeague sub-challenges
        challenges = get_master_league_challenges(event_id, rider_id, whichapp)
        response["resultStatus"] = challenges

    else:
        # Flow 2: department tiles
        tiles, dept_response = get_sub_department_tiles(event_id, rider_id)
        response["response"] = dept_response
        if dept_response == "true":
            response["resultStatus"] = tiles
        else:
            response["resultStatus"] = "no departments found"

    # Popup
    popup = _get_popup(event_id)
    response["upcoming"] = popup if popup else ""

    # App rating (only for TESTCASES)
    response["apprating"] = 1 if event_id == "TESTCASES" else 0

    # Exit league dialogue message — fetch whichapp from DB for accuracy
    db_whichapp = _get_rider_whichapp(rider_id) or whichapp
    if db_whichapp == "youthforseva":
        response["exitLeagueDialogueMessage"] = (
            "If you exit the meet-up, your RSVP will be reset and can access this meetup "
            "only AFTER you rejoin. Are you sure you want to exit from this meet up?"
        )
    else:
        response["exitLeagueDialogueMessage"] = (
            "Are you sure you want to exit this league? If you do, you will not be able "
            "to access this league until you rejoin"
        )

    return response
