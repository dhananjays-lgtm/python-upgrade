# save_activity_service.py
import logging
import json
import os
import random
from datetime import datetime
from django.db import connection
from django.utils import timezone
logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

FOUNDATION_LEAGUES = {
    "MAYWK0119", "MAYRN0119", "MAYCY0119", "MAYPL0119",
    "MAYSC0119", "LCSN26052020", "LCPU26052020", "LCSQ26052020", "RUBIK050420",
}

FALLBACK_CHALLENGE = {
    "Walking":        "MAYWK0119",
    "Running":        "MAYRN0119",
    "Cycling":        "MAYCY0119",
    "Plank":          "MAYPL0119",
    "Surya Namaskar": "SURYA210321",
    "Push-Ups":       "LCPU26052020",
    "Flat Foot Squat":"LCSQ26052020",
    "Rubik's Cube":   "RUBIK050420",
    "Sudoku":         "CLCYOE1474086250708095212",
}

ACTIVITY_TABS_KEY = {
    "Walking":        "Walking",
    "Running":        "Run",
    "Cycling":        "Cycle",
    "Plank":          "Plank",
    "Stair Climbing": "Stair Climbing",
    "Surya Namaskar": "Surya Namaskar",
    "Push-Ups":       "Push-Ups",
    "Flat Foot Squat":"Flat Foot Squat",
    "Rubik's Cube":   "Rubik's Cube",
    "Sudoku":         "Sudoku",
}

PLANK_VARIANTS = {
    "Elbow Plank", "Basic Plank", "Elevated Side Plank",
    "Plank Leg Raise", "Plank Arm Reach", "Side Plank",
    "Side Plank Knee Tuck(1)", "Side Plank Leg Lift",
    "Side Plank Knee Tuck(2)", "Reverse Plank",
}

SPEED_CAPS = {"Walking": 10, "Running": 15, "Cycling": 40}

DEFAULT_ACTIVITY_IMAGES = {
    "Rubik's Cube":           "rubicks_activity.png",
    "Surya Namaskar":         "13-suryanamaskara.jpg",
    "Push-Ups":               "12-push-ups.jpg",
    "Flat Foot Squat":        "11-flat-foot-squats-3.jpg",
    "Plank":                  "plank_image.png",
    "Elbow Plank":            "01-elbow-plank-act.jpg",
    "Basic Plank":            "02-basic-plank-act.jpg",
    "Elevated Side Plank":    "04-elevated-side-plank-act.jpg",
    "Plank Leg Raise":        "05-plank-leg-raise-act.jpg",
    "Plank Arm Reach":        "06-plank-arm-reach-act.jpg",
    "Side Plank":             "03-side-plank-act.jpg",
    "Side Plank Knee Tuck(1)":"07-side-plank-knee-tuck1-act.jpg",
    "Side Plank Leg Lift":    "09-side-plank-leg-lift-act.jpg",
    "Side Plank Knee Tuck(2)":"08-side-plank-knee-tuck2-act.jpg",
    "Reverse Plank":          "10-reverse-plank-act.jpg",
    "Sudoku":                 "https://cykul.in/dashboard/leagueAutomation/timelinePOSTS/sudokuTimelinecard.png",
}

NO_LOCATION_MODES = {
    "Plank", "Surya Namaskar", "Flat Foot Squat", "Push-Ups",
    "Rubik's Cube", "Steps", "Stair Climbing",
} | PLANK_VARIANTS

ACTIVITY_DETAILS_URL = "http://cykul.in/app/lifeCykul/webservice/activityDetails/"
ALLOWED_IMAGE_EXTS   = {"jpeg", "jpg", "png", "gif"}
ALLOWED_IMAGE_MIMES  = {"image/png", "image/jpeg", "image/jpg"}


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _sanitize(value):
    """Mirrors PHP test_input()."""
    if not isinstance(value, str):
        value = str(value) if value is not None else ""
    return value.strip().replace("<", "").replace(">", "")


def _timeformat(seconds):
    """Mirrors PHP timeformat() — seconds to HH:MM:SS."""
    seconds = int(seconds or 0)
    h = seconds // 3600
    m = (seconds % 3600) // 60
    s = seconds % 60
    return f"{h:02d}:{m:02d}:{s:02d}"


def _seconds_from_time(time_str):
    """Mirrors PHP seconds_from_time() — HH:MM:SS to seconds."""
    try:
        parts = str(time_str).split(":")
        if len(parts) == 3:
            return int(parts[0]) * 3600 + int(parts[1]) * 60 + int(parts[2])
        if len(parts) == 2:
            return int(parts[0]) * 60 + int(parts[1])
    except (ValueError, TypeError):
        pass
    return 0


def _normalize_elapsed(value):
    """If time is MM:SS (5 chars), prepend 00:. Mirrors PHP strlen check."""
    s = str(value or "")
    if len(s) == 5:
        return "00:" + s
    return s


def _parse_date(value):
    """Parse date string to Y-m-d H:i:s format."""
    if not value:
        return None
    try:
        dt = datetime.strptime(str(value), "%Y-%m-%d %H:%M:%S")
        return dt.strftime("%Y-%m-%d %H:%M:%S")
    except ValueError:
        try:
            from dateutil import parser as dp
            return dp.parse(str(value)).strftime("%Y-%m-%d %H:%M:%S")
        except Exception:
            return str(value)


def _safe_json(value):
    """Parse JSON string or return empty list."""
    if not value:
        return []
    if isinstance(value, list):
        return value
    try:
        return json.loads(value)
    except (ValueError, TypeError):
        return []


def _trim_brackets(value):
    """Mirrors PHP trim($val, '[]')."""
    return str(value or "").strip("[]")


# ---------------------------------------------------------------------------
# DB helpers
# ---------------------------------------------------------------------------

def _get_challenge_id(rider_id, activity):
    """
    Mirrors PHP getChallengeID() — find most recently joined challenge
    that includes this activity in tabsOrder.
    """
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT m.challengeID FROM mychallenges AS m
                LEFT JOIN challenges150 AS c ON c.challengeID = m.challengeID
                WHERE m.rider_id = %s AND m.status = 1 AND c.status = 1
                  AND FIND_IN_SET(%s, c.tabsOrder)
                ORDER BY m.joinDate DESC LIMIT 1
                """,
                [rider_id, activity],
            )
            row = cursor.fetchone()
        return row[0] if row else ""
    except Exception as exc:
        logger.warning("_get_challenge_id error: %s", exc)
        return ""


def _check_and_join_challenge(rider_id, challenge_id):
    """
    Mirrors PHP checkMychallenge() — auto-join if not already in mychallenges.
    Only for rider_id > 4.
    """
    if int(rider_id or 0) <= 4:
        return
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT id FROM mychallenges WHERE rider_id=%s AND challengeID=%s AND status=1 LIMIT 1",
                [rider_id, challenge_id],
            )
            row = cursor.fetchone()
        if not row:
            with connection.cursor() as cursor:
                cursor.execute(
                    "INSERT INTO mychallenges (rider_id,challengeID,joinDate,paymentMode,status,regVia) "
                    "VALUES (%s,%s,%s,'saveActivity',1,'')",
                    [rider_id, challenge_id, timezone.now()],
                )
    except Exception as exc:
        logger.warning("_check_and_join_challenge error: %s", exc)


def _get_league_end_date(challenge_id):
    """Fetch endDate from challenges150."""
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT endDate FROM challenges150 WHERE challengeID=%s AND endDate!='' LIMIT 1",
                [challenge_id],
            )
            row = cursor.fetchone()
        return str(row[0]) if row and row[0] else ""
    except Exception as exc:
        logger.warning("_get_league_end_date error: %s", exc)
        return ""


def _get_rider_info(rider_id):
    """Fetch whichApp and emailID from registrations."""
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT whichApp, emailID FROM registrations WHERE rider_id=%s AND status=1 LIMIT 1",
                [rider_id],
            )
            row = cursor.fetchone()
        if row:
            return {"whichApp": row[0] or "", "emailID": row[1] or ""}
    except Exception as exc:
        logger.warning("_get_rider_info error: %s", exc)
    return {"whichApp": "", "emailID": ""}


def _get_rider_id_from_mobile(mobile):
    """Resolve rider_id from mobileNumber."""
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT rider_id FROM registrations WHERE mobileNumber=%s AND status=1 LIMIT 1",
                [mobile],
            )
            row = cursor.fetchone()
        return int(row[0]) if row else 0
    except Exception as exc:
        logger.warning("_get_rider_id_from_mobile error: %s", exc)
        return 0


def _get_team_id(rider_id, challenge_id):
    """Fetch teamID from teamIDS table."""
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT teamID FROM teamIDS WHERE userID=%s AND eventID=%s AND status=1 ORDER BY id DESC LIMIT 1",
                [rider_id, challenge_id],
            )
            row = cursor.fetchone()
        return str(row[0]) if row and row[0] else "0"
    except Exception as exc:
        logger.warning("_get_team_id error: %s", exc)
        return "0"


def _get_next_activity_id():
    """SELECT MAX(activityID)+1 FROM one50activites."""
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT MAX(activityID)+1 FROM one50activites")
            row = cursor.fetchone()
        return int(row[0]) if row and row[0] else 1
    except Exception as exc:
        logger.error("_get_next_activity_id error: %s", exc)
        return 1


def _check_duplicate(rider_id, start_date, ride_mode):
    """
    Mirrors PHP offline duplicate check:
    SELECT id FROM one50activites WHERE rider_id=? AND startedDate=? AND activityMode=?
    Returns id if duplicate exists.
    """
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT id FROM one50activites WHERE rider_id=%s AND TIMESTAMP(startedDate)=TIMESTAMP(%s) AND activityMode=%s LIMIT 1",
                [rider_id, start_date, ride_mode],
            )
            row = cursor.fetchone()
        return int(row[0]) if row else 0
    except Exception as exc:
        logger.warning("_check_duplicate error: %s", exc)
        return 0


def _get_donation_card_flag(challenge_id):
    """Fetch donationCard and milestoneCard flags from challenges150."""
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT donationCard, milestoneCard FROM challenges150 WHERE challengeID=%s LIMIT 1",
                [challenge_id],
            )
            row = cursor.fetchone()
        if row:
            return {"donationCard": int(row[0] or 0), "milestoneCard": int(row[1] or 0)}
    except Exception as exc:
        logger.warning("_get_donation_card_flag error: %s", exc)
    return {"donationCard": 0, "milestoneCard": 0}


# ---------------------------------------------------------------------------
# Moving time + mavgspeed calculation (GPS activities only)
# ---------------------------------------------------------------------------

def _calculate_moving_time_and_speed(
    latitude, longitude, speed_array, loc_time, distance, elapsed_time, ride_mode
):
    """
    Mirrors PHP moving time calculation block for Walking/Running/Cycling.
    Returns (moving_time_str, mavgspeed_float)
    """
    moving_time_sec = 0
    for k in range(len(latitude)):
        if k == 0:
            continue
        if k < len(speed_array) and (speed_array[k] == 0 or speed_array[k] == "0"):
            continue
        if k < len(loc_time) and k - 1 < len(loc_time):
            try:
                t1 = datetime.strptime(str(loc_time[k]),   "%Y-%m-%d %H:%M:%S")
                t0 = datetime.strptime(str(loc_time[k-1]), "%Y-%m-%d %H:%M:%S")
                diff = (t1 - t0).total_seconds()
                if diff > 0:
                    moving_time_sec += diff
            except (ValueError, TypeError):
                pass

    elapsed_sec = _seconds_from_time(elapsed_time)
    if elapsed_sec < moving_time_sec:
        moving_time_sec = elapsed_sec

    moving_time_str = _timeformat(moving_time_sec)

    # Calculate mavgspeed
    mavgspeed = 0.0
    if moving_time_sec > 0:
        distance_m = float(distance or 0) * 1000
        avg_m_per_s = distance_m / moving_time_sec
        mavgspeed = round(avg_m_per_s * 3.6, 2)

    # Apply speed cap
    cap = SPEED_CAPS.get(ride_mode)
    if cap and mavgspeed > cap:
        mavgspeed = 0.0  # will use avgspeed from client

    return moving_time_str, mavgspeed


# ---------------------------------------------------------------------------
# Image handling
# ---------------------------------------------------------------------------

def _get_default_image(ride_mode):
    """Return default activity image filename for the given rideMode."""
    return DEFAULT_ACTIVITY_IMAGES.get(ride_mode, "")


def _handle_uploaded_images(image_files):
    """
    Process uploaded activity image files.
    Mirrors PHP foreach ($_FILES["activityImage"]["tmp_name"]) block.
    Returns list of saved filenames.
    """
    uploaded = []
    if not image_files:
        return uploaded

    upload_dir = os.path.join(getattr(__import__('django.conf', fromlist=['settings']).conf, 'settings').MEDIA_ROOT, "images", "activityImages")
    os.makedirs(upload_dir, exist_ok=True)

    for img_file in image_files:
        try:
            from PIL import Image as PILImage
            import io
            content = img_file.read()
            img_file.seek(0)
            pil_img = PILImage.open(io.BytesIO(content))
            w, h = pil_img.size
            if w <= 0 or h <= 0:
                continue
            mime = pil_img.format
            if not mime or mime.lower() not in ("png", "jpeg", "jpg"):
                continue
        except Exception:
            continue

        ext = os.path.splitext(img_file.name)[1].lstrip(".").lower()
        if ext not in ALLOWED_IMAGE_EXTS:
            continue

        rand_num  = random.randint(100000, 999999)
        filename  = f"{rand_num}.{ext}"
        dest_path = os.path.join(upload_dir, filename)
        try:
            with open(dest_path, "wb") as f:
                for chunk in img_file.chunks():
                    f.write(chunk)
            uploaded.append(filename)
        except Exception as exc:
            logger.warning("Image upload error: %s", exc)

    return uploaded


# ---------------------------------------------------------------------------
# Post-insert: referral points
# ---------------------------------------------------------------------------

def _allocate_referral_points(rider_id, email_id, distance, current_date):
    """
    Mirrors PHP referral points allocation block.
    If rider was referred and distance >= 1km, award 10 points to referrer.
    """
    try:
        if float(distance or 0) < 1:
            return
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT COUNT(id) FROM referralProgram WHERE emailID=%s AND status=1",
                [email_id],
            )
            row = cursor.fetchone()
        if not row or int(row[0]) == 0:
            return

        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT referredBy FROM referralProgram WHERE emailID=%s AND status=1 LIMIT 1",
                [email_id],
            )
            row = cursor.fetchone()
        if not row:
            return

        assign_to = row[0]
        with connection.cursor() as cursor:
            cursor.execute(
                "INSERT INTO pointsTable (eventID,riderID,category,activityID,spent,points,created_date,status) "
                "VALUES ('REFERRALPROGRAM',%s,'referralReward','',%s,10,%s,1)",
                [assign_to, distance, current_date],
            )
    except Exception as exc:
        logger.warning("_allocate_referral_points error: %s", exc)


# ---------------------------------------------------------------------------
# Post-insert: location details
# ---------------------------------------------------------------------------

def _insert_location_details(
    rider_id, activity_id, challenge_id, current_date, status,
    lat_csv, lng_csv, alt_csv, speed_csv, time_csv, pause_csv,
):
    """
    Mirrors PHP INSERT INTO riderslocationDetails.
    Only called for GPS activities (not plank/steps/etc).
    """
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                INSERT INTO riderslocationDetails
                    (rider_id,activityID,latitude,longitude,altitude,speed,
                     locTime,challengeID,date,status,pauseTime)
                VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
                """,
                [rider_id, activity_id, lat_csv, lng_csv, alt_csv,
                 speed_csv, time_csv, challenge_id, current_date, status, pause_csv],
            )
    except Exception as exc:
        logger.warning("_insert_location_details error: %s", exc)


# ---------------------------------------------------------------------------
# Post-insert: JSON activity file
# ---------------------------------------------------------------------------

def _write_activity_json(
    activity_id, rider_id, challenge_id, team_id, activity_image,
    speed, avgspeed, distance, ride_mode, elapsed_time, moving_time,
    start_date, end_date, current_date, device_info, access_type,
    map_restrict, data_restrict, description, activity_name,
    cadence, avg_cadence, latitude, longitude, altitude, speed_array, loc_time,
):
    """
    Mirrors PHP JSON file write block.
    Saves activity details to a JSON file and returns the URL path.
    """
    try:
        from django.conf import settings as dj_settings
        details_dir = os.path.join(dj_settings.BASE_DIR, "activityDetails")
        os.makedirs(details_dir, exist_ok=True)

        details = []
        for i in range(len(latitude)):
            details.append({
                "latitude":  latitude[i] if i < len(latitude) else "",
                "longitude": longitude[i] if i < len(longitude) else "",
                "altitude":  altitude[i] if i < len(altitude) else "",
                "speed":     speed_array[i] if i < len(speed_array) else "",
                "locTime":   loc_time[i] if i < len(loc_time) else "",
            })

        payload = {
            "challengeID": challenge_id, "teamID": team_id,
            "activityID": activity_id, "activityImage": activity_image,
            "rider_id": rider_id, "speed": speed, "avgspeed": avgspeed,
            "distance": distance, "activityMode": ride_mode,
            "elapsedTime": elapsed_time, "movingTime": moving_time,
            "startedDate": start_date, "endDate": end_date,
            "activityDate": current_date, "deviceInfo": device_info,
            "accessType": access_type, "mapRestrict": map_restrict,
            "dataRestrict": data_restrict, "description": description,
            "activityName": activity_name, "cadence": cadence,
            "avgCadence": avg_cadence, "activityDetails": details,
        }

        filename = f"{activity_id}_{rider_id}.json"
        url_path = ACTIVITY_DETAILS_URL + filename
        payload["filepath"] = url_path

        file_path = os.path.join(details_dir, filename)
        with open(file_path, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(payload))

        return url_path
    except Exception as exc:
        logger.warning("_write_activity_json error: %s", exc)
        return ""


# ---------------------------------------------------------------------------
# Main service entry point
# ---------------------------------------------------------------------------

def save_activity(data, image_files=None):
    """
    Main orchestrator for saveActivityV2.
    data: dict of POST fields
    image_files: list of uploaded image file objects
    Returns response dict: {resultStatus, reportStatus}
    """
    # --- Parse inputs ---
    rider_id     = str(data.get("rider_id", "") or "").strip()
    challenge_id = _sanitize(data.get("challengeID", "") or "")
    ride_mode    = _sanitize(data.get("rideMode", "") or "")
    app_version  = str(data.get("appVersion", "") or "")
    ai_flag      = str(data.get("aiFlag", "") or "")

    speed        = str(data.get("speed", "0") or "0")
    avgspeed     = str(data.get("avgSpeed", "0") or "0")
    distance     = str(data.get("distance", "0") or "0")

    elapsed_time = _normalize_elapsed(data.get("elapsedTime", ""))
    moving_time  = _normalize_elapsed(data.get("movingTime", ""))

    start_date   = _parse_date(data.get("startTime", "")) or ""
    end_date     = _parse_date(data.get("endTime", "")) or ""

    device_info     = str(data.get("deviceInfo", "") or "")
    access_type     = str(data.get("accessType", "") or "")
    map_restrict    = str(data.get("mapRestrict", "") or "")
    data_restrict   = str(data.get("dataRestrict", "") or "")
    analysis        = str(data.get("analysis", "") or "")
    activity_sub    = str(data.get("activitySubMode", "") or "")
    activity_based  = str(data.get("activityBased", "") or "")
    uuid            = str(data.get("uuid", "") or "")
    pace            = str(data.get("pace", "") or "")
    sets            = str(data.get("sets", "") or "")
    my_score        = str(data.get("myScore", "") or "")
    description     = str(data.get("description", "") or "")
    cadence         = str(data.get("cadence", "") or "0") or "0"
    avg_cadence     = str(data.get("avgCadence", "") or "0") or "0"
    pedo_count      = str(data.get("pedSteps", "") or "0")
    activity_name   = _sanitize(data.get("activityName", "") or "")
    ride_date       = str(data.get("currentDate", "") or "")

    str_analysis_duration = _trim_brackets(data.get("analysisDuration", ""))
    str_analysis_distance = _trim_brackets(data.get("analysisDistance", ""))
    str_analysis_speed    = _trim_brackets(data.get("analysisSpeed", ""))
    str_analysis_time     = _trim_brackets(data.get("analysisTime", ""))

    latitude         = _safe_json(data.get("latitude", "[]"))
    longitude        = _safe_json(data.get("longitude", "[]"))
    altitude         = _safe_json(data.get("altitude", "[]"))
    speed_array      = _safe_json(data.get("speedArray", "[]"))
    loc_time         = _safe_json(data.get("locTime", "[]"))
    pause_resume     = _safe_json(data.get("pauseResumeArray", "[]"))

    # --- Normalize rideMode for plank variants ---
    ride_activity_mode = ride_mode
    if ride_mode in PLANK_VARIANTS:
        ride_activity_mode = "Plank"

    # --- Resolve challengeID when "Myactivity" ---
    if challenge_id == "Myactivity":
        tabs_key = ACTIVITY_TABS_KEY.get(ride_activity_mode, ride_activity_mode)
        challenge_id = _get_challenge_id(rider_id, tabs_key)
        if not challenge_id:
            challenge_id = FALLBACK_CHALLENGE.get(ride_activity_mode, "")

    # --- League end-date check → fallback to foundation ---
    if challenge_id not in FOUNDATION_LEAGUES:
        end_date_league = _get_league_end_date(challenge_id)
        if end_date_league:
            from datetime import date as _date
            today_str = _date.today().strftime("%Y-%m-%d")
            if today_str > end_date_league[:10]:
                challenge_id = FALLBACK_CHALLENGE.get(ride_activity_mode, challenge_id)

    # --- Resolve rider_id from mobile if missing ---
    if not rider_id:
        mobile = str(data.get("mobileNumber", "") or "")
        rider_id = str(_get_rider_id_from_mobile(mobile))

    # --- Fetch rider info (whichApp, emailID) ---
    rider_info = _get_rider_info(rider_id)
    whichapp   = rider_info["whichApp"]
    email_id   = rider_info["emailID"]

    # vidyabharat override
    if whichapp == "vidyabharat":
        challenge_id = "VIDYABHARATCHALLENGM"

    # --- teamID ---
    team_id = _get_team_id(rider_id, challenge_id)

    # --- Moving time + mavgspeed for GPS activities ---
    lats = ""
    lngs = ""
    mavgspeed = ""

    if ride_mode in ("Walking", "Running", "Cycling"):
        moving_time, mavgspeed_val = _calculate_moving_time_and_speed(
            latitude, longitude, speed_array, loc_time,
            distance, elapsed_time, ride_mode,
        )
        # If speed was capped (mavgspeed_val == 0), use client avgspeed
        mavgspeed = str(mavgspeed_val) if mavgspeed_val > 0 else avgspeed
        lats = ""
        lngs = ""
    else:
        lats  = str(data.get("latitude", "") or "")
        lngs  = str(data.get("longitude", "") or "")

    # --- Activity images ---
    uploaded_files = []
    default_img = _get_default_image(ride_mode)
    if default_img:
        uploaded_files.append(default_img)

    if image_files:
        uploaded_files.extend(_handle_uploaded_images(image_files))

    activity_image = ",".join(uploaded_files)

    # --- Duplicate check ---
    if not ai_flag or ai_flag in ("", "0"):
        dup_id = _check_duplicate(rider_id, start_date, ride_mode)
        if dup_id > 0:
            ai_flag = "2"

    # --- Get next activityID ---
    activity_id  = _get_next_activity_id()
    actual_date  = timezone.now().strftime("%Y-%m-%d %H:%M:%S")
    current_date = end_date or actual_date

    # --- CSV arrays ---
    str_lat   = ",".join(str(v) for v in latitude)
    str_lng   = ",".join(str(v) for v in longitude)
    str_alt   = ",".join(str(v) for v in altitude)
    str_speed = ",".join(str(v) for v in speed_array)
    time_csv  = ",".join(str(v) for v in loc_time)
    pause_csv = ",".join(str(v) for v in pause_resume)

    # --- Donation/milestone card flags ---
    card_flags = _get_donation_card_flag(challenge_id)

    # --- INSERT into one50activites ---
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                INSERT INTO one50activites (
                    rider_id, challengeID, teamID, activityID,
                    speed, avgspeed, distance, activityMode, timelineCardType,
                    elapsedTime, movingTime, activityDate, status,
                    deviceInfo, startedDate, endDate,
                    accessType, mapRestrict, dataRestrict,
                    activityName, description, cadence, avgCadence,
                    filepath, pedoCount, activityImage,
                    analysis, analysisDuration, analysisDistance, analysisSpeed, analysisTime,
                    activitySubMode, activityBased, uuid,
                    lats, longs, pace, sets, appVersion,
                    actualDate, aiFlag, mavgspeed, myScore
                ) VALUES (
                    %s,%s,%s,%s,
                    %s,%s,%s,%s,%s,
                    %s,%s,%s,%s,
                    %s,%s,%s,
                    %s,%s,%s,
                    %s,%s,%s,%s,
                    %s,%s,%s,
                    %s,%s,%s,%s,%s,
                    %s,%s,%s,
                    %s,%s,%s,%s,%s,
                    %s,%s,%s,%s
                )
                """,
                [
                    rider_id, challenge_id, team_id, activity_id,
                    speed, avgspeed, distance, ride_mode, ride_mode,
                    elapsed_time, moving_time, actual_date, "1",
                    device_info, start_date, end_date,
                    access_type, map_restrict, data_restrict,
                    activity_name, description, cadence, avg_cadence,
                    "",  # filepath — updated after JSON write
                    pedo_count, activity_image,
                    analysis, str_analysis_duration, str_analysis_distance,
                    str_analysis_speed, str_analysis_time,
                    activity_sub, activity_based, uuid,
                    lats, lngs, pace, sets, app_version,
                    actual_date, ai_flag, mavgspeed, my_score,
                ],
            )
        inserted = True
    except Exception as exc:
        logger.error("save_activity INSERT error: %s", exc)
        inserted = False

    if not inserted:
        return {
            "resultStatus": "false",
            "reportStatus": "Data Inserting Issue - 3",
        }

    # --- Post-insert tasks ---

    # 1. Referral points
    _allocate_referral_points(rider_id, email_id, distance, current_date)

    # 2. Location details (GPS activities only)
    if ride_mode not in NO_LOCATION_MODES:
        _insert_location_details(
            rider_id, activity_id, challenge_id, current_date, "1",
            str_lat, str_lng, str_alt, str_speed, time_csv, pause_csv,
        )

    # 3. JSON activity file
    url_path = _write_activity_json(
        activity_id, rider_id, challenge_id, team_id, activity_image,
        speed, avgspeed, distance, ride_mode, elapsed_time, moving_time,
        start_date, end_date, current_date, device_info, access_type,
        map_restrict, data_restrict, description, activity_name,
        cadence, avg_cadence, latitude, longitude, altitude, speed_array, loc_time,
    )

    # 4. Update filepath in one50activites
    if url_path:
        try:
            with connection.cursor() as cursor:
                cursor.execute(
                    "UPDATE one50activites SET filepath=%s WHERE activityID=%s AND rider_id=%s",
                    [url_path, activity_id, rider_id],
                )
        except Exception as exc:
            logger.warning("filepath update error: %s", exc)

    return {
        "resultStatus": "true",
        "reportStatus": "Congratulations! your activity has been saved successfully.",
    }
