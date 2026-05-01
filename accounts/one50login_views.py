"""
one50login_views.py

Python/Django REST equivalent of one50Login.php
Handles three operation types via POST:
  - type=login     : Check mobile registration, generate & send OTP
  - type=issueList : Submit a reported problem and notify via email
  - type=register  : Register new user (duplicate check + OTP)

whichapp routing is handled here; each sub-app can override behaviour
by being listed in WHICHAPP_HANDLERS below.
"""

import random
import logging
from datetime import datetime, timedelta

from django.utils import timezone
from django.core.mail import send_mail
from django.conf import settings

from drf_spectacular.utils import extend_schema, OpenApiParameter, OpenApiExample
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status, permissions

from .models import Registrations
from .utils.sms_setup import send_sms
from .utils.email_setup import send_email
from .schemas import (
    One50LoginRequestSerializer,
    One50LoginResponseSerializer,
    
)

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

# Apps that are routed through this endpoint (mirrors PHP include() list)
WHICHAPP_HANDLERS = {
    "thub", "vidyabharat", "heal", "onerupee",
    "youthforseva", "carelon", "ontropi", "swagraam", "campuslife",
}

DEFAULT_WHICHAPP = "Lifecykul"

OTP_TIMER = "600"  # seconds, returned to client

ISSUES_LIST = [
    "How can I register?",
    "Did not receive OTP",
    "Did not receive OTP via email",
    "Trouble in logging-in",
    "How can I update my email address?",
]

# Domain-specific filter data (mirrors PHP bottom section)
DOMAIN_FILTERS = {
    "deloitte.com": {
        "locations": [
            "Ahmedabad", "Baroda", "Bengaluru", "Chennai", "Coimbatore",
            "Coimbatore - CEC", "Delhi", "Goa", "Hague", "Hyderabad",
            "Houston", "Jamshedpur", "Kochi", "Kolkata", "London",
            "Mumbai - OIC", "Mumbai - CEC", "Mumbai - LCP", "Pune",
            "UK", "Bhubaneshwar",
        ],
        "functions": [
            "Audit & Assurance", "Consulting", "Enabling Areas",
            "Financial Advisory", "Risk Advisory", "Tax",
        ],
        "services": {
            "Audit & Assurance": ["Assurance", "Audit"],
            "Consulting": ["BO", "DCM", "ET&P", "HC", "National Office", "SA&MA"],
            "Enabling Areas": [
                "Admin", "B&C", "COG", "C&I", "CSR", "Finance", "HR", "IT",
                "National Office", "OGC/Legal", "Partner Matters", "RRO",
                "Strategy & Innovation", "CEC",
            ],
            "Financial Advisory": [
                "CF", "F&DS", "TS", "Business Modelling", "Valuation",
                "Data Analytics", "Restructuring Services",
            ],
            "Risk Advisory": ["A&IC", "CYBER", "R&LS", "RA Others"],
            "Tax": [
                "BPS", "Business Tax", "GES", "IDT", "M&A", "Tax NFL",
                "TP", "Tax Technology", "Global Transfer Pricing Center",
            ],
        },
    },
    "deloitte.co.uk": None,   # same as deloitte.com — resolved at runtime
    "deloitte.nl": None,
    "unifedbank.com": {
        "locations": [
            "India", "Philippines", "United States", "Germany", "Romania",
            "United Kingdom", "Austria", "United Arab Emirates",
            "Singapore", "Australia", "Mexico",
        ],
        "functions": [
            "Global Cash Management", "Foreign Exchange", "Trade Finance",
            "Online Services", "Import & Export Services",
        ],
        "services": {
            "Global Cash Management": ["Savings Accounts", "Money Market Deposit Accounts"],
            "Foreign Exchange": ["Trading", "Future Exchanges", "Spot Exchanges"],
            "Trade Finance": ["Export Credit", "Invoicing"],
            "Online Services": ["Loans", "Exchange"],
            "Import & Export Services": ["Trade", "Customs"],
        },
    },
}

# Domains that trigger a custom league registration screen
EXTRA_REG_SCREEN_DOMAINS = {
    "deloitte.com", "deloitte.co.uk", "deloitte.nl",
    "nagarro.com", "nagarro-es.com",
}


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _sanitize(value: str) -> str:
    """Mirrors PHP test_input(): strip tags, trim, remove < >."""
    if not isinstance(value, str):
        value = str(value) if value is not None else ""
    value = value.strip()
    value = value.replace("<", "").replace(">", "")
    return value


def _get_domain(email: str) -> str:
    """Extract domain from an email address."""
    parts = email.split("@")
    return parts[-1].lower() if len(parts) >= 2 else ""


def _get_filters_for_domain(domain: str) -> dict:
    """Return domain-specific filter payload."""
    # Deloitte sub-domains share the same filter as deloitte.com
    if domain in ("deloitte.co.uk", "deloitte.nl"):
        domain = "deloitte.com"
    return DOMAIN_FILTERS.get(domain, {}) or {}


def _generate_otp() -> str:
    return str(random.randint(100000, 999999))


def _build_base_response(domain: str) -> dict:
    """Build the common tail fields every response includes."""
    return {
        "timer": OTP_TIMER,
        "issuesList": ISSUES_LIST,
        "filters": _get_filters_for_domain(domain),
    }


def _build_otp_html(otp: str, whichapp: str) -> str:
    """
    Build HTML OTP email body — mirrors PHP emailGateway.php template.
    """
    return f"""<!DOCTYPE html>
<html>
<head>
    <title>OTP - {whichapp} Login</title>
    <style>
        tr.border_bottom td {{ border-bottom: 1pt solid #666666; }}
        tr.border_top td {{ border-top: 1pt solid #666666; }}
        tr.dotted_border td {{ border-bottom: 1pt dotted #666666; }}
        tbody.solid_border_left tr {{ border-left: 1pt dotted #666666; }}
    </style>
</head>
<body>
    <div style="font-family: Calibri; font-size: 18px; color: black;">
        <p><strong>{otp}</strong></p>
        <p>is your One Time Password (OTP) for {whichapp} App Login.</p>
        <p>This OTP is valid for 10 minutes. Do not share it with anyone.</p>
    </div>
</body>
</html>"""


def _send_otp_notifications(
    mobile_number: str,
    country_code: str,
    email_receiver: str,
    otp: str,
    whichapp: str,
    allowed_domains: list,
) -> dict:
    """
    Send OTP via SMS and/or email depending on country code and domain rules.
    Returns {'sent': bool, 'email_sent': bool}.
    """
    sent = False
    email_sent = False
    domain = _get_domain(email_receiver)

    try:
        if str(country_code) != "91":
            # International: send via email only
            if len(email_receiver) > 5:
                subject = f"{email_receiver} : OTP - {whichapp} App Login!"
                result = send_email(
                    to_email=email_receiver,
                    subject=subject,
                    message=f"Your OTP for {whichapp} is: {otp}. Valid for 10 minutes.",
                    html_message=_build_otp_html(otp, whichapp),
                )
                if "successfully" in result.lower():
                    email_sent = sent = True
                else:
                    logger.warning("OTP email failed (international): %s", result)
        else:
            # Domestic (India)
            if domain not in allowed_domains:
                # Send SMS for non-exclusive domains
                sms_content = f"{otp} is your One Time Password (OTP) for {whichapp}."
                send_sms(mobile_number=mobile_number, message=sms_content)

            sent = True

            # Always try email if address is present
            if len(email_receiver) >= 5:
                subject = f"{email_receiver} : OTP - {whichapp} App Login!"
                result = send_email(
                    to_email=email_receiver,
                    subject=subject,
                    message=f"Your OTP for {whichapp} is: {otp}. Valid for 10 minutes.",
                    html_message=_build_otp_html(otp, whichapp),
                )
                if "successfully" in result.lower():
                    email_sent = True
                else:
                    logger.warning("OTP email failed (domestic): %s", result)

    except Exception as exc:
        logger.error("OTP notification error: %s", exc)

    return {"sent": sent, "email_sent": email_sent}


def _get_allowed_domains() -> list:
    """
    Fetch allowed/exclusive domains from the DB.
    Falls back to an empty list if the table is unavailable.
    """
    try:
        from django.db import connection
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT domain FROM exclusiveLeagues WHERE status = 1 GROUP BY domain"
            )
            rows = cursor.fetchall()
        return [row[0].lower() for row in rows]
    except Exception as exc:
        logger.warning("Could not fetch exclusiveLeagues: %s", exc)
        return []


# ---------------------------------------------------------------------------
# Main View
# ---------------------------------------------------------------------------

class One50LoginAPIView(APIView):
    """
    POST /accounts/one50login/

    Body params:
        mobileNumber  (str)  – user's mobile number
        code          (str)  – country code (e.g. 91)
        type          (str)  – "login" | "issueList" | "register"
        whichapp      (str)  – app identifier (default: "Lifecykul")
        emailID       (str)  – required for register type
        issueList     (str)  – required for issueList type
    """

    authentication_classes = []
    permission_classes = [permissions.AllowAny]

    @extend_schema(
        tags=["OTP Login"],
        summary="Send OTP / Submit Issue",
        description=(
            "Handles three operation types:\n\n"
            "- **login**: Check if mobile is registered → generate OTP → send via SMS + email\n"
            "- **register**: Duplicate check → generate OTP → send via SMS + email\n"
            "- **issueList**: Submit a reported problem → notify info@lifecykul.com\n\n"
            "**whichapp values:** Lifecykul | campuslife | carelon | thub | vidyabharat | "
            "heal | onerupee | youthforseva | ontropi | swagraam\n\n"
            "**Country code 91 (India):** OTP sent via SMS + email\n\n"
            "**International:** OTP sent via email only"
        ),
        request=One50LoginRequestSerializer,
        responses={200: One50LoginResponseSerializer},
        examples=[
            OpenApiExample(
                "Login – India",
                value={"mobileNumber": "9876543210", "code": "91", "type": "login", "whichapp": "campuslife"},
                request_only=True,
            ),
            OpenApiExample(
                "Register",
                value={"mobileNumber": "9876543210", "code": "91", "type": "register", "emailID": "user@example.com", "whichapp": "campuslife"},
                request_only=True,
            ),
            OpenApiExample(
                "Issue List",
                value={"mobileNumber": "9876543210", "code": "91", "type": "issueList", "issueList": "Did not receive OTP", "whichapp": "campuslife"},
                request_only=True,
            ),
        ],
    )
    def post(self, request):
        data = request.data

        mobile_number = _sanitize(data.get("mobileNumber", ""))
        country_code  = _sanitize(data.get("code", "91"))
        req_type      = _sanitize(data.get("type", ""))
        whichapp      = _sanitize(data.get("whichapp", ""))

        if not whichapp:
            whichapp = DEFAULT_WHICHAPP

        # Validate required fields
        if not mobile_number:
            return Response(
                {"resultStatus": "false", "reportStatus": "Mobile number is required"},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if not req_type:
            return Response(
                {"resultStatus": "false", "reportStatus": "Request type is required"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        # Route by type
        if req_type == "login":
            return self._handle_login(mobile_number, country_code, whichapp)
        elif req_type == "issueList":
            return self._handle_issue_list(request, mobile_number, whichapp)
        elif req_type == "register":
            return self._handle_register(mobile_number, country_code, whichapp, data)
        else:
            return Response(
                {"resultStatus": "false", "reportStatus": "Invalid request type"},
                status=status.HTTP_400_BAD_REQUEST,
            )

    # ------------------------------------------------------------------
    # type = login
    # ------------------------------------------------------------------
    def _handle_login(self, mobile_number: str, country_code: str, whichapp: str):
        """
        Check if mobile is registered → generate OTP → send via SMS/email.
        """
        domain = ""

        try:
            registration = Registrations.objects.filter(
                mobilenumber=mobile_number,
                status=1,
                whichapp=whichapp,
            ).exclude(mobilenumber="").first()
        except Exception as exc:
            logger.error("Login DB error: %s", exc)
            return Response(
                {"resultStatus": "false", "reportStatus": "Could not send OTP please try again"},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )

        if not registration:
            response_data = {
                "resultStatus": "false",
                "mobileNumber": mobile_number,
                "reportStatus": (
                    "Sorry! this is not a registered mobile number. "
                    "Please enter a valid/registered mobile number or SignUp with this number"
                ),
                "reportStatusNew": (
                    "This number is not registered. Change to a registered number above & REFRESH; "
                    "or, register this number by filling in below to PROCEED."
                ),
            }
            response_data.update(_build_base_response(domain))
            return Response(response_data, status=status.HTTP_200_OK)

        email_receiver = (registration.emailid or "").lower()
        domain = _get_domain(email_receiver)
        otp = _generate_otp()
        allowed_domains = _get_allowed_domains()

        result = _send_otp_notifications(
            mobile_number=mobile_number,
            country_code=country_code,
            email_receiver=email_receiver,
            otp=otp,
            whichapp=whichapp,
            allowed_domains=allowed_domains,
        )

        if result["sent"]:
            if str(country_code) != "91" and result["email_sent"]:
                report_status = (
                    "Please enter the OTP sent to your registered email address "
                    "to verify your account!"
                )
            else:
                report_status = (
                    "Please enter the OTP sent to your registered mobile number "
                    "and email address to verify your account!"
                )
            response_data = {"resultStatus": "true", "reportStatus": report_status}
        else:
            if str(country_code) != "91":
                report_status = "Could not find registered email ID"
            else:
                report_status = "Could not send OTP please try again"
            response_data = {"resultStatus": "false", "reportStatus": report_status}

        response_data.update(_build_base_response(domain))
        return Response(response_data, status=status.HTTP_200_OK)

    # ------------------------------------------------------------------
    # type = issueList
    # ------------------------------------------------------------------
    def _handle_issue_list(self, request, mobile_number: str, whichapp: str):
        """
        Submit a reported problem and send an email notification.
        """
        issue_list = _sanitize(request.data.get("issueList", ""))
        domain = ""

        if not issue_list:
            return Response(
                {"resultStatus": "false", "reportStatus": "issueList is required"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            registration = Registrations.objects.filter(
                mobilenumber=mobile_number,
                status=1,
            ).exclude(mobilenumber="").first()
        except Exception as exc:
            logger.error("issueList DB error: %s", exc)
            return Response(
                {"resultStatus": "false", "reportStatus": "Could not process request"},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )

        name = ""
        email_id = ""
        if registration:
            name = f"{registration.firstname or ''} {registration.lastname or ''}".strip()
            email_id = (registration.emailid or "").lower()
            domain = _get_domain(email_id)

        # Persist the reported problem via raw SQL (mirrors PHP insert)
        try:
            from django.db import connection
            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    INSERT INTO reportedProblems
                        (firstname, lastname, emailID, mobileNumber, problems,
                         status, reportedON, whichApp)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                    """,
                    [
                        registration.firstname if registration else "",
                        registration.lastname if registration else "",
                        email_id,
                        mobile_number,
                        issue_list,
                        1,
                        timezone.now(),
                        whichapp,
                    ],
                )
        except Exception as exc:
            logger.warning("Could not insert reportedProblems: %s", exc)

        # Send notification email
        try:
            html_body = f"""
            <html><body>
            <div style="font-family:Calibri;font-size:18px;color:black;">
                <p>{issue_list}</p>
                <p>Issues list received from a user.</p>
            </div>
            <div style="font-family:Calibri;font-size:16px;color:green;">
                Request sent from:
                <ul>
                    <li>Name: {name}</li>
                    <li>Mobile Number: {mobile_number}</li>
                    <li>EmailID: {email_id}</li>
                </ul>
            </div>
            </body></html>
            """
            send_email(
                to_email="info@lifecykul.com",
                subject="Lifecykul Login Screen - Queries!",
                message=html_body,
            )
            response_data = {
                "resultStatus": "true",
                "reportStatus": "Your request has been submitted successfully!",
            }
        except Exception as exc:
            logger.error("issueList email error: %s", exc)
            response_data = {
                "resultStatus": "false",
                "reportStatus": "Could not send OTP please try again",
            }

        response_data.update(_build_base_response(domain))
        return Response(response_data, status=status.HTTP_200_OK)

    # ------------------------------------------------------------------
    # type = register
    # ------------------------------------------------------------------
    def _handle_register(
        self, mobile_number: str, country_code: str, whichapp: str, data: dict
    ):
        """
        Check for duplicate registration → generate OTP → send via SMS/email.
        """
        email_receiver = _sanitize(data.get("emailID", "")).lower()
        domain = _get_domain(email_receiver)
        allowed_domains = _get_allowed_domains()

        # Duplicate check: use email for allowed domains, mobile otherwise
        try:
            if domain in allowed_domains:
                duplicate_exists = Registrations.objects.filter(
                    emailid=email_receiver,
                    status=1,
                    whichapp=whichapp,
                ).exclude(emailid="").exists()
            else:
                duplicate_exists = Registrations.objects.filter(
                    mobilenumber=mobile_number,
                    status=1,
                    whichapp=whichapp,
                ).exclude(mobilenumber="").exists()
        except Exception as exc:
            logger.error("Register duplicate check error: %s", exc)
            return Response(
                {"resultStatus": "false", "reportStatus": "Could not send OTP please try again"},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )

        if duplicate_exists:
            response_data = {
                "resultStatus": "false",
                "reportStatus": (
                    "Sorry, this mobile number/email address has been already registered. "
                    "Please click on 'LOGIN' and enter your registered mobile number"
                ),
                "reportStatusNew": (
                    "This number is not registered. Change to a registered number above & REFRESH; "
                    "or, register this number by filling in below to PROCEED."
                ),
            }
            response_data.update(_build_base_response(domain))
            return Response(response_data, status=status.HTTP_200_OK)

        # Generate OTP
        otp = _generate_otp()

        # customLeague flag (mirrors PHP $extraRegScreen check)
        custom_league = 1 if domain in EXTRA_REG_SCREEN_DOMAINS else 0

        # Send OTP
        result = _send_otp_notifications(
            mobile_number=mobile_number,
            country_code=country_code,
            email_receiver=email_receiver,
            otp=otp,
            whichapp=whichapp,
            allowed_domains=allowed_domains,
        )

        if result["sent"] or result["email_sent"]:
            response_data = {
                "resultStatus": "true",
                "reportStatus": (
                    "Please enter the OTP sent to your registered mobile number "
                    "and email address to verify your account!"
                ),
                "customLeague": custom_league,
            }
        else:
            response_data = {
                "resultStatus": "false",
                "reportStatus": "Could not send OTP please try again",
                "customLeague": custom_league,
            }

        response_data.update(_build_base_response(domain))
        return Response(response_data, status=status.HTTP_200_OK)
