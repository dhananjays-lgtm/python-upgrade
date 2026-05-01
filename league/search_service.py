"""
league/search_service.py

Business logic for searchPosts API.
Mirrors app/lifeCykul/webservice/Vfinal/searchPosts.php

Two app flows:
  swagraam                              -> SWG_Text_Stories UNION SWG_tagged_posts
  carelon/youthforseva/campuslife/lifecykul -> posts table

Filter building:
  label1 = state, label2 = district, label3 = taluk, label4 = village
  label5 = tagged categories (LOCATE)
  openSearchValue = free-text search across multiple fields

Per-row enrichment by activityMode:
  textStory -> textFeedActivities likes, textFeedVote votes, swagraam location tags
  mivPosts  -> mivFeedActivities likes, textFeedVote votes, imagesVideos (JSON)
  fotolity/videoPosts -> skipped (commented out in PHP)
"""

import json
import logging
from datetime import datetime

from django.db import connection

logger = logging.getLogger(__name__)

PAGE_LIMIT = 20

# whichapps that use the posts table
POSTS_TABLE_APPS = {"carelon", "youthforseva", "campuslife", "lifecykul"}

# Share URL map per whichapp + activityMode
SHARE_URLS = {
    ("swagraam",     "textStory"): "https://cykul.in/SCoGa/postShare.php?AM=textStory&AI=",
    ("swagraam",     "mivPosts"):  "https://cykul.in/SCoGa/postShare.php?AM=mivPosts&AI=",
    ("youthforseva", "mivPosts"):  "https://cykul.in/SCoGa/YFS/activityShare.php?AM=mivPosts&AI=",
    ("default",      "mivPosts"):  "https://cykul.in/SCoGa/postShare.php?AM=mivPosts&AI=",
}


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _sanitize(v):
    return str(v or "").strip().replace("<", "").replace(">", "")


def _get_rider_event_ids(rider_id: int) -> list:
    """Fetch all challengeIDs the rider has joined."""
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT challengeID FROM mychallenges WHERE status = 1 AND rider_id = %s",
                [rider_id],
            )
            rows = cursor.fetchall()
        return [row[0] for row in rows if row[0]]
    except Exception as exc:
        logger.error("_get_rider_event_ids error: %s", exc)
        return []


def _build_label_filter(label1, label2, label3, label4) -> str:
    """Build SQL WHERE fragment for label1-4 filters."""
    parts = []
    if len(label1) > 1:
        parts.append(f"AND state = '{label1}'")
    if len(label2) > 1:
        parts.append(f"AND district = '{label2}'")
    if len(label3) > 1:
        parts.append(f"AND taluk = '{label3}'")
    if len(label4) > 1:
        parts.append(f"AND (village LIKE '%{label4}%' OR otherVillage LIKE '%{label4}%')")
    return " ".join(parts)


def _build_tags_filter(label5: str) -> str:
    """Build SQL WHERE fragment for label5 tagged categories."""
    if not label5:
        return ""
    categories = [c.strip() for c in label5.split(",") if c.strip()]
    if not categories:
        return ""
    conditions = " || ".join(f"LOCATE('{c}', taggedPostCategories) > 0" for c in categories)
    return f"AND ({conditions})"


def _build_search_filter_posts(open_search: str) -> str:
    """
    Build SQL WHERE fragment for openSearchValue on posts/SWG tables.
    Mirrors PHP single-word search for carelon/campuslife flow.
    """
    if not open_search or len(open_search) <= 2:
        return ""
    s = open_search.replace("'", "''")
    return (
        f"AND (s.state LIKE '%{s}%' OR s.district LIKE '%{s}%' "
        f"OR s.taluk LIKE '%{s}%' OR s.village LIKE '%{s}%' "
        f"OR s.otherVillage LIKE '%{s}%' "
        f"OR LOCATE('{s}', taggedPostCategories) > 0 "
        f"OR r.firstName LIKE '%{s}%' OR r.lastName LIKE '%{s}%' "
        f"OR s.title LIKE '%{s}%' OR s.description LIKE '%{s}%')"
    )


def _build_search_filter_swg(open_search: str, words: list) -> tuple:
    """
    Build SQL WHERE fragments for swagraam (mivPosts + textStory).
    Returns (rec_join_query_i, rec_join_query_it)
    """
    if not open_search or len(open_search) <= 2:
        return "", ""

    s = open_search.replace("'", "''")

    if len(words) > 1:
        name_parts = []
        for w in words:
            w = w.replace("'", "''")
            name_parts.append(
                f"r.firstName LIKE '%{w}%' OR r.lastName LIKE '%{w}%' "
                f"OR s.state LIKE '%{w}%' OR s.district LIKE '%{w}%' "
                f"OR s.taluk LIKE '%{w}%' OR LOCATE('{w}', taggedPostCategories) > 0 "
                f"OR s.village LIKE '%{w}%' OR s.otherVillage LIKE '%{w}%' "
                f"OR s.title LIKE '%{w}%' OR s.description LIKE '%{w}%'"
            )
        name_query = " || ".join(name_parts)
        text_story_q = " || ".join(
            f"t.title LIKE '%{w.replace(chr(39), chr(39)+chr(39))}%' OR t.story LIKE '%{w.replace(chr(39), chr(39)+chr(39))}%'"
            for w in words
        )
        rec_i  = f"AND ({name_query})"
        rec_it = f"AND ({name_query} || {text_story_q})"
    else:
        name_query = (
            f"r.firstName LIKE '%{s}%' OR r.lastName LIKE '%{s}%'"
        )
        rec_i = (
            f"AND (s.state LIKE '%{s}%' OR s.district LIKE '%{s}%' "
            f"OR s.taluk LIKE '%{s}%' OR s.village LIKE '%{s}%' "
            f"OR s.otherVillage LIKE '%{s}%' "
            f"OR LOCATE('{s}', taggedPostCategories) > 0 "
            f"OR {name_query} "
            f"OR s.title LIKE '%{s}%' OR s.description LIKE '%{s}%')"
        )
        rec_it = (
            f"AND (s.state LIKE '%{s}%' OR s.district LIKE '%{s}%' "
            f"OR s.taluk LIKE '%{s}%' OR s.village LIKE '%{s}%' "
            f"OR s.otherVillage LIKE '%{s}%' "
            f"OR LOCATE('{s}', taggedPostCategories) > 0 "
            f"OR {name_query} "
            f"OR s.title LIKE '%{s}%' OR s.description LIKE '%{s}%' "
            f"OR t.title LIKE '%{s}%' OR t.story LIKE '%{s}%')"
        )

    return rec_i, rec_it


# ---------------------------------------------------------------------------
# Query builders
# ---------------------------------------------------------------------------

def _fetch_swagraam_posts(event_ids: list, label_filter: str, tags_filter: str,
                          rec_i: str, rec_it: str, start: int) -> tuple:
    """
    UNION query for swagraam: SWG_Text_Stories + SWG_tagged_posts.
    Returns (rows, total_count)
    """
    if not event_ids:
        return [], 0

    ids_str = "','".join(str(e) for e in event_ids)

    main_sql = f"""
        SELECT t.storyID AS id, t.memberID AS riderID, t.eventID AS challengeID,
               t.storyID AS activityID, 'textStory' AS activityMode,
               t.title AS activityTitle, t.status, t.status, t.status,
               t.status AS activityImage, t.createdDate AS created_date,
               t.story AS description, t.status, s.status, s.co_owner
        FROM SWG_Text_Stories AS t
        LEFT JOIN SWG_tagged_posts AS s ON s.activityID = t.storyID
        LEFT JOIN registrations AS r ON r.rider_id = t.memberID
        WHERE t.status = 1 AND s.status = 1 AND t.saveasdraft = 0
          AND t.eventID IN ('{ids_str}')
          {label_filter} {rec_it} {tags_filter}

        UNION ALL

        SELECT s.activityID, s.memberID AS riderID, s.eventID AS challengeID,
               s.activityID AS activityID, 'mivPosts' AS activityMode,
               s.title AS activityTitle, s.status, s.status, s.status,
               s.status AS activityImage, s.createdDate AS created_date,
               s.description, s.status, s.status, s.co_owner
        FROM SWG_tagged_posts AS s
        LEFT JOIN registrations AS r ON r.rider_id = s.memberID
        WHERE s.status = 1 AND s.saveasdraft = 0 AND s.category <> 'textStory'
          AND s.eventID IN ('{ids_str}')
          {label_filter} {rec_i} {tags_filter}

        ORDER BY created_date DESC
        LIMIT {PAGE_LIMIT} OFFSET {start}
    """

    count_sql = f"""
        SELECT t.storyID AS id
        FROM SWG_Text_Stories AS t
        LEFT JOIN SWG_tagged_posts AS s ON s.activityID = t.storyID
        LEFT JOIN registrations AS r ON r.rider_id = t.memberID
        WHERE t.status = 1 AND s.status = 1 AND t.saveasdraft = 0
          AND t.eventID IN ('{ids_str}')
          {label_filter} {rec_it} {tags_filter}

        UNION ALL

        SELECT s.activityID AS id
        FROM SWG_tagged_posts AS s
        LEFT JOIN registrations AS r ON r.rider_id = s.memberID
        WHERE s.status = 1 AND s.saveasdraft = 0 AND s.category <> 'textStory'
          AND s.eventID IN ('{ids_str}')
          {label_filter} {rec_i} {tags_filter}
    """

    try:
        with connection.cursor() as cursor:
            cursor.execute(count_sql)
            total = len(cursor.fetchall())
            cursor.execute(main_sql)
            cols = [c[0] for c in cursor.description]
            rows = cursor.fetchall()
        return [dict(zip(cols, row)) for row in rows], total
    except Exception as exc:
        logger.error("_fetch_swagraam_posts error: %s", exc)
        return [], 0


def _fetch_posts_table(event_ids: list, label_filter: str, tags_filter: str,
                       rec_i: str, start: int) -> tuple:
    """
    Query for carelon/campuslife/youthforseva/lifecykul: posts table.
    Returns (rows, total_count)
    """
    if not event_ids:
        return [], 0

    ids_str = "','".join(str(e) for e in event_ids)

    main_sql = f"""
        SELECT s.activityID, s.memberID AS riderID, s.eventID AS challengeID,
               s.activityID AS activityID, 'mivPosts' AS activityMode,
               s.title AS activityTitle, s.postedFilesPath, s.status, s.status,
               s.status AS activityImage, s.createdDate AS created_date,
               s.description, s.status, s.status
        FROM posts AS s
        LEFT JOIN registrations AS r ON r.rider_id = s.memberID
        WHERE s.status = 1 AND s.saveasdraft = 0 AND s.category <> 'textStory'
          AND s.eventID IN ('{ids_str}')
          {label_filter} {rec_i} {tags_filter}
        ORDER BY created_date DESC
        LIMIT {PAGE_LIMIT} OFFSET {start}
    """

    count_sql = f"""
        SELECT s.activityID AS id
        FROM posts AS s
        LEFT JOIN registrations AS r ON r.rider_id = s.memberID
        WHERE s.status = 1 AND s.saveasdraft = 0 AND s.category <> 'textStory'
          AND s.eventID IN ('{ids_str}')
          {label_filter} {rec_i} {tags_filter}
    """

    try:
        with connection.cursor() as cursor:
            cursor.execute(count_sql)
            total = len(cursor.fetchall())
            cursor.execute(main_sql)
            cols = [c[0] for c in cursor.description]
            rows = cursor.fetchall()
        return [dict(zip(cols, row)) for row in rows], total
    except Exception as exc:
        logger.error("_fetch_posts_table error: %s", exc)
        return [], 0


# ---------------------------------------------------------------------------
# Per-row enrichment helpers
# ---------------------------------------------------------------------------

def _get_profile(rider_id) -> dict:
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT r.firstName, r.lastName, r.profileUrl, r.mobileNumber, r.organization
                FROM registrations AS r
                JOIN profile AS p ON p.rider_id = r.rider_id
                WHERE r.rider_id = %s AND r.status = 1 AND p.status = 1
                LIMIT 1
                """,
                [rider_id],
            )
            row = cursor.fetchone()
        if row:
            return {"firstName": row[0] or "", "lastName": row[1] or "",
                    "profileUrl": row[2] or "", "mobileNumber": row[3] or "",
                    "organization": row[4] or ""}
    except Exception as exc:
        logger.warning("_get_profile error: %s", exc)
    return {"firstName": "", "lastName": "", "profileUrl": "", "mobileNumber": "", "organization": ""}


def _get_challenge_name(challenge_id: str) -> str:
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT rideName FROM challenges150 WHERE challengeID = %s LIMIT 1",
                [challenge_id],
            )
            row = cursor.fetchone()
        return row[0] or "" if row else ""
    except Exception:
        return ""


def _get_likes(table: str, id_col: str, activity_id, user_id, challenge_id=None) -> tuple:
    """Returns (liked_by_me: int, likes_count: str)"""
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                f"SELECT COUNT({id_col}) FROM {table} WHERE {id_col} = %s AND riderID = %s",
                [activity_id, user_id],
            )
            liked = 1 if cursor.fetchone()[0] > 0 else 0

            if challenge_id:
                cursor.execute(
                    f"SELECT COUNT(riderID) FROM {table} WHERE {id_col} = %s AND eventID = %s",
                    [activity_id, challenge_id],
                )
            else:
                cursor.execute(
                    f"SELECT COUNT(riderID) FROM {table} WHERE {id_col} = %s",
                    [activity_id],
                )
            count = cursor.fetchone()[0] or 0
        return liked, str(count) if count > 0 else "0"
    except Exception as exc:
        logger.warning("_get_likes error: %s", exc)
        return 0, "0"


def _get_comment_count(activity_id, challenge_id: str, activity_mode: str) -> int:
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT COUNT(rider_id) FROM comment "
                "WHERE activity_id = %s AND eventID = %s AND activityMode = %s AND status = 1",
                [activity_id, challenge_id, activity_mode],
            )
            row = cursor.fetchone()
        return int(row[0]) if row else 0
    except Exception:
        return 0


def _get_vote_data(table: str, id_col: str, activity_id, user_id, challenge_id: str) -> dict:
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                f"SELECT COUNT(id) FROM {table} WHERE eventID = %s AND riderID = %s AND {id_col} = %s AND status = 1 AND rating > 0",
                [challenge_id, user_id, activity_id],
            )
            voted = 1 if cursor.fetchone()[0] > 0 else 0

            cursor.execute(
                f"SELECT COUNT(id) FROM {table} WHERE eventID = %s AND riderID = %s AND status = 1 AND rating > 0",
                [challenge_id, user_id],
            )
            my_count = cursor.fetchone()[0] or 0

            cursor.execute(
                f"SELECT COUNT(id) FROM {table} WHERE eventID = %s AND {id_col} = %s AND status = 1 AND rating > 0",
                [challenge_id, activity_id],
            )
            vote_count = cursor.fetchone()[0] or 0

        return {"voted": voted, "myVotedCount": my_count, "voteCount": vote_count}
    except Exception:
        return {"voted": 0, "myVotedCount": 0, "voteCount": 0}


def _get_swg_location_tags(activity_id, rider_id, category: str) -> dict:
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT state, district, taluk, village, otherVillage, taggedPostCategories, co_owner, postedFilesPath "
                "FROM SWG_tagged_posts WHERE activityID = %s AND memberID = %s AND status = 1 AND category = %s LIMIT 1",
                [activity_id, rider_id, category],
            )
            row = cursor.fetchone()
        if row:
            village = row[4] if row[3] == "other" else row[3]
            return {
                "locationTags":      f"{row[0]}, {row[1]}, {row[2]}, {village}",
                "taggedCategories":  row[5] or "",
                "co_owner":          row[6] or "",
                "postedFilesPath":   row[7] or "",
            }
    except Exception as exc:
        logger.warning("_get_swg_location_tags error: %s", exc)
    return {}


def _parse_posted_files(raw) -> list:
    """Mirrors PHP unserialize($postedFilesPath) — try JSON first."""
    if not raw:
        return []
    try:
        return json.loads(raw)
    except (ValueError, TypeError):
        return []


def _format_date(dt) -> str:
    if not dt:
        return ""
    try:
        if hasattr(dt, "strftime"):
            return dt.strftime("%d %b %Y %I:%M %p")
        return datetime.strptime(str(dt), "%Y-%m-%d %H:%M:%S").strftime("%d %b %Y %I:%M %p")
    except Exception:
        return str(dt)


# ---------------------------------------------------------------------------
# Row enrichment
# ---------------------------------------------------------------------------

def _enrich_row(row: dict, user_id, whichapp: str) -> dict | None:
    """
    Enrich a single result row based on activityMode.
    Returns enriched dict or None if mode should be skipped.
    """
    mode         = row.get("activityMode", "")
    activity_id  = row.get("activityID")
    challenge_id = str(row.get("challengeID", "") or "")
    rider_id     = row.get("riderID")

    # fotolity and videoPosts are commented out in PHP — skip
    if mode in ("fotolity", "videoPosts"):
        return None

    profile       = _get_profile(rider_id)
    challenge_name = _get_challenge_name(challenge_id)
    activity_title = str(row.get("activityTitle", "") or "")

    rep = {
        "rider_id":        rider_id,
        "challengeID":     challenge_id,
        "activityID":      activity_id,
        "category":        mode,
        "timelineCardType":"post",
        "challengeName":   activity_title if len(activity_title) > 2 else challenge_name,
        "title":           activity_title,
        "description":     str(row.get("description", "") or ""),
        "activityDate":    _format_date(row.get("created_date")),
        "name":            f"{profile['firstName']} {profile['lastName']}".strip(),
        "mobileNumber":    profile["mobileNumber"],
        "profileUrl":      profile["profileUrl"],
        "profileUrlStatus":1 if profile["profileUrl"] else 0,
        "imageURL":        "",
        "imageStatus":     0,
        "voteEnable":      0,
    }

    if mode == "textStory":
        liked, likes_count = _get_likes("textFeedActivities", "activityID", activity_id, user_id)
        comment_count      = _get_comment_count(activity_id, challenge_id, "textStory")
        vote_data          = _get_vote_data("textFeedVote", "activityID", activity_id, user_id, challenge_id)

        share_url = SHARE_URLS.get(("swagraam", "textStory"), "") if whichapp == "swagraam" else ""
        rep.update({
            "likeCount":    likes_count,
            "likedbyme":    liked,
            "commentCount": comment_count,
            "shareURL":     share_url,
            **vote_data,
        })

        if whichapp == "swagraam":
            tags = _get_swg_location_tags(activity_id, rider_id, "textStory")
            rep.update({
                "locationTags":     tags.get("locationTags", ""),
                "taggedCategories": tags.get("taggedCategories", ""),
                "co_owner":         tags.get("co_owner", ""),
            })

    elif mode == "mivPosts":
        liked, likes_count = _get_likes("mivFeedActivities", "activityID", activity_id, user_id, challenge_id)
        comment_count      = _get_comment_count(activity_id, challenge_id, "mivPosts")
        vote_data          = _get_vote_data("textFeedVote", "activityID", activity_id, user_id, challenge_id)

        share_url = SHARE_URLS.get((whichapp, "mivPosts"), SHARE_URLS.get(("default", "mivPosts"), ""))
        rep.update({
            "likeCount":    likes_count,
            "likedbyme":    liked,
            "commentCount": comment_count,
            "shareURL":     share_url,
            **vote_data,
        })

        if whichapp == "swagraam":
            tags = _get_swg_location_tags(activity_id, rider_id, "mivPosts")
            rep.update({
                "locationTags":     tags.get("locationTags", ""),
                "taggedCategories": tags.get("taggedCategories", ""),
                "imagesVideos":     _parse_posted_files(tags.get("postedFilesPath", "")),
                "co_owner":         tags.get("co_owner", ""),
            })
        else:
            rep["imagesVideos"] = _parse_posted_files(row.get("postedFilesPath", ""))

    return rep


# ---------------------------------------------------------------------------
# Main service entry point
# ---------------------------------------------------------------------------

def search_posts(
    whichapp: str,
    rider_id: int,
    event_id: str,
    department_id: str,
    label1: str, label2: str, label3: str, label4: str, label5: str,
    open_search: str,
    page: int,
) -> dict:
    """
    Main orchestrator for searchPosts.
    Returns {totalCount, followresultStatus}
    """
    start = 0 if page <= 1 else (page - 1) * PAGE_LIMIT
    words = open_search.split() if open_search else []

    # Resolve event IDs
    if not event_id:
        event_ids = _get_rider_event_ids(rider_id)
    else:
        event_ids = [event_id]

    if not event_ids:
        return {"totalCount": 0, "followresultStatus": []}

    # Build filters
    label_filter = _build_label_filter(label1, label2, label3, label4)
    tags_filter  = _build_tags_filter(label5)

    # Fetch rows
    if whichapp == "swagraam":
        rec_i, rec_it = _build_search_filter_swg(open_search, words)
        rows, total   = _fetch_swagraam_posts(event_ids, label_filter, tags_filter, rec_i, rec_it, start)
    elif whichapp in POSTS_TABLE_APPS:
        rec_i = _build_search_filter_posts(open_search)
        rows, total = _fetch_posts_table(event_ids, label_filter, tags_filter, rec_i, start)
    else:
        return {"totalCount": 0, "followresultStatus": []}

    # Enrich rows
    result = []
    for row in rows:
        enriched = _enrich_row(row, rider_id, whichapp)
        if enriched:
            result.append(enriched)

    # Sort by activityDate DESC (mirrors PHP usort + array_reverse)
    def _sort_key(item):
        d = item.get("activityDate", "")
        try:
            return datetime.strptime(d, "%d %b %Y %I:%M %p")
        except (ValueError, TypeError):
            return datetime.min

    result.sort(key=_sort_key, reverse=True)

    return {
        "totalCount":         total,
        "followresultStatus": result,
    }
