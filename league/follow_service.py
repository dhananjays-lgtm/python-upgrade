"""
league/follow_service.py

Business logic for the followRequestTile API.
Mirrors app/lifeCykul/webservice/Vfinal/followRequestTile.php

Flow:
  1. Fetch follower's existing following list + block list from `follows`
  2. Fetch pending follow requests (status=2) from `followActivities`
  3. Fetch all members of the challenge from mychallenges JOIN registrations_crypto
  4. For each member: clean name fields, set following/requestsent/block/lcmember flags

Note on crypto:
  PHP uses decryptField() from crypto.php on registrations_crypto columns.
  In this Python implementation we read from registrations_crypto directly —
  if the DB stores encrypted values, plug in your decryption utility in
  _decrypt_field(). If the DB stores plain text, the no-op default is correct.
"""

import logging
import re

from django.db import connection

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Crypto stub
# ---------------------------------------------------------------------------

def _decrypt_field(value: str) -> str:
    """
    Mirrors PHP decryptField().
    Replace this with your actual AES decryption if registrations_crypto
    stores encrypted values. Returns value as-is if no encryption is needed.
    """
    return value or ""


def _clean_name(value: str) -> str:
    """
    Mirrors PHP preg_replace("/[^A-Za-z0-9\\-']/", "", ...).
    Strips everything except alphanumeric, hyphen, apostrophe.
    """
    return re.sub(r"[^A-Za-z0-9\-']", "", value)


# ---------------------------------------------------------------------------
# DB helpers
# ---------------------------------------------------------------------------

def _get_follow_lists(follower: str, whichapp: str) -> tuple:
    """
    Fetch the follower's existing following list and block list.
    Mirrors PHP: SELECT following, block FROM follows WHERE mobileNumber=? AND status=1 AND whichApp=?
    Returns (following_list: list[str], block_list: list[str])
    """
    following_list = []
    block_list     = []
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT following, block FROM follows
                WHERE mobileNumber = %s AND status = 1 AND whichApp = %s
                LIMIT 1
                """,
                [follower, whichapp],
            )
            row = cursor.fetchone()
        if row:
            following_raw = row[0] or ""
            block_raw     = row[1] or ""
            following_list = [f.strip() for f in following_raw.split(",") if f.strip()]
            block_list     = [b.strip() for b in block_raw.split(",") if b.strip()]
    except Exception as exc:
        logger.warning("_get_follow_lists error: %s", exc)
    return following_list, block_list


def _get_follow_requests_sent(follower: str, whichapp: str) -> list:
    """
    Fetch mobile numbers to which follower has sent a pending follow request (status=2).
    Mirrors PHP: SELECT following FROM followActivities WHERE follower=? AND status=2 AND whichApp=?
    Returns list of mobile numbers.
    """
    result = []
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT following FROM followActivities
                WHERE follower = %s AND status = 2 AND whichApp = %s
                """,
                [follower, whichapp],
            )
            rows = cursor.fetchall()
        result = [row[0] for row in rows if row[0]]
    except Exception as exc:
        logger.warning("_get_follow_requests_sent error: %s", exc)
    return result


def _get_challenge_members(challenge_id: str, whichapp: str) -> list:
    """
    Fetch all members of a challenge from mychallenges JOIN registrations_crypto.
    Mirrors PHP $fetchData query.
    Returns list of dicts with raw (possibly encrypted) field values.
    """
    members = []
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT DISTINCT b.mobileNumber, b.firstName, b.lastName, b.rider_id
                FROM mychallenges AS a
                JOIN registrations_crypto AS b ON a.rider_id = b.rider_id
                WHERE a.challengeID = %s
                  AND a.status = 1
                  AND b.status = 1
                  AND b.mobileNumber NOT IN ('', '1000000001')
                  AND b.whichApp = %s
                """,
                [challenge_id, whichapp],
            )
            rows = cursor.fetchall()
        for row in rows:
            members.append({
                "mobileNumber": row[0] or "",
                "firstName":    row[1] or "",
                "lastName":     row[2] or "",
                "rider_id":     row[3],
            })
    except Exception as exc:
        logger.error("_get_challenge_members error: %s", exc)
    return members


# ---------------------------------------------------------------------------
# Main service entry point
# ---------------------------------------------------------------------------

def get_follow_request_tile(
    follower: str,
    rider_id: int,
    challenge_id: str,
    whichapp: str,
) -> dict:
    """
    Main orchestrator for followRequestTile.
    Returns full response dict.
    """
    default_response = {
        "resultStatus": "false",
        "reportStatus": "Mobile Numbers has not found",
    }

    if len(follower) <= 5:
        return default_response

    # Step 1: Fetch following + block lists
    following_list, block_list = _get_follow_lists(follower, whichapp)

    # Step 2: Fetch pending follow requests sent by this follower
    follow_req_list = _get_follow_requests_sent(follower, whichapp)

    # Step 3: Fetch challenge members
    members = _get_challenge_members(challenge_id, whichapp)

    # Step 4: Build response list
    response = []
    for member in members:
        # Decrypt fields (no-op if plain text)
        mobile     = _decrypt_field(member["mobileNumber"])
        first_raw  = _decrypt_field(member["firstName"])
        last_raw   = _decrypt_field(member["lastName"])

        # Clean names — mirrors PHP preg_replace
        first_name = _clean_name(first_raw) if first_raw else ""
        last_name  = _clean_name(last_raw)  if last_raw  else ""

        result_data = {
            "firstName":    first_name,
            "lastName":     last_name,
            "rider_id":     member["rider_id"],
            "mobileNumber": mobile,
            "following":    "1" if mobile in following_list  else "0",
            "requestsent":  "1" if mobile in follow_req_list else "0",
            "block":        "1" if mobile in block_list      else "0",
            "lcmember":     "1",
        }
        response.append(result_data)

    return {
        "resultStatus": "true",
        "reportStatus": response,
    }


# ---------------------------------------------------------------------------
# searchPeopleV2 service
# ---------------------------------------------------------------------------

def _sanitize_name(value: str) -> str:
    """Mirrors PHP test_input() for firstName."""
    if not isinstance(value, str):
        value = str(value) if value is not None else ""
    return value.strip().replace("<", "").replace(">", "")


def _get_rider_id_from_mobile(mobile: str, whichapp: str) -> int:
    """Resolve rider_id from mobileNumber + whichApp."""
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT rider_id FROM registrations "
                "WHERE mobileNumber = %s AND status = 1 AND whichApp = %s LIMIT 1",
                [mobile, whichapp],
            )
            row = cursor.fetchone()
        return int(row[0]) if row else 0
    except Exception as exc:
        logger.warning("_get_rider_id_from_mobile error: %s", exc)
    return 0


def _fetch_people_youthforseva_campuslife(rider_id: int, whichapp: str) -> list:
    """
    Mirrors PHP youthforseva/campuslife query:
    Shared challenges (last 2 years, exclude CAMPUSLIFEOFFCAMPUS).
    """
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT DISTINCT b.mobileNumber, b.firstName, b.lastName, b.rider_id
                FROM mychallenges AS a
                JOIN registrations AS b ON a.rider_id = b.rider_id
                WHERE a.challengeID IN (
                    SELECT challengeID FROM mychallenges
                    WHERE rider_id = %s AND status = 1
                      AND challengeID != 'CAMPUSLIFEOFFCAMPUS'
                      AND joinDate > DATE_SUB(CURDATE(), INTERVAL 2 YEAR)
                )
                AND b.status = 1
                AND b.whichApp = %s
                """,
                [rider_id, whichapp],
            )
            rows = cursor.fetchall()
        return [{"mobileNumber": r[0], "firstName": r[1], "lastName": r[2], "rider_id": r[3]} for r in rows]
    except Exception as exc:
        logger.error("_fetch_people_youthforseva_campuslife error: %s", exc)
    return []


def _fetch_people_swagraam(rider_id: int, whichapp: str) -> list:
    """
    Mirrors PHP swagraam query:
    Shared challenges via SWG_tagged_posts join (posts from 2020+).
    """
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT DISTINCT b.mobileNumber, b.firstName, b.lastName, b.rider_id
                FROM SWG_tagged_posts AS c
                LEFT JOIN mychallenges AS a ON c.memberID = a.rider_id
                JOIN registrations AS b ON a.rider_id = b.rider_id
                WHERE a.challengeID IN (
                    SELECT challengeID FROM mychallenges
                    WHERE rider_id = %s AND status = 1
                      AND joinDate > DATE_SUB(CURDATE(), INTERVAL 2 YEAR)
                )
                AND b.status = 1
                AND YEAR(c.createdDate) >= 2020
                AND b.whichApp = %s
                """,
                [rider_id, whichapp],
            )
            rows = cursor.fetchall()
        return [{"mobileNumber": r[0], "firstName": r[1], "lastName": r[2], "rider_id": r[3]} for r in rows]
    except Exception as exc:
        logger.error("_fetch_people_swagraam error: %s", exc)
    return []


def _fetch_people_default(rider_id: int, whichapp: str) -> list:
    """
    Mirrors PHP default query:
    mychallenges self-join — people in shared leagues (last 1 year).
    """
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT DISTINCT b.mobileNumber, b.firstName, b.lastName, b.rider_id
                FROM mychallenges mc1
                JOIN mychallenges mc2
                  ON mc1.challengeID = mc2.challengeID
                  AND mc2.rider_id = %s
                  AND mc2.status = 1
                  AND mc2.joinDate > DATE_SUB(CURDATE(), INTERVAL 1 YEAR)
                JOIN registrations b
                  ON mc1.rider_id = b.rider_id
                  AND b.status = 1
                  AND b.whichApp = %s
                """,
                [rider_id, whichapp],
            )
            rows = cursor.fetchall()
        return [{"mobileNumber": r[0], "firstName": r[1], "lastName": r[2], "rider_id": r[3]} for r in rows]
    except Exception as exc:
        logger.error("_fetch_people_default error: %s", exc)
    return []


def search_people(
    mobile_numbers: str,
    follower: str,
    whichapp: str,
) -> dict:
    """
    Main orchestrator for searchPeopleV2.
    Returns full response dict.

    Note: following/requestsent/block flags are intentionally NOT returned —
    they are commented out in the original PHP.
    """
    default_response = {
        "resultStatus": "false",
        "reportStatus": "Mobile Numbers has not found",
    }

    if len(follower) <= 5:
        return default_response

    # Step 1: Resolve rider_id from follower mobile
    rider_id = _get_rider_id_from_mobile(follower, whichapp)
    if not rider_id:
        return default_response

    # Step 2: Fetch people based on whichapp
    if whichapp in ("youthforseva", "campuslife"):
        people = _fetch_people_youthforseva_campuslife(rider_id, whichapp)
    elif whichapp == "swagraam":
        people = _fetch_people_swagraam(rider_id, whichapp)
    else:
        people = _fetch_people_default(rider_id, whichapp)

    # Step 3: Build response — sanitize names (mirrors PHP test_input + preg_replace)
    response = []
    for person in people:
        response.append({
            "firstName":    _sanitize_name(person.get("firstName", "") or ""),
            "lastName":     _clean_name(person.get("lastName", "") or ""),
            "rider_id":     person.get("rider_id"),
            "mobileNumber": person.get("mobileNumber", ""),
        })

    return {
        "resultStatus": "true",
        "reportStatus": response,
    }


# ---------------------------------------------------------------------------
# fetchFollowRequestsNew service
# ---------------------------------------------------------------------------

# whichapp values that support this endpoint
FOLLOW_REQUESTS_SUPPORTED_APPS = {"campuslife2", "carelon2", "swagraam"}

# Status values that mean "unfollow/deleted" — excluded from results
FOLLOW_EXCLUDED_STATUSES = ("3", "7")

# Status values that are normalized to 4
FOLLOW_STATUS_NORMALIZE_TO_4 = {4, 5, 6}


def _get_follow_requests(following: int, whichapp: str) -> list:
    """
    Fetch all follow activity rows for the given `following` mobile number.
    Mirrors PHP $requestData query.
    Returns list of raw dicts.
    """
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT id, follower, status, updatedDate,
                       readStatus, deleteStatus, profileReadStatus
                FROM followActivities
                WHERE following = %s
                  AND whichApp = %s
                  AND status NOT IN ('3', '7')
                ORDER BY id DESC
                """,
                [str(following), whichapp],
            )
            columns = ["id", "follower", "status", "updatedDate",
                       "readStatus", "deleteStatus", "profileReadStatus"]
            rows = cursor.fetchall()
        return [dict(zip(columns, row)) for row in rows]
    except Exception as exc:
        logger.error("_get_follow_requests error: %s", exc)
        return []


def _get_profile_for_mobile(mobile: str, whichapp: str) -> dict:
    """
    Fetch firstName, lastName, profileUrl from registrations for a mobile number.
    Mirrors PHP $checkLcMember query.
    """
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT firstName, lastName, profileUrl FROM registrations "
                "WHERE mobileNumber = %s AND whichApp = %s AND status = 1 LIMIT 1",
                [mobile, whichapp],
            )
            row = cursor.fetchone()
        if row:
            return {
                "firstName":  row[0] or "",
                "lastName":   row[1] or "",
                "profileUrl": row[2] or "",
            }
    except Exception as exc:
        logger.warning("_get_profile_for_mobile error: %s", exc)
    return {"firstName": "", "lastName": "", "profileUrl": ""}


def fetch_follow_requests(following_raw: str, whichapp: str) -> dict:
    """
    Main orchestrator for fetchFollowRequestsNew.
    Returns full response dict.

    following_raw: raw string value of the `following` POST param (mobile number)
    whichapp:      app identifier
    """
    default_no_requests = {
        "resultStatus": "false",
        "reportStatus": "No requests found.",
    }

    # Cast to int then back to string (mirrors PHP (int)$following)
    try:
        following = int(str(following_raw).strip())
    except (ValueError, TypeError):
        following = 0

    if not following:
        return {
            "resultStatus": "false",
            "reportStatus": "Mobile Numbers has not found.",
        }

    # Only supported for specific whichapp values
    if whichapp not in FOLLOW_REQUESTS_SUPPORTED_APPS:
        return default_no_requests

    # Check if any follow activities exist
    rows = _get_follow_requests(following, whichapp)
    if not rows:
        return default_no_requests

    # Build enriched response array
    request_array = []
    for row in rows:
        follower_mobile = str(row.get("follower", "") or "")
        profile         = _get_profile_for_mobile(follower_mobile, whichapp)

        # Status normalization: 4/5/6 → 4 (mirrors PHP)
        raw_status = int(row.get("status") or 0)
        if raw_status in FOLLOW_STATUS_NORMALIZE_TO_4:
            raw_status = 4

        # Format date: mirrors PHP date("Y-m-d H:i A", strtotime($updatedDate))
        updated_date = row.get("updatedDate")
        if updated_date:
            try:
                if hasattr(updated_date, "strftime"):
                    date_str = updated_date.strftime("%Y-%m-%d %I:%M %p")
                else:
                    from datetime import datetime as _dt
                    date_str = _dt.strptime(str(updated_date), "%Y-%m-%d %H:%M:%S").strftime("%Y-%m-%d %I:%M %p")
            except (ValueError, TypeError):
                date_str = str(updated_date)
        else:
            date_str = ""

        request_array.append({
            "id":                row.get("id"),
            "name":              f"{profile['firstName']} {profile['lastName']}".strip(),
            "profileUrl":        profile["profileUrl"],
            "mobileNumber":      follower_mobile,
            "status":            raw_status,
            "readStatus":        row.get("readStatus"),
            "deleteStatus":      row.get("deleteStatus"),
            "profileReadStatus": row.get("profileReadStatus"),
            "date":              date_str,
        })

    return {
        "resultStatus": "true",
        "reportCount":  str(len(request_array)),
        "reportStatus": request_array,
    }
