"""
league/reward_service.py

Business logic for the fetchRewardData API.
Mirrors app/lifeCykul/webservice/Vfinal/fetchRewardData.php

Flow:
  1. Fetch rider's UPIID from profile
  2. Calculate total gift value for the requested category
  3. Fetch reward items list (rewardWinners JOIN rewardCampaigns JOIN rewardCards)
  4. Enrich each item with enable/message/brandLogo/webviewURLGP
  5. Filter: claimed=1 only shown if voucher or value>0; unclaimed always shown
  6. Fetch category counts (voucher, amount/gift, trophy)
  7. Build final response
"""

import logging
from django.db import connection

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

DEFAULT_BRAND_LOGO = "http://13.126.20.47/app/lifeCykul/images/departments/trophy.png"
GOODIE_TRACK_URL   = "http://13.126.20.47/app/lifeCykul/webservice/Vfinal/trackYourGoodie.php"


# ---------------------------------------------------------------------------
# DB helpers
# ---------------------------------------------------------------------------

def _get_upi_id(rider_id: int) -> str:
    """Fetch UPIID from profile table."""
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT UPIID FROM profile WHERE status = 1 AND rider_id = %s AND rider_id != '' LIMIT 1",
                [rider_id],
            )
            row = cursor.fetchone()
        return str(row[0]) if row and row[0] else "0"
    except Exception as exc:
        logger.warning("_get_upi_id error: %s", exc)
    return "0"


def _get_total_gift(rider_id: int, category: str) -> tuple:
    """
    Fetch total gift value and count for the given category.
    Returns (total_gift: str, total_count: str)
    """
    try:
        with connection.cursor() as cursor:
            if category == "all":
                cursor.execute(
                    """
                    SELECT SUM(s.rewardValue) AS totGift, COUNT(w.id) AS rCount
                    FROM rewardWinners AS w
                    LEFT JOIN rewardCampaigns AS s ON s.id = w.campaignID
                    WHERE w.status = 1 AND w.riderID = %s
                      AND w.assigned = 1 AND w.claimed = 1
                    """,
                    [rider_id],
                )
            else:
                cursor.execute(
                    """
                    SELECT SUM(s.rewardValue) AS totGift, COUNT(w.id) AS rCount
                    FROM rewardWinners AS w
                    LEFT JOIN rewardCampaigns AS s ON s.id = w.campaignID
                    WHERE w.status = 1 AND w.riderID = %s
                      AND w.assigned = 1 AND s.category = %s AND w.claimed = 1
                    """,
                    [rider_id, category],
                )
            row = cursor.fetchone()
        total_gift  = str(row[0]) if row and row[0] is not None else "0"
        total_count = str(row[1]) if row and row[1] is not None else "0"
        return total_gift, total_count
    except Exception as exc:
        logger.error("_get_total_gift error: %s", exc)
        return "0", "0"


def _get_reward_items(rider_id: int, category: str) -> list:
    """
    Fetch reward items list from rewardWinners JOIN rewardCampaigns.
    """
    try:
        with connection.cursor() as cursor:
            if category == "all":
                cursor.execute(
                    """
                    SELECT w.id, s.category, s.rewardValue AS value, w.claimed,
                           s.imageURL, s.enableDate, s.couponImage,
                           s.subCategory, s.voucherName, s.eventID,
                           s.description, s.logo
                    FROM rewardWinners AS w
                    LEFT JOIN rewardCampaigns AS s ON s.id = w.campaignID
                    WHERE w.status = 1 AND w.riderID = %s
                      AND w.assigned = 1 AND s.status = 1
                    ORDER BY w.id DESC
                    """,
                    [rider_id],
                )
            else:
                cursor.execute(
                    """
                    SELECT w.id, s.category, s.rewardValue AS value, w.claimed,
                           s.imageURL, s.enableDate, s.couponImage,
                           s.subCategory, s.voucherName, s.eventID,
                           s.description, s.logo
                    FROM rewardWinners AS w
                    LEFT JOIN rewardCampaigns AS s ON s.id = w.campaignID
                    WHERE w.status = 1 AND w.riderID = %s
                      AND w.assigned = 1 AND s.status = 1
                      AND s.category = %s
                    ORDER BY w.id DESC
                    """,
                    [rider_id, category],
                )
            columns = [
                "id", "category", "value", "claimed",
                "imageURL", "enableDate", "couponImage",
                "subCategory", "voucherName", "eventID",
                "description", "logo",
            ]
            rows = cursor.fetchall()
        return [dict(zip(columns, row)) for row in rows]
    except Exception as exc:
        logger.error("_get_reward_items error: %s", exc)
        return []


def _get_category_counts(rider_id: int) -> dict:
    """
    Fetch counts for voucher, amount/gift, and trophy categories.
    """
    counts = {"giftsCount": 0, "voucherCount": 0, "trophyCount": 0}
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT COUNT(w.id) FROM rewardWinners AS w
                LEFT JOIN rewardCampaigns AS s ON s.id = w.campaignID
                WHERE w.status = 1 AND w.riderID = %s
                  AND w.assigned = 1 AND s.category = 'voucher'
                """,
                [rider_id],
            )
            row = cursor.fetchone()
            counts["voucherCount"] = int(row[0]) if row else 0

            cursor.execute(
                """
                SELECT COUNT(w.id) FROM rewardWinners AS w
                LEFT JOIN rewardCampaigns AS s ON s.id = w.campaignID
                WHERE w.status = 1 AND w.riderID = %s
                  AND w.assigned = 1 AND s.category = 'amount'
                """,
                [rider_id],
            )
            row = cursor.fetchone()
            counts["giftsCount"] = int(row[0]) if row else 0

            cursor.execute(
                """
                SELECT COUNT(w.id) FROM rewardWinners AS w
                WHERE w.category = 'trophy' AND w.status = 1 AND w.riderID = %s
                """,
                [rider_id],
            )
            row = cursor.fetchone()
            counts["trophyCount"] = int(row[0]) if row else 0

    except Exception as exc:
        logger.error("_get_category_counts error: %s", exc)

    return counts


# ---------------------------------------------------------------------------
# Item enrichment
# ---------------------------------------------------------------------------

def _enrich_item(row: dict) -> dict:
    """
    Build the enriched response dict for a single reward item.
    Mirrors PHP while loop body.
    """
    category     = row.get("category", "") or ""
    sub_category = row.get("subCategory", "") or ""
    value        = row.get("value")
    voucher_name = row.get("voucherName", "") or ""
    description  = row.get("description", "") or ""
    logo         = row.get("logo", "") or ""
    enable_date  = str(row.get("enableDate", "") or "")

    # brandLogo: use logo if len > 10, else default
    brand_logo = logo if len(logo) > 10 else DEFAULT_BRAND_LOGO

    # webviewURLGP for giftpack sub-category
    webview_url = GOODIE_TRACK_URL if sub_category == "giftpack" else ""

    # message logic
    if category == "voucher":
        message = "Congratulations! "
    elif sub_category in ("giftcard", "giftpack"):
        if len(description) > 10:
            message = description
        else:
            message = f"Congratulations! You won {voucher_name} Gift card"
    else:
        message = "Congrats!  The reward money will be transferred to your UPI linked account withing a week. "

    return {
        "id":           row.get("id"),
        "eventID":      row.get("eventID", "") or "",
        "category":     category,
        "subCategory":  sub_category,
        "gift":         value,
        "claimed":      row.get("claimed"),
        "logo":         row.get("imageURL", "") or "",
        "couponImage":  row.get("couponImage", "") or "",
        "enable":       "1",
        "enabledText":  f"Available on {enable_date}",
        "description":  description,
        "brandLogo":    brand_logo,
        "optout":       1,
        "webviewURLGP": webview_url,
        "message":      message,
    }


def _should_include(item: dict) -> bool:
    """
    Mirrors PHP filter logic:
    - claimed=1: only include if category=voucher OR value>0
    - claimed=0: always include
    """
    claimed  = int(item.get("claimed") or 0)
    category = item.get("category", "") or ""
    value    = item.get("gift")

    if claimed == 1:
        try:
            val = float(value or 0)
        except (ValueError, TypeError):
            val = 0
        return category == "voucher" or val > 0
    return True


# ---------------------------------------------------------------------------
# Main service entry point
# ---------------------------------------------------------------------------

def fetch_reward_data(rider_id: int, category: str) -> dict:
    """
    Main orchestrator for fetchRewardData.
    Returns full response dict.
    """
    # Step 1: UPIID
    upi_id = _get_upi_id(rider_id)

    # Step 2: Total gift + count
    total_gift, total_count = _get_total_gift(rider_id, category)

    # Step 3: Reward items
    raw_items = _get_reward_items(rider_id, category)

    # Step 4: Enrich + filter
    result_status = []
    for row in raw_items:
        enriched = _enrich_item(row)
        if _should_include(enriched):
            result_status.append(enriched)

    # Step 5: Category counts
    counts = _get_category_counts(rider_id)

    # Step 6: Build response
    response = {
        "giftsCount":   counts["giftsCount"],
        "voucherCount": counts["voucherCount"],
        "trophyCount":  counts["trophyCount"],
        "bannerText":   "",
    }

    if result_status or counts["trophyCount"] > 0:
        response["resultStatus"] = "true"
        response["reportStatus"] = result_status
        response["totalGift"]    = total_gift
        response["totalCount"]   = total_count
        response["UPIID"]        = upi_id
    else:
        response["resultStatus"] = "false"
        response["reportStatus"] = "No rewards found"

    return response
