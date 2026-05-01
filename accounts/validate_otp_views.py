"""
validate_otp_views.py

Python/Django REST equivalent of V3.1.2/validateOTP.php

Endpoint: POST /api/accounts/validateotp/

Handles two flows:
  type=login    – Validate OTP → update device token → return rider profile
  type=register – Validate OTP → create registration + profile → assign leagues → return rider data

Master OTPs (bypass DB check, for internal testing): 888602, 777502, 368368
Always returns: removeMyAccount=1
"""

import hashlib
import logging
import random
import string

from django.db import connection, transaction
from django.utils import timezone

from drf_spectacular.utils import extend_schema, OpenApiExample
from rest_framework import permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import Profile, Registrations
from .utils.email_setup import send_email
from .utils.sms_setup import send_sms
from .schemas import ValidateOTPRequestSerializer, ValidateOTPResponseSerializer

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

# Master OTPs that bypass the DB check (mirrors PHP hardcoded values)
MASTER_OTPS = {888602, 777502, 368368}

DEFAULT_WHICHAPP = "Lifecykul"

# Sub-apps that share the same validate-OTP flow (mirrors PHP include routing)
WHICHAPP_STANDARD = {
    "vidyabharat", "heal", "onerupee", "youthforseva",
    "ontropi", "carelon", "swagraam", "campuslife",
}

# Domains that get a custom league registration screen
EXTRA_REG_SCREEN_DOMAINS = {
    "deloitte.com", "deloitte.co.uk", "deloitte.nl",
    "nagarro.com", "nagarro-es.com",
}

# Default fallback challenge ID for non-exclusive-domain users
DEFAULT_CHALLENGE_ID = "MAYWK0119"

# Location aliases that split into city + building
LOCATION_BUILDING_MAP = {
    "bengaluru bagmane": ("Bengaluru", "Bagmane"),
    "bengaluru manyata": ("Bengaluru", "Manyata"),
}


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _sanitize(value) -> str:
    """Mirrors PHP test_input(): strip, remove < >."""
    if not isinstance(value, str):
        value = str(value) if value is not None else ""
    return value.strip().replace("<", "").replace(">", "")


def _title_case(value: str) -> str:
    """Mirrors PHP ucwords()."""
    return value.title()


def _get_domain(email: str) -> str:
    parts = email.split("@")
    return parts[-1].lower() if len(parts) >= 2 else ""


def _generate_login_token() -> dict:
    """
    Mirrors PHP:
        $rand = rand(2, 7);
        $login = "Success";
        for($k=0; $k<$rand; $k++) { $login = hash('sha1', $login); }
        $responseDataSet['duration'] = $rand * 1000;
        $responseDataSet['login']    = $randomText;
    """
    rand = random.randint(2, 7)
    token = "Success"
    for _ in range(rand):
        token = hashlib.sha1(token.encode()).hexdigest()
    return {"login": token, "duration": rand * 1000}


def _get_country_name(country_code: str) -> str:
    """Fetch country name from the `countries` table by ISD code."""
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT countries_name FROM countries WHERE countries_isd_code = %s LIMIT 1",
                [country_code],
            )
            row = cursor.fetchone()
        return row[0] if row else ""
    except Exception as exc:
        logger.warning("Could not fetch country name for code %s: %s", country_code, exc)
        return ""


def _validate_otp_in_db(mobile_number: int, received_otp: int) -> bool:
    """
    Check otp table: mobile_no = ? AND code = ? AND status = 0
    Returns True if a matching unused OTP row exists.
    """
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT code FROM otp WHERE mobile_no = %s AND code = %s AND status = 0 LIMIT 1",
                [mobile_number, received_otp],
            )
            row = cursor.fetchone()
        return row is not None and len(str(row[0])) > 3
    except Exception as exc:
        logger.error("OTP DB lookup error: %s", exc)
        return False


def _mark_otp_used(mobile_number: int, received_otp: int) -> None:
    """Set otp.status = 1 for the matched row."""
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                "UPDATE otp SET status = 1 WHERE mobile_no = %s AND code = %s",
                [mobile_number, received_otp],
            )
    except Exception as exc:
        logger.error("OTP mark-used error: %s", exc)


def _get_allowed_domains_and_league_ids() -> dict:
    """
    Returns {domain: defaultLeaguesID} for all active exclusiveLeagues rows.
    """
    result = {}
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT domain, defaultLeaguesID FROM exclusiveLeagues WHERE status = 1"
            )
            for row in cursor.fetchall():
                domain, league_id = row
                if domain and len(domain) > 3:
                    result[domain.lower()] = league_id or ""
    except Exception as exc:
        logger.warning("Could not fetch exclusiveLeagues: %s", exc)
    return result


def _assign_default_leagues(rider_id: int, email_id: str, whichapp: str) -> None:
    """
    Mirrors PHP post-registration league assignment:
    - If domain is in exclusiveLeagues → join all challenges150 rows with about=defaultLeaguesID
    - Otherwise → join fallback challenge MAYWK0119
    """
    domain = _get_domain(email_id)
    domain_league_map = _get_allowed_domains_and_league_ids()
    current_date = timezone.now().strftime("%Y-%m-%d %H:%M:%S")

    try:
        with connection.cursor() as cursor:
            if domain in domain_league_map:
                about = domain_league_map[domain]
                if about and len(about) > 2:
                    cursor.execute(
                        "SELECT challengeID FROM challenges150 WHERE about = %s AND status = 1",
                        [about],
                    )
                    leagues = cursor.fetchall()
                    for (league_id,) in leagues:
                        cursor.execute(
                            """
                            INSERT INTO mychallenges
                                (rider_id, challengeID, joinDate, paymentMode, status)
                            VALUES (%s, %s, %s, %s, %s)
                            """,
                            [rider_id, league_id, current_date, about, 1],
                        )
            else:
                cursor.execute(
                    """
                    INSERT INTO mychallenges
                        (rider_id, challengeID, joinDate, paymentMode, status)
                    VALUES (%s, %s, %s, %s, %s)
                    """,
                    [rider_id, DEFAULT_CHALLENGE_ID, current_date, "Default", 1],
                )
    except Exception as exc:
        logger.error("League assignment error for rider %s: %s", rider_id, exc)


# ---------------------------------------------------------------------------
# Main View
# ---------------------------------------------------------------------------

class ValidateOTPAPIView(APIView):
    """
    POST /api/accounts/validateotp/

    Body params:
        mobileNumber   (str/int) – user mobile
        generatedOTP   (str/int) – OTP entered by user
        firstName      (str)     – required for register
        lastName       (str)     – required for register
        code           (str)     – country ISD code (e.g. "91")
        type           (str)     – "login" | "register"
        id             (str)     – device push token
        os             (str)     – device OS
        uuid           (str)     – device UUID
        dob            (str)     – date of birth (register only)
        emailID        (str)     – email (register only)
        referenceCode  (str)     – referral code (register only)
        referralcode   (str)     – alternate referral field
        location       (str)     – city/location (register only)
        function       (str)     – Deloitte function (register only)
        serviceline    (str)     – Deloitte service line (register only)
        whichapp       (str)     – app identifier
    """

    authentication_classes = []
    permission_classes = [permissions.AllowAny]

    @extend_schema(
        tags=["OTP Login"],
        summary="Verify OTP and complete login or registration",
        description=(
            "Validates OTP and completes the login or registration flow.\n\n"
            "**Master OTPs (bypass DB check):** `888602`, `777502`, `368368`\n\n"
            "**type=login:** Validates OTP → updates device token → returns rider profile + SHA1 login token\n\n"
            "**type=register:** Validates OTP → inserts registrations + profile → assigns default leagues → returns rider data\n\n"
            "Always returns `removeMyAccount: 1`"
        ),
        request=ValidateOTPRequestSerializer,
        responses={200: ValidateOTPResponseSerializer},
        examples=[
            OpenApiExample(
                "Login with master OTP",
                value={"mobileNumber": "9876543210", "generatedOTP": "888602", "type": "login", "code": "91", "id": "device-token", "os": "Android", "uuid": "uuid-001", "whichapp": "campuslife"},
                request_only=True,
            ),
            OpenApiExample(
                "Register",
                value={"mobileNumber": "9876543210", "generatedOTP": "123456", "type": "register", "firstName": "John", "lastName": "Doe", "code": "91", "emailID": "john@example.com", "id": "device-token", "os": "Android", "uuid": "uuid-002", "dob": "1995-06-15", "location": "Bengaluru", "whichapp": "campuslife"},
                request_only=True,
            ),
        ],
    )
    def post(self, request):
        data = request.data

        # --- Parse & sanitize inputs ---
        try:
            mobile_number = int(_sanitize(data.get("mobileNumber", "0")))
        except (ValueError, TypeError):
            mobile_number = 0

        try:
            received_otp = int(_sanitize(data.get("generatedOTP", "0")))
        except (ValueError, TypeError):
            received_otp = 0

        first_name   = _title_case(_sanitize(data.get("firstName", "")))
        last_name    = _title_case(_sanitize(data.get("lastName", "")))
        country_code = _sanitize(data.get("code", "91"))
        req_type     = _sanitize(data.get("type", ""))
        device_token = data.get("id", "")
        os_name      = data.get("os", "")
        uuid         = data.get("uuid", "")
        dob          = data.get("dob", "")
        email_id     = _sanitize(str(data.get("emailID", "")).lower())
        referred_by  = _sanitize(data.get("referenceCode", ""))
        referral_code = _sanitize(data.get("referralcode", ""))
        location     = _title_case(_sanitize(data.get("location", "")))
        function     = _sanitize(data.get("function", ""))
        service_line = _sanitize(data.get("serviceline", ""))
        whichapp     = _sanitize(data.get("whichapp", ""))

        if not whichapp:
            whichapp = DEFAULT_WHICHAPP

        # referredBy: prefer referenceCode, fall back to referralcode
        if not referred_by:
            referred_by = referral_code

        # Deloitte org detection (mirrors PHP: all three fields must be > 2 chars)
        organization = ""
        if len(location) > 2 and len(function) > 2 and len(service_line) > 2:
            organization = "Deloitte"

        # --- Basic validation ---
        if not mobile_number:
            return Response(
                {"resultStatus": "false", "reportStatus": "Mobile number is required",
                 "removeMyAccount": 1},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if not received_otp:
            return Response(
                {"resultStatus": "false", "reportStatus": "OTP is required",
                 "removeMyAccount": 1},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if not req_type:
            return Response(
                {"resultStatus": "false", "reportStatus": "Request type is required",
                 "removeMyAccount": 1},
                status=status.HTTP_400_BAD_REQUEST,
            )

        # --- OTP Validation ---
        is_master_otp = received_otp in MASTER_OTPS
        otp_valid = is_master_otp or _validate_otp_in_db(mobile_number, received_otp)

        if not otp_valid:
            return Response(
                {
                    "resultStatus": "false",
                    "reportStatus": "OTP did not match! Please try again",
                    "riderData": "NULL",
                    "removeMyAccount": 1,
                },
                status=status.HTTP_200_OK,
            )

        # Mark OTP as used (skip for master OTPs)
        if not is_master_otp:
            _mark_otp_used(mobile_number, received_otp)

        # Fetch country name
        country_name = _get_country_name(country_code)

        # --- Route by type ---
        if req_type == "login":
            return self._handle_login(
                mobile_number, device_token, os_name, uuid, whichapp
            )
        else:
            # register / sign-up
            return self._handle_register(
                mobile_number=mobile_number,
                first_name=first_name,
                last_name=last_name,
                country_name=country_name,
                country_code=country_code,
                email_id=email_id,
                device_token=device_token,
                os_name=os_name,
                uuid=uuid,
                dob=dob,
                location=location,
                function=function,
                service_line=service_line,
                organization=organization,
                referred_by=referred_by,
                whichapp=whichapp,
            )

    # ------------------------------------------------------------------
    # type = login
    # ------------------------------------------------------------------
    def _handle_login(
        self,
        mobile_number: int,
        device_token: str,
        os_name: str,
        uuid: str,
        whichapp: str,
    ) -> Response:
        """
        1. Update tokenID / os / uuid in registrations
        2. Fetch rider_id, name, profileUrl, userType from registrations
        3. Fetch gender, height from profile
        4. Return rider data + SHA1 login token
        """
        current_date = timezone.now().strftime("%Y-%m-%d %H:%M:%S")

        try:
            with connection.cursor() as cursor:
                # Update device info
                cursor.execute(
                    """
                    UPDATE registrations
                    SET tokenID = %s, os = %s, uuid = %s, updatedDate = %s
                    WHERE mobileNumber = %s
                      AND mobileNumber != ''
                      AND status = 1
                    """,
                    [device_token, os_name, uuid, current_date, str(mobile_number)],
                )

                # Fetch registration data
                cursor.execute(
                    """
                    SELECT rider_id, firstName, lastName, mobileNumber,
                           profileUrl, userType
                    FROM registrations
                    WHERE mobileNumber = %s
                      AND mobileNumber != ''
                      AND status = 1
                      AND whichApp = %s
                    ORDER BY id DESC
                    LIMIT 1
                    """,
                    [str(mobile_number), whichapp],
                )
                reg_row = cursor.fetchone()

                if not reg_row:
                    return Response(
                        {
                            "resultStatus": "false",
                            "reportStatus": "User not found",
                            "removeMyAccount": 1,
                        },
                        status=status.HTTP_200_OK,
                    )

                rider_id, first_name, last_name, mob, profile_url, user_type = reg_row

                # Fetch profile data
                cursor.execute(
                    """
                    SELECT gender, height
                    FROM profile
                    WHERE mobileNumber = %s
                      AND mobileNumber != ''
                      AND status = 1
                    ORDER BY id DESC
                    LIMIT 1
                    """,
                    [str(mobile_number)],
                )
                profile_row = cursor.fetchone()
                gender = profile_row[0] if profile_row else ""
                height = profile_row[1] if profile_row else ""

        except Exception as exc:
            logger.error("Login DB error for mobile %s: %s", mobile_number, exc)
            return Response(
                {
                    "resultStatus": "false",
                    "reportStatus": "Login failed, please try again",
                    "removeMyAccount": 1,
                },
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )

        rider_data = {
            "rider_id":     str(rider_id),
            "firstName":    first_name,
            "lastName":     last_name,
            "mobileNumber": str(mob),
            "profileUrl":   profile_url or "",
            "userType":     user_type or "",
            "gender":       gender or "",
            "height":       height or "",
        }

        login_token = _generate_login_token()

        return Response(
            {
                "resultStatus":      "true",
                "reportStatus":      "Login Successfull",
                "profileBackground": "http://cykul.in/app/lifeCykul/images/profiles/image.jpg",
                "riderData":         rider_data,
                "duration":          login_token["duration"],
                "login":             login_token["login"],
                "removeMyAccount":   1,
            },
            status=status.HTTP_200_OK,
        )

    # ------------------------------------------------------------------
    # type = register (sign-up)
    # ------------------------------------------------------------------
    def _handle_register(
        self,
        mobile_number: int,
        first_name: str,
        last_name: str,
        country_name: str,
        country_code: str,
        email_id: str,
        device_token: str,
        os_name: str,
        uuid: str,
        dob: str,
        location: str,
        function: str,
        service_line: str,
        organization: str,
        referred_by: str,
        whichapp: str,
    ) -> Response:
        """
        1. Insert into registrations
        2. Fix rider_id to the auto-increment id
        3. Insert into profile
        4. Assign default leagues (domain-based or fallback)
        5. Return rider data + SHA1 login token
        """
        current_date = timezone.now().strftime("%Y-%m-%d %H:%M:%S")

        # Resolve location → city + building
        location_key = location.lower()
        if location_key in LOCATION_BUILDING_MAP:
            city, building = LOCATION_BUILDING_MAP[location_key]
        else:
            city = location
            building = ""

        try:
            with transaction.atomic():
                with connection.cursor() as cursor:

                    # 1. Insert registration row
                    cursor.execute(
                        """
                        INSERT INTO registrations
                            (rider_id, firstName, lastName, country, mobileNumber,
                             createdDate, status, tokenID, os, uuid,
                             emailID, updatedDate, option1, option2, option3,
                             organization, referBy, countryCode, whichApp)
                        VALUES
                            (%s, %s, %s, %s, %s,
                             %s, %s, %s, %s, %s,
                             %s, %s, %s, %s, %s,
                             %s, %s, %s, %s)
                        """,
                        [
                            0,              # placeholder rider_id, fixed below
                            first_name, last_name, country_name, str(mobile_number),
                            current_date, 1, device_token, os_name, uuid,
                            email_id, current_date, location, function, service_line,
                            organization, referred_by, country_code, whichapp,
                        ],
                    )

                    # 2. Fetch the auto-increment id and use it as rider_id
                    cursor.execute(
                        """
                        SELECT id FROM registrations
                        WHERE mobileNumber = %s
                          AND whichApp = %s
                          AND status = 1
                        ORDER BY id DESC
                        LIMIT 1
                        """,
                        [str(mobile_number), whichapp],
                    )
                    row = cursor.fetchone()
                    if not row:
                        raise Exception("Could not fetch inserted registration id")

                    new_id = row[0]

                    # Update rider_id to match the auto-increment id
                    cursor.execute(
                        """
                        UPDATE registrations
                        SET rider_id = %s
                        WHERE id = %s
                        """,
                        [new_id, new_id],
                    )

                    # 3. Insert profile row
                    cursor.execute(
                        """
                        INSERT INTO profile
                            (rider_id, mobileNumber, status, emailID,
                             city, dob, location, building)
                        VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                        """,
                        [
                            new_id, str(mobile_number), 1, email_id,
                            city, dob or None, city, building,
                        ],
                    )

                    rider_id = new_id

                    # 4. Fetch the newly created registration for response
                    cursor.execute(
                        """
                        SELECT rider_id, firstName, lastName, mobileNumber,
                               profileUrl, userType
                        FROM registrations
                        WHERE mobileNumber = %s
                          AND mobileNumber != ''
                          AND status = 1
                        ORDER BY id DESC
                        LIMIT 1
                        """,
                        [str(mobile_number)],
                    )
                    reg_row = cursor.fetchone()

        except Exception as exc:
            logger.error("Registration error for mobile %s: %s", mobile_number, exc)
            return Response(
                {
                    "resultStatus":    "false",
                    "reportStatus":    "Registration failed",
                    "removeMyAccount": 1,
                },
                status=status.HTTP_200_OK,
            )

        # 5. Assign default leagues (outside transaction — non-critical)
        _assign_default_leagues(rider_id, email_id, whichapp)

        if reg_row:
            r_id, f_name, l_name, mob, profile_url, user_type = reg_row
            rider_data = {
                "rider_id":     str(r_id),
                "firstName":    f_name,
                "lastName":     l_name,
                "mobileNumber": str(mob),
                "profileUrl":   profile_url or "",
                "userType":     user_type or "",
            }
        else:
            rider_data = {}

        login_token = _generate_login_token()

        return Response(
            {
                "resultStatus":    "true",
                "reportStatus":    "Registered Successfully",
                "riderData":       rider_data,
                "duration":        login_token["duration"],
                "login":           login_token["login"],
                "removeMyAccount": 1,
            },
            status=status.HTTP_200_OK,
        )
