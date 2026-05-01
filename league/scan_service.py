"""
league/scan_service.py

Business logic for the scanActivities API.
Mirrors app/lifeCykul/webservice/scanning/scanActivities.php

Flow:
  1. Sub-app routing (campuslife / youthforseva / carelon special events)
  2. User existence check
  3. QR code validation via adminScanActivities
  4. Special event pre-checks (CARELONLIBRARYPHYSICAL, CARELONTAMBOLAWINNERS,
     CARELONLIBRARYREADERSMEET5)
  5. Core scan: count existing activities vs itemCount → insert or return already-scanned
"""

import logging
from datetime import datetime

from django.db import connection
from django.utils import timezone

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

# Sub-app / event IDs that have dedicated scan flows (mirrors PHP include+exit)
# These return a routing_required flag so the view can respond accordingly.
DEDICATED_SCAN_EVENTS = {
    # campuslife daily attendance
    "CAMPUSLIFEDAILYATTENDANCE",
}

# eventID prefixes that route to belong scan
BELONG_SCAN_PREFIX = "CARELONBELONGTREASUREHUNT"
BELONG_SCAN_EXACT  = "CARELONINNOVERSE"

# Special event categories / IDs
ONE_MINUTE_GAMES_SPORT_TYPES = {"ONEMINUTEGAMES", "CARELONCNFOMG2025"}
ONE_MINUTE_GAMES_EVENT_IDS   = {"ONEMINUTEGAMES1024_test", "ONEMINUTEGAMES1125", "ONEMINUTEGAMES1024"}

TOWN_HALL_EVENT_IDS = {
    "CARELONTOWNHALL23", "CARELONTSHIRTPAINTING", "CARELONTOWNHALLCNF",
    "CARELONONEPINCOLLECT", "CARETOWNHALLCEDCIT", "MUSICALCHAIRS2023",
    "CARELON79230817024622", "CARELONADJUDIATIONTH", "CARETOWNHALLCEDCITQ3",
    "CAREYEARENDCELEBRATIONS", "TREEPLANTATIONOCT2023", "LIMITLESSSAFARI24",
    "CARETOWNHALLHBDCSBD", "CARETOWNHALLEBCNSITLOS2", "CARELONMADDMASTERCHEF",
    "CARELONLIBRARYREADERSMEET4", "VOLUNTEERINGDAANUTSAV24",
    "CARELONLAKECLEANING24", "GRATTITUDEYEAREND2024",
}

FAMILY_EVENT_IDS = {
    "CARELONKINFOLKJOB", "CARELONFAMJAM2023NOV", "CARELONFAMJAM2024JAN",
    "CARELONFAMJAM2024MARG", "CARELONFAMJAM2024MAY", "WELLBEINGHEALTHCAMP24",
    "EYESCREENINGCAMP24", "CARELONFAMJAM2025APRIL", "CARELONFAMJAM2025MAY",
}

SPORTS_EVENT_IDS = {"SPORTSCLUBBADMINTON24", "SPORTSCLUBCRICKETTRIALS3"}

# CARELONLIBRARYPHYSICAL QR code → location/building map
LIBRARY_QR_LOCATION_MAP = {
    "1416781": ("Bengaluru", "Bagmane"),
    "5251401": ("Bengaluru", "Manyata"),
    "3326003": ("Gurugram", ""),
    "4536522": ("Hyderabad", ""),
}

# Department ID for physical library checkin
PHYSICAL_LIBRARY_CHECKIN_DEPT = "PHYSICALLIBRARYCHECKIN"

# Food scan department
FOOD_SCAN_DEPT = "CISUBFOOD20260117142748"


# ---------------------------------------------------------------------------
# DB Helpers
# ---------------------------------------------------------------------------

def _fetch_name(rider_id: int) -> str:
    """Mirrors PHP fetchname() — returns 'firstName lastName'."""
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT firstName, lastName FROM registrations WHERE rider_id = %s AND status = 1 LIMIT 1",
                [rider_id],
            )
            row = cursor.fetchone()
        if row:
            return f"{row[0] or ''} {row[1] or ''}".strip()
    except Exception as exc:
        logger.warning("_fetch_name error: %s", exc)
    return ""


def _fetch_email(rider_id: int) -> str:
    """Mirrors PHP fetchemail()."""
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT emailID FROM registrations WHERE rider_id = %s AND status = 1 LIMIT 1",
                [rider_id],
            )
            row = cursor.fetchone()
        return (row[0] or "").strip() if row else ""
    except Exception as exc:
        logger.warning("_fetch_email error: %s", exc)
    return ""


def _user_exists(rider_id: int) -> tuple:
    """
    Check if rider exists in registrations.
    Returns (exists: bool, name: str)
    """
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT firstName, lastName FROM registrations WHERE rider_id = %s AND status = 1 LIMIT 1",
                [rider_id],
            )
            row = cursor.fetchone()
        if row:
            name = f"{row[0] or ''} {row[1] or ''}".strip()
            return True, name
    except Exception as exc:
        logger.error("_user_exists error: %s", exc)
    return False, ""


def _get_scan_activity_config(event_id: str, qr_code: str) -> dict:
    """
    Fetch successMessage, failureMessage, itemCount, rsvp from adminScanActivities.
    Mirrors PHP $fetchMessages query.
    """
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT successMessage, failureMessage, itemCount, rsvp
                FROM adminScanActivities
                WHERE eventID = %s AND status = 1 AND qrCode = %s
                LIMIT 1
                """,
                [event_id, qr_code],
            )
            row = cursor.fetchone()
        if row:
            return {
                "successMessage": row[0] or "",
                "failureMessage": row[1] or "",
                "itemCount":      int(row[2] or 1),
                "rsvp":           row[3],
            }
    except Exception as exc:
        logger.error("_get_scan_activity_config error: %s", exc)
    return {}


def _get_event_sport_type(event_id: str, whichapp: str) -> str:
    """Fetch sportType from challenges150 for special event routing."""
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT sportType FROM challenges150 WHERE challengeID = %s AND status = 1 AND whichapp = %s LIMIT 1",
                [event_id, whichapp],
            )
            row = cursor.fetchone()
        return (row[0] or "").strip() if row else ""
    except Exception as exc:
        logger.warning("_get_event_sport_type error: %s", exc)
    return ""


def _get_activity_count(event_id: str, qr_code: str, rider_id: int) -> int:
    """Count existing scan activities for this rider+event+qr."""
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT COUNT(id) FROM activities
                WHERE eventID = %s AND qrCode = %s AND status = 1 AND bibNumber = %s
                """,
                [event_id, qr_code, str(rider_id)],
            )
            row = cursor.fetchone()
        return int(row[0]) if row else 0
    except Exception as exc:
        logger.error("_get_activity_count error: %s", exc)
        return 0


def _get_last_scan_time(event_id: str, qr_code: str, rider_id: int) -> str:
    """Fetch the created_date of the last scan for this rider+event+qr."""
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT created_date FROM activities
                WHERE eventID = %s AND qrCode = %s AND status = 1 AND bibNumber = %s
                ORDER BY id DESC LIMIT 1
                """,
                [event_id, qr_code, str(rider_id)],
            )
            row = cursor.fetchone()
        if row and row[0]:
            dt = row[0]
            if isinstance(dt, str):
                dt = datetime.strptime(dt, "%Y-%m-%d %H:%M:%S")
            return dt.strftime("%d %b %H:%M:%S")
    except Exception as exc:
        logger.warning("_get_last_scan_time error: %s", exc)
    return ""


def _insert_activity(event_id: str, rider_id: int, department_id: str, qr_code: str) -> bool:
    """Insert a new scan activity record."""
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                INSERT INTO activities (eventID, bibNumber, departmentID, created_date, status, qrCode)
                VALUES (%s, %s, %s, %s, 1, %s)
                """,
                [event_id, str(rider_id), department_id, timezone.now(), qr_code],
            )
        return True
    except Exception as exc:
        logger.error("_insert_activity error: %s", exc)
        return False


# ---------------------------------------------------------------------------
# Special pre-checks
# ---------------------------------------------------------------------------

def _check_event_registration(rider_id: int, event_id: str) -> bool:
    """
    Check if rider is enrolled in eventRegistration for the given event.
    Used for CARELONLIBRARYREADERSMEET5.
    """
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT COUNT(id) FROM eventRegistration WHERE rider_id = %s AND challengeID = %s AND status = 1",
                [rider_id, event_id],
            )
            row = cursor.fetchone()
        return bool(row and int(row[0]) > 0)
    except Exception as exc:
        logger.warning("_check_event_registration error: %s", exc)
        return False


def _check_tambola_winner(rider_id: int) -> bool:
    """
    Check if rider has won a tambola game (CARELONTAMBOLAWINNERS).
    Mirrors PHP tambola winner check.
    """
    try:
        with connection.cursor() as cursor:
            # Fetch CNFT tambola league IDs
            cursor.execute(
                """
                SELECT leagueID FROM leagueConfiguration
                WHERE option2 = 'CNFT' AND activityMode = 'Tambola'
                  AND DATE(gameTime) > '2024-01-01'
                """
            )
            rows = cursor.fetchall()
            league_ids = [row[0] for row in rows if row[0]]

        if not league_ids:
            return False

        placeholders = ",".join(["%s"] * len(league_ids))
        with connection.cursor() as cursor:
            cursor.execute(
                f"""
                SELECT COUNT(tw.id) FROM tambolaWinners AS tw
                LEFT JOIN tambolaGames AS tg ON tg.gameID = tw.gameID
                LEFT JOIN registrations AS r ON r.rider_id = tw.riderID
                WHERE tg.challengeID IN ({placeholders})
                  AND tw.status = 1 AND tw.riderID = %s
                """,
                league_ids + [rider_id],
            )
            row = cursor.fetchone()
        return bool(row and int(row[0]) > 0)
    except Exception as exc:
        logger.warning("_check_tambola_winner error: %s", exc)
        return False


def _handle_physical_library_checkin(
    event_id: str, rider_id: int, department_id: str, qr_code: str, current_date: str
) -> None:
    """
    CARELONLIBRARYPHYSICAL + PHYSICALLIBRARYCHECKIN dept:
    - Fetch checkin QR codes from adminScanActivities
    - If first-time checkin → insert eventRegistration with location/building
    Mirrors PHP physical library checkin block.
    """
    try:
        with connection.cursor() as cursor:
            # Fetch checkin QR codes
            cursor.execute(
                "SELECT qrCode FROM adminScanActivities WHERE eventID = %s AND checkin = 1",
                [event_id],
            )
            rows = cursor.fetchall()
        checkin_qr_codes = [row[0] for row in rows if row[0]]

        if not checkin_qr_codes:
            return

        # Check if first-time checkin
        placeholders = ",".join(["%s"] * len(checkin_qr_codes))
        with connection.cursor() as cursor:
            cursor.execute(
                f"""
                SELECT COUNT(departmentID) FROM activities
                WHERE eventID = %s AND bibNumber = %s AND status = 1
                  AND qrCode IN ({placeholders})
                """,
                [event_id, str(rider_id)] + checkin_qr_codes,
            )
            row = cursor.fetchone()
        checkin_count = int(row[0]) if row else 0

        if checkin_count == 0 and qr_code in checkin_qr_codes:
            # Determine location/building from QR code
            location, building = LIBRARY_QR_LOCATION_MAP.get(qr_code, ("", ""))

            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    INSERT INTO eventRegistration
                        (rider_id, challengeID, departmentID, rsvp, status, paymentDate, option1, option2)
                    VALUES (%s, %s, %s, 1, 1, %s, %s, %s)
                    """,
                    [rider_id, event_id, department_id, current_date, building, location],
                )
    except Exception as exc:
        logger.error("_handle_physical_library_checkin error: %s", exc)


# ---------------------------------------------------------------------------
# Routing helpers
# ---------------------------------------------------------------------------

def _get_routing_info(event_id: str, department_id: str, whichapp: str) -> dict:
    """
    Determines if this request should be routed to a dedicated sub-handler.
    Returns dict with 'route' key:
      - None: proceed with standard flow
      - str:  name of the dedicated handler (for the view to respond with 501)
    """
    # youthforseva → dedicated
    if whichapp == "youthforseva":
        return {"route": "yfsScanActivities"}

    # campuslife routing
    if whichapp == "campuslife":
        if event_id == "CAMPUSLIFEDAILYATTENDANCE":
            return {"route": "stationSAttendance"}
        if department_id == FOOD_SCAN_DEPT:
            return {"route": "foodScanActivities"}
        return {"route": "campusLifeScanActivities"}

    # CARELONBELONGTREASUREHUNT* or CARELONINNOVERSE
    if event_id.startswith(BELONG_SCAN_PREFIX) or event_id == BELONG_SCAN_EXACT:
        return {"route": "belongScanActivities"}

    return {"route": None}


# ---------------------------------------------------------------------------
# Main service entry point
# ---------------------------------------------------------------------------

def handle_scan_activity(
    event_id: str,
    department_id: str,
    rider_id: int,
    qr_code: str,
    whichapp: str,
) -> dict:
    """
    Main orchestrator for scanActivities.
    Returns response dict: { response, resultStatus, time?, activity? }
    """
    current_date = timezone.now()
    current_date_str = current_date.strftime("%Y-%m-%d %H:%M:%S")
    today_display    = current_date.strftime("%d %b %H:%M:%S")

    # --- Step 1: Sub-app routing check ---
    routing = _get_routing_info(event_id, department_id, whichapp)
    if routing["route"]:
        # These dedicated flows are not yet implemented — return informative response
        return {
            "response":     "false",
            "resultStatus": f"Dedicated handler '{routing['route']}' is not yet implemented in this API.",
        }

    # --- Step 2: User existence check ---
    user_exists, name = _user_exists(rider_id)
    if not user_exists:
        return {
            "response":     "false",
            "resultStatus": "Sorry! This user does not exist.",
        }

    # --- Step 3: CARELONLIBRARYPHYSICAL special flow ---
    if event_id == "CARELONLIBRARYPHYSICAL":
        if department_id != PHYSICAL_LIBRARY_CHECKIN_DEPT:
            # physicalLibrary.php flow — not yet implemented
            return {
                "response":     "false",
                "resultStatus": "Physical library non-checkin flow is not yet implemented.",
            }
        # Handle first-time checkin registration
        _handle_physical_library_checkin(
            event_id, rider_id, department_id, qr_code, current_date_str
        )

    # --- Step 4: QR code validation ---
    config = _get_scan_activity_config(event_id, qr_code)
    if not config or (not config.get("successMessage") and not config.get("failureMessage")):
        return {
            "response":     "false",
            "resultStatus": "Sorry! This is a invalid QR code. Please scan the related activity QR code....",
        }

    success_message = config["successMessage"]
    failure_message = config["failureMessage"]
    item_count      = config["itemCount"]

    # --- Step 5: Special event routing by sportType / eventID ---
    sport_type = _get_event_sport_type(event_id, whichapp)

    if event_id in ONE_MINUTE_GAMES_EVENT_IDS or sport_type in ONE_MINUTE_GAMES_SPORT_TYPES:
        return {
            "response":     "false",
            "resultStatus": "One Minute Games scan flow is not yet implemented.",
        }

    if event_id == "CARELONCNFFUN":
        return {
            "response":     "false",
            "resultStatus": "Fun Fest scan flow is not yet implemented.",
        }

    if event_id in SPORTS_EVENT_IDS:
        return {
            "response":     "false",
            "resultStatus": "Sports scan flow is not yet implemented.",
        }

    if event_id in TOWN_HALL_EVENT_IDS:
        return {
            "response":     "false",
            "resultStatus": "Town Hall scan flow is not yet implemented.",
        }

    if event_id in FAMILY_EVENT_IDS:
        return {
            "response":     "false",
            "resultStatus": "Family Event scan flow is not yet implemented.",
        }

    if event_id == "CARELONVOLUNTEERACTIVITY":
        return {
            "response":     "false",
            "resultStatus": "Carelon volunteer scan flow is not yet implemented.",
        }

    # --- Step 6: CARELONTAMBOLAWINNERS pre-check ---
    if event_id == "CARELONTAMBOLAWINNERS":
        if not _check_tambola_winner(rider_id):
            return {
                "response":     "false",
                "resultStatus": "Sorry! You have to win a tambola game to collect this goody",
            }

    # --- Step 7: CARELONLIBRARYREADERSMEET5 enrollment check ---
    if event_id == "CARELONLIBRARYREADERSMEET5":
        if not _check_event_registration(rider_id, event_id):
            return {
                "response":     "false",
                "resultStatus": "Please enroll first to the event to use the service.",
            }

    # --- Step 8: Core scan logic ---
    current_count = _get_activity_count(event_id, qr_code, rider_id)

    if current_count < item_count:
        # Under limit — insert new activity
        inserted = _insert_activity(event_id, rider_id, department_id, qr_code)
        if inserted:
            return {
                "response":     "true",
                "time":         current_date_str,
                "activity":     success_message,
                "resultStatus": f"Hello {name}, {success_message} on {today_display}",
            }
        else:
            return {
                "response":     "false",
                "resultStatus": "Something went wrong, try again.",
            }
    else:
        # Already scanned — return last scan time
        last_time = _get_last_scan_time(event_id, qr_code, rider_id)
        if last_time:
            return {
                "response":     "false",
                "time":         last_time,
                "activity":     failure_message,
                "resultStatus": f"Hello {name}, {failure_message} on {last_time}",
            }
        else:
            return {
                "response":     "false",
                "resultStatus": "Sorry! This is a invalid QR code",
            }
