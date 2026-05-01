"""
accounts/delete_activity_service.py

Business logic for deleteActivity API.
Mirrors app/lifeCykul/webservice/deleteActivity.php

Three flows based on activityMode:
  1. textStory  → UPDATE SWG_Text_Stories + SWG_tagged_posts
  2. mivPosts   → UPDATE SWG_tagged_posts (swagraam) or posts (others)
  3. default    → fetch timelineCardType from one50activites
                  → if wordGames: UPDATE wridlResult or wordGames table
                  → UPDATE one50activites (with/without rider_id filter)
"""

import logging
from django.db import connection

logger = logging.getLogger(__name__)

DELETED_STATUS  = "0"
DELETED_REMARKS = "deleted by user"

SUCCESS_MSG = "You have deleted your activity"
FAILURE_MSG = "We are facing an issue to delete this activity. Please try again."


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _update(sql: str, params: list) -> int:
    """Execute an UPDATE and return affected row count."""
    try:
        with connection.cursor() as cursor:
            cursor.execute(sql, params)
            return cursor.rowcount
    except Exception as exc:
        logger.error("_update error: %s | sql: %s", exc, sql)
        return 0


def _fetch_activity_meta(activity_id) -> dict:
    """
    Fetch timelineCardType, activityMode, activityDate from one50activites.
    Mirrors PHP $fetchTCType query.
    """
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT timelineCardType, activityMode, activityDate "
                "FROM one50activites WHERE activityID = %s AND status = 1 LIMIT 1",
                [activity_id],
            )
            row = cursor.fetchone()
        if row:
            return {
                "timelineCardType": row[0] or "",
                "activityMode":     row[1] or "",
                "activityDate":     row[2],
            }
    except Exception as exc:
        logger.error("_fetch_activity_meta error: %s", exc)
    return {}


# ---------------------------------------------------------------------------
# Flow handlers
# ---------------------------------------------------------------------------

def _delete_text_story(activity_id) -> dict:
    """
    Mirrors PHP textStory block:
    1. UPDATE SWG_Text_Stories SET status=0
    2. If affected → also UPDATE SWG_tagged_posts SET status=0
    """
    affected = _update(
        "UPDATE SWG_Text_Stories SET status = %s, remarks = %s WHERE storyID = %s",
        [DELETED_STATUS, DELETED_REMARKS, activity_id],
    )
    if affected > 0:
        # Also soft-delete from SWG_tagged_posts
        _update(
            "UPDATE SWG_tagged_posts SET status = %s, remarks = %s WHERE activityID = %s",
            [DELETED_STATUS, DELETED_REMARKS, activity_id],
        )
        return {"resultStatus": "true", "reportStatus": SUCCESS_MSG}
    return {"resultStatus": "false", "reportStatus": FAILURE_MSG}


def _delete_miv_posts(activity_id, whichapp: str) -> dict:
    """
    Mirrors PHP mivPosts block:
    swagraam → SWG_tagged_posts; others → posts
    """
    if whichapp == "swagraam":
        table = "SWG_tagged_posts"
        id_col = "activityID"
    else:
        table = "posts"
        id_col = "activityID"

    affected = _update(
        f"UPDATE `{table}` SET status = %s, remarks = %s WHERE {id_col} = %s",
        [DELETED_STATUS, DELETED_REMARKS, activity_id],
    )
    if affected > 0:
        return {"resultStatus": "true", "reportStatus": SUCCESS_MSG}
    return {"resultStatus": "false", "reportStatus": FAILURE_MSG}


def _delete_word_games(rider_id, activity_date, timeline_card_type: str) -> None:
    """
    Mirrors PHP wordGames block:
    bullsnbears → UPDATE wridlResult
    others      → UPDATE wordGames WHERE gameType=timelineCardType
    """
    if not activity_date:
        return

    if timeline_card_type == "bullsnbears":
        _update(
            "UPDATE wridlResult SET status = %s "
            "WHERE DATE(enteredDate) = DATE(%s) AND riderID = %s AND status = 1",
            [DELETED_STATUS, activity_date, rider_id],
        )
    else:
        _update(
            "UPDATE wordGames SET status = %s "
            "WHERE DATE(enteredDate) = DATE(%s) AND riderID = %s AND status = 1 AND gameType = %s",
            [DELETED_STATUS, activity_date, rider_id, timeline_card_type],
        )


def _delete_one50_activity(activity_id, rider_id) -> dict:
    """
    Mirrors PHP default UPDATE one50activites block.
    Uses rider_id filter if rider_id > 0.
    """
    try:
        rid = int(rider_id or 0)
    except (ValueError, TypeError):
        rid = 0

    if rid > 0:
        affected = _update(
            "UPDATE one50activites SET status = %s, remarks = %s "
            "WHERE activityID = %s AND rider_id = %s",
            [DELETED_STATUS, DELETED_REMARKS, activity_id, rid],
        )
    else:
        affected = _update(
            "UPDATE one50activites SET status = %s, remarks = %s WHERE activityID = %s",
            [DELETED_STATUS, DELETED_REMARKS, activity_id],
        )

    if affected > 0:
        return {"resultStatus": "true", "reportStatus": SUCCESS_MSG}
    return {"resultStatus": "false", "reportStatus": FAILURE_MSG}


# ---------------------------------------------------------------------------
# Main service entry point
# ---------------------------------------------------------------------------

def delete_activity(activity_id, whichapp: str, rider_id, activity_mode: str) -> dict:
    """
    Main orchestrator for deleteActivity.
    Returns response dict: {resultStatus, reportStatus}
    """
    # Flow 1: textStory
    if activity_mode == "textStory":
        return _delete_text_story(activity_id)

    # Flow 2: mivPosts
    if activity_mode == "mivPosts":
        return _delete_miv_posts(activity_id, whichapp)

    # Flow 3: default — fetch meta from one50activites
    meta = _fetch_activity_meta(activity_id)

    timeline_card_type = meta.get("timelineCardType", "")
    db_activity_mode   = meta.get("activityMode", "") or activity_mode
    activity_date      = meta.get("activityDate")

    # If wordGames — also update the game result table
    if db_activity_mode == "wordGames":
        _delete_word_games(rider_id, activity_date, timeline_card_type)

    # Always update one50activites
    return _delete_one50_activity(activity_id, rider_id)
