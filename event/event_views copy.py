import math
from django.db import models
from django.db.models import Q, OuterRef, Exists, Count
import pandas as pd
import os
import random
import json
from django.conf import settings
from django.utils import timezone
from datetime import datetime, timedelta
from django.db import connection, transaction
from django.db.utils import IntegrityError
from accounts.models import AdminUsers, Challenges150, Departments, Registrations
from event.serializers import EventLocationSerializer
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from setting.model import AdditionalFeatures, AppTileCategory, AssignTilewebview
from .models import Activity, CheckinCheckoutTimestamp, EventCategory, EventLocation, College  # adjust imports if different
from django.core.files.storage import default_storage
from django.core.files.base import ContentFile
from django.utils.text import slugify
from rest_framework import permissions
from rest_framework_simplejwt.authentication import JWTAuthentication
from rest_framework.permissions import IsAuthenticated
import traceback
from accounts.utils.audit_logs import create_audit_log
import requests
from django.conf import settings
from configure.models import GeneralConfigure
import requests
from django.db.models import Q
from django.utils.timezone import now
from .s3_utils import generate_banner_image, generate_tile_image,upload_file_to_s3
GOOGLE_MAPS_API_KEY = "AIzaSyAIoGRnaBX6G24GRHlC9ja7ZTSGJRMTLeU"  # move to settings.py in production
from django.utils import timezone
from django.utils.dateparse import parse_datetime
def get_lat_lng_from_address(address):
    """
    Get latitude and longitude using Google Geocoding API
    """
    try:
        if not address:
            return None, None
        
        getconfig = GeneralConfigure.objects.only("map_key").first()
        GOOGLE_MAPS_API_KEY = ''
        if getconfig:
            GOOGLE_MAPS_API_KEY = getconfig.map_key
     
        url = "https://maps.googleapis.com/maps/api/geocode/json"

        params = {
            "address": address,
            "key": GOOGLE_MAPS_API_KEY
        }

        response = requests.get(url, params=params, timeout=10)
        print(response)
        data = response.json()
        
        print("Google geocode response:", data)

        if data.get("status") == "OK":
            location = data["results"][0]["geometry"]["location"]
            return location["lat"], location["lng"]

    except Exception as e:
        print("Geocode error:", e)

    return None, None


def parse_datetime_safe(dt):
    if not dt:
        return None

    # If string → convert
    if isinstance(dt, str):
        dt = parse_datetime(dt)

    # If naive → make aware
    if dt and timezone.is_naive(dt):
        dt = timezone.make_aware(dt)

    return dt

# ---------- Helpers ----------
def test_input(value):
    if value is None:
        return ""
    # replicate the PHP cleanup behavior conservatively
    v = str(value)
    v = v.strip()
    v = v.replace('\\', '')
    v = v.replace('<', '')
    v = v.replace('>', '')
    # Django templates escape; here we just return cleaned string
    return v

def format_url(url):
    if not url:
        return ""
    url = str(url).strip()
    if url and not url.startswith(('http://', 'https://')):
        return 'https://' + url
    return url

# def parse_datetime_safe(date_str, time_str):
#     dt_str = f"{date_str} {time_str}".strip()
#     if not dt_str:
#         return None

#     try:
#         return datetime.strptime(dt_str, "%Y-%m-%d %H:%M")
#     except Exception:
#         return None
    
def fetch_single_row(query, params=()):
    with connection.cursor() as cursor:
        cursor.execute(query, params)
        row = cursor.fetchone()
        if row:
            # return as dict using cursor.description
            desc = [col[0] for col in cursor.description]
            return dict(zip(desc, row))
        return None

# def execute_sql(query, params=()):
#     with connection.cursor() as cursor:
#         cursor.execute(query, params)
#         return cursor.rowcount
def combine_date_time(date_str, time_str):
    if not date_str or not time_str:
        return None
    dt_str = f"{date_str} {time_str}"
    try:
        dt = datetime.strptime(dt_str, "%Y-%m-%d %H:%M")
        return timezone.make_aware(dt)
    except:
        return None
    
def execute_sql(query, params=()):
    """
    Safe SQL executor:
      - Uses with connection.cursor()
      - DOES NOT call connection.commit() (let transaction.atomic handle commits)
      - Checks placeholder count (%s) vs len(params) and raises helpful error if mismatch
    """
    # very small helper to count %s placeholders (only counts literal %s, not %% or others)
    expected = query.count('%s')
    actual = len(params) if params is not None else 0

    if expected != actual:
        # helpful diagnostics to avoid "not all arguments converted" errors
        msg = (f"Placeholder count mismatch: query has {expected} '%s' placeholders "
               f"but {actual} params provided.\nQUERY:\n{query}\nPARAMS:\n{params}")
        raise ValueError(msg)

    try:
        with connection.cursor() as cursor:
            cursor.execute(query, params)
            # Do NOT call connection.commit() — transaction.atomic must control commit/rollback.
            # If you need lastrowid for inserts, you can use cursor.lastrowid for MySQL or
            # appropriate driver-specific access (but beware portability).
            return True
    except Exception as e:
        print("SQL ERROR:", e)
        print("QUERY:", query)
        print("PARAMS:", params)
        raise
# ---------- Main API View ----------

def upload_file(f_obj, field_name):
    """
    Upload file to S3 and return the full S3 URL
    """
    if not f_obj:
        return None

    ext = os.path.splitext(f_obj.name)[1]
    timestamp = timezone.now().strftime("%y%m%d%H%M%S%f")
    filename = f"{slugify(field_name)}_{timestamp}{ext}"

    try:
        # Upload to S3
        s3_url = upload_file_to_s3(f_obj, filename, folder="campuslife/APTS/creative")
        return s3_url
    except Exception as e:
        print(f"Error uploading file to S3: {e}")
        # Fallback to local storage if S3 fails
        upload_dir = os.path.join(settings.MEDIA_ROOT, 'campuslife', 'APTS', 'creative')
        os.makedirs(upload_dir, exist_ok=True)
        relative_path = os.path.join("campuslife", "APTS", "creative", filename)
        default_storage.save(relative_path, ContentFile(f_obj.read()))
        return settings.BASE_URL + settings.MEDIA_URL + "campuslife/APTS/creative/" + filename

class EventCreateAPIView(APIView):
    authentication_classes = [JWTAuthentication] 
    permission_classes = [permissions.IsAuthenticated]

    @transaction.atomic

    def post(self, request):
        imported = 0
        try:
            data = request.data

            # -------------------------------
            # 1. BASIC INPUTS (sanitize)
            # -------------------------------
            addedBy = test_input(data.get("addedBy"))
            eventID = test_input(data.get("eventID"))
            departmentID = test_input(data.get("departmentID"))
            riderID = test_input(data.get("addedBy"))
            eventTitle = test_input(data.get("eventTitle")).strip().title()
            description = test_input(data.get("description"))
            location = test_input(data.get("location"))
            address = test_input(data.get("address"))
            mapLink = format_url(test_input(data.get("locationMap")))
            slots = int(data.get("membersCount") or 0)
            eventVisibility = test_input(data.get("eventVisibility") or "private")
            facultyEmail = test_input(data.get("facultyEmail") or "--")
            contactDetail = test_input(data.get("contactDetail") or "0000000000")
            id_category = test_input(data.get("id_category"))
            leagueType = 'My Events'  # Events go under "My Events" tile (MYEVENTS)
            timed = timezone.now().strftime("%y%m%d%H%M%S")
            currentDate = timezone.now()
            college_ids = request.data.getlist("id_college[]")

            if not college_ids:
                return Response({
                    "status": "error",
                    "message": "College ID is required"
                }, status=400)
           
            # -------------------------
            # EVENT TILE IMAGE
            # -------------------------
            event_image_file = request.FILES.get("eventImage")
            imageName = ''
            if event_image_file:
                eventImage = upload_file(event_image_file, "eventImage")
            else:
                eventImage = generate_tile_image(eventTitle)
            imageName = eventImage
            # -------------------------
            # EVENT BANNER
            # -------------------------
            event_banner_file = request.FILES.get("eventBanner")
          
            if event_banner_file:
                eventBanner = upload_file(event_banner_file, "eventBanner")
            else:
                eventBanner = generate_banner_image(eventTitle)
            bannerName = eventBanner   
            # -------------------------
            # INFO IMAGE
            # -------------------------
            # info_image_file = request.FILES.get("infoImage")

            # if info_image_file:
            #     infoImage = upload_to_s3(info_image_file, "infoImage")
            # else:
            #     infoImage = eventBanner
                        
            
         

            startTime = combine_date_time(data.get("start_date"), data.get("start_time"))
            endTime   = combine_date_time(data.get("end_date"), data.get("end_time"))

            for id_college in college_ids:
                inviteCode = random.randint(1, 999999)
                leagueID = f"CLCYOE{riderID}{timed}{id_college}"
                currentDate = timezone.now() 
                college_row = fetch_single_row("SELECT id,challenge_id FROM apts_colleges WHERE id = %s LIMIT 1", (id_college,))
                if  college_row:   
                    eventID = college_row.get('challenge_id')
                    id_college = college_row.get('id')
                    print("eventID:", eventID)
                    campus_query = """
                        SELECT challengeID FROM challenges150
                        WHERE masterLeague = %s AND rideName = %s AND status = 1
                        ORDER BY id ASC LIMIT 1
                    """
                    campus_row = fetch_single_row(campus_query, (eventID, leagueType))
                    if not campus_row:
                        return Response({
                            "status": "error",
                            "message": "Invalid campusAdminID or league type."
                        }, status=status.HTTP_400_BAD_REQUEST)
                    eventTileId = campus_row.get('challengeID')
                    print("eventTileId:", eventTileId)    
                    
                    # Construct masterLeague as {college_challenge_id}MYEVENTS
                    masterLeague = f"{eventID}MYEVENTS"
                
                    resultCard = data.get("resultCard", 0)
                    regLink = data.get("regLink", "")

                    # -------------------------------
                    # 4. Insert into leagueConfiguration (raw SQL since model not provided)
                    # -------------------------------
                    # Get category name for storage
                    category_name = None
                    try:
                        category_obj = EventCategory.objects.get(id=int(id_category)) if id_category else None
                        category_name = category_obj.category_name if category_obj else ""
                        print("dfsadsad",category_name)
                    except (EventCategory.DoesNotExist, ValueError):
                        category_name = ""
                
                    lc_query = """
                        INSERT INTO leagueConfiguration
                        (leagueID, leagueName, activityMode, createdBy, createdOn, status, invitationCode, leagueShortName, option1, option2, option3, startDate, endDate, organizerEmails, description, location, mapLink, event_category)
                        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                    """
                    activityMode = data.get("activityMode", "")
                    leagueShortName = data.get("leagueShortName", "")
                    option1 = location
                    option2 = data.get("function", "")
                    option3 = data.get("serviceline", "")
                    lc_params = (
                        leagueID, eventTitle.strip().title(), activityMode, riderID, currentDate, 1, inviteCode,
                        leagueShortName, option1, option2, option3, startTime or None, endTime or None,
                        facultyEmail, description, location, mapLink, category_name
                    )
                    execute_sql(lc_query, lc_params)
            
                    # -------------------------------
                    # 5. Get next tileOrder and insert into challenges150
                    # -------------------------------
                    res = fetch_single_row("SELECT MAX(tileOrder)+1 as tileOrder FROM challenges150", ())
                    tileOrder = res.get('tileOrder') if res and res.get('tileOrder') else 1
                    print("dddd1")
                    # challenges150 insert (fields as per your DB; adjust as necessary)
                    c150_query = """
                        INSERT INTO challenges150
                        (challengeID, rideName, category, categorytype, activityCategory, sportType, tabsOrder, tileOrder, date, startedDate, endDate, assignChalleges, status, rideLogo, rideBanner, eventType, eventTypes, donationCard, milestoneCard, teamSize, webURL, masterLeague, rewards, whichapp, subTile, searchable, event_category,about)
                        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                    """
                    sportType = data.get("sportType", "")
                    resultCard = data.get("resultCard", 0)
                    whichapp = data.get("whichapp", "campuslife")
                    c150_params = (
                        leagueID, eventTitle.strip().title(), "event", "leagues", "multiple", sportType, activityMode, tileOrder,
                        currentDate, startTime or currentDate, endTime or None, 1, 1,
                        eventImage or '', eventBanner or '', eventVisibility, "private", 0, 0,
                        slots, regLink, masterLeague, resultCard, whichapp, 1, 0, category_name,description
                    )
                    execute_sql(c150_query, c150_params)
                    print("dddd2")
                    # -------------------------------
                    # 6. Insert department rows for the event
                    # Format: departmentID = {PREFIX}{riderID}YOE{riderID[:3]}
                    # -------------------------------
                    
                    # Set webUrl for Event Info and Feedback
                    webUrl_eventinfo = f"{settings.BASE_URL}api/events/event-info/"

                    webUrl_feedback = ''
                    
                    # Get feedback webUrl from assigntilewebview if configured
                    features_row = AdditionalFeatures.objects.filter(display_type__iexact='Event').first()
                    if features_row:
                        cate_ids = features_row.id_apptilecate or []
                        for cate_id in cate_ids:
                            assigntile_row = fetch_single_row("SELECT * FROM apts_assigntilewebview WHERE id_apptilecate = %s LIMIT 1", (cate_id,))
                            if assigntile_row:
                                cat_obj = AppTileCategory.objects.filter(id_apptilecate=cate_id).first()
                                if cat_obj:
                                    cat_name = cat_obj.category_name.strip().lower()
                                    if cat_name in ['feedback']:
                                        webUrl_feedback = assigntile_row.get('webUrl', '')
                    
                    # DepartmentID suffix format: YOE + first 3 chars of riderID
                    dept_suffix = f"YOE{riderID[:3]}"
                    
                    # MULTIPOST departmentID (used as parent for PHOTOSUBMIT and VIEWPOST)
                    departmentID_multipost = f"MULTIPOST{leagueID}"
                    
                    # 1. Event Info (status=1, listOrder=1)
                    departmentID_eventinfo = f"LINFO{riderID}{dept_suffix}"
                    execute_sql("""
                        INSERT INTO departments (eventID, departmentID, status, name, category, gameTypeCategory, activity, activityBased, webUrl, imageUrl, stateDate, endDate, listOrder, newImageUrl, title, visibilityType, dateFilter)
                        VALUES (%s, %s, 1, 'Event info', 'webview', '', 'info', '', %s, 'https://cykul.in/dashboard/leagueAutomation/departments/Event Info (1).jpg', '0000-00-00 00:00:00', '0000-00-00 00:00:00', 1, 'No file uploaded or upload error.', '', 0, 1)
                    """, (leagueID, departmentID_eventinfo, webUrl_eventinfo))
                    
                    # 2. Checkin (status=0, listOrder=3)
                    departmentID_checkin = f"CHEKIN{riderID}{dept_suffix}"
                    execute_sql("""
                        INSERT INTO departments (eventID, departmentID, status, name, category, gameTypeCategory, activity, activityBased, webUrl, imageUrl, stateDate, endDate, listOrder, newImageUrl, title, visibilityType, dateFilter)
                        VALUES (%s, %s, 1, 'Checkin', 'scanqrcode', '', 'checkin', '', '', 'https://cykul.in/dashboard/leagueAutomation/departments/checkin.png', '0000-00-00 00:00:00', '0000-00-00 00:00:00', 3, '', '', 0, 1)
                    """, (leagueID, departmentID_checkin))
                    
                    # Add adminScanActivities for Checkin
                    qrcode_checkin = random.randint(1000111, 9999999)
                    execute_sql("""
                        INSERT INTO adminScanActivities (qrCode, country, status, eventID, departmentID, departmentName, checkin, category, alertMessage, image, itemCategory, stallName, itemCount, successMessage, failureMessage, enableDate, created_date, activity)
                        VALUES (%s, 'India', 1, %s, %s, 'Checkin', 1, 'qrcode', 'Click OK to do the Venue check-in', 'https://cykul.in/dashboard/leagueAutomation/departments/checkin.png', 'image', 'Check IN', 1, 'Venue Check-in successful', 'Looks like you have already done the venue check-in', '0000-00-00 00:00:00', %s, 'checkin')
                    """, (qrcode_checkin, leagueID, departmentID_checkin, currentDate))
                    
                    # 3. Checkout (status=0, listOrder=3)
                    departmentID_checkout = f"CHEKOUT{riderID}{dept_suffix}"
                    execute_sql("""
                        INSERT INTO departments (eventID, departmentID, status, name, category, gameTypeCategory, activity, activityBased, webUrl, imageUrl, stateDate, endDate, listOrder, newImageUrl, title, visibilityType, dateFilter)
                        VALUES (%s, %s, 1, 'Checkout', 'scanqrcode', '', 'checkout', '', '', 'https://cykul.in/dashboard/leagueAutomation/departments/checkout.png', '0000-00-00 00:00:00', '0000-00-00 00:00:00', 3, '', '', 0, 1)
                    """, (leagueID, departmentID_checkout))
                    
                    # Add adminScanActivities for Checkout
                    qrcode_checkout = random.randint(1000111, 9999999)
                    execute_sql("""
                        INSERT INTO adminScanActivities (qrCode, country, status, eventID, departmentID, departmentName, checkin, category, alertMessage, image, itemCategory, stallName, itemCount, successMessage, failureMessage, enableDate, created_date, activity)
                        VALUES (%s, 'India', 1, %s, %s, 'Checkout', 1, 'qrcode', 'Click OK to do the Venue check-out', 'https://cykul.in/dashboard/leagueAutomation/departments/checkout.png', 'image', 'Check OUT', 1, 'Venue Check-out successful', 'Looks like you have already done the venue check-out', '0000-00-00 00:00:00', %s, 'checkout')
                    """, (qrcode_checkout, leagueID, departmentID_checkout, currentDate))
                    
                    # 4. Photos & Videos - PARENT (status=1, listOrder=5)
                    execute_sql("""
                        INSERT INTO departments (eventID, departmentID, status, name, category, gameTypeCategory, activity, activityBased, webUrl, imageUrl, stateDate, endDate, listOrder, newImageUrl, title, visibilityType, dateFilter)
                        VALUES (%s, %s, 1, 'Photos & Videos', 'sublevel', '', '', '', '', 'https://cykul.in/dashboard/leagueAutomation/departments/Photos & Videos.jpg', '0000-00-00 00:00:00', '0000-00-00 00:00:00', 5, '', '', 0, 1)
                    """, (leagueID, departmentID_multipost))
                    
                    # 5. Invite (status=1, listOrder=6)
                    departmentID_invite = f"INVITE{riderID}{dept_suffix}"
                    execute_sql("""
                        INSERT INTO departments (eventID, departmentID, status, name, category, gameTypeCategory, activity, activityBased, webUrl, imageUrl, stateDate, endDate, listOrder, newImageUrl, title, visibilityType, dateFilter)
                        VALUES (%s, %s, 1, 'Invite', 'inviteSocial', '', 'Walk,Run,Cycle', '', '', 'https://zdotapps.com/CampusLife/campuses/clubs_groups/images/departments/InviteCL.jpg', '0000-00-00 00:00:00', '0000-00-00 00:00:00', 6, '', '', 0, 1)
                    """, (leagueID, departmentID_invite))
                    
                    # 6. Quick Help (status=0, listOrder=7)
                    departmentID_qhelp = f"QHELP{riderID}{dept_suffix}"
                    execute_sql("""
                        INSERT INTO departments (eventID, departmentID, status, name, category, gameTypeCategory, activity, activityBased, webUrl, imageUrl, stateDate, endDate, listOrder, newImageUrl, title, visibilityType, dateFilter)
                        VALUES (%s, %s, 1, 'Quick Help', 'quickhelp', '', '', '', '', 'https://zdotapps.com/CampusLife/campuses/clubs_groups/images/departments/QuickHelpCL.jpg', '0000-00-00 00:00:00', '0000-00-00 00:00:00', 7, '', '', 0, 1)
                    """, (leagueID, departmentID_qhelp))
                    
                    # # 7. Feedback (status=1, listOrder=7)
                    # departmentID_feedback = f"Feedba{timed}"
                    # execute_sql("""
                    #     INSERT INTO departments (eventID, departmentID, status, name, category, gameTypeCategory, activity, activityBased, webUrl, imageUrl, stateDate, endDate, listOrder, newImageUrl, title, visibilityType, dateFilter)
                    #     VALUES (%s, %s, 1, 'Feedback', 'webview', '', '', '', %s, 'https://cykul.in/dashboard/leagueAutomation/departments/tile_6901f2fb855a6_feedback.jpg', %s, %s, 7, 'https://cykul.in/app/lifeCykul/images/GoSocial/Share-on-Social-Media-Creative[Generic](1080x1080)-V2b.jpg', '', 0, 1)
                    # """, (leagueID, departmentID_feedback, webUrl_feedback, startTime or '0000-00-00 00:00:00', endTime or '0000-00-00 00:00:00'))
                    
                    # 8. Admin Services (status=1, listOrder=8, visibilityType=1)
                    departmentID_admin = f"ADMIN{leagueID}"
                    execute_sql("""
                        INSERT INTO departments (eventID, departmentID, status, name, category, gameTypeCategory, activity, activityBased, webUrl, imageUrl, stateDate, endDate, listOrder, newImageUrl, title, visibilityType, dateFilter)
                        VALUES (%s, %s, 1, 'Admin Services', 'sublevel', '', 'admin', '', '', 'https://cykul.in/dashboard/leagueAutomation/departments/Admin Services.jpg', '0000-00-00 00:00:00', '0000-00-00 00:00:00', 8, '', '', 1, 1)
                    """, (leagueID, departmentID_admin))
                    
                    # 9. Upload Post - CHILD of MULTIPOST (status=1, listOrder=4)
                    departmentID_photosubmit = f"PHOTOSUBMIT{riderID}{dept_suffix}"
                    execute_sql("""
                        INSERT INTO departments (eventID, departmentID, status, name, category, gameTypeCategory, activity, activityBased, webUrl, imageUrl, stateDate, endDate, listOrder, newImageUrl, title, visibilityType, dateFilter)
                        VALUES (%s, %s, 1, 'Upload Post', 'post', '', '', '', '', 'https://cykul.in/dashboard/leagueAutomation/departments/Upload.jpg', '0000-00-00 00:00:00', '0000-00-00 00:00:00', 4, '', '', 0, 1)
                    """, (departmentID_multipost, departmentID_photosubmit))
                    
                    # 10. View Posts - CHILD of MULTIPOST (status=1, listOrder=4)
                    departmentID_viewpost = f"VIEWPOST{riderID}{dept_suffix}"
                    execute_sql("""
                        INSERT INTO departments (eventID, departmentID, status, name, category, gameTypeCategory, activity, activityBased, webUrl, imageUrl, stateDate, endDate, listOrder, newImageUrl, title, visibilityType, dateFilter)
                        VALUES (%s, %s, 1, 'View Posts', 'searchposts', '', '', '', '', 'https://cykul.in/dashboard/leagueAutomation/departments/View Or Like.jpg', '0000-00-00 00:00:00', '0000-00-00 00:00:00', 4, '', '', 0, 1)
                    """, (departmentID_multipost, departmentID_viewpost))

                    inviteText = f"Hi, happy to invite you to the {eventTitle}. Invitation Code: {inviteCode}."
                    inviteImage = "https://cykul.in/app/lifeCykul/webservice/webview/legato/meetups/images/meetupV3.jpg"

                    execute_sql("""
                        INSERT INTO socialMediaContent
                        (challengeID, departmentID, tile, sms, wImage, wtext, lImage, ltext, fImage, ftext, iImage, itext, tImage, ttext, status, createdDate)
                        VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,1,%s)
                    """, (leagueID, '', 'invite', inviteText, inviteImage, inviteText, inviteImage, inviteText, inviteImage, inviteText, inviteImage, inviteText, inviteImage, inviteText, currentDate))

                    # quickhelpQuestions
                    qhQuestions = "Unable to create club,Unable invite associates,Unable to join club,Others"
                    execute_sql("INSERT INTO quickhelpQuestions (challengeID, questions, status) VALUES (%s,%s,1)", (leagueID, qhQuestions))

                    # imageFeedSettings
                    execute_sql("""
                        INSERT INTO imageFeedSettings
                        (eventID, enableUploaButton, uploadCount, dailyLimit, enabelJury, enableVote, enableTitle, userVotingLimit, enableHighResUpload, alertMessage, status)
                        VALUES (%s,1,20,20,0,0,1,0,0,%s,1)
                    """, (leagueID, 'All images should be related to the meetup'))

                    # videoFeedSettings
                    execute_sql("""
                        INSERT INTO videoFeedSettings
                        (eventID, enableUploaButton, uploadCount, durationAllowed, enabelJury, enableVote, enableTitle, userVotingLimit, enableHighResUpload, alertMessage, status)
                        VALUES (%s,1,5,60,0,0,1,0,0,%s,1)
                    """, (leagueID, 'All images should be related to the event'))

                    print("id_college:", id_college)    
                    college_obj = None
                    try:
                        college_obj = College.objects.get(id=id_college)
                    except College.DoesNotExist:
                        college_obj = None

                    # Get college name for storage
                    college_name = ""
                    if college_obj:
                        college_name = college_obj.college_name
                 
                    
                    
        
                    EventLocation.objects.create(
                        eventTitle=eventTitle.strip().title(),
                        eventID=leagueID,
                        description=description,
                        eventImage=imageName,
                        eventBanner=bannerName,
                        collegeName=college_name,
                        eventLocation=location,
                        locationMap=mapLink,
                        address=address,
                        status=1,
                        createdDate=currentDate,
                        startDate=startTime,
                        endDate=endTime,
                        facultyEmail=facultyEmail,
                        contactDetail=contactDetail,
                        POC=contactDetail,
                        addedBy=addedBy,
                        id_college=college_obj,
                        id_category=category_obj
                    )

                    imported += 1
            create_audit_log(
                admin_user=request.user if request.user.is_authenticated else None,
                action="EVENT_CREATE",
                details=f"Event created: {eventTitle} ({leagueID})",
                whichapp="apts"
            )

            return Response({
                "status": "success",
                "message": f"{leagueType} added successfully!",
                "eventID": eventID,
                "api_eventID": leagueID,
                "inviteCode": inviteCode
            }, status=status.HTTP_201_CREATED)

        except IntegrityError as ie:
            return Response({"status": "error", "message": "DB integrity error: " + str(ie)}, status=status.HTTP_400_BAD_REQUEST)
        
        except Exception as e:
            print("ERROR:", str(e))
            return Response({"status": "error", "message": str(e)}, status=status.HTTP_400_BAD_REQUEST)

# ============================================================
#  UPDATE EVENT
# ============================================================
class EventUpdateAPIView(APIView):
    authentication_classes = [JWTAuthentication] 
    permission_classes = [permissions.IsAuthenticated]

    @transaction.atomic
    def put(self, request, id):
        updated = 0
        try:
            data = request.data

            # -------------------------------
            # 1. BASIC INPUTS (sanitize)
            # -------------------------------
            addedBy = test_input(data.get("addedBy"))
            college_ids = data.get("id_college")
            id = data.get("id")
            departmentID = test_input(data.get("departmentID"))
            riderID = test_input(data.get("addedBy"))
            # keep the original eventID from body for EventLocation update
            original_eventID = test_input(data.get("eventID"))
            eventID  = test_input(data.get("eventID"))
            eventTitle = test_input(data.get("eventTitle")).strip().title()
            description = test_input(data.get("description"))
            location = test_input(data.get("location"))
            address = test_input(data.get("address"))
            mapLink = format_url(test_input(data.get("locationMap")))
            slots = int(data.get("membersCount") or 0)
            eventVisibility = test_input(data.get("eventVisibility") or "private")
            facultyEmail = test_input(data.get("facultyEmail") or "--")
            contactDetail = test_input(data.get("contactDetail") or "0000000000")
            raw_id_category = data.get("id_category")
            leagueType = 'My Events'
            timed = timezone.now().strftime("%y%m%d%H%M%S")
            currentDate = timezone.now()
            if not college_ids or not isinstance(college_ids, list):
                return Response({
                    "status": "error",
                    "message": "College ID is required"
                }, status=400)
            print(college_ids)
            id_college = college_ids[0]
            # -------------------------
            # SANITIZE id_category (safe)
            # -------------------------
            id_category = None
            try:
                if raw_id_category in ["", None, "null", "undefined", "None"]:
                    id_category = None
                else:
                    # allow numeric strings like "15"
                    id_category = int(raw_id_category)
            except (ValueError, TypeError):
                id_category = None

             # -------------------------
            # EVENT TILE IMAGE
            # -------------------------
            event_image_file = request.FILES.get("eventImage")
            imageName = ''
            if event_image_file:
                eventImage = upload_file(event_image_file, "eventImage")
            else:
                print(eventTitle)
                eventImage = generate_tile_image(eventTitle)
            imageName = eventImage
            # -------------------------
            # EVENT BANNER
            # -------------------------
            event_banner_file = request.FILES.get("eventBanner")
          
            if event_banner_file:
                eventBanner = upload_file(event_banner_file, "eventBanner")
            else:
                eventBanner = generate_banner_image(eventTitle)
            bannerName = eventBanner   

            # -------------------------
            # INFO IMAGE
            # -------------------------
            # info_image_file = request.FILES.get("infoImage")
            # if info_image_file:
            #     infoName = upload_to_s3(info_image_file, "infoImage")
            #     infoImage = settings.BASE_URL + settings.MEDIA_URL + "creative/" + infoName
            # else:
            #     infoImage = eventBanner

            inviteCode = random.randint(1, 999999)
            leagueID = eventID
            startTime = combine_date_time(data.get("start_date"), data.get("start_time"))
            endTime = combine_date_time(data.get("end_date"), data.get("end_time"))
            currentDate = timezone.now()

            # -------------------------
            # GET EXISTING COLLEGE
            # -------------------------
            college_row = fetch_single_row(
                "SELECT id,challenge_id FROM apts_colleges WHERE id = %s LIMIT 1", (id_college,)
            )
            if college_row:
                # IMPORTANT: do not overwrite original_eventID until after we save it separately
                eventID = college_row.get('challenge_id')
                id_college = college_row.get('id')

                campus_query = """
                    SELECT challengeID FROM challenges150
                    WHERE masterLeague = %s AND rideName = %s AND status = 1
                    ORDER BY id ASC LIMIT 1
                """
                campus_row = fetch_single_row(campus_query, (eventID, leagueType))
                if not campus_row:
                    return Response({
                        "status": "error",
                        "message": "Invalid campusAdminID or league type."
                    }, status=status.HTTP_400_BAD_REQUEST)

                eventTileId = campus_row.get('challengeID')
                masterLeague = f"{eventID}MYEVENTS"

                resultCard = data.get("resultCard", 0)
                regLink = data.get("regLink", "")

                # -------------------------------
                # 4. UPDATE leagueConfiguration
                # -------------------------------
                # FIX 1: safe category handling (use sanitized id_category)
                category_name = ""
                category_obj = None
                if id_category:
                    category_obj = EventCategory.objects.filter(id=id_category).first()
                    if category_obj:
                        category_name = category_obj.category_name.strip().title()

        

                activityMode = data.get("activityMode", "")
                leagueShortName = data.get("leagueShortName", "")
                option1 = location
                option2 = data.get("function", "")
                option3 = data.get("serviceline", "")

                execute_sql("""
                    UPDATE leagueConfiguration
                    SET leagueName=%s, activityMode=%s, createdBy=%s, createdOn=%s, invitationCode=%s,
                        leagueShortName=%s, option1=%s, option2=%s, option3=%s, startDate=%s, endDate=%s,
                        organizerEmails=%s, description=%s, location=%s, mapLink=%s, event_category=%s
                    WHERE leagueID=%s
                """, (
                    eventTitle, activityMode, riderID, currentDate, inviteCode, leagueShortName,
                    option1, option2, option3, startTime or None, endTime or None,
                    facultyEmail, description, location, mapLink, category_name, leagueID
                ))

                # -------------------------------
                # 5. UPDATE challenges150
                # -------------------------------
                res = fetch_single_row("SELECT MAX(tileOrder)+1 as tileOrder FROM challenges150", ())
                tileOrder = res.get('tileOrder') if res and res.get('tileOrder') else 1

                sportType = data.get("sportType", "")
                whichapp = data.get("whichapp", "campuslife")
                execute_sql("""
                    UPDATE challenges150
                    SET rideName=%s, category=%s, categorytype=%s, activityCategory=%s, sportType=%s,
                        tabsOrder=%s, tileOrder=%s, date=%s, startedDate=%s, endDate=%s, assignChalleges=%s,
                        status=%s, rideLogo=%s, rideBanner=%s, eventType=%s, eventTypes=%s, donationCard=%s,
                        milestoneCard=%s, teamSize=%s, webURL=%s, masterLeague=%s, rewards=%s, whichapp=%s,
                        subTile=%s, searchable=%s, event_category=%s, about=%s
                    WHERE challengeID=%s
                """, (
                    eventTitle.strip().title(), "event", "leagues", "multiple", sportType, activityMode, tileOrder,
                    currentDate, startTime or currentDate, endTime or None, 1, 1, eventImage or '', eventBanner or '',
                    eventVisibility, "private", 0, 0, slots, regLink, masterLeague, resultCard, whichapp,
                    1, 0, category_name, description, leagueID
                ))

                # -------------------------------
                # 6. UPDATE departments
                # -------------------------------
                dept_suffix = f"YOE{riderID[:3]}"
                departmentID_multipost = f"MULTIPOST{leagueID}"
                webUrl_eventinfo = ''
                webUrl_feedback = ''

                # Set webUrl for Event Info and Feedback
                webUrl_eventinfo = f"{settings.BASE_URL}api/events/event-info/"
                webUrl_feedback = ''

                # Get feedback webUrl from assigntilewebview if configured
                features_row = AdditionalFeatures.objects.filter(display_type__iexact='Event').first()
                if features_row:
                    cate_ids = features_row.id_apptilecate or []
                    for cate_id in cate_ids:
                        assigntile_row = fetch_single_row(
                            "SELECT * FROM apts_assigntilewebview WHERE id_apptilecate = %s LIMIT 1", (cate_id,)
                        )
                        if assigntile_row:
                            cat_obj = AppTileCategory.objects.filter(id_apptilecate=cate_id).first()
                            if cat_obj:
                                cat_name = cat_obj.category_name.strip().lower()
                                if cat_name in ['feedback']:
                                    webUrl_feedback = assigntile_row.get('webUrl', '')

                # Update all 10 departments
                from copy import deepcopy
                department_updates = [
                    {"name": "Event info", "category": "webview", "activity": "info", "webUrl": webUrl_eventinfo,
                     "imageUrl": "https://cykul.in/dashboard/leagueAutomation/departments/Event Info (1).jpg", "listOrder": 1,
                     "departmentID": f"LINFO{riderID}{dept_suffix}"},
                    {"name": "Checkin", "category": "scanqrcode", "activity": "checkin",
                     "imageUrl": "https://cykul.in/dashboard/leagueAutomation/departments/checkin.png", "listOrder": 3,
                     "departmentID": f"CHEKIN{riderID}{dept_suffix}"},
                    {"name": "Checkout", "category": "scanqrcode", "activity": "checkout",
                     "imageUrl": "https://cykul.in/dashboard/leagueAutomation/departments/checkout.png", "listOrder": 3,
                     "departmentID": f"CHEKOUT{riderID}{dept_suffix}"},
                    {"name": "Photos & Videos", "category": "sublevel", "imageUrl": "https://cykul.in/dashboard/leagueAutomation/departments/Photos & Videos.jpg", "listOrder": 5,
                     "departmentID": departmentID_multipost},
                    {"name": "Invite", "category": "inviteSocial", "activity": "Walk,Run,Cycle", "imageUrl": "https://zdotapps.com/CampusLife/campuses/clubs_groups/images/departments/InviteCL.jpg", "listOrder": 6,
                     "departmentID": f"INVITE{riderID}{dept_suffix}"},
                    {"name": "Quick Help", "category": "quickhelp", "imageUrl": "https://zdotapps.com/CampusLife/campuses/clubs_groups/images/departments/QuickHelpCL.jpg", "listOrder": 7,
                     "departmentID": f"QHELP{riderID}{dept_suffix}"},
                    {"name": "Feedback", "category": "webview", "webUrl": webUrl_feedback, "imageUrl": "https://cykul.in/dashboard/leagueAutomation/departments/tile_6901f2fb855a6_feedback.jpg", "listOrder": 7,
                     "departmentID": f"Feedba{timed}"},
                    {"name": "Admin Services", "category": "sublevel", "activity": "admin", "imageUrl": "https://cykul.in/dashboard/leagueAutomation/departments/Admin Services.jpg", "listOrder": 8,
                     "departmentID": f"ADMIN{leagueID}"},
                    {"name": "Upload Post", "category": "post", "imageUrl": "https://cykul.in/dashboard/leagueAutomation/departments/Upload.jpg", "listOrder": 4,
                     "departmentID": f"PHOTOSUBMIT{riderID}{dept_suffix}", "parentID": departmentID_multipost},
                    {"name": "View Posts", "category": "searchposts", "imageUrl": "https://cykul.in/dashboard/leagueAutomation/departments/View Or Like.jpg", "listOrder": 4,
                     "departmentID": f"VIEWPOST{riderID}{dept_suffix}", "parentID": departmentID_multipost},
                ]

                for d in department_updates:
                    update_sql = """
                        UPDATE departments
                        SET status=1, name=%s, category=%s, activity=%s, webUrl=%s, imageUrl=%s, listOrder=%s
                        WHERE eventID=%s AND departmentID=%s
                    """
                    execute_sql(update_sql, (
                        d.get("name"), d.get("category"), d.get("activity", ""), d.get("webUrl", ""), d.get("imageUrl", ""),
                        d.get("listOrder"), leagueID, d.get("departmentID")
                    ))

                # -------------------------------
                # 7. socialMediaContent UPDATE
                # -------------------------------
                inviteText = f"Hi, happy to invite you to the {eventTitle}. Invitation Code: {inviteCode}."
                inviteImage = "https://cykul.in/app/lifeCykul/webservice/webview/legato/meetups/images/meetupV3.jpg"
                execute_sql("""
                UPDATE socialMediaContent
                SET tile='invite', sms=%s, wImage=%s, wtext=%s, lImage=%s, ltext=%s, fImage=%s, ftext=%s,
                    iImage=%s, itext=%s, tImage=%s, ttext=%s, status=1, createdDate=%s
                WHERE challengeID=%s AND departmentID=''
                    """, (
                        inviteText,     # sms
                        inviteImage,    # wImage
                        inviteText,     # wtext
                        inviteImage,    # lImage
                        inviteText,     # ltext
                        inviteImage,    # fImage
                        inviteText,     # ftext
                        inviteImage,    # iImage
                        inviteText,     # itext
                        inviteImage,    # tImage
                        inviteText,     # ttext
                        currentDate,    # createdDate
                        leagueID        # challengeID
                    ))
                # quickhelpQuestions update
                qhQuestions = "Unable to create club,Unable invite associates,Unable to join club,Others"
                execute_sql("UPDATE quickhelpQuestions SET questions=%s, status=1 WHERE challengeID=%s", (qhQuestions, leagueID))

                # imageFeedSettings update
                execute_sql("""
                    UPDATE imageFeedSettings
                    SET enableUploaButton=1, uploadCount=20, dailyLimit=20, enabelJury=0, enableVote=0,
                        enableTitle=1, userVotingLimit=0, enableHighResUpload=0, alertMessage=%s, status=1
                    WHERE eventID=%s
                """, ('All images should be related to the meetup', leagueID))

                # videoFeedSettings update
                execute_sql("""
                    UPDATE videoFeedSettings
                    SET enableUploaButton=1, uploadCount=5, durationAllowed=60, enabelJury=0, enableVote=0,
                        enableTitle=1, userVotingLimit=0, enableHighResUpload=0, alertMessage=%s, status=1
                    WHERE eventID=%s
                """, ('All images should be related to the event', leagueID))

                # -------------------------------
                # 8. EventLocation UPDATE
                # -------------------------------
            
                college_obj = College.objects.filter(id=id_college).first()
                college_name = college_obj.college_name if college_obj else ""

                # SAFE category instance for EventLocation (already fetched above)
                # category_obj variable is available from earlier

                print("hiiiiiiiiiiiii - about to update EventLocation for original_eventID:", original_eventID)

                # Build update dict and set id_category only when valid
                update_data = {
                    "eventID":original_eventID,
                    "eventTitle": eventTitle.strip().title(),
                    "description": description,
                    "eventImage": imageName,
                    "eventBanner": bannerName,
                    "collegeName": college_name,
                    "eventLocation": location,
                    "locationMap": mapLink,
                    "address": address,
                    "status": 1,
                    "createdDate": currentDate,
                    "startDate": startTime,
                    "endDate": endTime,
                    "facultyEmail": facultyEmail,
                    "contactDetail": contactDetail,
                    "addedBy": None if addedBy in ["", "undefined", None] else addedBy,
                    "id_college": college_obj
                }
           
                # attach id_category only if valid, otherwise set to None
                if category_obj:
                    update_data["id_category_id"] = category_obj.id
                else:
                    update_data["id_category"] = None
                print(update_data)
                # Use original_eventID from request body for updating EventLocation rows
                EventLocation.objects.filter(
                    eventID=original_eventID,
                    status=1
                ).update(**update_data)

                updated += 1
            create_audit_log(
                admin_user=request.user if request.user.is_authenticated else None,
                action="EVENT_UPDATE",
                details=f"Event updated: {eventTitle} ({leagueID})",
                whichapp="apts"
            )

            return Response({
                "status": "success",
                "message": f"{leagueType} updated successfully!",
                "eventID": eventID,
                "api_eventID": leagueID,
                "inviteCode": inviteCode
            }, status=status.HTTP_200_OK)

        except IntegrityError as ie:
            return Response({"status": "error", "message": "DB integrity error: " + str(ie)}, status=status.HTTP_400_BAD_REQUEST)
        except Exception as e:
            print("ERROR:", str(e))
            return Response({"status": "error", "message": str(e)}, status=status.HTTP_400_BAD_REQUEST)




# # ============================================================
# #  GET EVENT DETAILS
# # ============================================================
# class EventDetailAPIView(APIView):
#     def get(self, request, pk):
#         try:
#             event = EventLocation.objects.get(pk=pk)
#         except EventLocation.DoesNotExist:
#             return Response({"status": "error", "message": "Event not found"}, status=404)

#         serializer = EventLocationSerializer(event)
#         return Response({"status": "success", "data": serializer.data})

# from django.db.models import Q, OuterRef, Exists
# from django.utils import timezone
# from rest_framework.views import APIView
# from rest_framework.response import Response
# import math

# class EventDataTableAPIView(APIView):
#     authentication_classes = []
#     permission_classes = []

#     def post(self, request):
#         page = int(request.data.get("page", 1))
#         length = int(request.data.get("length", 10))
#         search = request.data.get("search", "")
#         id_college = request.data.get("id_college", "")
#         is_active = request.data.get("is_active", 1)
#         from_date = request.data.get("from_date", "")
#         to_date = request.data.get("to_date", "")
#         eventType = request.data.get("eventType", "")

#         now = timezone.now()

#         # -------------------------------
#         # BASE QUERY
#         # -------------------------------
#         queryset = Challenges150.objects.filter(
#             category='event',
#             masterleague__startswith='APTS',
#             masterleague__endswith='MYEVENTS',
#             status=1
#         ).order_by("-id")

#         # -------------------------------
#         # COLLEGE FILTER
#         # -------------------------------
#         if id_college and str(id_college) not in ['', '0', 'null', 'undefined', 'None']:
#             try:
#                 college = College.objects.get(id=int(id_college))
#                 if college.challenge_id:
#                     master_league_id = f"{college.challenge_id}MYEVENTS"
#                     queryset = queryset.filter(masterleague=master_league_id)
#             except:
#                 pass

#         # -------------------------------
#         # SEARCH
#         # -------------------------------
#         if search:
#             queryset = queryset.filter(
#                 Q(ridename__icontains=search) |
#                 Q(about__icontains=search) |
#                 Q(event_category__icontains=search) |
#                 Q(challengeid__icontains=search)
#             )





#         # ------------------------------- # -------------------------------
#         # ✅ EVENT TYPE FILTER (FIXED)
#         # ------------------------------- # -------------------------------
#         event_location_filter = EventLocation.objects.filter(
#             eventID=OuterRef('challengeid'),
#             status=1
#         )

#         if eventType == 'upcoming':
#             event_location_filter = event_location_filter.filter(startDate__gt=now)

#         elif eventType == 'current':
#             event_location_filter = event_location_filter.filter(
#                 startDate__lte=now,
#                 endDate__gte=now
#             )

#         elif eventType == 'closed':
#             event_location_filter = event_location_filter.filter(
#                 endDate__lt=now
#             )

#         if eventType in ['upcoming', 'current', 'closed']:
#             queryset = queryset.annotate(
#                 has_event=Exists(event_location_filter)
#             ).filter(has_event=True)

#         # -------------------------------
#         # FALLBACK FILTERS
#         # -------------------------------
#         if eventType not in ['upcoming', 'current', 'closed']:
#             if is_active not in [None, ""]:
#                 queryset = queryset.filter(status=is_active)

#             if from_date:
#                 queryset = queryset.filter(starteddate__gte=from_date)

#             if to_date:
#                 queryset = queryset.filter(enddate__lte=to_date)

#         # -------------------------------
#         # PAGINATION
#         # -------------------------------
#         total_records = queryset.count()
#         start = (page - 1) * length
#         paginated_qs = queryset[start:start + length]

#         # -------------------------------
#         # ✅ BULK FETCH (OPTIMIZED)
#         # -------------------------------
#         event_ids = [e.challengeid for e in paginated_qs]

#         locations = EventLocation.objects.filter(
#             eventID__in=event_ids,
#             status=1
#         )

#         location_map = {}
#         location_count_map = {}

#         for loc in locations:
#             if loc.eventID not in location_map:
#                 location_map[loc.eventID] = loc
#             location_count_map[loc.eventID] = location_count_map.get(loc.eventID, 0) + 1

#         volunteer_counts = dict(
#             CheckinCheckoutTimestamp.objects.filter(
#                 eventID__in=event_ids,
#                 status=1
#             ).values('eventID')
#             .annotate(count=models.Count('riderID', distinct=True))
#             .values_list('eventID', 'count')
#         )

#         # -------------------------------
#         # BUILD RESPONSE
#         # -------------------------------
#         events_data = []

#         for event in paginated_qs:
#             first_location = location_map.get(event.challengeid)
#             location_count = location_count_map.get(event.challengeid, 0)
#             total_volunteer = volunteer_counts.get(event.challengeid, 0)

#             # College Info
#             college_name = ""
#             college_id = None
#             university_id = None

#             if event.masterleague:
#                 college_challenge_id = event.masterleague.replace('MYEVENTS', '')
#                 college_obj = College.objects.filter(
#                     challenge_id=college_challenge_id
#                 ).first()

#                 if college_obj:
#                     college_name = college_obj.college_name
#                     college_id = college_obj.id
#                     university_id = (
#                         college_obj.university_id.id_university
#                         if college_obj.university_id else None
#                     )

#             # Datetime
#             if first_location:
#                 startDate = parse_datetime_safe(first_location.startDate)
#                 endDate = parse_datetime_safe(first_location.endDate)
#             else:
#                 startDate = None
#                 endDate = None

#             current_time = timezone.now()

#             # -------------------------------
#             # ✅ STATUS LOGIC FIXED
#             # -------------------------------
#             event_status = "Upcoming"
#             status_color = "#0d6efd"

#             if startDate and startDate > current_time:
#                 event_status = "Upcoming"

#             elif startDate and endDate and startDate <= current_time <= endDate:
#                 event_status = "Current"
#                 status_color = "#198754"

#             elif endDate and endDate < current_time:
#                 event_status = "Closed"
#                 status_color = "#dc3545"

#             # -------------------------------
#             # RESPONSE OBJECT
#             # -------------------------------
#             events_data.append({
#                 'id': first_location.id if first_location else event.id,
#                 'total_volunteer': total_volunteer,
#                 'challengeID': event.challengeid,
#                 'eventTitle': event.ridename or '',
#                 'rideName': event.ridename or '',
#                 'category': event.category or '',
#                 'event_category': event.event_category or '',
#                 'rideLogo': event.ridelogo or '',
#                 'rideBanner': event.ridebanner or '',
#                 'eventImage': event.ridelogo or '',
#                 'eventBanner': event.ridebanner or '',
#                 'about': event.about or '',
#                 'description': event.about or '',
#                 'startDate': str(startDate) if startDate else '',
#                 'endDate': str(endDate) if endDate else '',
#                 'status': event.status,
#                 'finished': event.finished,
#                 'masterLeague': event.masterleague or '',
#                 'eventLocation': first_location.eventLocation if first_location else '',
#                 'address': first_location.address if first_location else '',
#                 'locationMap': first_location.locationMap if first_location else '',
#                 'id_category': first_location.id_category_id if first_location else '',
#                 'categoryName': (
#                     first_location.id_category.category_name
#                     if first_location and first_location.id_category else ''
#                 ),
#                 'facultyEmail': first_location.facultyEmail if first_location else '',
#                 'contactDetail': first_location.contactDetail if first_location else '',
#                 'createdDate': (
#                     str(first_location.createdDate)
#                     if first_location and first_location.createdDate else ''
#                 ),
#                 'locationCount': location_count,
#                 'collegeName': college_name,
#                 'event_status': event_status,
#                 'status_color': status_color,
#                 'id_college': college_id,
#                 'id_university': university_id
#             })

#         return Response({
#             "status": "success",
#             "page": page,
#             "length": length,
#             "total_records": total_records,
#             "total_pages": math.ceil(total_records / length) if length else 1,
#             "data": events_data
#         })

# ============================================================
#  UPCOMING EVENT DATATABLE (POST) - Events starting tomorrow or later
# ============================================================
class UpcomingEventDataTableAPIView(APIView):
    authentication_classes = []
    permission_classes = [permissions.AllowAny]

    def post(self, request):
        page = int(request.data.get("page", 1))
        length = int(request.data.get("length", 10))
        search = request.data.get("search", "")
        id_college = request.data.get("id_college", "")
        is_active = request.data.get("is_active", None)
        from_date = request.data.get("from_date", "")
        to_date = request.data.get("to_date", "")

        queryset = Challenges150.objects.filter(
            category='event',
            masterleague__startswith='APTS',
            masterleague__endswith='MYEVENTS'
        ).order_by("-id")

        if id_college:
            try:
                college = College.objects.get(id=id_college)
                if college.challenge_id:
                    queryset = queryset.filter(masterleague=f"{college.challenge_id}MYEVENTS")
            except College.DoesNotExist:
                pass

        if search:
            queryset = queryset.filter(
                Q(ridename__icontains=search) | Q(about__icontains=search) | Q(event_category__icontains=search)
            )

        if is_active not in [None, ""]:
            queryset = queryset.filter(status=is_active)

        if from_date:
            queryset = queryset.filter(starteddate__gte=from_date)
        else:
            tomorrow = datetime.now().date() + timedelta(days=1)
            queryset = queryset.filter(starteddate__gte=tomorrow)
        
        if to_date:
            queryset = queryset.filter(enddate__lte=to_date)

        total_records = queryset.count()
        start = (page - 1) * length
        paginated_qs = queryset[start:start + length]

        events_data = []
        for event in paginated_qs:
            first_location = EventLocation.objects.filter(eventID=event.challengeid, status=1).first()
            location_count = EventLocation.objects.filter(eventID=event.challengeid, status=1).count()
            college_name = ""
            college_id = None
            if event.masterleague:
                college_obj = College.objects.filter(challenge_id=event.masterleague.replace('MYEVENTS', '')).first()
                if college_obj:
                    college_name = college_obj.college_name
                    college_id = college_obj.id
            
            events_data.append({
                'id': event.id, 'challengeID': event.challengeid,
                'eventTitle': event.ridename or '', 'rideName': event.ridename or '',
                'event_category': event.event_category or '', 'categoryName': event.event_category or '',
                'rideLogo': event.ridelogo or '', 'rideBanner': event.ridebanner or '',
                'about': event.about or '',
                'startDate': str(event.starteddate) if event.starteddate else '',
                'endDate': str(event.enddate) if event.enddate else '',
                'status': event.status, 'collegeName': college_name or '', 'id_college': college_id,
                'locationCount': location_count,
                'eventLocation': first_location.eventLocation if first_location else '',
                'address': first_location.address if first_location else '',
                'locationMap': first_location.locationMap if first_location else '',
                'addedBy': first_location.addedBy if first_location else '',
                'createdDate': str(first_location.createdDate) if first_location and first_location.createdDate else ''
            })

        return Response({
            "status": "success",
            "page": page,
            "length": length,
            "total_records": total_records,
            "total_pages": math.ceil(total_records / length) if length else 1,
            "data": events_data
        })



# ============================================================
#  LIST ALL ACTIVE EVENTS - From challenges150 table
# ============================================================
class EventListAPIView(APIView):
    authentication_classes = []
    permission_classes = [permissions.AllowAny]
    
    def get(self, request):
        # Get all active APTS events from challenges150
        events = Challenges150.objects.filter(
            category='event',
            masterleague__startswith='APTS',
            masterleague__endswith='MYEVENTS',
            status=1
        ).order_by("-id")
        
        events_data = []
        for event in events:
            location_count = EventLocation.objects.filter(eventID=event.challengeid, status=1).count()
            
            college_name = ""
            if event.masterleague:
                college_challenge_id = event.masterleague.replace('MYEVENTS', '')
                college_obj = College.objects.filter(challenge_id=college_challenge_id).first()
                if college_obj:
                    college_name = college_obj.college_name
            
            events_data.append({
                'id': event.id,
                'challengeID': event.challengeid,
                'eventTitle': event.ridename,
                'rideName': event.ridename,
                'event_category': event.event_category,
                'rideLogo': event.ridelogo,
                'rideBanner': event.ridebanner,
                'about': event.about,
                'startedDate': str(event.starteddate) if event.starteddate else None,
                'endDate': str(event.enddate) if event.enddate else None,
                'status': event.status,
                'collegeName': college_name,
                'locationCount': location_count
            })
        
        return Response({"status": "success", "data": events_data})


# ============================================================
#  DELETE EVENT (SOFT DELETE)
# ============================================================
class EventDeleteAPIView(APIView):
    def delete(self, request, eventID):
        try:
            # Get all EventLocation objects for this eventID
            event_locations = EventLocation.objects.filter(eventID=eventID)
            if not event_locations.exists():
                return Response({"status": "error", "message": "Event not found"}, status=404)

            # Soft delete all EventLocation rows
            event_locations.update(status=0)

            # Soft delete related Challenges150 event(s)
            # Departments.objects.filter(eventID=eventID).update(status=0)
            Challenges150.objects.filter(challengeid=eventID).update(status=0)

        except Exception as e:
            print(f"Error deleting event: {e}")
            return Response({"status": "error", "message": "Something went wrong"}, status=500)

        return Response({"status": "success", "message": "Event removed successfully"})

# ============================================================
#  TOGGLE ACTIVE STATUS (ON/OFF)
# ============================================================
class EventToggleActiveAPIView(APIView):
    def get(self, request, pk):
        try:
            event = EventLocation.objects.get(pk=pk)
        except EventLocation.DoesNotExist:
            return Response({"status": "error", "message": "Event not found"}, status=404)

        EventLocation.status = 0 if EventLocation.status == 1 else 1
        EventLocation.save()

        return Response({
            "status": "success",
            "message": "Status updated",
            "current_status": EventLocation.status
        })

def parse_excel_datetime(val):
    if not val:
        return None
    if isinstance(val, datetime):
        return val
    try:
        # Adjust the format according to your Excel
        return datetime.strptime(str(val), "%d-%m-%Y %H:%M")
    except Exception:
        return None
# ============================================================
#  IMPORT EVENTS (EXCEL)
# ============================================================
class EventImportListAPIView(APIView):
    """
    Import events from Excel and process each row using EventCreateAPIView logic
    """
    authentication_classes = []  # Ignore all authentication
    permission_classes = [permissions.AllowAny]

    @transaction.atomic
    def post(self, request):
        addedBy = test_input(request.POST.get("addedBy"))
        college_ids = request.POST.getlist("id_college[]")
        
        if not college_ids:
            return Response({
                "status": "error",
                "message": "College ID is required"
            }, status=400)
        
        try:
            college_ids = [int(cid) for cid in college_ids if str(cid).isdigit()]
        except ValueError:
            return Response({
                "status": "error",
                "message": "Invalid college ID format"
            }, status=400)

        file = request.FILES.get("file")
        if not file:
            return Response({"status": "error", "message": "No file uploaded"}, status=400)

        try:
            df = pd.read_excel(file)
        except Exception as e:
            return Response({"status": "error", "message": "Invalid Excel format: " + str(e)}, status=400)

        imported = 0
        errors = []

        # Clean column names - strip whitespace and normalize
        df.columns = df.columns.str.strip()
        
        # Required columns in Excel (case-insensitive matching)
        required_columns = ["Event Name", "Event Info", "Event Category", "Start Date", "End Date", "Volunteering Location", "Address", "Map", "Contact Email", "Contact No"]
        
        # Create a mapping of lowercase column names to actual column names
        actual_columns_lower = {col.lower(): col for col in df.columns}
        
        # Check for column mismatch (case-insensitive)
        missing_cols = []
        column_mapping = {}
        for req_col in required_columns:
            req_col_lower = req_col.lower()
            if req_col_lower in actual_columns_lower:
                column_mapping[req_col] = actual_columns_lower[req_col_lower]
            else:
                missing_cols.append(req_col)
        
        if missing_cols:
            return Response({
                "status": "error",
                "message": f"Column mismatch. Missing columns: {', '.join(missing_cols)}. Found columns: {', '.join(df.columns.tolist())}"
            }, status=400)
        # Process each row
        for index, row in df.iterrows():
            try:             
                # Use column mapping to get values (handles case differences)
                eventTitle = test_input(row.get(column_mapping.get("Event Name", "Event Name"))).strip().title()              
                description = test_input(row.get(column_mapping.get("Event Info", "Event Info")))
                category = test_input(row.get(column_mapping.get("Event Category", "Event Category")))
                startTime = test_input(row.get(column_mapping.get("Start Date", "Start Date"), ''))
                endTime = test_input(row.get(column_mapping.get("End Date", "End Date"), ''))
                location = test_input(row.get(column_mapping.get("Volunteering Location", "Volunteering Location")))
                address = test_input(row.get(column_mapping.get("Address", "Address")))
                mapLink = format_url(test_input(row.get(column_mapping.get("Map", "Map"))))
                slots = test_input(row.get("membersCount") or 0)
                resultCard = row.get("resultCard", 0)
                regLink = row.get("regLink", "")
                activityMode = row.get("activityMode", "")
                leagueShortName = row.get("leagueShortName", "")
                option2 = row.get("function", "")
                option3 = row.get("serviceline", "")
                sportType = row.get("sportType", "")
                eventVisibility = test_input(row.get("eventVisibility") or "private")
                facultyEmail = test_input(row.get(column_mapping.get("Contact Email", "Contact Email")) or "---")
                contactDetail = test_input(row.get(column_mapping.get("Contact No", "Contact No")) or "0000000000")
                leagueType = 'My Events'  # Events go under "My Events" tile (MYEVENTS)
                timed = timezone.now().strftime("%y%m%d%H%M%S")
                currentDate = timezone.now()
              # -------------------------
                # EVENT TILE IMAGE
                # -------------------------
                event_image_file = request.FILES.get("eventImage")
                imageName = ''
                if event_image_file:
                    eventImage = upload_file(event_image_file, "eventImage")
                else:
                    eventImage = generate_tile_image(eventTitle)
                imageName = eventImage
                # -------------------------
                # EVENT BANNER
                # -------------------------
                event_banner_file = request.FILES.get("eventBanner")
            
                if event_banner_file:
                    eventBanner = upload_file(event_banner_file, "eventBanner")
                else:
                    eventBanner = generate_banner_image(eventTitle)
                bannerName = eventBanner   
                infoImage = eventBanner 
                riderID=addedBy
                
                for id_college in college_ids:
                    inviteCode = random.randint(1, 999999)
                    leagueID = f"CLCYOE{riderID}{timed}{id_college}"
                    print(id_college)
                    college_row = fetch_single_row("SELECT id,challenge_id FROM apts_colleges WHERE id = %s LIMIT 1", (id_college,))
                    print(college_row)
                    if  college_row:   
                        eventID = college_row.get('challenge_id')
                        id_college = college_row.get('id')
                        
                        campus_query = """
                            SELECT challengeID FROM challenges150
                            WHERE masterLeague = %s AND rideName = %s AND status = 1
                            ORDER BY id ASC LIMIT 1
                        """
                        campus_row = fetch_single_row(campus_query, (eventID, leagueType))
                        if not campus_row:
                            return Response({
                                "status": "error",
                                "message": "Invalid campusAdminID or league type."
                            }, status=status.HTTP_400_BAD_REQUEST)
                        eventTileId = campus_row.get('challengeID')
                        
                        
                        # Construct masterLeague as {college_challenge_id}MYEVENTS
                        masterLeague = f"{eventID}MYEVENTS"
            
                        # -------------------------------
                        # 4. Insert into leagueConfiguration (raw SQL since model not provided)
                        # -------------------------------
                        # Get category name for storage
                        id_category = None
                        category_name = category   
                        print(category_name)  
                        
                        if category:
                            category_obj = EventCategory.objects.filter(
                                category_name__iexact=category.strip().title()
                            ).first()

                            if not category_obj:
                                category_obj = EventCategory.objects.create(
                                    category_name=category.strip().title(),
                                    event_type="Event" 
                                )

                            id_category = category_obj.id

                        startTime = parse_excel_datetime(startTime) or timezone.now()
                        endTime = parse_excel_datetime(endTime) or startTime + timedelta(hours=1)             
                        print(startTime)
                        print(endTime)
                        currentDate = timezone.now() 
                        lc_query = """
                            INSERT INTO leagueConfiguration
                            (leagueID, leagueName, activityMode, createdBy, createdOn, status, invitationCode, leagueShortName, option1, option2, option3, startDate, endDate, organizerEmails, description, location, mapLink, event_category)
                            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                        """
                        
                        
                        option1 = location
                        lc_params = (
                                leagueID, eventTitle, activityMode, riderID, currentDate, 1, inviteCode,
                                leagueShortName, option1, option2, option3, startTime, endTime,
                                facultyEmail, description, location, mapLink, category_name.strip().title()
                            )
                        execute_sql(lc_query, lc_params)
                        print("hiii")
                        # -------------------       ------------
                        # 5. Get next tileOrder and insert into challenges150
                        # -------------------------------
                        res = fetch_single_row("SELECT MAX(tileOrder)+1 as tileOrder FROM challenges150", ())
                        tileOrder = res.get('tileOrder') if res and res.get('tileOrder') else 1
                        print("ssss")    
                        # challenges150 insert (fields as per your DB; adjust as necessary)
                        c150_query = """
                        INSERT INTO challenges150
                            (challengeID, rideName, category, categorytype, activityCategory, sportType, tabsOrder, tileOrder, date, startedDate, endDate, assignChalleges, status, rideLogo, rideBanner, eventType, eventTypes, donationCard, milestoneCard, teamSize, webURL, masterLeague, rewards, whichapp, subTile, searchable, event_category,about)
                            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                        """
                        
                        whichapp = row.get("whichapp", "campuslife")
                        c150_params = (
                            leagueID, eventTitle, "event", "leagues", "multiple", sportType, activityMode, tileOrder,
                            currentDate, startTime, endTime, 1, 1,
                            eventImage or '', eventBanner or '', eventVisibility, "private", 0, 0,
                            slots, regLink, masterLeague, resultCard, whichapp, 1, 0, category_name.strip().title(), description
                        )
                        execute_sql(c150_query, c150_params)
                        print("ssss")
                        # -------------------------------
                        # 6. Insert department rows for the event (BULK IMPORT)
                        # Format: departmentID = {PREFIX}{riderID}YOE{riderID[:3]}
                        # -------------------------------
                        
                        # Set webUrl for Event Info and Feedback
                        webUrl_eventinfo = f"{settings.BASE_URL}api/events/event-info/"
                        webUrl_feedback = ''
                        
                        # Get feedback webUrl from assigntilewebview if configured
                        features_row = AdditionalFeatures.objects.filter(display_type__iexact='Event').first()
                        if features_row:
                            cate_ids = features_row.id_apptilecate or []
                            for cate_id in cate_ids:
                                assigntile_row = fetch_single_row("SELECT * FROM apts_assigntilewebview WHERE id_apptilecate = %s LIMIT 1", (cate_id,))
                                if assigntile_row:
                                    cat_obj = AppTileCategory.objects.filter(id_apptilecate=cate_id).first()
                                    if cat_obj:
                                        cat_name = cat_obj.category_name.strip().title()
                                        if cat_name in ['feedback']:
                                            webUrl_feedback = assigntile_row.get('webUrl', '')
                        
                        # DepartmentID suffix format: YOE + first 3 chars of riderID
                        dept_suffix = f"YOE{riderID[:3]}"
                        
                        # MULTIPOST departmentID (used as parent for PHOTOSUBMIT and VIEWPOST)
                        departmentID_multipost = f"MULTIPOST{leagueID}"
                        
                        # 1. Event Info (status=1, listOrder=1)
                        departmentID_eventinfo = f"LINFO{riderID}{dept_suffix}"
                        execute_sql("""
                            INSERT INTO departments (eventID, departmentID, status, name, category, gameTypeCategory, activity, activityBased, webUrl, imageUrl, stateDate, endDate, listOrder, newImageUrl, title, visibilityType, dateFilter)
                            VALUES (%s, %s, 1, 'Event info', 'webview', '', 'info', '', %s, 'https://cykul.in/dashboard/leagueAutomation/departments/Event Info (1).jpg', '0000-00-00 00:00:00', '0000-00-00 00:00:00', 1, 'No file uploaded or upload error.', '', 0, 1)
                        """, (leagueID, departmentID_eventinfo, webUrl_eventinfo))
                        
                        # 2. Checkin (status=0, listOrder=3)
                        departmentID_checkin = f"CHEKIN{riderID}{dept_suffix}"
                        execute_sql("""
                            INSERT INTO departments (eventID, departmentID, status, name, category, gameTypeCategory, activity, activityBased, webUrl, imageUrl, stateDate, endDate, listOrder, newImageUrl, title, visibilityType, dateFilter)
                            VALUES (%s, %s, 0, 'Checkin', 'scanqrcode', '', 'checkin', '', '', 'https://cykul.in/dashboard/leagueAutomation/departments/checkin.png', '0000-00-00 00:00:00', '0000-00-00 00:00:00', 3, '', '', 0, 1)
                        """, (leagueID, departmentID_checkin))
                        
                        # Add adminScanActivities for Checkin
                        qrcode_checkin = random.randint(1000111, 9999999)
                        execute_sql("""
                            INSERT INTO adminScanActivities (qrCode, country, status, eventID, departmentID, departmentName, checkin, category, alertMessage, image, itemCategory, stallName, itemCount, successMessage, failureMessage, enableDate, created_date, activity)
                            VALUES (%s, 'India', 1, %s, %s, 'Checkin', 1, 'qrcode', 'Click OK to do the Venue check-in', 'https://cykul.in/dashboard/leagueAutomation/departments/checkin.png', 'image', 'Check IN', 1, 'Venue Check-in successful', 'Looks like you have already done the venue check-in', '0000-00-00 00:00:00', %s, 'checkin')
                        """, (qrcode_checkin, leagueID, departmentID_checkin, currentDate))
                        
                        # 3. Checkout (status=0, listOrder=3)
                        departmentID_checkout = f"CHEKOUT{riderID}{dept_suffix}"
                        execute_sql("""
                            INSERT INTO departments (eventID, departmentID, status, name, category, gameTypeCategory, activity, activityBased, webUrl, imageUrl, stateDate, endDate, listOrder, newImageUrl, title, visibilityType, dateFilter)
                            VALUES (%s, %s, 0, 'Checkout', 'scanqrcode', '', 'checkout', '', '', 'https://cykul.in/dashboard/leagueAutomation/departments/checkout.png', '0000-00-00 00:00:00', '0000-00-00 00:00:00', 3, '', '', 0, 1)
                        """, (leagueID, departmentID_checkout))
                        
                        # Add adminScanActivities for Checkout
                        qrcode_checkout = random.randint(1000111, 9999999)
                        execute_sql("""
                            INSERT INTO adminScanActivities (qrCode, country, status, eventID, departmentID, departmentName, checkin, category, alertMessage, image, itemCategory, stallName, itemCount, successMessage, failureMessage, enableDate, created_date, activity)
                            VALUES (%s, 'India', 1, %s, %s, 'Checkout', 1, 'qrcode', 'Click OK to do the Venue check-out', 'https://cykul.in/dashboard/leagueAutomation/departments/checkout.png', 'image', 'Check OUT', 1, 'Venue Check-out successful', 'Looks like you have already done the venue check-out', '0000-00-00 00:00:00', %s, 'checkout')
                        """, (qrcode_checkout, leagueID, departmentID_checkout, currentDate))
                        
                        # 4. Photos & Videos - PARENT (status=1, listOrder=5)
                        execute_sql("""
                            INSERT INTO departments (eventID, departmentID, status, name, category, gameTypeCategory, activity, activityBased, webUrl, imageUrl, stateDate, endDate, listOrder, newImageUrl, title, visibilityType, dateFilter)
                            VALUES (%s, %s, 1, 'Photos & Videos', 'sublevel', '', '', '', '', 'https://cykul.in/dashboard/leagueAutomation/departments/Photos & Videos.jpg', '0000-00-00 00:00:00', '0000-00-00 00:00:00', 5, '', '', 0, 1)
                        """, (leagueID, departmentID_multipost))
                        
                        # 5. Invite (status=1, listOrder=6)
                        departmentID_invite = f"INVITE{riderID}{dept_suffix}"
                        execute_sql("""
                            INSERT INTO departments (eventID, departmentID, status, name, category, gameTypeCategory, activity, activityBased, webUrl, imageUrl, stateDate, endDate, listOrder, newImageUrl, title, visibilityType, dateFilter)
                            VALUES (%s, %s, 1, 'Invite', 'inviteSocial', '', 'Walk,Run,Cycle', '', '', 'https://zdotapps.com/CampusLife/campuses/clubs_groups/images/departments/InviteCL.jpg', '0000-00-00 00:00:00', '0000-00-00 00:00:00', 6, '', '', 0, 1)
                        """, (leagueID, departmentID_invite))
                        
                        # 6. Quick Help (status=0, listOrder=7)
                        departmentID_qhelp = f"QHELP{riderID}{dept_suffix}"
                        execute_sql("""
                            INSERT INTO departments (eventID, departmentID, status, name, category, gameTypeCategory, activity, activityBased, webUrl, imageUrl, stateDate, endDate, listOrder, newImageUrl, title, visibilityType, dateFilter)
                            VALUES (%s, %s, 0, 'Quick Help', 'quickhelp', '', '', '', '', 'https://zdotapps.com/CampusLife/campuses/clubs_groups/images/departments/QuickHelpCL.jpg', '0000-00-00 00:00:00', '0000-00-00 00:00:00', 7, '', '', 0, 1)
                        """, (leagueID, departmentID_qhelp))
                        
                        # 7. Feedback (status=1, listOrder=7)
                        # departmentID_feedback = f"Feedba{timed}"
                        # execute_sql("""
                        #     INSERT INTO departments (eventID, departmentID, status, name, category, gameTypeCategory, activity, activityBased, webUrl, imageUrl, stateDate, endDate, listOrder, newImageUrl, title, visibilityType, dateFilter)
                        #     VALUES (%s, %s, 1, 'Feedback', 'webview', '', '', '', %s, 'https://cykul.in/dashboard/leagueAutomation/departments/tile_6901f2fb855a6_feedback.jpg', %s, %s, 7, 'https://cykul.in/app/lifeCykul/images/GoSocial/Share-on-Social-Media-Creative[Generic](1080x1080)-V2b.jpg', '', 0, 1)
                        # """, (leagueID, departmentID_feedback, webUrl_feedback, startTime or '0000-00-00 00:00:00', endTime or '0000-00-00 00:00:00'))
                        
                        # 8. Admin Services (status=1, listOrder=8, visibilityType=1)
                        departmentID_admin = f"ADMIN{leagueID}"
                        execute_sql("""
                            INSERT INTO departments (eventID, departmentID, status, name, category, gameTypeCategory, activity, activityBased, webUrl, imageUrl, stateDate, endDate, listOrder, newImageUrl, title, visibilityType, dateFilter)
                            VALUES (%s, %s, 1, 'Admin Services', 'sublevel', '', 'admin', '', '', 'https://cykul.in/dashboard/leagueAutomation/departments/Admin Services.jpg', '0000-00-00 00:00:00', '0000-00-00 00:00:00', 8, '', '', 1, 1)
                        """, (leagueID, departmentID_admin))
                        
                        # 9. Upload Post - CHILD of MULTIPOST (status=1, listOrder=4)
                        departmentID_photosubmit = f"PHOTOSUBMIT{riderID}{dept_suffix}"
                        execute_sql("""
                            INSERT INTO departments (eventID, departmentID, status, name, category, gameTypeCategory, activity, activityBased, webUrl, imageUrl, stateDate, endDate, listOrder, newImageUrl, title, visibilityType, dateFilter)
                            VALUES (%s, %s, 1, 'Upload Post', 'post', '', '', '', '', 'https://cykul.in/dashboard/leagueAutomation/departments/Upload.jpg', '0000-00-00 00:00:00', '0000-00-00 00:00:00', 4, '', '', 0, 1)
                        """, (departmentID_multipost, departmentID_photosubmit))
                        
                        # 10. View Posts - CHILD of MULTIPOST (status=1, listOrder=4)
                        departmentID_viewpost = f"VIEWPOST{riderID}{dept_suffix}"
                        execute_sql("""
                            INSERT INTO departments (eventID, departmentID, status, name, category, gameTypeCategory, activity, activityBased, webUrl, imageUrl, stateDate, endDate, listOrder, newImageUrl, title, visibilityType, dateFilter)
                            VALUES (%s, %s, 1, 'View Posts', 'searchposts', '', '', '', '', 'https://cykul.in/dashboard/leagueAutomation/departments/View Or Like.jpg', '0000-00-00 00:00:00', '0000-00-00 00:00:00', 4, '', '', 0, 1)
                        """, (departmentID_multipost, departmentID_viewpost))
                        
                        # Insert socialMediaContent
                        inviteText = f"Hi, happy to invite you to the {eventTitle}. Invitation Code: {inviteCode}."
                        inviteImage = "https://cykul.in/app/lifeCykul/webservice/webview/legato/meetups/images/meetupV3.jpg"
                        execute_sql("""
                            INSERT INTO socialMediaContent
                            (challengeID, departmentID, tile, sms, wImage, wtext, lImage, ltext, fImage, ftext, iImage, itext, tImage, ttext, status, createdDate)
                            VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,1,%s)
                        """, (leagueID, '', 'invite', inviteText, inviteImage, inviteText, inviteImage, inviteText, inviteImage, inviteText, inviteImage, inviteText, inviteImage, inviteText, currentDate))

                        # quickhelpQuestions
                        qhQuestions = "Unable to create club,Unable invite associates,Unable to join club,Others"
                        execute_sql("INSERT INTO quickhelpQuestions (challengeID, questions, status) VALUES (%s,%s,1)", (leagueID, qhQuestions))

                        # imageFeedSettings
                        execute_sql("""
                            INSERT INTO imageFeedSettings
                            (eventID, enableUploaButton, uploadCount, dailyLimit, enabelJury, enableVote, enableTitle, userVotingLimit, enableHighResUpload, alertMessage, status)
                            VALUES (%s,1,20,20,0,0,1,0,0,%s,1)
                        """, (leagueID, 'All images should be related to the meetup'))

                        # videoFeedSettings
                        execute_sql("""
                            INSERT INTO videoFeedSettings
                            (eventID, enableUploaButton, uploadCount, durationAllowed, enabelJury, enableVote, enableTitle, userVotingLimit, enableHighResUpload, alertMessage, status)
                            VALUES (%s,1,5,60,0,0,1,0,0,%s,1)
                        """, (leagueID, 'All images should be related to the event'))

                        
                        print("hiii")      
                        college_obj = None
                        try:
                            college_obj = College.objects.get(id=id_college)
                        except College.DoesNotExist:
                            college_obj = None
                
                        try:
                            category_obj = EventCategory.objects.get(id=id_category)
                        except College.DoesNotExist:
                            category_obj = None
                        
                        
                        EventLocation.objects.create(
                            eventTitle=eventTitle.strip().title(),
                            description=description,
                            eventImage='',
                            eventBanner='',
                            eventID=leagueID,
                            eventLocation=location,   # ✅ single location per row
                            locationMap=mapLink,
                            address=address,
                            startDate=startTime,
                            endDate=endTime,
                            facultyEmail=facultyEmail,
                            contactDetail=contactDetail,
                            POC=contactDetail,
                            createdDate=currentDate,
                            status=1,
                            addedBy=addedBy,
                            id_college=college_obj,
                            id_category=category_obj
                        )

                        imported += 1

            except Exception as e:
                errors.append(f"Row {index + 2}: {str(e)}")  # +2 for Excel row number

        return Response({
            "status": "success" if imported > 0 else "error",
            "imported": imported,
            "errors": errors,
            "message": f"{imported} events imported successfully"
        }, status=status.HTTP_200_OK if imported > 0 else status.HTTP_400_BAD_REQUEST)

# ============================================================
#  Event Location List APIs
# ============================================================

class EventLocationListAPIView(APIView):
    """
    Get list of events from challenges150 table for a college.
    Events are stored in challenges150 with category='event' and masterleague ending with 'MYEVENTS'
    """
    authentication_classes = []
    permission_classes = [permissions.AllowAny]
    
    def post(self, request):
        id_college = request.data.get("id_college", "")
        
        # If no college specified, get all APTS events (for super admin)
        if not id_college:
            # Get all events where masterleague contains 'APTS' and ends with 'MYEVENTS'
            events = Challenges150.objects.filter(
                category='event',
                masterleague__startswith='APTS',
                masterleague__endswith='MYEVENTS',
                status=1
            ).order_by('-id')
        else:
            # Get college's challenge_id
            try:
                college = College.objects.get(id=id_college)
            except College.DoesNotExist:
                return Response({"status": "error", "message": "College not found"}, status=404)
            
            if not college.challenge_id:
                return Response({"status": "error", "message": "College has no challenge_id"}, status=400)
            
            # Get events where masterleague = {college_challenge_id}MYEVENTS
            master_league_id = f"{college.challenge_id}MYEVENTS"
            events = Challenges150.objects.filter(
                category='event',
                masterleague=master_league_id,
                status=1
            ).order_by('-id')
        
        # Build response data
        events_data = []
        for event in events:
            # Get location count for this event
            location_count = EventLocation.objects.filter(eventID=event.challengeid, status=1).count()
            
            events_data.append({
                'id': event.id,
                'challengeID': event.challengeid,
                'rideName': event.ridename,
                'category': event.category,
                'event_category': event.event_category,
                'rideLogo': event.ridelogo,
                'rideBanner': event.ridebanner,
                'about': event.about,
                'startedDate': str(event.starteddate) if event.starteddate else None,
                'endDate': str(event.enddate) if event.enddate else None,
                'status': event.status,
                'finished': event.finished,
                'masterLeague': event.masterleague,
                'locationCount': location_count
            })
        
        return Response({'status': 'success', 'data': events_data})

class EventLocationDataTableAPIView(APIView):
    """
    DataTable API for events from challenges150 table.
    Shows events with pagination, search, and filtering.
    """
    authentication_classes = []
    permission_classes = [permissions.AllowAny]

    def post(self, request):
        page = int(request.data.get("page", 1))
        length = int(request.data.get("length", 10))
        search = request.data.get("search", "")
        id_college = request.data.get("id_college", "")
        is_active = request.data.get("is_active", None)
        from_date = request.data.get("from_date", "")
        to_date = request.data.get("to_date", "")

        # Base query: Get events from challenges150 where category='event' and APTS related
        queryset = Challenges150.objects.filter(
            category='event',
            masterleague__startswith='APTS',
            masterleague__endswith='MYEVENTS'
        ).order_by("-id")

        # 🏫 College filter - filter by specific college's masterleague
        if id_college:
            try:
                college = College.objects.get(id=id_college)
                if college.challenge_id:
                    master_league_id = f"{college.challenge_id}MYEVENTS"
                    queryset = queryset.filter(masterleague=master_league_id)
            except College.DoesNotExist:
                pass

        # 🔍 Search
        if search:
            queryset = queryset.filter(
                Q(ridename__icontains=search) |
                Q(about__icontains=search) |
                Q(event_category__icontains=search) |
                Q(challengeid__icontains=search)
            )

        # 🔄 Active/Inactive filter
        if is_active not in [None, ""]:
            queryset = queryset.filter(status=is_active)

        # 📅 Date range filters
        if from_date:
            queryset = queryset.filter(starteddate__gte=from_date)

        if to_date:
            queryset = queryset.filter(enddate__lte=to_date)

        # Total before pagination
        total_records = queryset.count()

        # Pagination logic
        start = (page - 1) * length
        paginated_qs = queryset[start:start + length]

        # Build response data
        events_data = []
        for event in paginated_qs:
            # Get location count for this event
            location_count = EventLocation.objects.filter(eventID=event.challengeid, status=1).count()
            
            # Extract college name from masterleague (e.g., APTSCLG02327748MYEVENTS -> find college)
            college_name = ""
            college_id = None
            if event.masterleague:
                # masterleague format: {college_challenge_id}MYEVENTS
                college_challenge_id = event.masterleague.replace('MYEVENTS', '')
                college_obj = College.objects.filter(challenge_id=college_challenge_id).first()
                if college_obj:
                    college_name = college_obj.college_name
                    college_id = college_obj.id
            
            events_data.append({
                'id': event.id,
                'challengeID': event.challengeid,
                'eventTitle': event.ridename,
                'rideName': event.ridename,
                'category': event.category,
                'event_category': event.event_category,
                'rideLogo': event.ridelogo,
                'rideBanner': event.ridebanner,
                'about': event.about,
                'description': event.about,
                'startedDate': str(event.starteddate) if event.starteddate else None,
                'endDate': str(event.enddate) if event.enddate else None,
                'status': event.status,
                'finished': event.finished,
                'masterLeague': event.masterleague,
                'locationCount': location_count,
                'collegeName': college_name,
                'id_college': college_id
            })

        return Response({
            "status": "success",
            "page": page,
            "length": length,
            "total_records": total_records,
            "total_pages": math.ceil(total_records / length) if length else 1,
            "data": events_data
        })



class EventLocationCreateAPIView(APIView):
    """Add a new location to an event"""
    authentication_classes = []
    permission_classes = [permissions.AllowAny]
    
    def post(self, request):
        event_id = request.data.get("eventID")
        event_location = request.data.get("eventLocation")
        location_map = format_url(request.data.get("locationMap", ""))
        address = request.data.get("address", "")
        category = request.data.get("category", "")
        poc = request.data.get("POC", "")
        added_by = request.data.get("addedBy", "")
        id_college = request.data.get("id_college", "")
        start_date = request.data.get("startDate")
        end_date = request.data.get("endDate")
        
        if not event_id or not event_location:
            return Response({"status": "error", "message": "Event ID and Location are required"}, status=400)
        
        college_name = ""
        if id_college:
            try:
                college = College.objects.get(id=id_college)
                college_name = college.college_name
            except College.DoesNotExist:
                pass

        start_dt = None
        end_dt = None

        if start_date:
            try:
                start_dt = datetime.strptime(start_date, "%Y-%m-%d %H:%M:%S")
            except ValueError:
                start_dt = datetime.strptime(start_date, "%Y-%m-%d %H:%M")

        if end_date:
            try:
                end_dt = datetime.strptime(end_date, "%Y-%m-%d %H:%M:%S")
            except ValueError:
                end_dt = datetime.strptime(end_date, "%Y-%m-%d %H:%M")

        latitude = None
        longitude = None
        full_address = f"{event_location}, {address}" if event_location else address
        latitude, longitude = get_lat_lng_from_address(full_address)

        id_category = None
        getEvent = EventLocation.objects.filter(eventID=event_id, status=1).order_by("id").first()
        if getEvent:
            id_category = getEvent.id_category

        location = EventLocation.objects.create(
            eventID=event_id,
            collegeName=college_name,
            eventLocation=event_location,
            locationMap=location_map,
            address=address,
            category=category,
            POC=poc,
            addedBy=added_by,
            id_category=id_category,
            status=1,
            createdDate=timezone.now(),
            startDate=start_dt,
            endDate=end_dt,
            latitude=latitude,
            longitude=longitude
        )

        return Response({
            "status": "success",
            "message": "Location added successfully",
            "id": location.id
        }, status=201)



class EventLocationUpdateAPIView(APIView):
    """Update an event location"""
    authentication_classes = []
    permission_classes = [permissions.AllowAny]

    def put(self, request, pk):
        try:
            location = EventLocation.objects.get(pk=pk)
        except EventLocation.DoesNotExist:
            return Response({"status": "error", "message": "Location not found"}, status=404)

        location.eventLocation = request.data.get("eventLocation", location.eventLocation)
        new_map = request.data.get("locationMap")
        if new_map:
            location.locationMap = format_url(new_map)
        location.address = request.data.get("address", location.address)
        location.POC = request.data.get("POC", location.POC)

        # Parse dates
        start_date = request.data.get("startDate")
        end_date = request.data.get("endDate")
        start_date_str = start_date
        end_date_str = end_date

        if start_date:
            dt_start = datetime.strptime(start_date, "%Y-%m-%d %H:%M:%S")
            print(dt_start)
            location.startDate = dt_start

        if end_date:
            dt_end = datetime.strptime(end_date, "%Y-%m-%d %H:%M:%S")
            print(dt_end)
            location.endDate = dt_end

        # if dt_end <= dt_start:
        #     return Response(
        #         {"status": "error", "message": "End date must be greater than start date"},
        #         status=400
        #     )


        id_category = None

        getEvent = EventLocation.objects.filter(eventID=location.eventID, status=1).order_by("id").first()

        if getEvent:
            id_category = getEvent.id_category


        # ✅ get coordinates
        latitude, longitude = get_lat_lng_from_address(request.data.get("address", location.address))  
        location.id_category = id_category
        location.latitude = latitude
        location.longitude = longitude
        print(latitude, longitude)
        location.save()

        # Update related Challenges150 records
        challengeevents = Challenges150.objects.filter(
            category='event',
            masterleague__startswith=location.eventID
        )

        if challengeevents.exists():
            challengeevents.update(starteddate=start_date_str, enddate=end_date_str)

        return Response({"status": "success", "message": "Location updated successfully"})

class EventLocationsByEventAPIView(APIView):
    authentication_classes = []
    permission_classes = [permissions.AllowAny]

    def post(self, request):
        event_id = request.data.get("event_id")

        if not event_id:
            return Response({"status": "error", "message": "event_id is required"}, status=400)

        try:
            locations = EventLocation.objects.filter(
                eventID=event_id,
                status=1
            ).order_by('id')

            data = []

            for loc in locations:

                # ✅ COUNT volunteers (JOIN condition)
                total_volunteer = CheckinCheckoutTimestamp.objects.filter(
                    eventID=loc.eventID,
                    status=1,
                    sevakendraID= loc.id,
                    activityID__in=Activity.objects.filter(
                        eventID=loc.eventID,
                        status=1
                    ).values_list('id', flat=True)
                ).values('riderID').distinct().count()

                data.append({
                    "id": loc.id,
                    "eventID": loc.eventID,
                    "eventTitle": loc.eventTitle or "",
                    "eventLocation": loc.eventLocation or "",
                    "address": loc.address or "",
                    "locationMap": loc.locationMap or "",
                    "total_volunteer": total_volunteer,
                    "POC": loc.POC or "",
                    "startDate": str(loc.startDate) if loc.startDate else None,
                    "endDate": str(loc.endDate) if loc.endDate else None,
                })

            return Response({
                "status": "success",
                "data": data,
                "total": len(data)
            })

        except Exception as e:
            return Response({"status": "error", "message": str(e)}, status=500)

class EventLocationDeleteAPIView(APIView):
    """Soft delete an event location"""
    authentication_classes = []
    permission_classes = [permissions.AllowAny]
    
    def delete(self, request, pk):
        try:
            location = EventLocation.objects.get(pk=pk)
            location.status = 0
            location.save()

            # Soft-delete related Challenges150 entries
            Challenges150.objects.filter(masterleague__startswith=location.eventID).update(status=0)

            # Soft-delete related departments
            execute_sql(
                "UPDATE departments SET status=0 WHERE eventID=%s",
                (location.eventID,)
            )

            # Soft-delete social media content
            execute_sql(
                "UPDATE socialMediaContent SET status=0 WHERE challengeID=%s",
                (location.eventID,)
            )

            # Soft-delete adminScanActivities
            execute_sql(
                "UPDATE adminScanActivities SET status=0 WHERE eventID=%s",
                (location.eventID,)
            )

            # Soft-delete imageFeedSettings
            execute_sql(
                "UPDATE imageFeedSettings SET status=0 WHERE eventID=%s",
                (location.eventID,)
            )

            # Soft-delete videoFeedSettings
            execute_sql(
                "UPDATE videoFeedSettings SET status=0 WHERE eventID=%s",
                (location.eventID,)
            )

            return Response({"status": "success", "message": "Location and related records deleted successfully"})

        except EventLocation.DoesNotExist:
            return Response({"status": "error", "message": "Location not found"}, status=404)





class EventImageTilesUpdateAPIView(APIView):
    """Soft delete an event location"""
    authentication_classes = []
    permission_classes = [permissions.AllowAny]
    
    def delete(self, request, pk):
        try:
            location = EventLocation.objects.get(pk=pk)
            location.status = 0
            location.save()

            # Soft-delete related Challenges150 entries
            Challenges150.objects.filter(masterleague__startswith=location.eventID).update(status=0)

            # Soft-delete related departments
            execute_sql(
                "UPDATE departments SET status=0 WHERE eventID=%s",
                (location.eventID,)
            )

            # Soft-delete social media content
            execute_sql(
                "UPDATE socialMediaContent SET status=0 WHERE challengeID=%s",
                (location.eventID,)
            )

            # Soft-delete adminScanActivities
            execute_sql(
                "UPDATE adminScanActivities SET status=0 WHERE eventID=%s",
                (location.eventID,)
            )

            # Soft-delete imageFeedSettings
            execute_sql(
                "UPDATE imageFeedSettings SET status=0 WHERE eventID=%s",
                (location.eventID,)
            )

            # Soft-delete videoFeedSettings
            execute_sql(
                "UPDATE videoFeedSettings SET status=0 WHERE eventID=%s",
                (location.eventID,)
            )

            return Response({"status": "success", "message": "Location and related records deleted successfully"})

        except EventLocation.DoesNotExist:
            return Response({"status": "error", "message": "Location not found"}, status=404)

import math
from django.db import models
from django.db.models import Q, OuterRef, Exists, Count
import pandas as pd
import os
import random
import json
from django.conf import settings
from django.utils import timezone
from datetime import datetime, timedelta
from django.db import connection, transaction
from django.db.utils import IntegrityError
from accounts.models import AdminUsers, Challenges150, Departments, Registrations
from event.serializers import EventLocationSerializer
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from setting.model import AdditionalFeatures, AppTileCategory, AssignTilewebview
from .models import Activity, CheckinCheckoutTimestamp, EventCategory, EventLocation, College  # adjust imports if different
from django.core.files.storage import default_storage
from django.core.files.base import ContentFile
from django.utils.text import slugify
from rest_framework import permissions
from rest_framework_simplejwt.authentication import JWTAuthentication
from rest_framework.permissions import IsAuthenticated
import traceback
from accounts.utils.audit_logs import create_audit_log
import requests
from django.conf import settings
from configure.models import GeneralConfigure
import requests
from django.db.models import Q
from django.utils.timezone import now
from .s3_utils import generate_banner_image, generate_tile_image,upload_file_to_s3
GOOGLE_MAPS_API_KEY = "AIzaSyAIoGRnaBX6G24GRHlC9ja7ZTSGJRMTLeU"  # move to settings.py in production
from django.utils import timezone
from django.utils.dateparse import parse_datetime
def get_lat_lng_from_address(address):
    """
    Get latitude and longitude using Google Geocoding API
    """
    try:
        if not address:
            return None, None
        
        getconfig = GeneralConfigure.objects.only("map_key").first()
        GOOGLE_MAPS_API_KEY = ''
        if getconfig:
            GOOGLE_MAPS_API_KEY = getconfig.map_key
     
        url = "https://maps.googleapis.com/maps/api/geocode/json"

        params = {
            "address": address,
            "key": GOOGLE_MAPS_API_KEY
        }

        response = requests.get(url, params=params, timeout=10)
        print(response)
        data = response.json()
        
        print("Google geocode response:", data)

        if data.get("status") == "OK":
            location = data["results"][0]["geometry"]["location"]
            return location["lat"], location["lng"]

    except Exception as e:
        print("Geocode error:", e)

    return None, None


def parse_datetime_safe(dt):
    if not dt:
        return None

    # If string → convert
    if isinstance(dt, str):
        dt = parse_datetime(dt)

    # If naive → make aware
    if dt and timezone.is_naive(dt):
        dt = timezone.make_aware(dt)

    return dt

# ---------- Helpers ----------
def test_input(value):
    if value is None:
        return ""
    # replicate the PHP cleanup behavior conservatively
    v = str(value)
    v = v.strip()
    v = v.replace('\\', '')
    v = v.replace('<', '')
    v = v.replace('>', '')
    # Django templates escape; here we just return cleaned string
    return v

def format_url(url):
    if not url:
        return ""
    url = str(url).strip()
    if url and not url.startswith(('http://', 'https://')):
        return 'https://' + url
    return url

# def parse_datetime_safe(date_str, time_str):
#     dt_str = f"{date_str} {time_str}".strip()
#     if not dt_str:
#         return None

#     try:
#         return datetime.strptime(dt_str, "%Y-%m-%d %H:%M")
#     except Exception:
#         return None
    
def fetch_single_row(query, params=()):
    with connection.cursor() as cursor:
        cursor.execute(query, params)
        row = cursor.fetchone()
        if row:
            # return as dict using cursor.description
            desc = [col[0] for col in cursor.description]
            return dict(zip(desc, row))
        return None

# def execute_sql(query, params=()):
#     with connection.cursor() as cursor:
#         cursor.execute(query, params)
#         return cursor.rowcount
def combine_date_time(date_str, time_str):
    if not date_str or not time_str:
        return None
    dt_str = f"{date_str} {time_str}"
    try:
        dt = datetime.strptime(dt_str, "%Y-%m-%d %H:%M")
        return timezone.make_aware(dt)
    except:
        return None
    
def execute_sql(query, params=()):
    """
    Safe SQL executor:
      - Uses with connection.cursor()
      - DOES NOT call connection.commit() (let transaction.atomic handle commits)
      - Checks placeholder count (%s) vs len(params) and raises helpful error if mismatch
    """
    # very small helper to count %s placeholders (only counts literal %s, not %% or others)
    expected = query.count('%s')
    actual = len(params) if params is not None else 0

    if expected != actual:
        # helpful diagnostics to avoid "not all arguments converted" errors
        msg = (f"Placeholder count mismatch: query has {expected} '%s' placeholders "
               f"but {actual} params provided.\nQUERY:\n{query}\nPARAMS:\n{params}")
        raise ValueError(msg)

    try:
        with connection.cursor() as cursor:
            cursor.execute(query, params)
            # Do NOT call connection.commit() — transaction.atomic must control commit/rollback.
            # If you need lastrowid for inserts, you can use cursor.lastrowid for MySQL or
            # appropriate driver-specific access (but beware portability).
            return True
    except Exception as e:
        print("SQL ERROR:", e)
        print("QUERY:", query)
        print("PARAMS:", params)
        raise
# ---------- Main API View ----------

def upload_file(f_obj, field_name):
    """
    Upload file to S3 and return the full S3 URL
    """
    if not f_obj:
        return None

    ext = os.path.splitext(f_obj.name)[1]
    timestamp = timezone.now().strftime("%y%m%d%H%M%S%f")
    filename = f"{slugify(field_name)}_{timestamp}{ext}"

    try:
        # Upload to S3
        s3_url = upload_file_to_s3(f_obj, filename, folder="campuslife/APTS/creative")
        return s3_url
    except Exception as e:
        print(f"Error uploading file to S3: {e}")
        # Fallback to local storage if S3 fails
        upload_dir = os.path.join(settings.MEDIA_ROOT, 'campuslife', 'APTS', 'creative')
        os.makedirs(upload_dir, exist_ok=True)
        relative_path = os.path.join("campuslife", "APTS", "creative", filename)
        default_storage.save(relative_path, ContentFile(f_obj.read()))
        return settings.BASE_URL + settings.MEDIA_URL + "campuslife/APTS/creative/" + filename

class EventCreateAPIView(APIView):
    authentication_classes = [JWTAuthentication] 
    permission_classes = [permissions.IsAuthenticated]

    @transaction.atomic

    def post(self, request):
        imported = 0
        try:
            data = request.data

            # -------------------------------
            # 1. BASIC INPUTS (sanitize)
            # -------------------------------
            addedBy = test_input(data.get("addedBy"))
            eventID = test_input(data.get("eventID"))
            departmentID = test_input(data.get("departmentID"))
            riderID = test_input(data.get("addedBy"))
            eventTitle = test_input(data.get("eventTitle")).strip().title()
            description = test_input(data.get("description"))
            location = test_input(data.get("location"))
            address = test_input(data.get("address"))
            mapLink = format_url(test_input(data.get("locationMap")))
            slots = int(data.get("membersCount") or 0)
            eventVisibility = test_input(data.get("eventVisibility") or "private")
            facultyEmail = test_input(data.get("facultyEmail") or "--")
            contactDetail = test_input(data.get("contactDetail") or "0000000000")
            id_category = test_input(data.get("id_category"))
            leagueType = 'My Events'  # Events go under "My Events" tile (MYEVENTS)
            timed = timezone.now().strftime("%y%m%d%H%M%S")
            currentDate = timezone.now()
            college_ids = request.data.getlist("id_college[]")

            if not college_ids:
                return Response({
                    "status": "error",
                    "message": "College ID is required"
                }, status=400)
           
            # -------------------------
            # EVENT TILE IMAGE
            # -------------------------
            event_image_file = request.FILES.get("eventImage")
            imageName = ''
            if event_image_file:
                eventImage = upload_file(event_image_file, "eventImage")
            else:
                eventImage = generate_tile_image(eventTitle)
            imageName = eventImage
            # -------------------------
            # EVENT BANNER
            # -------------------------
            event_banner_file = request.FILES.get("eventBanner")
          
            if event_banner_file:
                eventBanner = upload_file(event_banner_file, "eventBanner")
            else:
                eventBanner = generate_banner_image(eventTitle)
            bannerName = eventBanner   
            # -------------------------
            # INFO IMAGE
            # -------------------------
            # info_image_file = request.FILES.get("infoImage")

            # if info_image_file:
            #     infoImage = upload_to_s3(info_image_file, "infoImage")
            # else:
            #     infoImage = eventBanner
                        
            
         

            startTime = combine_date_time(data.get("start_date"), data.get("start_time"))
            endTime   = combine_date_time(data.get("end_date"), data.get("end_time"))

            for id_college in college_ids:
                inviteCode = random.randint(1, 999999)
                leagueID = f"CLCYOE{riderID}{timed}{id_college}"
                currentDate = timezone.now() 
                college_row = fetch_single_row("SELECT id,challenge_id FROM apts_colleges WHERE id = %s LIMIT 1", (id_college,))
                if  college_row:   
                    eventID = college_row.get('challenge_id')
                    id_college = college_row.get('id')
                    print("eventID:", eventID)
                    campus_query = """
                        SELECT challengeID FROM challenges150
                        WHERE masterLeague = %s AND rideName = %s AND status = 1
                        ORDER BY id ASC LIMIT 1
                    """
                    campus_row = fetch_single_row(campus_query, (eventID, leagueType))
                    if not campus_row:
                        return Response({
                            "status": "error",
                            "message": "Invalid campusAdminID or league type."
                        }, status=status.HTTP_400_BAD_REQUEST)
                    eventTileId = campus_row.get('challengeID')
                    print("eventTileId:", eventTileId)    
                    
                    # Construct masterLeague as {college_challenge_id}MYEVENTS
                    masterLeague = f"{eventID}MYEVENTS"
                
                    resultCard = data.get("resultCard", 0)
                    regLink = data.get("regLink", "")

                    # -------------------------------
                    # 4. Insert into leagueConfiguration (raw SQL since model not provided)
                    # -------------------------------
                    # Get category name for storage
                    category_name = None
                    try:
                        category_obj = EventCategory.objects.get(id=int(id_category)) if id_category else None
                        category_name = category_obj.category_name if category_obj else ""
                        print("dfsadsad",category_name)
                    except (EventCategory.DoesNotExist, ValueError):
                        category_name = ""
                
                    lc_query = """
                        INSERT INTO leagueConfiguration
                        (leagueID, leagueName, activityMode, createdBy, createdOn, status, invitationCode, leagueShortName, option1, option2, option3, startDate, endDate, organizerEmails, description, location, mapLink, event_category)
                        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                    """
                    activityMode = data.get("activityMode", "")
                    leagueShortName = data.get("leagueShortName", "")
                    option1 = location
                    option2 = data.get("function", "")
                    option3 = data.get("serviceline", "")
                    lc_params = (
                        leagueID, eventTitle.strip().title(), activityMode, riderID, currentDate, 1, inviteCode,
                        leagueShortName, option1, option2, option3, startTime or None, endTime or None,
                        facultyEmail, description, location, mapLink, category_name
                    )
                    execute_sql(lc_query, lc_params)
            
                    # -------------------------------
                    # 5. Get next tileOrder and insert into challenges150
                    # -------------------------------
                    res = fetch_single_row("SELECT MAX(tileOrder)+1 as tileOrder FROM challenges150", ())
                    tileOrder = res.get('tileOrder') if res and res.get('tileOrder') else 1
                    print("dddd1")
                    # challenges150 insert (fields as per your DB; adjust as necessary)
                    c150_query = """
                        INSERT INTO challenges150
                        (challengeID, rideName, category, categorytype, activityCategory, sportType, tabsOrder, tileOrder, date, startedDate, endDate, assignChalleges, status, rideLogo, rideBanner, eventType, eventTypes, donationCard, milestoneCard, teamSize, webURL, masterLeague, rewards, whichapp, subTile, searchable, event_category,about)
                        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                    """
                    sportType = data.get("sportType", "")
                    resultCard = data.get("resultCard", 0)
                    whichapp = data.get("whichapp", "campuslife")
                    c150_params = (
                        leagueID, eventTitle.strip().title(), "event", "leagues", "multiple", sportType, activityMode, tileOrder,
                        currentDate, startTime or currentDate, endTime or None, 1, 1,
                        eventImage or '', eventBanner or '', eventVisibility, "private", 0, 0,
                        slots, regLink, masterLeague, resultCard, whichapp, 1, 0, category_name,description
                    )
                    execute_sql(c150_query, c150_params)
                    print("dddd2")
                    # -------------------------------
                    # 6. Insert department rows for the event
                    # Format: departmentID = {PREFIX}{riderID}YOE{riderID[:3]}
                    # -------------------------------
                    
                    # Set webUrl for Event Info and Feedback
                    webUrl_eventinfo = f"{settings.BASE_URL}api/events/event-info/"

                    webUrl_feedback = ''
                    
                    # Get feedback webUrl from assigntilewebview if configured
                    features_row = AdditionalFeatures.objects.filter(display_type__iexact='Event').first()
                    if features_row:
                        cate_ids = features_row.id_apptilecate or []
                        for cate_id in cate_ids:
                            assigntile_row = fetch_single_row("SELECT * FROM apts_assigntilewebview WHERE id_apptilecate = %s LIMIT 1", (cate_id,))
                            if assigntile_row:
                                cat_obj = AppTileCategory.objects.filter(id_apptilecate=cate_id).first()
                                if cat_obj:
                                    cat_name = cat_obj.category_name.strip().lower()
                                    if cat_name in ['feedback']:
                                        webUrl_feedback = assigntile_row.get('webUrl', '')
                    
                    # DepartmentID suffix format: YOE + first 3 chars of riderID
                    dept_suffix = f"YOE{riderID[:3]}"
                    
                    # MULTIPOST departmentID (used as parent for PHOTOSUBMIT and VIEWPOST)
                    departmentID_multipost = f"MULTIPOST{leagueID}"
                    
                    # 1. Event Info (status=1, listOrder=1)
                    departmentID_eventinfo = f"LINFO{riderID}{dept_suffix}"
                    execute_sql("""
                        INSERT INTO departments (eventID, departmentID, status, name, category, gameTypeCategory, activity, activityBased, webUrl, imageUrl, stateDate, endDate, listOrder, newImageUrl, title, visibilityType, dateFilter)
                        VALUES (%s, %s, 1, 'Event info', 'webview', '', 'info', '', %s, 'https://cykul.in/dashboard/leagueAutomation/departments/Event Info (1).jpg', '0000-00-00 00:00:00', '0000-00-00 00:00:00', 1, 'No file uploaded or upload error.', '', 0, 1)
                    """, (leagueID, departmentID_eventinfo, webUrl_eventinfo))
                    
                    # 2. Checkin (status=0, listOrder=3)
                    departmentID_checkin = f"CHEKIN{riderID}{dept_suffix}"
                    execute_sql("""
                        INSERT INTO departments (eventID, departmentID, status, name, category, gameTypeCategory, activity, activityBased, webUrl, imageUrl, stateDate, endDate, listOrder, newImageUrl, title, visibilityType, dateFilter)
                        VALUES (%s, %s, 1, 'Checkin', 'scanqrcode', '', 'checkin', '', '', 'https://cykul.in/dashboard/leagueAutomation/departments/checkin.png', '0000-00-00 00:00:00', '0000-00-00 00:00:00', 3, '', '', 0, 1)
                    """, (leagueID, departmentID_checkin))
                    
                    # Add adminScanActivities for Checkin
                    qrcode_checkin = random.randint(1000111, 9999999)
                    execute_sql("""
                        INSERT INTO adminScanActivities (qrCode, country, status, eventID, departmentID, departmentName, checkin, category, alertMessage, image, itemCategory, stallName, itemCount, successMessage, failureMessage, enableDate, created_date, activity)
                        VALUES (%s, 'India', 1, %s, %s, 'Checkin', 1, 'qrcode', 'Click OK to do the Venue check-in', 'https://cykul.in/dashboard/leagueAutomation/departments/checkin.png', 'image', 'Check IN', 1, 'Venue Check-in successful', 'Looks like you have already done the venue check-in', '0000-00-00 00:00:00', %s, 'checkin')
                    """, (qrcode_checkin, leagueID, departmentID_checkin, currentDate))
                    
                    # 3. Checkout (status=0, listOrder=3)
                    departmentID_checkout = f"CHEKOUT{riderID}{dept_suffix}"
                    execute_sql("""
                        INSERT INTO departments (eventID, departmentID, status, name, category, gameTypeCategory, activity, activityBased, webUrl, imageUrl, stateDate, endDate, listOrder, newImageUrl, title, visibilityType, dateFilter)
                        VALUES (%s, %s, 1, 'Checkout', 'scanqrcode', '', 'checkout', '', '', 'https://cykul.in/dashboard/leagueAutomation/departments/checkout.png', '0000-00-00 00:00:00', '0000-00-00 00:00:00', 3, '', '', 0, 1)
                    """, (leagueID, departmentID_checkout))
                    
                    # Add adminScanActivities for Checkout
                    qrcode_checkout = random.randint(1000111, 9999999)
                    execute_sql("""
                        INSERT INTO adminScanActivities (qrCode, country, status, eventID, departmentID, departmentName, checkin, category, alertMessage, image, itemCategory, stallName, itemCount, successMessage, failureMessage, enableDate, created_date, activity)
                        VALUES (%s, 'India', 1, %s, %s, 'Checkout', 1, 'qrcode', 'Click OK to do the Venue check-out', 'https://cykul.in/dashboard/leagueAutomation/departments/checkout.png', 'image', 'Check OUT', 1, 'Venue Check-out successful', 'Looks like you have already done the venue check-out', '0000-00-00 00:00:00', %s, 'checkout')
                    """, (qrcode_checkout, leagueID, departmentID_checkout, currentDate))
                    
                    # 4. Photos & Videos - PARENT (status=1, listOrder=5)
                    execute_sql("""
                        INSERT INTO departments (eventID, departmentID, status, name, category, gameTypeCategory, activity, activityBased, webUrl, imageUrl, stateDate, endDate, listOrder, newImageUrl, title, visibilityType, dateFilter)
                        VALUES (%s, %s, 1, 'Photos & Videos', 'sublevel', '', '', '', '', 'https://cykul.in/dashboard/leagueAutomation/departments/Photos & Videos.jpg', '0000-00-00 00:00:00', '0000-00-00 00:00:00', 5, '', '', 0, 1)
                    """, (leagueID, departmentID_multipost))
                    
                    # 5. Invite (status=1, listOrder=6)
                    departmentID_invite = f"INVITE{riderID}{dept_suffix}"
                    execute_sql("""
                        INSERT INTO departments (eventID, departmentID, status, name, category, gameTypeCategory, activity, activityBased, webUrl, imageUrl, stateDate, endDate, listOrder, newImageUrl, title, visibilityType, dateFilter)
                        VALUES (%s, %s, 1, 'Invite', 'inviteSocial', '', 'Walk,Run,Cycle', '', '', 'https://zdotapps.com/CampusLife/campuses/clubs_groups/images/departments/InviteCL.jpg', '0000-00-00 00:00:00', '0000-00-00 00:00:00', 6, '', '', 0, 1)
                    """, (leagueID, departmentID_invite))
                    
                    # 6. Quick Help (status=0, listOrder=7)
                    departmentID_qhelp = f"QHELP{riderID}{dept_suffix}"
                    execute_sql("""
                        INSERT INTO departments (eventID, departmentID, status, name, category, gameTypeCategory, activity, activityBased, webUrl, imageUrl, stateDate, endDate, listOrder, newImageUrl, title, visibilityType, dateFilter)
                        VALUES (%s, %s, 1, 'Quick Help', 'quickhelp', '', '', '', '', 'https://zdotapps.com/CampusLife/campuses/clubs_groups/images/departments/QuickHelpCL.jpg', '0000-00-00 00:00:00', '0000-00-00 00:00:00', 7, '', '', 0, 1)
                    """, (leagueID, departmentID_qhelp))
                    
                    # # 7. Feedback (status=1, listOrder=7)
                    # departmentID_feedback = f"Feedba{timed}"
                    # execute_sql("""
                    #     INSERT INTO departments (eventID, departmentID, status, name, category, gameTypeCategory, activity, activityBased, webUrl, imageUrl, stateDate, endDate, listOrder, newImageUrl, title, visibilityType, dateFilter)
                    #     VALUES (%s, %s, 1, 'Feedback', 'webview', '', '', '', %s, 'https://cykul.in/dashboard/leagueAutomation/departments/tile_6901f2fb855a6_feedback.jpg', %s, %s, 7, 'https://cykul.in/app/lifeCykul/images/GoSocial/Share-on-Social-Media-Creative[Generic](1080x1080)-V2b.jpg', '', 0, 1)
                    # """, (leagueID, departmentID_feedback, webUrl_feedback, startTime or '0000-00-00 00:00:00', endTime or '0000-00-00 00:00:00'))
                    
                    # 8. Admin Services (status=1, listOrder=8, visibilityType=1)
                    departmentID_admin = f"ADMIN{leagueID}"
                    execute_sql("""
                        INSERT INTO departments (eventID, departmentID, status, name, category, gameTypeCategory, activity, activityBased, webUrl, imageUrl, stateDate, endDate, listOrder, newImageUrl, title, visibilityType, dateFilter)
                        VALUES (%s, %s, 1, 'Admin Services', 'sublevel', '', 'admin', '', '', 'https://cykul.in/dashboard/leagueAutomation/departments/Admin Services.jpg', '0000-00-00 00:00:00', '0000-00-00 00:00:00', 8, '', '', 1, 1)
                    """, (leagueID, departmentID_admin))
                    
                    # 9. Upload Post - CHILD of MULTIPOST (status=1, listOrder=4)
                    departmentID_photosubmit = f"PHOTOSUBMIT{riderID}{dept_suffix}"
                    execute_sql("""
                        INSERT INTO departments (eventID, departmentID, status, name, category, gameTypeCategory, activity, activityBased, webUrl, imageUrl, stateDate, endDate, listOrder, newImageUrl, title, visibilityType, dateFilter)
                        VALUES (%s, %s, 1, 'Upload Post', 'post', '', '', '', '', 'https://cykul.in/dashboard/leagueAutomation/departments/Upload.jpg', '0000-00-00 00:00:00', '0000-00-00 00:00:00', 4, '', '', 0, 1)
                    """, (departmentID_multipost, departmentID_photosubmit))
                    
                    # 10. View Posts - CHILD of MULTIPOST (status=1, listOrder=4)
                    departmentID_viewpost = f"VIEWPOST{riderID}{dept_suffix}"
                    execute_sql("""
                        INSERT INTO departments (eventID, departmentID, status, name, category, gameTypeCategory, activity, activityBased, webUrl, imageUrl, stateDate, endDate, listOrder, newImageUrl, title, visibilityType, dateFilter)
                        VALUES (%s, %s, 1, 'View Posts', 'searchposts', '', '', '', '', 'https://cykul.in/dashboard/leagueAutomation/departments/View Or Like.jpg', '0000-00-00 00:00:00', '0000-00-00 00:00:00', 4, '', '', 0, 1)
                    """, (departmentID_multipost, departmentID_viewpost))

                    inviteText = f"Hi, happy to invite you to the {eventTitle}. Invitation Code: {inviteCode}."
                    inviteImage = "https://cykul.in/app/lifeCykul/webservice/webview/legato/meetups/images/meetupV3.jpg"

                    execute_sql("""
                        INSERT INTO socialMediaContent
                        (challengeID, departmentID, tile, sms, wImage, wtext, lImage, ltext, fImage, ftext, iImage, itext, tImage, ttext, status, createdDate)
                        VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,1,%s)
                    """, (leagueID, '', 'invite', inviteText, inviteImage, inviteText, inviteImage, inviteText, inviteImage, inviteText, inviteImage, inviteText, inviteImage, inviteText, currentDate))

                    # quickhelpQuestions
                    qhQuestions = "Unable to create club,Unable invite associates,Unable to join club,Others"
                    execute_sql("INSERT INTO quickhelpQuestions (challengeID, questions, status) VALUES (%s,%s,1)", (leagueID, qhQuestions))

                    # imageFeedSettings
                    execute_sql("""
                        INSERT INTO imageFeedSettings
                        (eventID, enableUploaButton, uploadCount, dailyLimit, enabelJury, enableVote, enableTitle, userVotingLimit, enableHighResUpload, alertMessage, status)
                        VALUES (%s,1,20,20,0,0,1,0,0,%s,1)
                    """, (leagueID, 'All images should be related to the meetup'))

                    # videoFeedSettings
                    execute_sql("""
                        INSERT INTO videoFeedSettings
                        (eventID, enableUploaButton, uploadCount, durationAllowed, enabelJury, enableVote, enableTitle, userVotingLimit, enableHighResUpload, alertMessage, status)
                        VALUES (%s,1,5,60,0,0,1,0,0,%s,1)
                    """, (leagueID, 'All images should be related to the event'))

                    print("id_college:", id_college)    
                    college_obj = None
                    try:
                        college_obj = College.objects.get(id=id_college)
                    except College.DoesNotExist:
                        college_obj = None

                    # Get college name for storage
                    college_name = ""
                    if college_obj:
                        college_name = college_obj.college_name
                 
                    
                    
        
                    EventLocation.objects.create(
                        eventTitle=eventTitle.strip().title(),
                        eventID=leagueID,
                        description=description,
                        eventImage=imageName,
                        eventBanner=bannerName,
                        collegeName=college_name,
                        eventLocation=location,
                        locationMap=mapLink,
                        address=address,
                        status=1,
                        createdDate=currentDate,
                        startDate=startTime,
                        endDate=endTime,
                        facultyEmail=facultyEmail,
                        contactDetail=contactDetail,
                        POC=contactDetail,
                        addedBy=addedBy,
                        id_college=college_obj,
                        id_category=category_obj
                    )

                    imported += 1
            create_audit_log(
                admin_user=request.user if request.user.is_authenticated else None,
                action="EVENT_CREATE",
                details=f"Event created: {eventTitle} ({leagueID})",
                whichapp="apts"
            )

            return Response({
                "status": "success",
                "message": f"{leagueType} added successfully!",
                "eventID": eventID,
                "api_eventID": leagueID,
                "inviteCode": inviteCode
            }, status=status.HTTP_201_CREATED)

        except IntegrityError as ie:
            return Response({"status": "error", "message": "DB integrity error: " + str(ie)}, status=status.HTTP_400_BAD_REQUEST)
        
        except Exception as e:
            print("ERROR:", str(e))
            return Response({"status": "error", "message": str(e)}, status=status.HTTP_400_BAD_REQUEST)


# ============================================================
#  GET EVENT DETAILS
# ============================================================
class EventDetailAPIView(APIView):
    def get(self, request, pk):
        try:
            event = EventLocation.objects.get(pk=pk)
        except EventLocation.DoesNotExist:
            return Response({"status": "error", "message": "Event not found"}, status=404)

        serializer = EventLocationSerializer(event)
        return Response({"status": "success", "data": serializer.data})

# ============================================================
#  CURRENT EVENT DATATABLE (POST) - Events happening today or later
# ============================================================
class CurrentEventDataTableAPIView(APIView):
    authentication_classes = []
    permission_classes = [permissions.AllowAny]

    def post(self, request):
        page = int(request.data.get("page", 1))
        length = int(request.data.get("length", 10))
        search = request.data.get("search", "")
        id_college = request.data.get("id_college", "")
        is_active = request.data.get("is_active", None)

        queryset = Challenges150.objects.filter(
            category='event',
            masterleague__startswith='APTS',
            masterleague__endswith='MYEVENTS'
        ).order_by("-id")

        if id_college:
            try:
                college = College.objects.get(id=id_college)
                if college.challenge_id:
                    queryset = queryset.filter(masterleague=f"{college.challenge_id}MYEVENTS")
            except College.DoesNotExist:
                pass

        if search:
            queryset = queryset.filter(
                Q(ridename__icontains=search) | Q(about__icontains=search) | Q(event_category__icontains=search)
            )

        if is_active not in [None, ""]:
            queryset = queryset.filter(status=is_active)

        today = datetime.now().date()
        queryset = queryset.filter(starteddate__gte=today)

        total_records = queryset.count()
        start = (page - 1) * length
        paginated_qs = queryset[start:start + length]

        events_data = []
        for event in paginated_qs:
            first_location = EventLocation.objects.filter(eventID=event.challengeid, status=1).first()
            location_count = EventLocation.objects.filter(eventID=event.challengeid, status=1).count()
            college_name = ""
            college_id = None
            if event.masterleague:
                college_obj = College.objects.filter(challenge_id=event.masterleague.replace('MYEVENTS', '')).first()
                if college_obj:
                    college_name = college_obj.college_name
                    college_id = college_obj.id
            
            events_data.append({
                'id': event.id, 'challengeID': event.challengeid,
                'eventTitle': event.ridename or '', 'rideName': event.ridename or '',
                'event_category': event.event_category or '', 'categoryName': event.event_category or '',
                'rideLogo': event.ridelogo or '', 'rideBanner': event.ridebanner or '',
                'about': event.about or '',
                'startDate': str(event.starteddate) if event.starteddate else '',
                'endDate': str(event.enddate) if event.enddate else '',
                'status': event.status, 'collegeName': college_name or '', 'id_college': college_id,
                'locationCount': location_count,
                'eventLocation': first_location.eventLocation if first_location else '',
                'address': first_location.address if first_location else '',
                'locationMap': first_location.locationMap if first_location else '',
                'addedBy': first_location.addedBy if first_location else '',
                'createdDate': str(first_location.createdDate) if first_location and first_location.createdDate else ''
            })

        return Response({
            "status": "success", "page": page, "length": length,
            "total_records": total_records,
            "total_pages": math.ceil(total_records / length) if length else 1,
            "data": events_data
        })


# ============================================================
#  LIST ALL ACTIVE EVENTS - From challenges150 table
# ============================================================
class EventListAPIView(APIView):
    authentication_classes = []
    permission_classes = [permissions.AllowAny]
    
    def get(self, request):
        # Get all active APTS events from challenges150
        events = Challenges150.objects.filter(
            category='event',
            masterleague__startswith='APTS',
            masterleague__endswith='MYEVENTS',
            status=1
        ).order_by("-id")
        
        events_data = []
        for event in events:
            location_count = EventLocation.objects.filter(eventID=event.challengeid, status=1).count()
            
            college_name = ""
            if event.masterleague:
                college_challenge_id = event.masterleague.replace('MYEVENTS', '')
                college_obj = College.objects.filter(challenge_id=college_challenge_id).first()
                if college_obj:
                    college_name = college_obj.college_name
            
            events_data.append({
                'id': event.id,
                'challengeID': event.challengeid,
                'eventTitle': event.ridename,
                'rideName': event.ridename,
                'event_category': event.event_category,
                'rideLogo': event.ridelogo,
                'rideBanner': event.ridebanner,
                'about': event.about,
                'startedDate': str(event.starteddate) if event.starteddate else None,
                'endDate': str(event.enddate) if event.enddate else None,
                'status': event.status,
                'collegeName': college_name,
                'locationCount': location_count
            })
        
        return Response({"status": "success", "data": events_data})


# ============================================================
#  DELETE EVENT (SOFT DELETE)
# ============================================================
class EventDeleteAPIView(APIView):
    def delete(self, request, eventID):
        try:
            # Get all EventLocation objects for this eventID
            event_locations = EventLocation.objects.filter(eventID=eventID)
            if not event_locations.exists():
                return Response({"status": "error", "message": "Event not found"}, status=404)

            # Soft delete all EventLocation rows
            event_locations.update(status=0)

            # Soft delete related Challenges150 event(s)
            # Departments.objects.filter(eventID=eventID).update(status=0)
            Challenges150.objects.filter(challengeid=eventID).update(status=0)

        except Exception as e:
            print(f"Error deleting event: {e}")
            return Response({"status": "error", "message": "Something went wrong"}, status=500)

        return Response({"status": "success", "message": "Event removed successfully"})

# ============================================================
#  TOGGLE ACTIVE STATUS (ON/OFF)
# ============================================================
class EventToggleActiveAPIView(APIView):
    def get(self, request, pk):
        try:
            event = EventLocation.objects.get(pk=pk)
        except EventLocation.DoesNotExist:
            return Response({"status": "error", "message": "Event not found"}, status=404)

        EventLocation.status = 0 if EventLocation.status == 1 else 1
        EventLocation.save()

        return Response({
            "status": "success",
            "message": "Status updated",
            "current_status": EventLocation.status
        })

def parse_excel_datetime(val):
    if not val:
        return None
    if isinstance(val, datetime):
        return val
    try:
        # Adjust the format according to your Excel
        return datetime.strptime(str(val), "%d-%m-%Y %H:%M")
    except Exception:
        return None
# ============================================================
#  IMPORT EVENTS (EXCEL)
# ============================================================
class EventImportListAPIView(APIView):
    """
    Import events from Excel and process each row using EventCreateAPIView logic
    """
    authentication_classes = []  # Ignore all authentication
    permission_classes = [permissions.AllowAny]

    @transaction.atomic
    def post(self, request):
        addedBy = test_input(request.POST.get("addedBy"))
        college_ids = request.POST.getlist("id_college[]")
        
        if not college_ids:
            return Response({
                "status": "error",
                "message": "College ID is required"
            }, status=400)
        
        try:
            college_ids = [int(cid) for cid in college_ids if str(cid).isdigit()]
        except ValueError:
            return Response({
                "status": "error",
                "message": "Invalid college ID format"
            }, status=400)

        file = request.FILES.get("file")
        if not file:
            return Response({"status": "error", "message": "No file uploaded"}, status=400)

        try:
            df = pd.read_excel(file)
        except Exception as e:
            return Response({"status": "error", "message": "Invalid Excel format: " + str(e)}, status=400)

        imported = 0
        errors = []

        # Clean column names - strip whitespace and normalize
        df.columns = df.columns.str.strip()
        
        # Required columns in Excel (case-insensitive matching)
        required_columns = ["Event Name", "Event Info", "Event Category", "Start Date", "End Date", "Volunteering Location", "Address", "Map", "Contact Email", "Contact No"]
        
        # Create a mapping of lowercase column names to actual column names
        actual_columns_lower = {col.lower(): col for col in df.columns}
        
        # Check for column mismatch (case-insensitive)
        missing_cols = []
        column_mapping = {}
        for req_col in required_columns:
            req_col_lower = req_col.lower()
            if req_col_lower in actual_columns_lower:
                column_mapping[req_col] = actual_columns_lower[req_col_lower]
            else:
                missing_cols.append(req_col)
        
        if missing_cols:
            return Response({
                "status": "error",
                "message": f"Column mismatch. Missing columns: {', '.join(missing_cols)}. Found columns: {', '.join(df.columns.tolist())}"
            }, status=400)
        # Process each row
        for index, row in df.iterrows():
            try:             
                # Use column mapping to get values (handles case differences)
                eventTitle = test_input(row.get(column_mapping.get("Event Name", "Event Name"))).strip().title()              
                description = test_input(row.get(column_mapping.get("Event Info", "Event Info")))
                category = test_input(row.get(column_mapping.get("Event Category", "Event Category")))
                startTime = test_input(row.get(column_mapping.get("Start Date", "Start Date"), ''))
                endTime = test_input(row.get(column_mapping.get("End Date", "End Date"), ''))
                location = test_input(row.get(column_mapping.get("Volunteering Location", "Volunteering Location")))
                address = test_input(row.get(column_mapping.get("Address", "Address")))
                mapLink = format_url(test_input(row.get(column_mapping.get("Map", "Map"))))
                slots = test_input(row.get("membersCount") or 0)
                resultCard = row.get("resultCard", 0)
                regLink = row.get("regLink", "")
                activityMode = row.get("activityMode", "")
                leagueShortName = row.get("leagueShortName", "")
                option2 = row.get("function", "")
                option3 = row.get("serviceline", "")
                sportType = row.get("sportType", "")
                eventVisibility = test_input(row.get("eventVisibility") or "private")
                facultyEmail = test_input(row.get(column_mapping.get("Contact Email", "Contact Email")) or "---")
                contactDetail = test_input(row.get(column_mapping.get("Contact No", "Contact No")) or "0000000000")
                leagueType = 'My Events'  # Events go under "My Events" tile (MYEVENTS)
                timed = timezone.now().strftime("%y%m%d%H%M%S")
                currentDate = timezone.now()
              # -------------------------
                # EVENT TILE IMAGE
                # -------------------------
                event_image_file = request.FILES.get("eventImage")
                imageName = ''
                if event_image_file:
                    eventImage = upload_file(event_image_file, "eventImage")
                else:
                    eventImage = generate_tile_image(eventTitle)
                imageName = eventImage
                # -------------------------
                # EVENT BANNER
                # -------------------------
                event_banner_file = request.FILES.get("eventBanner")
            
                if event_banner_file:
                    eventBanner = upload_file(event_banner_file, "eventBanner")
                else:
                    eventBanner = generate_banner_image(eventTitle)
                bannerName = eventBanner   
                infoImage = eventBanner 
                riderID=addedBy
                
                for id_college in college_ids:
                    inviteCode = random.randint(1, 999999)
                    leagueID = f"CLCYOE{riderID}{timed}{id_college}"
                    print(id_college)
                    college_row = fetch_single_row("SELECT id,challenge_id FROM apts_colleges WHERE id = %s LIMIT 1", (id_college,))
                    print(college_row)
                    if  college_row:   
                        eventID = college_row.get('challenge_id')
                        id_college = college_row.get('id')
                        
                        campus_query = """
                            SELECT challengeID FROM challenges150
                            WHERE masterLeague = %s AND rideName = %s AND status = 1
                            ORDER BY id ASC LIMIT 1
                        """
                        campus_row = fetch_single_row(campus_query, (eventID, leagueType))
                        if not campus_row:
                            return Response({
                                "status": "error",
                                "message": "Invalid campusAdminID or league type."
                            }, status=status.HTTP_400_BAD_REQUEST)
                        eventTileId = campus_row.get('challengeID')
                        
                        
                        # Construct masterLeague as {college_challenge_id}MYEVENTS
                        masterLeague = f"{eventID}MYEVENTS"
            
                        # -------------------------------
                        # 4. Insert into leagueConfiguration (raw SQL since model not provided)
                        # -------------------------------
                        # Get category name for storage
                        id_category = None
                        category_name = category   
                        print(category_name)  
                        
                        if category:
                            category_obj = EventCategory.objects.filter(
                                category_name__iexact=category.strip().title()
                            ).first()

                            if not category_obj:
                                category_obj = EventCategory.objects.create(
                                    category_name=category.strip().title(),
                                    event_type="Event" 
                                )

                            id_category = category_obj.id

                        startTime = parse_excel_datetime(startTime) or timezone.now()
                        endTime = parse_excel_datetime(endTime) or startTime + timedelta(hours=1)             
                        print(startTime)
                        print(endTime)
                        currentDate = timezone.now() 
                        lc_query = """
                            INSERT INTO leagueConfiguration
                            (leagueID, leagueName, activityMode, createdBy, createdOn, status, invitationCode, leagueShortName, option1, option2, option3, startDate, endDate, organizerEmails, description, location, mapLink, event_category)
                            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                        """
                        
                        
                        option1 = location
                        lc_params = (
                                leagueID, eventTitle, activityMode, riderID, currentDate, 1, inviteCode,
                                leagueShortName, option1, option2, option3, startTime, endTime,
                                facultyEmail, description, location, mapLink, category_name.strip().title()
                            )
                        execute_sql(lc_query, lc_params)
                        print("hiii")
                        # -------------------       ------------
                        # 5. Get next tileOrder and insert into challenges150
                        # -------------------------------
                        res = fetch_single_row("SELECT MAX(tileOrder)+1 as tileOrder FROM challenges150", ())
                        tileOrder = res.get('tileOrder') if res and res.get('tileOrder') else 1
                        print("ssss")    
                        # challenges150 insert (fields as per your DB; adjust as necessary)
                        c150_query = """
                        INSERT INTO challenges150
                            (challengeID, rideName, category, categorytype, activityCategory, sportType, tabsOrder, tileOrder, date, startedDate, endDate, assignChalleges, status, rideLogo, rideBanner, eventType, eventTypes, donationCard, milestoneCard, teamSize, webURL, masterLeague, rewards, whichapp, subTile, searchable, event_category,about)
                            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                        """
                        
                        whichapp = row.get("whichapp", "campuslife")
                        c150_params = (
                            leagueID, eventTitle, "event", "leagues", "multiple", sportType, activityMode, tileOrder,
                            currentDate, startTime, endTime, 1, 1,
                            eventImage or '', eventBanner or '', eventVisibility, "private", 0, 0,
                            slots, regLink, masterLeague, resultCard, whichapp, 1, 0, category_name.strip().title(), description
                        )
                        execute_sql(c150_query, c150_params)
                        print("ssss")
                        # -------------------------------
                        # 6. Insert department rows for the event (BULK IMPORT)
                        # Format: departmentID = {PREFIX}{riderID}YOE{riderID[:3]}
                        # -------------------------------
                        
                        # Set webUrl for Event Info and Feedback
                        webUrl_eventinfo = f"{settings.BASE_URL}api/events/event-info/"
                        webUrl_feedback = ''
                        
                        # Get feedback webUrl from assigntilewebview if configured
                        features_row = AdditionalFeatures.objects.filter(display_type__iexact='Event').first()
                        if features_row:
                            cate_ids = features_row.id_apptilecate or []
                            for cate_id in cate_ids:
                                assigntile_row = fetch_single_row("SELECT * FROM apts_assigntilewebview WHERE id_apptilecate = %s LIMIT 1", (cate_id,))
                                if assigntile_row:
                                    cat_obj = AppTileCategory.objects.filter(id_apptilecate=cate_id).first()
                                    if cat_obj:
                                        cat_name = cat_obj.category_name.strip().title()
                                        if cat_name in ['feedback']:
                                            webUrl_feedback = assigntile_row.get('webUrl', '')
                        
                        # DepartmentID suffix format: YOE + first 3 chars of riderID
                        dept_suffix = f"YOE{riderID[:3]}"
                        
                        # MULTIPOST departmentID (used as parent for PHOTOSUBMIT and VIEWPOST)
                        departmentID_multipost = f"MULTIPOST{leagueID}"
                        
                        # 1. Event Info (status=1, listOrder=1)
                        departmentID_eventinfo = f"LINFO{riderID}{dept_suffix}"
                        execute_sql("""
                            INSERT INTO departments (eventID, departmentID, status, name, category, gameTypeCategory, activity, activityBased, webUrl, imageUrl, stateDate, endDate, listOrder, newImageUrl, title, visibilityType, dateFilter)
                            VALUES (%s, %s, 1, 'Event info', 'webview', '', 'info', '', %s, 'https://cykul.in/dashboard/leagueAutomation/departments/Event Info (1).jpg', '0000-00-00 00:00:00', '0000-00-00 00:00:00', 1, 'No file uploaded or upload error.', '', 0, 1)
                        """, (leagueID, departmentID_eventinfo, webUrl_eventinfo))
                        
                        # 2. Checkin (status=0, listOrder=3)
                        departmentID_checkin = f"CHEKIN{riderID}{dept_suffix}"
                        execute_sql("""
                            INSERT INTO departments (eventID, departmentID, status, name, category, gameTypeCategory, activity, activityBased, webUrl, imageUrl, stateDate, endDate, listOrder, newImageUrl, title, visibilityType, dateFilter)
                            VALUES (%s, %s, 0, 'Checkin', 'scanqrcode', '', 'checkin', '', '', 'https://cykul.in/dashboard/leagueAutomation/departments/checkin.png', '0000-00-00 00:00:00', '0000-00-00 00:00:00', 3, '', '', 0, 1)
                        """, (leagueID, departmentID_checkin))
                        
                        # Add adminScanActivities for Checkin
                        qrcode_checkin = random.randint(1000111, 9999999)
                        execute_sql("""
                            INSERT INTO adminScanActivities (qrCode, country, status, eventID, departmentID, departmentName, checkin, category, alertMessage, image, itemCategory, stallName, itemCount, successMessage, failureMessage, enableDate, created_date, activity)
                            VALUES (%s, 'India', 1, %s, %s, 'Checkin', 1, 'qrcode', 'Click OK to do the Venue check-in', 'https://cykul.in/dashboard/leagueAutomation/departments/checkin.png', 'image', 'Check IN', 1, 'Venue Check-in successful', 'Looks like you have already done the venue check-in', '0000-00-00 00:00:00', %s, 'checkin')
                        """, (qrcode_checkin, leagueID, departmentID_checkin, currentDate))
                        
                        # 3. Checkout (status=0, listOrder=3)
                        departmentID_checkout = f"CHEKOUT{riderID}{dept_suffix}"
                        execute_sql("""
                            INSERT INTO departments (eventID, departmentID, status, name, category, gameTypeCategory, activity, activityBased, webUrl, imageUrl, stateDate, endDate, listOrder, newImageUrl, title, visibilityType, dateFilter)
                            VALUES (%s, %s, 0, 'Checkout', 'scanqrcode', '', 'checkout', '', '', 'https://cykul.in/dashboard/leagueAutomation/departments/checkout.png', '0000-00-00 00:00:00', '0000-00-00 00:00:00', 3, '', '', 0, 1)
                        """, (leagueID, departmentID_checkout))
                        
                        # Add adminScanActivities for Checkout
                        qrcode_checkout = random.randint(1000111, 9999999)
                        execute_sql("""
                            INSERT INTO adminScanActivities (qrCode, country, status, eventID, departmentID, departmentName, checkin, category, alertMessage, image, itemCategory, stallName, itemCount, successMessage, failureMessage, enableDate, created_date, activity)
                            VALUES (%s, 'India', 1, %s, %s, 'Checkout', 1, 'qrcode', 'Click OK to do the Venue check-out', 'https://cykul.in/dashboard/leagueAutomation/departments/checkout.png', 'image', 'Check OUT', 1, 'Venue Check-out successful', 'Looks like you have already done the venue check-out', '0000-00-00 00:00:00', %s, 'checkout')
                        """, (qrcode_checkout, leagueID, departmentID_checkout, currentDate))
                        
                        # 4. Photos & Videos - PARENT (status=1, listOrder=5)
                        execute_sql("""
                            INSERT INTO departments (eventID, departmentID, status, name, category, gameTypeCategory, activity, activityBased, webUrl, imageUrl, stateDate, endDate, listOrder, newImageUrl, title, visibilityType, dateFilter)
                            VALUES (%s, %s, 1, 'Photos & Videos', 'sublevel', '', '', '', '', 'https://cykul.in/dashboard/leagueAutomation/departments/Photos & Videos.jpg', '0000-00-00 00:00:00', '0000-00-00 00:00:00', 5, '', '', 0, 1)
                        """, (leagueID, departmentID_multipost))
                        
                        # 5. Invite (status=1, listOrder=6)
                        departmentID_invite = f"INVITE{riderID}{dept_suffix}"
                        execute_sql("""
                            INSERT INTO departments (eventID, departmentID, status, name, category, gameTypeCategory, activity, activityBased, webUrl, imageUrl, stateDate, endDate, listOrder, newImageUrl, title, visibilityType, dateFilter)
                            VALUES (%s, %s, 1, 'Invite', 'inviteSocial', '', 'Walk,Run,Cycle', '', '', 'https://zdotapps.com/CampusLife/campuses/clubs_groups/images/departments/InviteCL.jpg', '0000-00-00 00:00:00', '0000-00-00 00:00:00', 6, '', '', 0, 1)
                        """, (leagueID, departmentID_invite))
                        
                        # 6. Quick Help (status=0, listOrder=7)
                        departmentID_qhelp = f"QHELP{riderID}{dept_suffix}"
                        execute_sql("""
                            INSERT INTO departments (eventID, departmentID, status, name, category, gameTypeCategory, activity, activityBased, webUrl, imageUrl, stateDate, endDate, listOrder, newImageUrl, title, visibilityType, dateFilter)
                            VALUES (%s, %s, 0, 'Quick Help', 'quickhelp', '', '', '', '', 'https://zdotapps.com/CampusLife/campuses/clubs_groups/images/departments/QuickHelpCL.jpg', '0000-00-00 00:00:00', '0000-00-00 00:00:00', 7, '', '', 0, 1)
                        """, (leagueID, departmentID_qhelp))
                        
                        # 7. Feedback (status=1, listOrder=7)
                        # departmentID_feedback = f"Feedba{timed}"
                        # execute_sql("""
                        #     INSERT INTO departments (eventID, departmentID, status, name, category, gameTypeCategory, activity, activityBased, webUrl, imageUrl, stateDate, endDate, listOrder, newImageUrl, title, visibilityType, dateFilter)
                        #     VALUES (%s, %s, 1, 'Feedback', 'webview', '', '', '', %s, 'https://cykul.in/dashboard/leagueAutomation/departments/tile_6901f2fb855a6_feedback.jpg', %s, %s, 7, 'https://cykul.in/app/lifeCykul/images/GoSocial/Share-on-Social-Media-Creative[Generic](1080x1080)-V2b.jpg', '', 0, 1)
                        # """, (leagueID, departmentID_feedback, webUrl_feedback, startTime or '0000-00-00 00:00:00', endTime or '0000-00-00 00:00:00'))
                        
                        # 8. Admin Services (status=1, listOrder=8, visibilityType=1)
                        departmentID_admin = f"ADMIN{leagueID}"
                        execute_sql("""
                            INSERT INTO departments (eventID, departmentID, status, name, category, gameTypeCategory, activity, activityBased, webUrl, imageUrl, stateDate, endDate, listOrder, newImageUrl, title, visibilityType, dateFilter)
                            VALUES (%s, %s, 1, 'Admin Services', 'sublevel', '', 'admin', '', '', 'https://cykul.in/dashboard/leagueAutomation/departments/Admin Services.jpg', '0000-00-00 00:00:00', '0000-00-00 00:00:00', 8, '', '', 1, 1)
                        """, (leagueID, departmentID_admin))
                        
                        # 9. Upload Post - CHILD of MULTIPOST (status=1, listOrder=4)
                        departmentID_photosubmit = f"PHOTOSUBMIT{riderID}{dept_suffix}"
                        execute_sql("""
                            INSERT INTO departments (eventID, departmentID, status, name, category, gameTypeCategory, activity, activityBased, webUrl, imageUrl, stateDate, endDate, listOrder, newImageUrl, title, visibilityType, dateFilter)
                            VALUES (%s, %s, 1, 'Upload Post', 'post', '', '', '', '', 'https://cykul.in/dashboard/leagueAutomation/departments/Upload.jpg', '0000-00-00 00:00:00', '0000-00-00 00:00:00', 4, '', '', 0, 1)
                        """, (departmentID_multipost, departmentID_photosubmit))
                        
                        # 10. View Posts - CHILD of MULTIPOST (status=1, listOrder=4)
                        departmentID_viewpost = f"VIEWPOST{riderID}{dept_suffix}"
                        execute_sql("""
                            INSERT INTO departments (eventID, departmentID, status, name, category, gameTypeCategory, activity, activityBased, webUrl, imageUrl, stateDate, endDate, listOrder, newImageUrl, title, visibilityType, dateFilter)
                            VALUES (%s, %s, 1, 'View Posts', 'searchposts', '', '', '', '', 'https://cykul.in/dashboard/leagueAutomation/departments/View Or Like.jpg', '0000-00-00 00:00:00', '0000-00-00 00:00:00', 4, '', '', 0, 1)
                        """, (departmentID_multipost, departmentID_viewpost))
                        
                        # Insert socialMediaContent
                        inviteText = f"Hi, happy to invite you to the {eventTitle}. Invitation Code: {inviteCode}."
                        inviteImage = "https://cykul.in/app/lifeCykul/webservice/webview/legato/meetups/images/meetupV3.jpg"
                        execute_sql("""
                            INSERT INTO socialMediaContent
                            (challengeID, departmentID, tile, sms, wImage, wtext, lImage, ltext, fImage, ftext, iImage, itext, tImage, ttext, status, createdDate)
                            VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,1,%s)
                        """, (leagueID, '', 'invite', inviteText, inviteImage, inviteText, inviteImage, inviteText, inviteImage, inviteText, inviteImage, inviteText, inviteImage, inviteText, currentDate))

                        # quickhelpQuestions
                        qhQuestions = "Unable to create club,Unable invite associates,Unable to join club,Others"
                        execute_sql("INSERT INTO quickhelpQuestions (challengeID, questions, status) VALUES (%s,%s,1)", (leagueID, qhQuestions))

                        # imageFeedSettings
                        execute_sql("""
                            INSERT INTO imageFeedSettings
                            (eventID, enableUploaButton, uploadCount, dailyLimit, enabelJury, enableVote, enableTitle, userVotingLimit, enableHighResUpload, alertMessage, status)
                            VALUES (%s,1,20,20,0,0,1,0,0,%s,1)
                        """, (leagueID, 'All images should be related to the meetup'))

                        # videoFeedSettings
                        execute_sql("""
                            INSERT INTO videoFeedSettings
                            (eventID, enableUploaButton, uploadCount, durationAllowed, enabelJury, enableVote, enableTitle, userVotingLimit, enableHighResUpload, alertMessage, status)
                            VALUES (%s,1,5,60,0,0,1,0,0,%s,1)
                        """, (leagueID, 'All images should be related to the event'))

                        
                        print("hiii")      
                        college_obj = None
                        try:
                            college_obj = College.objects.get(id=id_college)
                        except College.DoesNotExist:
                            college_obj = None
                
                        try:
                            category_obj = EventCategory.objects.get(id=id_category)
                        except College.DoesNotExist:
                            category_obj = None
                        
                        
                        
                        EventLocation.objects.create(
                            eventTitle=eventTitle.strip().title(),
                            description=description,
                            eventImage='',
                            eventBanner='',
                            eventID=leagueID,
                            eventLocation=location,   # ✅ single location per row
                            locationMap=mapLink,
                            address=address,
                            startDate=startTime,
                            endDate=endTime,
                            facultyEmail=facultyEmail,
                            contactDetail=contactDetail,
                            POC=contactDetail,
                            createdDate=currentDate,
                            status=1,
                            addedBy=addedBy,
                            id_college=college_obj,
                            id_category=category_obj
                        )

                        imported += 1

            except Exception as e:
                errors.append(f"Row {index + 2}: {str(e)}")  # +2 for Excel row number

        return Response({
            "status": "success" if imported > 0 else "error",
            "imported": imported,
            "errors": errors,
            "message": f"{imported} events imported successfully"
        }, status=status.HTTP_200_OK if imported > 0 else status.HTTP_400_BAD_REQUEST)

# ============================================================
#  Event Location List APIs
# ============================================================

class EventLocationListAPIView(APIView):
    """
    Get list of events from challenges150 table for a college.
    Events are stored in challenges150 with category='event' and masterleague ending with 'MYEVENTS'
    """
    authentication_classes = []
    permission_classes = [permissions.AllowAny]
    
    def post(self, request):
        id_college = request.data.get("id_college", "")
        
        # If no college specified, get all APTS events (for super admin)
        if not id_college:
            # Get all events where masterleague contains 'APTS' and ends with 'MYEVENTS'
            events = Challenges150.objects.filter(
                category='event',
                masterleague__startswith='APTS',
                masterleague__endswith='MYEVENTS',
                status=1
            ).order_by('-id')
        else:
            # Get college's challenge_id
            try:
                college = College.objects.get(id=id_college)
            except College.DoesNotExist:
                return Response({"status": "error", "message": "College not found"}, status=404)
            
            if not college.challenge_id:
                return Response({"status": "error", "message": "College has no challenge_id"}, status=400)
            
            # Get events where masterleague = {college_challenge_id}MYEVENTS
            master_league_id = f"{college.challenge_id}MYEVENTS"
            events = Challenges150.objects.filter(
                category='event',
                masterleague=master_league_id,
                status=1
            ).order_by('-id')
        
        # Build response data
        events_data = []
        for event in events:
            # Get location count for this event
            location_count = EventLocation.objects.filter(eventID=event.challengeid, status=1).count()
            
            events_data.append({
                'id': event.id,
                'challengeID': event.challengeid,
                'rideName': event.ridename,
                'category': event.category,
                'event_category': event.event_category,
                'rideLogo': event.ridelogo,
                'rideBanner': event.ridebanner,
                'about': event.about,
                'startedDate': str(event.starteddate) if event.starteddate else None,
                'endDate': str(event.enddate) if event.enddate else None,
                'status': event.status,
                'finished': event.finished,
                'masterLeague': event.masterleague,
                'locationCount': location_count
            })
        
        return Response({'status': 'success', 'data': events_data})

class EventLocationDataTableAPIView(APIView):
    """
    DataTable API for events from challenges150 table.
    Shows events with pagination, search, and filtering.
    """
    authentication_classes = []
    permission_classes = [permissions.AllowAny]

    def post(self, request):
        page = int(request.data.get("page", 1))
        length = int(request.data.get("length", 10))
        search = request.data.get("search", "")
        id_college = request.data.get("id_college", "")
        is_active = request.data.get("is_active", None)
        from_date = request.data.get("from_date", "")
        to_date = request.data.get("to_date", "")

        # Base query: Get events from challenges150 where category='event' and APTS related
        queryset = Challenges150.objects.filter(
            category='event',
            masterleague__startswith='APTS',
            masterleague__endswith='MYEVENTS'
        ).order_by("-id")

        # 🏫 College filter - filter by specific college's masterleague
        if id_college:
            try:
                college = College.objects.get(id=id_college)
                if college.challenge_id:
                    master_league_id = f"{college.challenge_id}MYEVENTS"
                    queryset = queryset.filter(masterleague=master_league_id)
            except College.DoesNotExist:
                pass

        # 🔍 Search
        if search:
            queryset = queryset.filter(
                Q(ridename__icontains=search) |
                Q(about__icontains=search) |
                Q(event_category__icontains=search) |
                Q(challengeid__icontains=search)
            )

        # 🔄 Active/Inactive filter
        if is_active not in [None, ""]:
            queryset = queryset.filter(status=is_active)

        # 📅 Date range filters
        if from_date:
            queryset = queryset.filter(starteddate__gte=from_date)

        if to_date:
            queryset = queryset.filter(enddate__lte=to_date)

        # Total before pagination
        total_records = queryset.count()

        # Pagination logic
        start = (page - 1) * length
        paginated_qs = queryset[start:start + length]

        # Build response data
        events_data = []
        for event in paginated_qs:
            # Get location count for this event
            location_count = EventLocation.objects.filter(eventID=event.challengeid, status=1).count()
            
            # Extract college name from masterleague (e.g., APTSCLG02327748MYEVENTS -> find college)
            college_name = ""
            college_id = None
            if event.masterleague:
                # masterleague format: {college_challenge_id}MYEVENTS
                college_challenge_id = event.masterleague.replace('MYEVENTS', '')
                college_obj = College.objects.filter(challenge_id=college_challenge_id).first()
                if college_obj:
                    college_name = college_obj.college_name
                    college_id = college_obj.id
            
            events_data.append({
                'id': event.id,
                'challengeID': event.challengeid,
                'eventTitle': event.ridename,
                'rideName': event.ridename,
                'category': event.category,
                'event_category': event.event_category,
                'rideLogo': event.ridelogo,
                'rideBanner': event.ridebanner,
                'about': event.about,
                'description': event.about,
                'startedDate': str(event.starteddate) if event.starteddate else None,
                'endDate': str(event.enddate) if event.enddate else None,
                'status': event.status,
                'finished': event.finished,
                'masterLeague': event.masterleague,
                'locationCount': location_count,
                'collegeName': college_name,
                'id_college': college_id
            })

        return Response({
            "status": "success",
            "page": page,
            "length": length,
            "total_records": total_records,
            "total_pages": math.ceil(total_records / length) if length else 1,
            "data": events_data
        })



class EventLocationCreateAPIView(APIView):
    """Add a new location to an event"""
    authentication_classes = []
    permission_classes = [permissions.AllowAny]
    
    def post(self, request):
        event_id = request.data.get("eventID")
        event_location = request.data.get("eventLocation")
        location_map = format_url(request.data.get("locationMap", ""))
        address = request.data.get("address", "")
        category = request.data.get("category", "")
        poc = request.data.get("POC", "")
        added_by = request.data.get("addedBy", "")
        id_college = request.data.get("id_college", "")
        start_date = request.data.get("startDate")
        end_date = request.data.get("endDate")
        
        if not event_id or not event_location:
            return Response({"status": "error", "message": "Event ID and Location are required"}, status=400)
        
        # Get college name
        college_name = ""
        if id_college:
            try:
                college = College.objects.get(id=id_college)
                college_name = college.college_name
            except College.DoesNotExist:
                pass
        start_date = request.data.get("startDate")
        end_date = request.data.get("endDate")
        start_date_str = start_date
        end_date_str = end_date

        start_dt = None
        end_dt = None

        if start_date:
            start_dt = datetime.strptime(start_date, "%Y-%m-%d %H:%M:%S")

        if end_date:
            end_dt = datetime.strptime(end_date, "%Y-%m-%d %H:%M:%S")

        # Optional validation
        if start_dt and end_dt and end_dt <= start_dt:
            return Response(
                {"status": "error", "message": "End date must be greater than start date"},
                status=400
            )

        # if dt_end <= dt_start:
        #     return Response(
        #         {"status": "error", "message": "End date must be greater than start date"},
        #         status=400
        #     )
       
        latitude = None
        longitude = None

        full_address = address

        if event_location:
            full_address = f"{event_location}, {address}"

        # ✅ get coordinates
        latitude, longitude = get_lat_lng_from_address(full_address)  
      
        id_category = None

        getEvent = EventLocation.objects.filter(eventID=event_id, status=1).order_by("id").first()

        if getEvent:
            id_category = getEvent.id_category


        location = EventLocation.objects.create(
            eventID=event_id,
            collegeName=college_name,
            eventLocation=event_location,
            locationMap=location_map,
            address=address,
            category=category,
            POC=poc,
            addedBy=added_by,
            id_category=id_category,
            status=1,
            createdDate=timezone.now(),
            startDate=start_dt,   # ✅ correct
            endDate=end_dt,       # ✅ correct
            latitude=latitude,
            longitude=longitude
        )
        
        
        return Response({
            "status": "success",
            "message": "Location added successfully",
            "id": location.id
        }, status=201)



class EventLocationUpdateAPIView(APIView):
    """Update an event location"""
    authentication_classes = []
    permission_classes = [permissions.AllowAny]

    def put(self, request, pk):
        try:
            location = EventLocation.objects.get(pk=pk)
        except EventLocation.DoesNotExist:
            return Response({"status": "error", "message": "Location not found"}, status=404)

        location.eventLocation = request.data.get("eventLocation", location.eventLocation)
        new_map = request.data.get("locationMap")
        if new_map:
            location.locationMap = format_url(new_map)
        location.address = request.data.get("address", location.address)
        location.POC = request.data.get("POC", location.POC)

        # Parse dates
        start_date = request.data.get("startDate")
        end_date = request.data.get("endDate")
        start_date_str = start_date
        end_date_str = end_date

        if start_date:
            dt_start = datetime.strptime(start_date, "%Y-%m-%d %H:%M:%S")
            print(dt_start)
            location.startDate = dt_start

        if end_date:
            dt_end = datetime.strptime(end_date, "%Y-%m-%d %H:%M:%S")
            print(dt_end)
            location.endDate = dt_end

        # if dt_end <= dt_start:
        #     return Response(
        #         {"status": "error", "message": "End date must be greater than start date"},
        #         status=400
        #     )


        id_category = None

        getEvent = EventLocation.objects.filter(eventID=location.eventID, status=1).order_by("id").first()

        if getEvent:
            id_category = getEvent.id_category


        # ✅ get coordinates
        latitude, longitude = get_lat_lng_from_address(request.data.get("address", location.address))  
        location.id_category = id_category
        # location.latitude = latitude
        # location.longitude = longitude
        # print(latitude, longitude)
        location.save()

        # Update related Challenges150 records
        challengeevents = Challenges150.objects.filter(
            category='event',
            masterleague__startswith=location.eventID
        )

        if challengeevents.exists():
            challengeevents.update(starteddate=start_date_str, enddate=end_date_str)

        return Response({"status": "success", "message": "Location updated successfully"})

class EventLocationsByEventAPIView(APIView):
    authentication_classes = []
    permission_classes = [permissions.AllowAny]

    def post(self, request):
        event_id = request.data.get("event_id")

        if not event_id:
            return Response({"status": "error", "message": "event_id is required"}, status=400)

        try:
            locations = EventLocation.objects.filter(
                eventID=event_id,
                status=1
            ).order_by('id')

            data = []

            for loc in locations:

                # ✅ COUNT volunteers (JOIN condition)
                total_volunteer = CheckinCheckoutTimestamp.objects.filter(
                    eventID=loc.eventID,
                    status=1,
                    sevakendraID= loc.id,
                    activityID__in=Activity.objects.filter(
                        eventID=loc.eventID,
                        status=1
                    ).values_list('id', flat=True)
                ).values('riderID').distinct().count()

                data.append({
                    "id": loc.id,
                    "eventID": loc.eventID,
                    "eventTitle": loc.eventTitle or "",
                    "eventLocation": loc.eventLocation or "",
                    "address": loc.address or "",
                    "locationMap": loc.locationMap or "",
                    "total_volunteer": total_volunteer,
                    "POC": loc.POC or "",
                    "startDate": str(loc.startDate) if loc.startDate else None,
                    "endDate": str(loc.endDate) if loc.endDate else None,
                })

            return Response({
                "status": "success",
                "data": data,
                "total": len(data)
            })

        except Exception as e:
            return Response({"status": "error", "message": str(e)}, status=500)

class EventLocationDeleteAPIView(APIView):
    """Soft delete an event location"""
    authentication_classes = []
    permission_classes = [permissions.AllowAny]
    
    def delete(self, request, pk):
        try:
            location = EventLocation.objects.get(pk=pk)
            location.status = 0
            location.save()

            # Soft-delete related Challenges150 entries
            Challenges150.objects.filter(masterleague__startswith=location.eventID).update(status=0)

            # Soft-delete related departments
            execute_sql(
                "UPDATE departments SET status=0 WHERE eventID=%s",
                (location.eventID,)
            )

            # Soft-delete social media content
            execute_sql(
                "UPDATE socialMediaContent SET status=0 WHERE challengeID=%s",
                (location.eventID,)
            )

            # Soft-delete adminScanActivities
            execute_sql(
                "UPDATE adminScanActivities SET status=0 WHERE eventID=%s",
                (location.eventID,)
            )

            # Soft-delete imageFeedSettings
            execute_sql(
                "UPDATE imageFeedSettings SET status=0 WHERE eventID=%s",
                (location.eventID,)
            )

            # Soft-delete videoFeedSettings
            execute_sql(
                "UPDATE videoFeedSettings SET status=0 WHERE eventID=%s",
                (location.eventID,)
            )

            return Response({"status": "success", "message": "Location and related records deleted successfully"})

        except EventLocation.DoesNotExist:
            return Response({"status": "error", "message": "Location not found"}, status=404)





class EventImageTilesUpdateAPIView(APIView):
    """Soft delete an event location"""
    authentication_classes = []
    permission_classes = [permissions.AllowAny]
    
    def delete(self, request, pk):
        try:
            location = EventLocation.objects.get(pk=pk)
            location.status = 0
            location.save()

            # Soft-delete related Challenges150 entries
            Challenges150.objects.filter(masterleague__startswith=location.eventID).update(status=0)

            # Soft-delete related departments
            execute_sql(
                "UPDATE departments SET status=0 WHERE eventID=%s",
                (location.eventID,)
            )

            # Soft-delete social media content
            execute_sql(
                "UPDATE socialMediaContent SET status=0 WHERE challengeID=%s",
                (location.eventID,)
            )

            # Soft-delete adminScanActivities
            execute_sql(
                "UPDATE adminScanActivities SET status=0 WHERE eventID=%s",
                (location.eventID,)
            )

            # Soft-delete imageFeedSettings
            execute_sql(
                "UPDATE imageFeedSettings SET status=0 WHERE eventID=%s",
                (location.eventID,)
            )

            # Soft-delete videoFeedSettings
            execute_sql(
                "UPDATE videoFeedSettings SET status=0 WHERE eventID=%s",
                (location.eventID,)
            )

            return Response({"status": "success", "message": "Location and related records deleted successfully"})

        except EventLocation.DoesNotExist:
            return Response({"status": "error", "message": "Location not found"}, status=404)

from django.db import connection
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import permissions

class EventVolunteeringListAPIView(APIView):
    authentication_classes = []
    permission_classes = [permissions.AllowAny]

    def post(self, request):

        def parse_int(value):
            try:
                return int(value)
            except (TypeError, ValueError):
                return None

        page = parse_int(request.data.get("page")) or 1
        length = parse_int(request.data.get("length")) or 10

        search = request.data.get("search", "")
        id_college = parse_int(request.data.get("id_college"))
        id_department = parse_int(request.data.get("id_department"))
        checkin_date = request.data.get("checkin_date")
        checkout_date = request.data.get("checkout_date")
        riderID = parse_int(request.data.get("riderID"))
        eventID = request.data.get("eventID") or None
        sevakendraID = request.data.get("sevakendraID") or None
        offset = (page - 1) * length

        # -------------------------------
        # WHERE CONDITIONS
        # -------------------------------
        where_clauses = ["c.status = 1"]
        params = []

        if id_college:
            where_clauses.append("el.id_college = %s")
            params.append(id_college)

        if riderID:
            where_clauses.append("r.rider_id = %s")
            params.append(riderID)

        if sevakendraID:
            where_clauses.append("c.sevakendraID = %s")
            params.append(sevakendraID)

        if eventID:
            where_clauses.append("el.eventID = %s")
            params.append(eventID)

        if search:
            where_clauses.append("""
                (r.firstName LIKE %s 
                OR r.lastName LIKE %s 
                OR r.mobileNumber LIKE %s)
            """)
            params.extend([f"%{search}%", f"%{search}%", f"%{search}%"])

        # ✅ Optimized date filters (NO DATE())
        if checkin_date:
            where_clauses.append("c.checkinTime >= %s")
            params.append(f"{checkin_date} 00:00:00")

        if checkout_date:
            where_clauses.append("c.checkoutTime <= %s")
            params.append(f"{checkout_date} 23:59:59")

        # ✅ Department filter (safe)
        if id_department:
            where_clauses.append("""
                EXISTS (
                    SELECT 1 
                    FROM apts_students aps
                    WHERE aps.rider_id = r.rider_id
                    AND aps.id_department = %s
                )
            """)
            params.append(id_department)

        where_sql = " AND ".join(where_clauses)

        # COUNT — unique riders
        count_query = f"""
            SELECT COUNT(DISTINCT c.riderID)
            FROM checkinCheckoutTimestamps c
            left JOIN apts_event_locations el ON el.eventID = c.eventID
           
            left JOIN apts_event_category ec ON ec.id = el.id_category
            left JOIN registrations r ON r.rider_id = c.riderID
            WHERE {where_sql}
        """

        # MAIN QUERY — one row per riderID (latest checkin)
        query = f"""
            SELECT
                r.firstName,
                r.lastName,
                r.mobileNumber,
                c.id,
                c.eventID,
                el.eventLocation   AS location_name,
                c.sevakendraID AS location_id,
                c.checkinTime,
                c.checkoutTime,
                c.duration,
                ec.category_name,
                el.eventTitle,
                c.createDate,
                apc.college_name,
                c.remarks,
                c.riderID,
                c.activityID
            FROM checkinCheckoutTimestamps c
            left JOIN apts_event_locations el ON el.eventID = c.eventID
            left JOIN apts_event_category ec ON ec.id = el.id_category
            left JOIN registrations r ON r.rider_id = c.riderID
            LEFT JOIN apts_colleges apc ON apc.id = el.id_college
            WHERE {where_sql}              
            ORDER BY c.checkinTime DESC
            LIMIT %s OFFSET %s
        """

        params_with_pagination = params + [length, offset]

        try:
            with connection.cursor() as cursor:

                cursor.execute(count_query, params)
                total_records = cursor.fetchone()[0]

                cursor.execute(query, params_with_pagination)
                columns = [col[0] for col in cursor.description]
                rows = cursor.fetchall()

            data = [dict(zip(columns, row)) for row in rows]

            # Fetch checkin/checkout addresses from activities table
            for record in data:
                activity_id = record.get("activityID")
                rider_id    = record.get("riderID")

                checkin_address  = None
                checkout_address = None

                if activity_id and rider_id:
                    with connection.cursor() as cursor:
                        # Checkin address — activity for this rider where departmentID starts with CHEKIN
                        cursor.execute("""
                            SELECT id, address, bibNumber, eventID FROM activities
                            WHERE id = %s AND departmentID LIKE 'CHEKIN%%'
                            LIMIT 1
                        """, [activity_id])
                        rowIN = cursor.fetchone()

                        if rowIN:
                            checkin_act_id  = rowIN[0]
                            checkin_address = rowIN[1]
                            bib_number      = rowIN[2]
                            eventID         = rowIN[3]

                            if bib_number:
                                cursor.execute("""
                                    SELECT address FROM activities
                                    WHERE bibNumber = %s AND departmentID LIKE 'CHEKOUT%%' AND eventID = %s AND id > %s
                                    LIMIT 1
                                """, [bib_number, eventID, checkin_act_id])
                                rowOut = cursor.fetchone()
                                checkout_address = rowOut[0] if rowOut else None

                record["checkin_address"]  = checkin_address  or ""
                record["checkout_address"] = checkout_address or ""

            return Response({
                "status": "success",
                "page": page,
                "length": length,
                "total_records": total_records,
                "total_pages": (total_records // length) + (1 if total_records % length else 0),
                "data": data
            })

        except Exception as e:
            return Response({
                "status": "error",
                "message": str(e)
            }, status=500)

from datetime import timedelta
from django.utils import timezone
from rest_framework.views import APIView
from rest_framework.response import Response
from django.db import connection
from rest_framework import permissions
from datetime import timedelta
from django.utils import timezone
from rest_framework.views import APIView
from rest_framework.response import Response
from django.db import connection
from rest_framework import permissions


class EventAutoLogoutCronAPIView(APIView):

    authentication_classes = []
    permission_classes = [permissions.AllowAny]

    def get(self, request):
        updated_forgot = 0
        updated_capped = 0
        skipped = 0

        try:
            query = """
                  SELECT
        c.id AS checkin_id,
        c.checkinTime,
        c.checkoutTime,
        el.endDate AS event_end
    FROM checkinCheckoutTimestamps c
    INNER JOIN apts_event_locations el
        ON el.id = c.sevakendraID AND el.eventID = c.eventID
    WHERE c.status = 1
      AND el.status = 1
      AND DATE(c.checkinTime) < CURDATE()
                  AND (
            c.checkoutTime IS NULL
            OR c.checkoutTime = '0000-00-00 00:00:00'
          )
      
            """
 
            with connection.cursor() as cursor:
                cursor.execute(query)
                columns = [col[0] for col in cursor.description]
                rows = cursor.fetchall()

            records = [dict(zip(columns, row)) for row in rows]

            for rec in records:
                checkin_id = rec["checkin_id"]
                checkin_time = rec["checkinTime"]
                checkout_time = rec["checkoutTime"]
                event_end = rec["event_end"]

                # -------------------------------
                # Rule 1: Forgot Checkout
                # -------------------------------
                if checkout_time is None:
                    new_checkout = checkin_time.replace(hour=23, minute=0, second=0)
                    duration = "02:00:00"

                    remarks = "Auto Logout Cron - Forgot Checkout"
                    updated_forgot += 1


                else:
                    skipped += 1
                    continue

                # Convert duration to HH:MM:SS
                duration_str = str(duration).split(".")[0]

                with connection.cursor() as cursor:
                    cursor.execute("""
                        UPDATE checkinCheckoutTimestamps
                        SET checkoutTime = %s,
                            duration = %s,
                            remarks = %s
                        WHERE id = %s
                    """, [new_checkout, duration_str, remarks, checkin_id])

            return Response({
                "status": "success",
                "updated_forgot_checkout": updated_forgot,
                "updated_capped_checkout": updated_capped,
                "skipped": skipped,
                "total_processed": len(records)
            })

        except Exception as e:
            return Response({
                "status": "error",
                "message": str(e)
            }, status=500)