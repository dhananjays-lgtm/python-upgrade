"""
league/post_service.py

Business logic for multipleImgsVideosPost API.
Mirrors app/lifeCykul/webservice/Vfinal/multipleImgsVideosPost.php

Handles:
  - eventID auto-resolution per whichapp
  - File upload validation (extension + size)
  - File storage (local media folder, S3-ready)
  - DB insert into posts or SWG_tagged_posts
  - Swagraam Firebase notification (async, non-blocking)
"""

import logging
import os
import pickle
import threading
from datetime import datetime

import requests
from django.conf import settings
from django.db import connection
from django.utils import timezone

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

ALLOWED_EXTENSIONS = {"jpeg", "jpg", "png", "gif", "mov", "mp4", "3gp", "ogg", "flv"}

# Max video size: 99 MB (mirrors PHP 103809024 bytes)
MAX_VIDEO_SIZE_BYTES = 103_809_024

# Local upload paths (relative to MEDIA_ROOT)
IMAGE_UPLOAD_SUBDIR = "imageFeeds/images"
VIDEO_UPLOAD_SUBDIR = "videoFeed/videos"
COVER_UPLOAD_SUBDIR = "videoFeed/coverPhotos"

# Public URL bases — override in settings if needed
IMAGE_UPLOAD_URL = getattr(settings, "IMAGE_UPLOAD_URL", "https://cykul.in/app/lifeCykul/imageFeeds/images/")
VIDEO_UPLOAD_URL = getattr(settings, "VIDEO_UPLOAD_URL", "https://cykul.in/app/lifeCykul/videoFeed/videos/")
COVER_UPLOAD_URL = getattr(settings, "COVER_UPLOAD_URL", "https://cykul.in/app/lifeCykul/videoFeed/coverPhotos/")

# Carelon country-code → eventID map
CARELON_COUNTRY_EVENT_MAP = {
    "91":    "CARELONMASTER2023",
    "63":    "CARELONMASTER24PHILIPPINES",
    "1-787": "CARELONMASTER24PRICO",
    "353":   "CARELONMASTER24IRELAND",
}

# Swagraam notification endpoint
SWAGRAAM_NOTIFICATION_URL = "http://13.234.41.119/devenv/appNotification/notificationSWG.php"


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _sanitize(value: str) -> str:
    """Mirrors PHP test_input()."""
    if not isinstance(value, str):
        value = str(value) if value is not None else ""
    return value.strip().replace("<", "").replace(">", "")


def _get_extension(filename: str) -> str:
    return os.path.splitext(filename)[1].lstrip(".").lower()


def _make_timestamp() -> str:
    """Mirrors PHP date('ymsHis') — compact timestamp for filenames."""
    return datetime.now().strftime("%y%m%d%H%M%S")


def _ensure_dir(path: str) -> None:
    os.makedirs(path, exist_ok=True)


def _get_next_activity_id(table: str) -> int:
    """Mirrors PHP SELECT max(activityID)+1 AS actID FROM <table>."""
    try:
        with connection.cursor() as cursor:
            cursor.execute(f"SELECT MAX(activityID) FROM `{table}`")
            row = cursor.fetchone()
        return (int(row[0]) + 1) if row and row[0] is not None else 1
    except Exception as exc:
        logger.error("_get_next_activity_id error for %s: %s", table, exc)
        return 1


def _get_rider_country_code(rider_id: int) -> str:
    """Fetch countryCode from registrations for carelon eventID resolution."""
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT countryCode FROM registrations WHERE status = 1 AND rider_id = %s LIMIT 1",
                [rider_id],
            )
            row = cursor.fetchone()
        return (row[0] or "").strip() if row else ""
    except Exception as exc:
        logger.warning("_get_rider_country_code error: %s", exc)
        return ""


def _get_rider_name(rider_id: int) -> str:
    """Fetch firstName + lastName for notification."""
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT firstName, lastName FROM registrations WHERE rider_id = %s AND status = 1 LIMIT 1",
                [rider_id],
            )
            row = cursor.fetchone()
        if row:
            return f"{row[0] or ''} {row[1] or ''}".strip()
    except Exception as exc:
        logger.warning("_get_rider_name error: %s", exc)
    return ""


def _is_swagraam_storytell_joined(rider_id: int) -> bool:
    """Check if rider has joined SWAGRAAMSTORYTELL league."""
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT COUNT(*) FROM mychallenges WHERE challengeID = 'SWAGRAAMSTORYTELL' AND status = 1 AND rider_id = %s",
                [rider_id],
            )
            row = cursor.fetchone()
        return bool(row and int(row[0]) > 0)
    except Exception as exc:
        logger.warning("_is_swagraam_storytell_joined error: %s", exc)
        return False


# ---------------------------------------------------------------------------
# eventID auto-resolution
# ---------------------------------------------------------------------------

def resolve_event_id(event_id: str, whichapp: str, rider_id: int, category: str) -> str:
    """
    Auto-resolves eventID when empty, based on whichapp.
    Mirrors PHP eventID resolution block.
    Only applies when category == 'post'.
    """
    if category != "post" or event_id:
        return event_id

    if whichapp == "carelon":
        country_code = _get_rider_country_code(rider_id)
        return CARELON_COUNTRY_EVENT_MAP.get(country_code, "CARELONMASTER2023")

    if whichapp == "swagraam":
        if _is_swagraam_storytell_joined(rider_id):
            return "SWAGRAAMSTORYTELL"
        return "SWAGRAAMMASTER"

    if whichapp == "campuslife":
        return "CAMPUSLIFEMASTER2024"

    return event_id


# ---------------------------------------------------------------------------
# File upload helpers
# ---------------------------------------------------------------------------

def _save_uploaded_file(django_file, dest_path: str) -> bool:
    """Save a Django InMemoryUploadedFile / TemporaryUploadedFile to disk."""
    try:
        _ensure_dir(os.path.dirname(dest_path))
        with open(dest_path, "wb") as f:
            for chunk in django_file.chunks():
                f.write(chunk)
        return True
    except Exception as exc:
        logger.error("_save_uploaded_file error: %s", exc)
        return False


def process_video_files(
    video_files,
    thumb_files,
    durations_raw,
    rider_id: int,
    whichapp: str,
) -> tuple:
    """
    Process uploaded video files + thumbnails.
    Returns (uploaded_files_list, uploaded_files_array, errors, upload_size_exceeded, upload_error)

    uploaded_files_list  — flat list of video URLs (for comma-join)
    uploaded_files_array — list of dicts {category, filepath, duration, coverPhoto}
    """
    uploaded_files      = []
    uploaded_files_array = []
    errors              = []
    upload_size_exceeded = False
    upload_error        = False

    if not video_files:
        return uploaded_files, uploaded_files_array, errors, upload_size_exceeded, upload_error

    # durations_raw may be a list or a single value
    if not isinstance(durations_raw, list):
        durations_raw = [durations_raw] if durations_raw else []

    img_counter = 1
    for idx, vid_file in enumerate(video_files):
        ts        = _make_timestamp()
        filename  = vid_file.name
        ext       = _get_extension(filename)

        if ext not in ALLOWED_EXTENSIONS:
            errors.append(f"{filename} has invalid file type.")
            continue

        if vid_file.size > MAX_VIDEO_SIZE_BYTES:
            upload_size_exceeded = True

        dest_filename = f"{rider_id}{ts}{img_counter}.{ext}"
        dest_path     = os.path.join(settings.MEDIA_ROOT, VIDEO_UPLOAD_SUBDIR, dest_filename)
        public_url    = VIDEO_UPLOAD_URL + dest_filename

        if not _save_uploaded_file(vid_file, dest_path):
            upload_error = True
            return uploaded_files, uploaded_files_array, errors, upload_size_exceeded, upload_error

        uploaded_files.append(public_url)
        duration = durations_raw[idx] if idx < len(durations_raw) else ""

        # Thumbnail / cover photo
        cover_url = ""
        if thumb_files and idx < len(thumb_files):
            thumb = thumb_files[idx]
            thumb_ext      = _get_extension(thumb.name)
            cp_filename    = f"{rider_id}{ts}CP{img_counter}.{thumb_ext}"
            cp_dest_path   = os.path.join(settings.MEDIA_ROOT, COVER_UPLOAD_SUBDIR, cp_filename)
            cover_url      = COVER_UPLOAD_URL + cp_filename
            _save_uploaded_file(thumb, cp_dest_path)

        uploaded_files_array.append({
            "category":   "video",
            "filepath":   public_url,
            "duration":   duration,
            "coverPhoto": cover_url,
        })
        img_counter += 1

    return uploaded_files, uploaded_files_array, errors, upload_size_exceeded, upload_error


def process_image_files(
    image_files,
    rider_id: int,
    img_counter_start: int = 1,
) -> tuple:
    """
    Process uploaded image files.
    Returns (uploaded_files_list, uploaded_files_array, errors, upload_error)
    """
    uploaded_files       = []
    uploaded_files_array = []
    errors               = []
    upload_error         = False

    if not image_files:
        return uploaded_files, uploaded_files_array, errors, upload_error

    img_counter = img_counter_start
    for img_file in image_files:
        ts       = _make_timestamp()
        filename = img_file.name
        ext      = _get_extension(filename)

        if ext not in ALLOWED_EXTENSIONS:
            errors.append(f"{filename} has invalid file type.")
            continue

        dest_filename = f"{rider_id}{ts}{img_counter}.{ext}"
        dest_path     = os.path.join(settings.MEDIA_ROOT, IMAGE_UPLOAD_SUBDIR, dest_filename)
        public_url    = IMAGE_UPLOAD_URL + dest_filename

        if not _save_uploaded_file(img_file, dest_path):
            upload_error = True
            return uploaded_files, uploaded_files_array, errors, upload_error

        uploaded_files.append(public_url)
        uploaded_files_array.append({
            "category":   "image",
            "filepath":   public_url,
            "duration":   "",
            "coverPhoto": "",
        })
        img_counter += 1

    return uploaded_files, uploaded_files_array, errors, upload_error


# ---------------------------------------------------------------------------
# DB insert helpers
# ---------------------------------------------------------------------------

def _serialize_files(files_array: list) -> str:
    """
    Mirrors PHP serialize($uploadedFilesArray).
    Uses Python pickle for compatibility — or JSON if preferred.
    In production you may want to store as JSON instead.
    """
    # Store as PHP-compatible serialized string is complex;
    # we store as a Python pickle bytes hex string.
    # If the consuming app expects PHP serialize format, replace with a
    # PHP-serialize library. For now we use JSON (more readable + portable).
    import json
    return json.dumps(files_array, ensure_ascii=False)


def insert_post(
    event_id: str,
    activity_id: int,
    rider_id: int,
    label1: str, label2: str, label3: str, label4: str,
    other_village: str, label5: str,
    title: str, description: str,
    uploaded_images_paths_v2: str,
    sequence: str,
    saveasdraft: int,
    whichapp: str,
) -> bool:
    """
    Insert into `posts` table (carelon / youthforseva / campuslife / lifecykul).
    Mirrors PHP $capturePost INSERT.
    """
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                INSERT INTO posts
                    (eventID, activityID, memberID, category,
                     state, district, taluk, village, otherVillage,
                     taggedPostCategories, status, createdDate,
                     title, description, postedFilesPath, postSequence, saveasdraft)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                """,
                [
                    event_id, activity_id, str(rider_id), "mivPosts",
                    label1, label2, label3, label4, other_village,
                    label5, 1, timezone.now(),
                    title, description, uploaded_images_paths_v2, sequence, saveasdraft,
                ],
            )
        return True
    except Exception as exc:
        logger.error("insert_post error: %s", exc)
        return False


def insert_swg_post(
    event_id: str,
    activity_id: int,
    rider_id: int,
    label1: str, label2: str, label3: str, label4: str,
    other_village: str, label5: str,
    title: str, description: str,
    uploaded_images_paths_v2: str,
    sequence: str,
    saveasdraft: int,
) -> bool:
    """
    Insert into `SWG_tagged_posts` table (swagraam).
    Mirrors PHP prepared statement INSERT.
    """
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                INSERT INTO SWG_tagged_posts
                    (eventID, activityID, memberID, category,
                     state, district, taluk, village, otherVillage,
                     taggedPostCategories, status, createdDate,
                     title, description, postedFilesPath, postSequence, saveasdraft, co_owner)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                """,
                [
                    event_id, activity_id, str(rider_id), "mivPosts",
                    label1, label2, label3, label4, other_village,
                    label5, 1, timezone.now(),
                    title, description, uploaded_images_paths_v2, sequence, saveasdraft,
                    str(rider_id),  # co_owner = riderID (mirrors PHP)
                ],
            )
        return True
    except Exception as exc:
        logger.error("insert_swg_post error: %s", exc)
        return False


# ---------------------------------------------------------------------------
# Swagraam Firebase notification (fire-and-forget)
# ---------------------------------------------------------------------------

def _send_swagraam_notification(rider_id: int) -> None:
    """
    Sends Firebase notification for swagraam posts.
    Mirrors PHP cURL call to notificationSWG.php.
    Runs in a background thread — non-blocking.
    """
    try:
        name    = _get_rider_name(rider_id)
        content = f"{name} just done a new post."
        requests.post(
            SWAGRAAM_NOTIFICATION_URL,
            data={
                "firebaseTokens": [],
                "title":          "Swagraam",
                "content":        content,
            },
            timeout=10,
        )
    except Exception as exc:
        logger.warning("Swagraam notification error: %s", exc)


def send_swagraam_notification_async(rider_id: int) -> None:
    """Fire-and-forget wrapper."""
    t = threading.Thread(target=_send_swagraam_notification, args=(rider_id,), daemon=True)
    t.start()


# ---------------------------------------------------------------------------
# Main service entry point
# ---------------------------------------------------------------------------

def handle_multiple_imgs_videos_post(
    rider_id: int,
    event_id: str,
    department_id: str,
    label1: str, label2: str, label3: str, label4: str,
    other_village: str, label5: str,
    description: str,
    category: str,
    title: str,
    whichapp: str,
    sequence_list: list,
    saveasdraft: int,
    video_files,
    thumb_files,
    image_files,
    durations_raw,
) -> dict:
    """
    Orchestrates the full post creation flow.
    Returns response dict with resultStatus + response message.
    """
    # --- Sanitize label4 ---
    if label4 == "others":
        label4 = ""

    # --- Resolve eventID ---
    event_id = resolve_event_id(event_id, whichapp, rider_id, category)

    # --- Process video files ---
    vid_urls, vid_array, vid_errors, size_exceeded, vid_upload_error = process_video_files(
        video_files, thumb_files, durations_raw, rider_id, whichapp
    )

    if vid_upload_error:
        return {
            "resultStatus": "false",
            "response": "Something went wrong while uploading the Video, Please try again!",
        }

    # --- Process image files ---
    img_counter_start = len(vid_array) + 1
    img_urls, img_array, img_errors, img_upload_error = process_image_files(
        image_files, rider_id, img_counter_start
    )

    if img_upload_error:
        return {
            "resultStatus": "false",
            "response": "Something went wrong while uploading the Photo!, Please try again",
        }

    # --- Validate extensions ---
    all_errors = vid_errors + img_errors
    if all_errors:
        return {
            "resultStatus": "false",
            "response": "Invalid file type. Please upload the file type supported.",
        }

    # --- Size exceeded: swagraam sends email notification (non-blocking) ---
    if size_exceeded and whichapp == "swagraam":
        # PHP includes sendMailNotification.php — log for now
        logger.info("Video size exceeded for swagraam rider %s", rider_id)

    # --- Build combined file data ---
    all_files_array = vid_array + img_array
    all_urls        = vid_urls + img_urls

    uploaded_images_paths    = ",".join(all_urls)
    uploaded_images_paths_v2 = _serialize_files(all_files_array)
    sequence                 = ",".join(str(s) for s in sequence_list)

    # --- DB insert ---
    if whichapp == "swagraam":
        activity_id = _get_next_activity_id("SWG_tagged_posts")
        success = insert_swg_post(
            event_id=event_id,
            activity_id=activity_id,
            rider_id=rider_id,
            label1=label1, label2=label2, label3=label3, label4=label4,
            other_village=other_village, label5=label5,
            title=title, description=description,
            uploaded_images_paths_v2=uploaded_images_paths_v2,
            sequence=sequence,
            saveasdraft=saveasdraft,
        )
        if success and saveasdraft == 0:
            send_swagraam_notification_async(rider_id)

        return {
            "resultStatus": "true" if success else "false",
            "response": "Your story uploaded successfully" if success else "Something went wrong",
        }

    elif whichapp in ("carelon", "youthforseva", "campuslife", "lifecykul"):
        activity_id = _get_next_activity_id("posts")
        success = insert_post(
            event_id=event_id,
            activity_id=activity_id,
            rider_id=rider_id,
            label1=label1, label2=label2, label3=label3, label4=label4,
            other_village=other_village, label5=label5,
            title=title, description=description,
            uploaded_images_paths_v2=uploaded_images_paths_v2,
            sequence=sequence,
            saveasdraft=saveasdraft,
            whichapp=whichapp,
        )

        if success:
            if whichapp == "youthforseva":
                msg = "Your files uploaded successfully"
            else:
                msg = "Your story uploaded successfully"
            return {"resultStatus": "true", "response": msg}
        else:
            return {"resultStatus": "false", "response": "Something went wrong"}

    else:
        # Unsupported whichapp — still attempt generic posts insert
        activity_id = _get_next_activity_id("posts")
        success = insert_post(
            event_id=event_id,
            activity_id=activity_id,
            rider_id=rider_id,
            label1=label1, label2=label2, label3=label3, label4=label4,
            other_village=other_village, label5=label5,
            title=title, description=description,
            uploaded_images_paths_v2=uploaded_images_paths_v2,
            sequence=sequence,
            saveasdraft=saveasdraft,
            whichapp=whichapp,
        )
        return {
            "resultStatus": "true" if success else "false",
            "response": "Your story uploaded successfully" if success else "Something went wrong",
        }
