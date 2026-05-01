"""
timeline_activity_service.py
Handles key=myActivities / leaderBoard — fetches paginated activity list,
enriches each card with images/likes/comments, builds aggregate cards.
Mirrors the main while-loop + aggregate logic in timelineActivitiesV20.php.
"""

import random
import logging
from datetime import datetime
from django.db import connection

from .timeline_constants import (
    ICON_ACTIVITY_MAP, MULTI_IMAGE_MAP, AGGREGATE_MODES, PLANK_MODES,
    ASHTA_BG_IMAGES, ASHTA_IMAGES, ASHTA_IMAGES_CHAUKA,
    HISTOGRAM_IMAGES, STAIR_FALLBACK_IMAGE, IMAGE_PATH, AWS_PATH,
    AGGREGATE_SUMMARY_IMAGE, WORD_GAME_AGGREGATE_IMAGE,
    HANGMAN_IMAGE, BULLS_BEARS_IMAGE, WRIDL_IMAGE,
    EXCLUDED_MODES, PAGE_LIMIT,
)
from .timeline_helpers import (
    get_name_image, get_challenge_name,
    get_like_count, get_liked_by_user, get_comment_count, get_report_count,
    get_department_dates, elapsed_to_seconds, timeformat, get_word_game_stats,
)

logger = logging.getLogger(__name__)

# Activity modes that are excluded from the main feed query
_EXCLUDED_IN = "','".join(EXCLUDED_MODES)

# ---------------------------------------------------------------------------
# Activity filter clause builder  (mirrors PHP $chaQu logic)
# ---------------------------------------------------------------------------

PLANK_IN = (
    "'Plank','Elbow Plank','Basic Plank','Elevated Side Plank',"
    "'Plank Leg Raise','Plank Arm Reach','Side Plank',"
    "'Side Plank Knee Tuck(1)','Side Plank Leg Lift',"
    "'Side Plank Knee Tuck(2)','Reverse Plank'"
)


def _build_activity_filter(activity: str) -> str:
    """Returns the SQL WHERE fragment for the activity filter."""
    if activity in ("Walking", "Steps"):
        return "AND activityMode IN ('Walking','histogram','Steps')"
    if activity == "Plank":
        return f"AND activityMode IN ({PLANK_IN})"
    if activity in ("All", ""):
        return ""
    return f"AND activityMode IN ('{activity}')"


def _build_date_filter(department_id: str) -> str:
    """Returns the SQL WHERE fragment for the department date range."""
    if not department_id:
        return ""
    dept = get_department_dates(department_id)
    if dept.get("stateDate") and dept.get("endDate"):
        return (
            f"AND (DATE(activityDate) >= DATE('{dept['stateDate']}') "
            f"AND DATE(activityDate) <= DATE('{dept['endDate']}'))"
        )
    return ""


# ---------------------------------------------------------------------------
# Main activity query
# ---------------------------------------------------------------------------

def fetch_activities(rider_id: int, activity: str, department_id: str, page: int) -> list:
    """
    Fetches paginated activity rows from one50activites.
    Mirrors the PHP $query + $query_cN construction.
    """
    if activity == "Quiz":
        activity = "quizResult"

    activity_filter = _build_activity_filter(activity)
    date_filter     = _build_date_filter(department_id)

    start = 0 if page <= 1 else (page - 1) * PAGE_LIMIT

    sql = f"""
        SELECT
            id, rider_id, challengeID, activityID,
            IF(TIME_TO_SEC(movingTime)>0, movingTime, elapsedTime) AS elapsedTime,
            speed,
            IF(mavgspeed>0, mavgspeed, avgspeed) AS avgspeed,
            distance, activityMode, accessType, mapRestrict, dataRestrict,
            description, activityName,
            DATE_FORMAT(activityDate, '%d-%b-%y') AS rideDate,
            DATE_FORMAT(activityDate, '%r')        AS rideTime,
            activityImage, activityDate, oppRiderID, goals, moves,
            matchID, analysisDuration, analysisDistance, analysisSpeed, analysisTime,
            activityBased, pace, sets, aiFlag, syncType, timelineCardType,
            matchResult, rounds, myScore, oppScore,
            pedoCount AS pedSteps
        FROM one50activites
        WHERE rider_id = %s
          AND status = 1
          AND activityMode NOT IN ('{_EXCLUDED_IN}')
          {activity_filter}
          {date_filter}
        ORDER BY activityDate DESC
        LIMIT %s OFFSET %s
    """
    try:
        with connection.cursor() as cursor:
            cursor.execute(sql, [rider_id, PAGE_LIMIT, start])
            columns = [col[0] for col in cursor.description]
            rows    = cursor.fetchall()
        return [dict(zip(columns, row)) for row in rows]
    except Exception as exc:
        logger.error("fetch_activities error: %s", exc)
        return []


# ---------------------------------------------------------------------------
# Image resolution helpers
# ---------------------------------------------------------------------------

def _resolve_images(row: dict) -> list:
    """
    Builds the activityImages list for a row.
    Mirrors the PHP image extraction block exactly:
    1. Surya Namaskar always prepends its card image
    2. activityImage CSV filenames are appended (using IMAGE_PATH prefix)
    3. Stair Climbing / Ashta Chamma get fallback images if still empty
    4. Cycling/Running/Walking/histogram/carrom/Chess get histogram card if timelineCardType=histogram
    5. Other modes get fallback from MULTI_IMAGE_MAP if still empty
    6. TimeBased activities get plank fallback if still empty
    """
    mode           = row.get("activityMode", "")
    timeline_type  = row.get("timelineCardType", "")
    activity_image = row.get("activityImage", "") or ""
    multi_image    = []

    # Step 1: Surya Namaskar always gets its card image first
    if mode == "Surya Namaskar":
        multi_image.append(MULTI_IMAGE_MAP.get("Surya Namaskar", ""))

    # Step 2: Append activityImage CSV filenames (PHP: getimagesize check skipped — trust DB)
    if activity_image:
        for img_file in filter(None, activity_image.split(",")):
            img_file = img_file.strip()
            if img_file:
                multi_image.append(IMAGE_PATH + img_file)

    # Step 3: Stair Climbing fallback
    if mode == "Stair Climbing" and not multi_image:
        multi_image.append(STAIR_FALLBACK_IMAGE)

    # Step 4: Ashta Chamma fallback
    elif mode == "Ashta Chamma" and not multi_image:
        if row.get("challengeID") == "ASHTA022036":
            multi_image.append(IMAGE_PATH + random.choice(ASHTA_IMAGES_CHAUKA))
        else:
            multi_image.append(IMAGE_PATH + random.choice(ASHTA_IMAGES))

    # Step 5: Histogram cards for Cycling/Running/Walking/histogram/carrom/Chess
    if mode in ("Cycling", "Running", "Walking", "histogram", "carrom", "Chess"):
        if timeline_type == "histogram":
            img = HISTOGRAM_IMAGES.get(mode)
            if img:
                multi_image.append(img)
    else:
        # Step 6: Other modes — fallback from MULTI_IMAGE_MAP if still empty
        if not multi_image:
            if timeline_type == "histogram" and mode == "Steps":
                multi_image.append("https://cykul.in/app/lifeCykul/images/icon/Step-On-Card-ii(784x500).jpg")
            elif row.get("description") == "Referral Bonus for 5 users" and mode == "Steps":
                multi_image.append("https://cykul.in/dashboard/leagueAutomation/departments/congragulations_referral_bonus.jpeg")
            elif row.get("description") == "Registration Referral Bonus" and mode == "Steps":
                multi_image.append("https://cykul.in/dashboard/leagueAutomation/departments/congragulations_5000_referral_bonus.jpg")
            else:
                fallback = MULTI_IMAGE_MAP.get(mode)
                if fallback:
                    multi_image.append(fallback)

    # Step 7: TimeBased plank fallback
    if row.get("activityBased") == "TimeBased" and not multi_image:
        multi_image.append(IMAGE_PATH + "plank_image.png")

    return multi_image


# ---------------------------------------------------------------------------
# Per-row card enrichment
# ---------------------------------------------------------------------------

def enrich_activity_row(row: dict, user_id, key: str) -> dict:
    """
    Adds name, profileUrl, likes, comments, images, calories, icon etc.
    Mirrors the PHP while-loop body.
    """
    activity_id = row.get("activityID")
    mode        = row.get("activityMode", "")
    challenge_id = row.get("challengeID", "") or ""

    # Profile
    profile = get_name_image(row["rider_id"])
    row["name"]         = f"{profile['firstName']} {profile['lastName']}".strip()
    row["profileUrl"]   = profile["profileUrl"]
    row["mobileNumber"] = profile["mobileNumber"]
    row["category"]     = "activity"
    row["activityDetails"] = []

    # Challenge name
    ch = get_challenge_name(challenge_id)
    row["ChallengeName"] = ch["rideName"]

    # Likes / comments / report
    row["likeCount"]    = get_like_count(activity_id)
    row["likedbyme"]    = get_liked_by_user(activity_id, user_id)
    row["commentCount"] = get_comment_count(activity_id)
    row["reportCount"]  = get_report_count(activity_id)

    # Images
    row["activityImages"] = _resolve_images(row)

    # Calories (only Stair Climbing)
    if mode == "Stair Climbing":
        steps = float(row.get("distance") or 0)
        row["calories"] = str(steps * 0.17)
    else:
        row["calories"] = "0"

    # Activity icon
    icon = ICON_ACTIVITY_MAP.get(mode, "")
    row["activityIcon"] = icon or (ICON_ACTIVITY_MAP.get("Plank", ""))

    # Analysis arrays
    row["analysisDuration2"] = str(row.get("analysisDuration") or "").split(",")
    row["analysisDistance2"] = str(row.get("analysisDistance") or "").split(",")
    row["analysisSpeed2"]    = str(row.get("analysisSpeed") or "").split(",")
    row["analysisTime2"]     = str(row.get("analysisTime") or "").split(",")

    row["errorText"] = (
        "Sorry, the details of this activity are yet to be synchronized on the server. "
        "This may take a day or two. Please check back tomorrow."
    )
    row["Flagdescription"] = (
        "This activity is truly extraordinary OR may be something went wrong. "
        "Either way our AI engine has flagged it for an additional review which will be completed and informed you soon!"
    )

    # Versus / webUrl for board games
    row["versus"] = row["webUrl"] = ""
    opp_rider_id = row.get("oppRiderID")

    if mode == "Ashta Chamma":
        opp_profile = get_name_image(opp_rider_id) if opp_rider_id else {}
        row["versus"]          = f"{profile['firstName']} vs {opp_profile.get('firstName', '')}"
        row["webUrl"]          = "https://cykul.in/app/lifeCykul/webservice/ashtachamma/defaultScoreCard.php"
        row["oppname"]         = opp_profile.get("firstName", "")
        row["oppprofileUrl"]   = opp_profile.get("profileUrl", "")
        row["backgroundImage"] = random.choice(ASHTA_BG_IMAGES)

    elif mode == "carrom":
        opp_profile = get_name_image(opp_rider_id) if opp_rider_id else {}
        row["category"]      = mode
        row["oppprofileUrl"] = opp_profile.get("profileUrl", "")
        row["oppname"]       = opp_profile.get("firstName", "")
        row["coverImg"]      = ch["rideBanner"]
        row["Joined"]        = "Yes"
        row["backgroundImage"] = (
            "https://cykul.in/app/lifeCykul/images/triggers/carrom_challenge-black-2.jpg"
            if row.get("timelineCardType") == "fixture"
            else "https://cykul.in/app/lifeCykul/images/triggers/Carrom-Challenge-purple.jpg"
        )

    elif mode == "Chess":
        opp_profile = get_name_image(opp_rider_id) if opp_rider_id else {}
        row["category"]        = mode
        row["oppprofileUrl"]   = opp_profile.get("profileUrl", "")
        row["oppname"]         = opp_profile.get("firstName", "")
        row["coverImg"]        = ch["rideBanner"]
        row["Joined"]          = "Yes"
        row["backgroundImage"] = "https://cykul.in/app/lifeCykul/images/triggers/Chess-Backgrounds-Timeline-Card3-V1(784x500).jpg"
        row["ChallengeName"]   = "CHESS TOURNAMENT"

    return row


# ---------------------------------------------------------------------------
# Special card builders
# ---------------------------------------------------------------------------

def _social_counts(row: dict, user_id) -> dict:
    """Attach like/comment counts to a special card dict."""
    activity_id = row.get("activityID")
    row["likeCount"]    = get_like_count(activity_id)
    row["likedbyme"]    = get_liked_by_user(activity_id, user_id)
    row["commentCount"] = get_comment_count(activity_id)
    return row


def build_greeting_card(row: dict, user_id) -> dict:
    """
    Mirrors PHP greeting card block.
    Uses activityImage CSV first image + AWS path images.
    companyLogo comes from getNameImage(challengeID) profileUrl.
    """
    profile = get_name_image(row["rider_id"])
    # Company logo: PHP calls getNameImage($responseData['challengeID'])
    org_profile = get_name_image(row.get("challengeID") or 0)
    company_logo = org_profile.get("profileUrl") or "https://cykul.com/webservices/wishCards/assets/images/cards/notification_logo.jpg"

    # Images: first image from CSV, then AWS path images
    act_img = row.get("activityImage", "") or ""
    images = []
    parts = list(filter(None, act_img.split(",")))
    if parts:
        images.append(parts[0])  # first image raw (greeting uses raw URL)
    for img in parts:
        img = img.strip()
        if img:
            full = AWS_PATH + img
            if full not in images:
                images.append(full)

    rep = {
        "id":              row["id"],
        "category":        row["activityMode"],
        "challengeName":   row.get("description", ""),
        "coverImg":        act_img,
        "timelineCardType":row.get("timelineCardType", ""),
        "rider_id":        row["rider_id"],
        "activityID":      row.get("activityID"),
        "activityDate":    row.get("activityDate"),
        "rideDate":        row.get("rideDate"),
        "rideTime":        row.get("rideTime"),
        "challengeID":     row.get("visibilityType"),   # PHP uses visibilityType here
        "name":            f"{profile['firstName']} {profile['lastName']}".strip(),
        "mobileNumber":    profile["mobileNumber"],
        "profileUrl":      profile["profileUrl"],
        "profileUrlStatus":1 if profile["profileUrl"] else 0,
        "organisation":    profile["organization"],
        "happyMoment":     "Happy Moment",
        "companyLogo":     company_logo,
        "activityImages":  images,
        "Joined":          "Yes",
    }
    return _social_counts(rep, user_id)


def build_send_a_card(row: dict, user_id) -> dict:
    """
    Mirrors PHP sendaCard block.
    Fetches masterLeague → rideLogo for companyLogo.
    quality field = "{username} you are so <b>{matchResult}</b>"
    """
    profile  = get_name_image(row["rider_id"])
    username = f"{profile['firstName']} {profile['lastName']}".strip()
    ch       = get_challenge_name(row.get("challengeID", "") or "")

    # masterLeague → rideLogo lookup
    master_league = ch.get("masterLeague", "")
    company_logo  = "https://cykul.com/webservices/wishCards/assets/images/cards/notification_logo.jpg"
    league_name   = "LifeCykul"
    if master_league:
        master_ch = get_challenge_name(master_league)
        if master_ch.get("rideLogo"):
            company_logo = master_ch["rideLogo"]
        if master_ch.get("rideName"):
            league_name = master_ch["rideName"]

    # Images: first image from CSV + AWS path images
    act_img = row.get("activityImage", "") or ""
    images  = []
    parts   = list(filter(None, act_img.split(",")))
    if parts:
        images.append(parts[0])
    for img in parts:
        img = img.strip()
        if img:
            full = AWS_PATH + img
            if full not in images:
                images.append(full)

    rep = {
        "id":              row["id"],
        "category":        row["activityMode"],
        "challengeName":   row.get("description", ""),
        "coverImg":        act_img,
        "timelineCardType":row.get("timelineCardType", ""),
        "rider_id":        row["rider_id"],
        "activityID":      row.get("activityID"),
        "description":     row.get("description", ""),
        "activityDate":    row.get("activityDate"),
        "rideDate":        row.get("rideDate"),
        "rideTime":        row.get("rideTime"),
        "challengeID":     row.get("challengeID"),
        "name":            league_name if league_name else "LifeCykul",
        "mobileNumber":    profile["mobileNumber"],
        "profileUrl":      profile["profileUrl"],
        "profileUrlStatus":1 if profile["profileUrl"] else 0,
        "organisation":    profile["organization"],
        "happyMoment":     "Happy Moment",
        "companyLogo":     company_logo,
        "quality":         f"{username} you are so <b>{row.get('matchResult', '')}</b>",
        "activityImages":  images,
        "Joined":          "Yes",
    }
    return _social_counts(rep, user_id)


def build_quiz_card(row: dict, user_id) -> dict:
    """
    Mirrors PHP quizResult block.
    activityImages = first image from activityImage CSV.
    """
    profile = get_name_image(row["rider_id"])
    points  = row.get("myScore", "0")
    cid     = row.get("challengeID", "")

    act_img = row.get("activityImage", "") or ""
    images  = []
    parts   = list(filter(None, act_img.split(",")))
    if parts:
        images.append(parts[0])
    for img in parts:
        img = img.strip()
        if img:
            full = AWS_PATH + img
            if full not in images:
                images.append(full)

    rep = {
        "id":              row["id"],
        "category":        row["activityMode"],
        "challengeName":   row.get("description", ""),
        "coverImg":        act_img,
        "timelineCardType":row.get("timelineCardType", ""),
        "rider_id":        row["rider_id"],
        "activityID":      row.get("activityID"),
        "points":          points,
        "description":     "just took this Quiz & scored",
        "line2":           f"{points} %" if cid == "XPAAS79230531095712" else f"{points} Points",
        "activityDate":    row.get("activityDate"),
        "rideDate":        row.get("rideDate"),
        "rideTime":        row.get("rideTime"),
        "challengeID":     row.get("visibilityType"),   # PHP uses visibilityType here
        "name":            f"{profile['firstName']} {profile['lastName']}".strip(),
        "mobileNumber":    profile["mobileNumber"],
        "profileUrl":      profile["profileUrl"],
        "profileUrlStatus":1 if profile["profileUrl"] else 0,
        "activityImages":  images,
        "Joined":          "Yes",
    }
    return _social_counts(rep, user_id)


def build_word_game_card(row: dict, user_id) -> dict:
    """
    Mirrors PHP wordGames block.
    Queries wridlResult/wordGames table for real successRate.
    wordGames cards go into aggregateCardsWG — NOT directly to resultStatus.
    """
    game_type    = row.get("timelineCardType", "")
    ch           = get_challenge_name(row.get("challengeID", "") or "")
    profile      = get_name_image(row["rider_id"])
    rounds       = int(row.get("rounds") or 1) or 1
    moves        = int(row.get("moves") or 0)

    # Fetch real stats from DB
    act_date_str = ""
    act_date = row.get("activityDate")
    if act_date:
        try:
            if hasattr(act_date, "strftime"):
                act_date_str = act_date.strftime("%Y-%m-%d")
            else:
                from datetime import datetime as _dt
                act_date_str = str(act_date)[:10]
        except Exception:
            act_date_str = str(act_date)[:10]

    stats = get_word_game_stats(row["rider_id"], act_date_str, game_type)

    if game_type == "hangman":
        card_image = [HANGMAN_IMAGE]
    elif game_type == "bullsnbears":
        card_image = [BULLS_BEARS_IMAGE]
    else:
        card_image = []

    rep = {
        "id":              row["id"],
        "category":        game_type,           # PHP uses timelineCardType as category
        "challengeName":   row.get("description", ""),
        "coverImg":        row.get("activityImage", ""),
        "timelineCardType":game_type,
        "rider_id":        row["rider_id"],
        "activityID":      row.get("activityID"),
        "wordsPlayed":     rounds,
        "avgAttemps":      moves / rounds,
        "successRate":     stats["successRate"],
        "points":          row.get("myScore", "0"),
        "description":     f"has participated in {ch['rideName']} and scored",
        "activityDate":    row.get("activityDate"),
        "rideDate":        row.get("rideDate"),
        "rideTime":        row.get("rideTime"),
        "challengeID":     row.get("challengeID"),
        "name":            f"{profile['firstName']} {profile['lastName']}".strip(),
        "mobileNumber":    profile["mobileNumber"],
        "profileUrl":      profile["profileUrl"],
        "profileUrlStatus":1 if profile["profileUrl"] else 0,
        "activityImages":  card_image,
        "Joined":          "Yes",
    }
    return _social_counts(rep, user_id)


def build_wridl_card(row: dict, user_id) -> dict:
    """
    Mirrors PHP wridlResult block.
    NOTE: PHP comments out $resultStatus[] = $rep — wridlResult is built but NOT added to feed.
    We build it for completeness but caller must NOT add it to resultStatus.
    """
    profile  = get_name_image(row["rider_id"])
    ch       = get_challenge_name(row.get("challengeID", "") or "")
    rounds   = int(row.get("rounds") or 1) or 1
    moves    = int(row.get("moves") or 0)

    act_date_str = str(row.get("activityDate", ""))[:10]
    stats = get_word_game_stats(row["rider_id"], act_date_str, "wridlResult")

    rep = {
        "id":              row["id"],
        "category":        row["activityMode"],
        "challengeName":   row.get("description", ""),
        "coverImg":        row.get("activityImage", ""),
        "timelineCardType":row.get("timelineCardType", ""),
        "rider_id":        row["rider_id"],
        "activityID":      row.get("activityID"),
        "wordsPlayed":     rounds,
        "avgAttemps":      moves / rounds,
        "successRate":     stats["successRate"],
        "points":          row.get("myScore", "0"),
        "description":     f"has participated in {ch['rideName']} and scored",
        "activityDate":    row.get("activityDate"),
        "rideDate":        row.get("rideDate"),
        "rideTime":        row.get("rideTime"),
        "challengeID":     row.get("challengeID"),
        "name":            f"{profile['firstName']} {profile['lastName']}".strip(),
        "mobileNumber":    profile["mobileNumber"],
        "profileUrl":      profile["profileUrl"],
        "profileUrlStatus":1 if profile["profileUrl"] else 0,
        "activityImages":  [WRIDL_IMAGE],   # PHP hardcodes wridl_dummy.jpg
        "Joined":          "Yes",
    }
    return _social_counts(rep, user_id)


# ---------------------------------------------------------------------------
# Aggregate card builder  (mirrors PHP aggregateCards block)
# ---------------------------------------------------------------------------

def build_aggregate_cards(aggregate_map: dict) -> list:
    """
    Groups plank/squat/pushup activities by date into aggregate workout cards.
    aggregate_map = { rideDate: [row, row, ...] }
    """
    result = []
    for ride_date, cards in aggregate_map.items():
        if len(cards) > 1:
            summary = {"Plank": [], "Flat Foot Squat": [], "Push-Ups": []}
            for card in cards:
                secs = elapsed_to_seconds(card.get("elapsedTime"))
                mode = card.get("activityMode", "")
                if mode in PLANK_MODES:
                    summary["Plank"].append(secs)
                elif mode == "Flat Foot Squat":
                    summary["Flat Foot Squat"].append(secs)
                elif mode == "Push-Ups":
                    summary["Push-Ups"].append(secs)

            temp = {}
            for k, v in summary.items():
                formatted = timeformat(sum(v))
                if formatted != "00:00:00":
                    temp[k] = formatted
            temp["activityImage"] = AGGREGATE_SUMMARY_IMAGE

            # Aggregate likes/comments across all activity IDs
            act_ids = [str(c.get("activityID")) for c in cards if c.get("activityID")]
            if act_ids:
                ids_csv = ",".join(act_ids)
                try:
                    with connection.cursor() as cursor:
                        cursor.execute(
                            f"SELECT COUNT(DISTINCT rider_id) FROM likes WHERE activity_id IN ({ids_csv}) AND status=1"
                        )
                        temp["likeCount"] = cursor.fetchone()[0] or 0
                        cursor.execute(
                            f"SELECT COUNT(rider_id) FROM comment WHERE activity_id IN ({ids_csv}) AND status=1"
                        )
                        temp["commentCount"] = cursor.fetchone()[0] or 0
                except Exception as exc:
                    logger.warning("aggregate likes error: %s", exc)
                    temp["likeCount"] = temp["commentCount"] = 0

            agg_entry = {
                "category":           "aggregatecards",
                "activityDate":       cards[0].get("activityDate"),
                "rider_id":           cards[0].get("rider_id"),
                "aggregatecardslist": [temp] + cards,
            }
            result.append(agg_entry)
        else:
            result.append(cards[0])
    return result


# ---------------------------------------------------------------------------
# Word-game aggregate card builder  (mirrors PHP aggregateCardsWG block)
# ---------------------------------------------------------------------------

def build_word_game_aggregate_cards(agg_wg_map: dict, user_id) -> list:
    """
    Groups word-game cards by rider_id → rideDate.
    Mirrors PHP aggregateCardsWG block.
    agg_wg_map = { rider_id: { rideDate: [card, ...] } }
    """
    result = []
    for rider_id, date_map in agg_wg_map.items():
        for ride_date, cards in date_map.items():
            if len(cards) > 1:
                temp = {}
                for card in cards:
                    cat = card.get("category", "")
                    pts = int(card.get("points") or 0)
                    key = "Bulls & Bears" if cat == "bullsnbears" else cat
                    temp[key] = temp.get(key, 0) + pts

                temp["activityImage"] = WORD_GAME_AGGREGATE_IMAGE
                temp["likedbyme"]     = 0
                temp["likeCount"]     = 0
                temp["commentCount"]  = 0

                # Aggregate likes/comments across all activity IDs
                act_ids = [str(c.get("activityID")) for c in cards if c.get("activityID")]
                if act_ids:
                    ids_csv = ",".join(act_ids)
                    try:
                        with connection.cursor() as cursor:
                            cursor.execute(
                                f"SELECT COUNT(DISTINCT rider_id) FROM likes WHERE activity_id IN ({ids_csv}) AND status=1"
                            )
                            temp["likeCount"] = cursor.fetchone()[0] or 0
                            cursor.execute(
                                f"SELECT COUNT(rider_id) FROM comment WHERE activity_id IN ({ids_csv}) AND status=1"
                            )
                            temp["commentCount"] = cursor.fetchone()[0] or 0
                    except Exception as exc:
                        logger.warning("word-game aggregate likes error: %s", exc)

                agg_entry = {
                    "category":               "aggregatecardsWG",
                    "activityDate":           cards[0].get("activityDate"),
                    "rider_id":               rider_id,
                    "aggregatecardsGamelist": [temp] + cards,
                }
                result.append(agg_entry)
            else:
                result.append(cards[0])
    return result


# ---------------------------------------------------------------------------
# Main service entry point
# ---------------------------------------------------------------------------

def get_activity_list(rider_id: int, activity: str, department_id: str,
                      page: int, user_id, key: str) -> dict:
    """
    Fetches and enriches the activity list for myActivities / leaderBoard / menu.
    Mirrors the PHP while-loop routing exactly:

    leaderBoard key:
      - greeting  → SKIP (PHP: empty if block)
      - quizResult → SKIP (PHP: empty if block)
      - all others → push to resultStatus (including aggregate modes)

    myActivities / menu key:
      - greeting  → build special card → push to resultStatus
      - sendaCard → build special card → push to resultStatus
      - quizResult → build special card → push to resultStatus
      - wordGames → build card → push to aggregateCardsWG (NOT resultStatus)
      - wridlResult → build card but DO NOT push (PHP comments out $resultStatus[])
      - aggregate modes (Plank/Squat/PushUp) → push to aggregateCards by rideDate
      - all others → push to resultStatus
    """
    rows = fetch_activities(rider_id, activity, department_id, page)
    if not rows:
        return {"count": 0, "resultStatus": [], "respText": "Sorry! no activities found."}

    result_status = []
    aggregate_map = {}    # { rideDate: [rows] }  for workout aggregate cards
    agg_wg_map    = {}    # { rider_id: { rideDate: [rows] } }  for word-game aggregate

    for row in rows:
        mode = row.get("activityMode", "")

        # ---- greeting ----
        if mode == "greeting":
            if key == "leaderBoard":
                pass  # PHP: empty if block — skip
            else:
                result_status.append(build_greeting_card(row, user_id))
            continue

        # ---- sendaCard ----
        if mode == "sendaCard":
            if key == "leaderBoard":
                pass  # PHP: sendaCard not in the leaderBoard skip list, but it falls through
                      # to the else branch which checks for greeting/sendaCard/quizResult/wordGames
                      # and skips them — so skip for leaderBoard too
            else:
                result_status.append(build_send_a_card(row, user_id))
            continue

        # ---- quizResult ----
        if mode == "quizResult":
            if key == "leaderBoard":
                pass  # PHP: empty if block — skip
            else:
                result_status.append(build_quiz_card(row, user_id))
            continue

        # ---- wordGames ----
        if mode == "wordGames":
            card = build_word_game_card(row, user_id)
            # PHP: goes into aggregateCardsWG, NOT resultStatus
            rid = row["rider_id"]
            rd  = row.get("rideDate", "")
            agg_wg_map.setdefault(rid, {}).setdefault(rd, []).append(card)
            continue

        # ---- wridlResult ----
        if mode == "wridlResult":
            # PHP builds the card but $resultStatus[] = $rep is commented out
            build_wridl_card(row, user_id)  # build but discard
            continue

        # ---- Regular activity enrichment ----
        row = enrich_activity_row(row, user_id, key)

        if key == "leaderBoard":
            # PHP: push ALL non-greeting/non-quiz rows (including aggregate modes)
            result_status.append(row)
        else:
            # myActivities / menu
            if mode in AGGREGATE_MODES:
                rd = row.get("rideDate", "")
                aggregate_map.setdefault(rd, []).append(row)
            else:
                result_status.append(row)

    # Build aggregate workout cards (only for myActivities/menu)
    if key != "leaderBoard":
        result_status.extend(build_aggregate_cards(aggregate_map))
        # Build word-game aggregate cards
        result_status.extend(build_word_game_aggregate_cards(agg_wg_map, user_id))

    # Sort by activityDate DESC (mirrors PHP usort + array_reverse)
    def _sort_key(item):
        d = item.get("activityDate")
        if d is None:
            return datetime.min
        if isinstance(d, str):
            try:
                return datetime.strptime(d, "%Y-%m-%d %H:%M:%S")
            except ValueError:
                return datetime.min
        return d

    result_status.sort(key=_sort_key, reverse=True)

    return {
        "count":        len(result_status),
        "resultStatus": result_status,
        "respText":     "Sorry! no activities found.",
    }
