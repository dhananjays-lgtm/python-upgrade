"""
league/social_media_service.py

Business logic for the socialMediaContent API.
Mirrors app/lifeCykul/webservice/Vfinal/socialMediaContent.php

Flow:
  1. Normalize challengeID (TESTCASES → RBL21092020, COMMUNITY/CORPORATE → RFGCD0221)
  2. Fetch sportType from challenges150
  3. Fetch rider emailID → extract domain → Deloitte check
  4. Fetch social media content row from socialMediaContent table
  5. Build iconset based on domain / special challengeID
  6. Build per-icon resultStatus entries with text substitution (#refer# → rider_id)
     and per-challengeID addon text
"""

import logging
from django.db import connection

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

BASE_ICON_URL = "https://cykul.in/app/lifeCykul/images/socialMedia/"

# Icon metadata: socialmedia → (icon_filename_non_deloitte, icon_filename_deloitte)
ICON_MAP = {
    "sms": {
        "default":  BASE_ICON_URL + "Messages_lineicon.png",
        "deloitte": BASE_ICON_URL + "Email-Icon-colour(513x513).png",
    },
    "whatsapp": {
        "default":  BASE_ICON_URL + "Whatsapp_lineicon.png",
        "deloitte": BASE_ICON_URL + "Notification-Bell-Icon-colour(513x513).png",
    },
    "linkedin": {
        "default":  BASE_ICON_URL + "Linkedin_lineicon.png",
        "deloitte": BASE_ICON_URL + "Linkedin_lineicon.png",
    },
    "facebook": {
        "default":  BASE_ICON_URL + "FaceBook_lineicon.png",
        "deloitte": BASE_ICON_URL + "FaceBook_lineicon.png",
    },
    "instagram": {
        "default":  BASE_ICON_URL + "Instagram_lineicon.png",
        "deloitte": BASE_ICON_URL + "Instagram_lineicon.png",
    },
    "twitter": {
        "default":  BASE_ICON_URL + "x_lineicon.png",
        "deloitte": BASE_ICON_URL + "x_lineicon.png",
    },
    "email": {
        "default":  BASE_ICON_URL + "Email-Icon-colour(513x513).png",
        "deloitte": BASE_ICON_URL + "Email-Icon-colour(513x513).png",
    },
}

# Domains that get restricted iconset (email + whatsapp only)
RESTRICTED_DOMAINS = {"deloitte.com"}

# Default iconset for non-restricted domains
DEFAULT_ICONSET = ["sms", "whatsapp", "linkedin", "facebook", "instagram", "twitter"]

# Restricted iconset for Deloitte
DELOITTE_ICONSET = ["email", "whatsapp"]

# challengeID that forces email-only iconset
EMAIL_ONLY_CHALLENGE = "AUJASNUSUMMIT2025ED2"

# challengeID normalization map
CHALLENGE_ID_NORMALIZE = {
    "TESTCASES": "RBL21092020",
    "testcases": "RBL21092020",
}


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _normalize_challenge_id(challenge_id: str) -> str:
    """
    Mirrors PHP challengeID normalization:
    - TESTCASES/testcases → RBL21092020
    - Contains COMMUNITY or CORPORATE → RFGCD0221
    """
    if challenge_id in CHALLENGE_ID_NORMALIZE:
        return CHALLENGE_ID_NORMALIZE[challenge_id]
    if "COMMUNITY" in challenge_id or "CORPORATE" in challenge_id:
        return "RFGCD0221"
    return challenge_id


def _get_domain(email: str) -> str:
    parts = email.split("@")
    return parts[-1].lower() if len(parts) >= 2 else ""


def _get_rider_email(rider_id: int) -> str:
    """Fetch emailID from registrations."""
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT emailID FROM registrations WHERE rider_id = %s AND status = 1 LIMIT 1",
                [rider_id],
            )
            row = cursor.fetchone()
        return (row[0] or "").strip() if row else ""
    except Exception as exc:
        logger.warning("_get_rider_email error: %s", exc)
    return ""


def _get_sport_type(challenge_id: str) -> str:
    """Fetch sportType from challenges150."""
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT sportType FROM challenges150 WHERE challengeID = %s AND status = 1 LIMIT 1",
                [challenge_id],
            )
            row = cursor.fetchone()
        return (row[0] or "").strip() if row else ""
    except Exception as exc:
        logger.warning("_get_sport_type error: %s", exc)
    return ""


def _get_social_media_content(challenge_id: str, tile: str) -> dict:
    """
    Fetch social media content row from socialMediaContent table.
    Mirrors PHP: SELECT sms, wImage, wtext, lImage, ltext, fImage, ftext,
                        iImage, itext, tImage, ttext
                 FROM socialMediaContent WHERE challengeID=? AND tile=? AND status=1
    """
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT sms, wImage, wtext, lImage, ltext,
                       fImage, ftext, iImage, itext, tImage, ttext
                FROM socialMediaContent
                WHERE challengeID = %s AND tile = %s AND status = 1
                LIMIT 1
                """,
                [challenge_id, tile],
            )
            columns = [
                "sms", "wImage", "wtext", "lImage", "ltext",
                "fImage", "ftext", "iImage", "itext", "tImage", "ttext",
            ]
            row = cursor.fetchone()
        if row:
            return dict(zip(columns, row))
    except Exception as exc:
        logger.error("_get_social_media_content error: %s", exc)
    return {}


def _build_addon(challenge_id: str, rider_id: int) -> str:
    """
    Builds the per-challengeID addon text appended to every share message.
    Mirrors PHP $addon if-else chain.
    """
    rid = str(rider_id)

    if challenge_id == "SURYA210321":
        return (
            f"USE {rid} as the Special Code to qualify for goodie raffles.\n\n"
            "Step 2: Download LifeCykul App from: http://onelink.to/lifecykul "
            "and Login with registered mobile no. & Start Recording your Surya Namaskars.  "
            "More exciting info to follow ...."
        )
    if challenge_id == "MAHIWELL101C":
        return (
            "Hi! Join me for the TechM Wellness 101 Challenge.\n"
            " Please follow the below steps:\n"
            f" Step 1: Register for the League at: https://cykul.com/techm/index.php?AID={rid}\n"
            " Step 2: Download LifeCykul app from: http://onelink.to/lifecykul "
            "and sign up with the registered mobile number.\n"
            " #WellnessChallenge #WellnessBeforeBusiness #Lifecykul"
        )
    if challenge_id == "OORWINHYD1021":
        return (
            "Hi! Join the Oorwin Club.\n"
            " Please follow the below steps:\n"
            f" Step 1: Register for the League at: https://cykul.com/oorwin/index.php?RID={rid}\n"
            f" Step 2: USE {rid} as the Referral Code to qualify for goodie;\n"
            " Step 3: Download LifeCykul app from: http://onelink.to/lifecykul "
            "and sign up with the registered mobile number.\n"
            " #Oorwin #Oorwinclub #Lifecykul"
        )
    if challenge_id == "AUJAS22122021":
        return (
            "Hi! Join the Journey To Wellness.\n"
            "Please follow the below steps:\n"
            f"Step 1: Register for the League at: https://cykul.com/aujas/index.php?RID={rid}\n"
            f"Step 2: USE {rid} as the Referral Code\n"
            "Step 3: Download the LifeCykul app from: http://onelink.to/lifecykul "
            "and sign up with the registered mobile number.\n"
            "#JourneyToWellnessAujas #Lifecykul"
        )
    if challenge_id == "PUNARJANM80921":
        return (
            "Hi! Join the Punarjanm - Play a Sport, Create an Imapact.\n"
            "Please follow the below steps:\n"
            f"Step 1: Register for the League at: https://cykul.com/punarjanm/index.php?RID={rid}\n"
            f"Step 2: USE {rid} as the Referral Code\n"
            "Step 3: Download the LifeCykul app from: http://onelink.to/lifecykul "
            "and sign up with the registered mobile number.\n"
            "#Punarjanm #Lifecykul"
        )
    return ""


def _build_icon_entry(
    icon: str,
    content: dict,
    rider_id: int,
    addon: str,
    is_deloitte: bool,
) -> dict:
    """
    Build a single resultStatus entry for one social media icon.
    Mirrors PHP foreach($activityModeArray as $actIcon) block.
    """
    rid = str(rider_id)
    icon_variant = "deloitte" if is_deloitte else "default"

    # Map icon name → content fields
    field_map = {
        "sms":       ("sms",    ""),
        "whatsapp":  ("wtext",  "wImage"),
        "linkedin":  ("ltext",  "lImage"),
        "facebook":  ("ftext",  "fImage"),
        "instagram": ("itext",  "iImage"),
        "twitter":   ("ttext",  "tImage"),
        "email":     ("ttext",  "tImage"),   # email uses twitter fields (mirrors PHP)
    }

    text_field, image_field = field_map.get(icon, ("sms", ""))

    raw_text = content.get(text_field, "") or ""
    text     = raw_text.replace("#refer#", rid) + addon
    image    = content.get(image_field, "") or "" if image_field else ""

    return {
        "socialmedia":     icon,
        "image":           image,
        "text":            text,
        "socialmediaIcon": ICON_MAP[icon][icon_variant],
    }


# ---------------------------------------------------------------------------
# Main service entry point
# ---------------------------------------------------------------------------

def get_social_media_content(
    challenge_id: str,
    department_id: str,
    rider_id: int,
    tile: str,
) -> dict:
    """
    Main orchestrator for socialMediaContent.
    Returns full response dict.
    """
    default_response = {
        "response":     "false",
        "resultStatus": [],
        "message":      "no data found",
    }

    # Step 1: Normalize challengeID
    challenge_id = _normalize_challenge_id(challenge_id)

    # Step 2: Fetch sportType (available for future use)
    sport_type = _get_sport_type(challenge_id)

    # Step 3: Fetch rider email → domain → Deloitte check
    email_id   = _get_rider_email(rider_id)
    domain     = _get_domain(email_id)
    is_deloitte = domain in RESTRICTED_DOMAINS

    # Step 4: Fetch social media content
    content = _get_social_media_content(challenge_id, tile)
    if not content:
        return default_response

    # Step 5: Determine iconset
    if challenge_id == EMAIL_ONLY_CHALLENGE:
        iconset = ["email"]
    elif is_deloitte:
        iconset = DELOITTE_ICONSET
    else:
        iconset = DEFAULT_ICONSET

    # Step 6: Build addon text
    addon = _build_addon(challenge_id, rider_id)

    # Step 7: Build resultStatus entries
    result_status = []
    for icon in iconset:
        entry = _build_icon_entry(icon, content, rider_id, addon, is_deloitte)
        result_status.append(entry)

    return {
        "response":     "true",
        "iconset":      iconset,
        "resultStatus": result_status,
        "message":      "",
    }
