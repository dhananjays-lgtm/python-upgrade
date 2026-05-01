"""
league/league_service.py

Fetches the "My Leagues" (joined + active challenges) list.
Mirrors the PHP myQuery4 UNION block in leagueListingScreen.php.
"""

import logging
from django.db import connection

from .helpers import CREATE_LEAGUE_TRIGGER_LEAGUES, LC_TEAM_IDS

logger = logging.getLogger(__name__)

# Columns selected from challenges150 (mirrors PHP SELECT list)
CHALLENGE_COLUMNS = (
    "id", "challengeID", "rideName", "category", "categorytype",
    "activityCategory", "sportType", "tabsOrder", "tileOrder", "date",
    "assignChalleges", "status", "finished", "rideLogo", "rideBanner",
    "about", "challengeInfo", "inviteText", "rewards", "header",
    "tabHeader", "countdownTime", "feedbackURL", "eventType", "eventTypes",
    "totalAmount", "amountRised", "menuItems", "challengeInfoButtons",
    "challengeInfoButtonsTwo", "leaderboard", "promo", "filter",
    "popUp", "amount", "webURL",
)
_COLS_C = ", ".join(f"c.{col}" for col in CHALLENGE_COLUMNS)
_COLS_G = ", ".join(f"g.{col}" for col in CHALLENGE_COLUMNS)


def _get_create_league_tiles() -> list:
    """
    Fetches challenges with category='createLeague' for LC/Deloitte/Legato team members.
    Mirrors PHP $fetchDefault query.
    """
    cols = ", ".join(f"c.{col}" for col in CHALLENGE_COLUMNS)
    sql = (
        f"SELECT {cols} FROM challenges150 AS c "
        f"WHERE c.category IN ('createLeague') AND c.status = 1"
    )
    try:
        with connection.cursor() as cursor:
            cursor.execute(sql)
            rows = cursor.fetchall()
        result = []
        for row in rows:
            item = dict(zip(CHALLENGE_COLUMNS, row))
            item["Joined"] = "Yes"
            result.append(item)
        return result
    except Exception as exc:
        logger.error("_get_create_league_tiles error: %s", exc)
        return []


def get_my_leagues(
    rider_id: int,
    whichapp: str,
    page: int,
    lc_team: str,
    recent_joined: list,
    limit: int = 20,
) -> list:
    """
    Returns the Data list for the league listing screen.

    Logic (mirrors PHP):
    1. Count joined+active challenges.
    2. If count > 0:
       a. If LC team / Deloitte / Legato master AND page == 1:
          prepend createLeague tiles.
       b. UNION query: joined challenges + opentoall challenges.
          Each row gets Joined="Yes".
    3. Returns flat list of challenge dicts.
    """
    # --- Count check ---
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT COUNT(*) FROM challenges150
                INNER JOIN mychallenges ON mychallenges.challengeID = challenges150.challengeID
                WHERE mychallenges.rider_id = %s
                  AND mychallenges.status = 1
                  AND challenges150.status = 1
                  AND challenges150.finished = 0
                  AND challenges150.whichapp = %s
                ORDER BY challenges150.id DESC
                """,
                [rider_id, whichapp],
            )
            count = cursor.fetchone()[0] or 0
    except Exception as exc:
        logger.error("get_my_leagues count error: %s", exc)
        return []

    if count <= 0:
        return []

    data = []

    # --- Prepend createLeague tiles for privileged members on page 1 ---
    is_privileged = (
        lc_team == "1"
        or bool(CREATE_LEAGUE_TRIGGER_LEAGUES & set(recent_joined))
    )
    if is_privileged and page == 1:
        data.extend(_get_create_league_tiles())

    # --- UNION: joined challenges + opentoall challenges ---
    start = 0 if page <= 1 else (page - 1) * limit

    sql = f"""
        SELECT {_COLS_C}
        FROM challenges150 AS c
        INNER JOIN mychallenges AS m ON m.challengeID = c.challengeID
        WHERE c.whichapp = %s
          AND m.rider_id = %s
          AND m.status = 1
          AND c.status = 1
          AND c.finished = 0
          AND c.subTile = 0

        UNION

        SELECT {_COLS_G}
        FROM challenges150 AS g
        INNER JOIN mychallenges AS m ON m.challengeID = g.challengeID
        WHERE g.categorytype = 'opentoall'
          AND g.whichapp = %s
          AND m.status = 1
          AND g.status = 1
          AND g.finished = 0
          AND g.subTile = 0
        GROUP BY m.challengeID

        ORDER BY tileOrder DESC
        LIMIT %s OFFSET %s
    """

    try:
        with connection.cursor() as cursor:
            cursor.execute(sql, [whichapp, rider_id, whichapp, limit, start])
            rows = cursor.fetchall()

        for row in rows:
            item = dict(zip(CHALLENGE_COLUMNS, row))
            item["Joined"] = "Yes"
            data.append(item)

    except Exception as exc:
        logger.error("get_my_leagues query error: %s", exc)

    return data
