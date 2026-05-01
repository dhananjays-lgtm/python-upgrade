"""
league/helpers.py

Shared DB helper utilities for the league app.
"""

import logging
from django.db import connection

logger = logging.getLogger(__name__)

# Rider IDs / mobile numbers that belong to the LC internal team
LC_TEAM_IDS = {9989399875, 9006, 8951252128, 1297799}

# Domains that force whichapp override
DOMAIN_WHICHAPP_MAP = {
    "carelon.com": "carelon",
}

# Challenge IDs that indicate a Deloitte / Nagarro / Legato master member
PREMIUM_MASTER_LEAGUES = {"DELOITTEMASTER", "NAGARROMASTER"}

# Challenge IDs that trigger createLeague prepend
CREATE_LEAGUE_TRIGGER_LEAGUES = {"DELOITTEMASTER", "LEGATOMASTER2022"}


def get_domain(email: str) -> str:
    parts = email.split("@")
    return parts[-1].lower() if len(parts) >= 2 else ""


def resolve_whichapp(mobile_number: str, whichapp: str) -> str:
    """
    Checks the rider's email domain and overrides whichapp if needed.
    Mirrors PHP: fetch emailID → explode domain → check $allowed.
    """
    if not whichapp:
        whichapp = "Lifecykul"
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT emailID FROM registrations WHERE mobileNumber = %s AND status = 1 LIMIT 1",
                [mobile_number],
            )
            row = cursor.fetchone()
        if row:
            email  = (row[0] or "").lower()
            domain = get_domain(email)
            override = DOMAIN_WHICHAPP_MAP.get(domain)
            if override:
                return override
    except Exception as exc:
        logger.warning("resolve_whichapp error: %s", exc)
    return whichapp


def resolve_rider_id(mobile_number: str, rider_id, whichapp: str):
    """
    If rider_id is empty/zero, look it up from registrations by mobile.
    Mirrors PHP: if strlen($rider_id)>0 skip, else fetch from DB.
    """
    try:
        rid = int(rider_id or 0)
    except (ValueError, TypeError):
        rid = 0

    if rid > 0:
        return rid

    try:
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT rider_id FROM registrations WHERE mobileNumber = %s AND status = 1 AND whichApp = %s LIMIT 1",
                [mobile_number, whichapp],
            )
            row = cursor.fetchone()
        return int(row[0]) if row else 0
    except Exception as exc:
        logger.warning("resolve_rider_id error: %s", exc)
        return 0


def get_recent_joined_challenges(rider_id: int) -> list:
    """
    Returns list of challengeIDs the rider has joined since 2020-05-01.
    Mirrors PHP $recjoined query.
    """
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT challengeID FROM mychallenges
                WHERE rider_id = %s AND status = 1
                  AND DATE(joinDate) >= DATE('2020-05-01')
                """,
                [rider_id],
            )
            rows = cursor.fetchall()
        return [row[0] for row in rows]
    except Exception as exc:
        logger.warning("get_recent_joined_challenges error: %s", exc)
        return []


def get_lc_team_flag(rider_id: int) -> str:
    """
    Returns '1' if the rider has lcTeam=1 in their profile, else '0'.
    Mirrors PHP profile join query.
    """
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT p.lcTeam
                FROM registrations AS r
                INNER JOIN profile AS p ON p.rider_id = r.rider_id
                WHERE r.rider_id = %s AND r.status = 1 AND p.status = 1
                LIMIT 1
                """,
                [rider_id],
            )
            row = cursor.fetchone()
        if row and row[0]:
            return "1" if int(row[0]) == 1 else "0"
    except Exception as exc:
        logger.warning("get_lc_team_flag error: %s", exc)
    return "0"
