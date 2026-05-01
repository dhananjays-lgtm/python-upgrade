"""
league/banner_service.py

Fetches scrolling banner data for the league listing screen.
Mirrors the PHP banner block in leagueListingScreen.php.
"""

import logging
from django.db import connection

from .helpers import PREMIUM_MASTER_LEAGUES

logger = logging.getLogger(__name__)

# Columns selected from banners table (mirrors PHP SELECT list)
BANNER_COLUMNS = (
    "id", "eventID", "bannerName", "image", "created_date",
    "status", "country", "type", "category", "webUrl", "bannerOrder",
)
_COLS = ", ".join(BANNER_COLUMNS)


def get_scrolling_banners(rider_id: int, whichapp: str, recent_joined: list) -> dict:
    """
    Returns bannersCount + scrollingBanners list.

    Logic (mirrors PHP):
    - If rider is in DELOITTEMASTER or NAGARROMASTER:
        → fetch all banners where status=1 AND eventID in joined leagues
    - Otherwise:
        → UNION of public banners + joined-league banners for this whichapp
    """
    banners = []

    try:
        with connection.cursor() as cursor:
            is_premium = bool(PREMIUM_MASTER_LEAGUES & set(recent_joined))

            if is_premium:
                # All banners for joined leagues
                if recent_joined:
                    placeholders = ",".join(["%s"] * len(recent_joined))
                    sql = (
                        f"SELECT {_COLS} FROM banners "
                        f"WHERE status = 1 AND eventID IN ({placeholders}) "
                        f"ORDER BY bannerOrder DESC"
                    )
                    cursor.execute(sql, recent_joined)
                else:
                    cursor.execute(
                        f"SELECT {_COLS} FROM banners WHERE status = 1 AND eventID = '' ORDER BY bannerOrder DESC"
                    )
            else:
                # Public banners UNION joined-league banners for this whichapp
                if recent_joined:
                    placeholders = ",".join(["%s"] * len(recent_joined))
                    sql = (
                        f"SELECT {_COLS} FROM banners "
                        f"WHERE status = 1 AND whichApp = %s AND eventID = 'public' "
                        f"UNION "
                        f"SELECT {_COLS} FROM banners "
                        f"WHERE status = 1 AND whichApp = %s AND eventID IN ({placeholders}) "
                        f"ORDER BY bannerOrder DESC"
                    )
                    cursor.execute(sql, [whichapp, whichapp] + recent_joined)
                else:
                    sql = (
                        f"SELECT {_COLS} FROM banners "
                        f"WHERE status = 1 AND whichApp = %s AND eventID = 'public' "
                        f"ORDER BY bannerOrder DESC"
                    )
                    cursor.execute(sql, [whichapp])

            rows = cursor.fetchall()

        for row in rows:
            banners.append(dict(zip(BANNER_COLUMNS, row)))

    except Exception as exc:
        logger.error("get_scrolling_banners error: %s", exc)

    return {
        "bannersCount":    len(banners),
        "scrollingBanners": banners,
    }
