"""
accounts/update_profile_service.py

Business logic for updateProfile API.
Mirrors app/lifeCykul/webservice/updateProfile.php

Flow:
  1. Check joined leagues for conditional field restrictions
  2. Normalize location (Bengaluru Bagmane/Manyata)
  3. UPDATE profile table
  4. UPDATE registrations table
  5. UPDATE swagraamRegistrations if present
"""

import logging
from datetime import datetime

from django.db import connection

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

# Leagues that block emailID updates
CANT_UPDATE_EMAIL_LEAGUES = {"DELOITTEMASTER"}

# Leagues that block city/otherCity updates
CANT_UPDATE_CITY_LEAGUES = {
    "TTECRN30102020", "TTECWK30102020", "TTECCY30102020",
}

# Leagues that block privacy (accessType) updates
CANT_UPDATE_PRIVACY_LEAGUES = {
    "MAHIWELL101C", "RBL16092021", "RBLRTRCMLP11021", "RBLRTRCMI11021",
    "RBLRTRCMG11021", "RBLRTRCMC11021", "RBLRTRCBQC11021", "RBLRTRCGW11021",
    "RBLRTRAQUA11021", "RBLRTRCMCA11021", "CYIUPSTEP21", "CYIUPSTEP21HYD",
    "CYIUPSTEP21PUNE", "CYIUPSTEP21MUMB", "CYIUPSTEP21VIZAG", "CYIUPSTEP21KAKI",
    "CYIUPSTEP21WARGL", "EXPERIANSTEPATHON", "EXPERIANSTEPATHONBOMBAY",
    "XPAAS92240203112014", "XPAAS82240203111527", "XPAAS76240203111434",
    "XPAAS78240203111314",
}

# Location aliases that split into city + building
LOCATION_BUILDING_MAP = {
    "bengaluru bagmane": ("Bengaluru", "Bagmane"),
    "bengaluru manyata": ("Bengaluru", "Manyata"),
}


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _sanitize(value):
    """Mirrors PHP test_input()."""
    if not isinstance(value, str):
        value = str(value) if value is not None else ""
    return value.strip().replace("<", "").replace(">", "")


def _title_case(value):
    """Mirrors PHP ucwords()."""
    return value.title()


def _parse_date(value):
    """Parse date to Y-m-d format."""
    if not value:
        return None
    try:
        dt = datetime.strptime(str(value), "%Y-%m-%d")
        return dt.strftime("%Y-%m-%d")
    except ValueError:
        try:
            from dateutil import parser as dp
            return dp.parse(str(value)).strftime("%Y-%m-%d")
        except Exception:
            return str(value)


def _check_joined_leagues(rider_id, league_set):
    """
    Mirrors PHP checkJoinedLeagues() — check if rider has joined any league in the set.
    Returns count > 0 if joined.
    """
    if not league_set:
        return 0
    try:
        placeholders = ",".join(["%s"] * len(league_set))
        with connection.cursor() as cursor:
            cursor.execute(
                f"SELECT COUNT(id) FROM mychallenges "
                f"WHERE challengeID IN ({placeholders}) AND rider_id = %s AND status = 1",
                list(league_set) + [rider_id],
            )
            row = cursor.fetchone()
        return int(row[0]) if row else 0
    except Exception as exc:
        logger.warning("_check_joined_leagues error: %s", exc)
        return 0


def _is_swagraam_registered(rider_id):
    """Check if rider is present in swagraamRegistrations."""
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT COUNT(*) FROM swagraamRegistrations WHERE rider_id = %s AND status = 1",
                [rider_id],
            )
            row = cursor.fetchone()
        return bool(row and int(row[0]) > 0)
    except Exception as exc:
        logger.warning("_is_swagraam_registered error: %s", exc)
        return False


# ---------------------------------------------------------------------------
# Main service entry point
# ---------------------------------------------------------------------------

def update_profile(data):
    """
    Main orchestrator for updateProfile.
    Returns response dict: {resultStatus, reportStatus}
    """
    # --- Parse inputs ---
    try:
        rider_id = int(data.get("rider_id") or 0)
    except (ValueError, TypeError):
        rider_id = 0

    if not rider_id:
        return {"resultStatus": "false", "reportStatus": "rider_id is required"}

    first_name    = _title_case(_sanitize(data.get("firstName", "") or ""))
    last_name     = _title_case(_sanitize(data.get("lastName", "") or ""))
    display_name  = _title_case(_sanitize(data.get("displayName", "") or ""))
    organization  = _sanitize(data.get("organization", "") or "")
    mobile_number = _sanitize(data.get("mobileNumber", "") or "")
    weight        = _sanitize(data.get("weight", "") or "")
    height        = _sanitize(data.get("height", "") or "")
    gender        = _sanitize(data.get("gender", "") or "")
    dob           = _parse_date(data.get("dob", ""))
    email_id      = _sanitize(data.get("email", "") or "")
    country       = _sanitize(data.get("country", "") or "")
    state         = _sanitize(data.get("state", "") or "")
    district      = _sanitize(data.get("district", "") or "")
    taluk         = _sanitize(data.get("taluk", "") or "")
    city          = _sanitize(data.get("city", "") or "")
    city1         = city
    pincode       = _sanitize(data.get("pincode", "") or "")
    operation     = _sanitize(data.get("operation", "") or "")
    privacy       = _sanitize(data.get("privacy", "") or "")
    building      = _sanitize(data.get("building", "") or "")
    community     = _sanitize(data.get("community", "") or "")
    level_hide    = _sanitize(data.get("levelHide", "") or "")
    address       = _sanitize(data.get("address", "") or "")
    other_city    = _sanitize(data.get("otherCity", "") or "")
    lichess_id    = (data.get("lichessID", "") or "").lower().strip()
    location      = _sanitize(data.get("location", "") or "")

    # Guard: firstName required
    if not first_name:
        return {"resultStatus": "false", "reportStatus": "firstName is required"}

    # --- Location normalization ---
    location_key = location.lower()
    if location_key in LOCATION_BUILDING_MAP:
        city, building = LOCATION_BUILDING_MAP[location_key]
        location = city
    else:
        building = ""

    # --- Conditional field restrictions ---
    profile_sub_query = ""

    # emailID restriction
    email_blocked = _check_joined_leagues(rider_id, CANT_UPDATE_EMAIL_LEAGUES)
    if not email_blocked:
        profile_sub_query += f", emailID = '{email_id}'"

    # city/otherCity restriction
    city_blocked = _check_joined_leagues(rider_id, CANT_UPDATE_CITY_LEAGUES)
    if not city_blocked:
        profile_sub_query += f", city = '{city}', otherCity = '{other_city}'"

    # privacy (accessType) restriction
    privacy_blocked = _check_joined_leagues(rider_id, CANT_UPDATE_PRIVACY_LEAGUES)
    if not privacy_blocked:
        profile_sub_query += f", accessType = '{privacy}'"

    # --- UPDATE profile ---
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                f"""
                UPDATE profile SET
                    gender = %s, dob = %s, weight = %s, height = %s,
                    country = %s, state = %s, district = %s, taluk = %s,
                    pincode = %s, address = %s, building = %s, community = %s,
                    levelHide = %s, lichessID = %s, location = %s
                    {profile_sub_query}
                WHERE rider_id = %s
                """,
                [
                    gender, dob, weight, height,
                    country, state, district, taluk,
                    pincode, address, building, community,
                    level_hide, lichess_id, location,
                    rider_id,
                ],
            )
    except Exception as exc:
        logger.error("UPDATE profile error: %s", exc)
        return {"resultStatus": "false", "reportStatus": "Data Update Issue"}

    # --- UPDATE registrations ---
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                UPDATE registrations SET
                    firstName = %s, lastName = %s, organization = %s,
                    displayName = %s, emailID = %s
                WHERE rider_id = %s AND rider_id != '' AND status = 1
                """,
                [first_name, last_name, organization, display_name, email_id, rider_id],
            )
            affected = cursor.rowcount
    except Exception as exc:
        logger.error("UPDATE registrations error: %s", exc)
        return {"resultStatus": "false", "reportStatus": "Data Update Issue"}

    # --- UPDATE swagraamRegistrations if present ---
    if _is_swagraam_registered(rider_id):
        try:
            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    UPDATE swagraamRegistrations SET
                        state = %s, district = %s, taluk = %s, city = %s,
                        otherCity = %s, pincode = %s, address = %s
                    WHERE rider_id = %s AND status = 1
                    """,
                    [state, district, taluk, city1, other_city, pincode, address, rider_id],
                )
        except Exception as exc:
            logger.warning("UPDATE swagraamRegistrations error: %s", exc)

    if affected > 0:
        return {"resultStatus": "true", "reportStatus": "Data Updated succesfully"}
    else:
        return {"resultStatus": "false", "reportStatus": "Data Update Issue"}
