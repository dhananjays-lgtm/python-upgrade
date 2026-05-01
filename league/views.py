"""

league/views.py



Views for the league app:

  - LeagueListingAPIView          POST /api/league/listing/

  - LeagueListingCarelonAPIView   POST /api/league/listing/carelon/

  - LeagueListingOntropiAPIView   POST /api/league/listing/ontropi/

  - LeagueListingCampuslifeAPIView POST /api/league/listing/campuslife/

  - SubDepartmentsAPIView         POST /api/league/subdepartments/

"""



import logging



from drf_spectacular.utils import extend_schema, OpenApiExample, inline_serializer

from rest_framework import permissions, serializers, status

from .schemas import (

    LeagueListingRequestSerializer,

    SubDepartmentsRequestSerializer,

    MultipleImgsVideosPostRequestSerializer,

    ScanActivityRequestSerializer,

    FollowRequestTileRequestSerializer,

    SocialMediaContentRequestSerializer,

    SearchPeopleRequestSerializer,

    FetchFollowRequestsSerializer,

    FetchRewardRequestSerializer,

    LeagueDetailsRequestSerializer,

    MyTrophiesRequestSerializer,

    ImageFeedsRequestSerializer,

)

from rest_framework.response import Response

from rest_framework.views import APIView



from .helpers import (

    LC_TEAM_IDS,

    resolve_whichapp,

    resolve_rider_id,

    get_recent_joined_challenges,

    get_lc_team_flag,

)

from .banner_service import get_scrolling_banners

from .league_service import get_my_leagues

from .sub_department_service import get_sub_departments



logger = logging.getLogger(__name__)



PAGE_LIMIT = 20





# ---------------------------------------------------------------------------

# Main listing view

# ---------------------------------------------------------------------------



class LeagueListingAPIView(APIView):

    authentication_classes = []

    permission_classes     = [permissions.AllowAny]



    @extend_schema(

        tags=["League"],

        summary="League Listing Screen",

        description=(

            "Returns scrolling banners + joined active leagues for the rider.\n\n"

            "Auto-routes to sub-app handler based on `whichapp` or email domain:\n"

            "- `carelon.com` email -> carelon handler\n"

            "- `whichapp=carelon` -> `/listing/carelon/`\n"

            "- `whichapp=ontropi` -> `/listing/ontropi/`\n"

            "- `whichapp=campuslife` -> `/listing/campuslife/`\n\n"

            "**Deloitte/Nagarro members** get all banners + createLeague tiles prepended on page 1."

        ),

        request=LeagueListingRequestSerializer,

        responses={200: None},

    )

    def post(self, request):

        data = request.data



        mobile_number = str(data.get("mobileNumber", "") or "").strip()

        rider_id_raw  = data.get("rider_id", "")

        whichapp      = str(data.get("whichapp", "") or "").strip()



        try:

            page = int(data.get("page") or 1)

        except (ValueError, TypeError):

            page = 1



        # Default whichapp

        if not whichapp:

            whichapp = "Lifecykul"



        # Step 1: Resolve whichapp override from email domain

        whichapp = resolve_whichapp(mobile_number, whichapp)



        # Step 2: Route sub-apps to their dedicated views

        if whichapp == "carelon":

            return LeagueListingCarelonAPIView().post(request)

        if whichapp == "ontropi":

            return LeagueListingOntropiAPIView().post(request)

        if whichapp == "campuslife":

            return LeagueListingCampuslifeAPIView().post(request)



        # Step 3: Resolve rider_id

        rider_id = resolve_rider_id(mobile_number, rider_id_raw, whichapp)



        # Step 4: LC Team check (special internal IDs)

        is_lc_team_id = (

            int(mobile_number) in LC_TEAM_IDS if mobile_number.isdigit() else False

        ) or (rider_id in LC_TEAM_IDS)



        # Step 5: Fetch recently joined challenges

        recent_joined = get_recent_joined_challenges(rider_id) if rider_id else []



        # Step 6: Build response

        response_data = {}



        # Scrolling banners

        banners = get_scrolling_banners(rider_id, whichapp, recent_joined)

        response_data.update(banners)



        # Profile / lcTeam flag

        lc_team = get_lc_team_flag(rider_id) if rider_id else "0"

        response_data["lcTeam"] = lc_team



        # My Leagues data

        league_data = get_my_leagues(

            rider_id=rider_id,

            whichapp=whichapp,

            page=page,

            lc_team=lc_team,

            recent_joined=recent_joined,

            limit=PAGE_LIMIT,

        )

        response_data["Data"] = league_data



        return Response(response_data, status=status.HTTP_200_OK)





# ---------------------------------------------------------------------------

# Sub-app dedicated views

# Each mirrors the PHP include("xxxLeagueListingScreen.php") + exit pattern.

# Implement the specific logic per sub-app here when available.

# ---------------------------------------------------------------------------



class LeagueListingCarelonAPIView(APIView):

    """

    POST /api/league/listing/carelon/

    Handles carelon-specific league listing.

    Mirrors PHP: include("carelonLeagueListingScreen.php"); exit;

    """

    authentication_classes = []

    permission_classes     = [permissions.AllowAny]



    @extend_schema(tags=["League"], summary="League Listing - Carelon", request=LeagueListingRequestSerializer, responses={200: None})

    def post(self, request):

        data          = request.data

        mobile_number = str(data.get("mobileNumber", "") or "").strip()

        rider_id_raw  = data.get("rider_id", "")



        try:

            page = int(data.get("page") or 1)

        except (ValueError, TypeError):

            page = 1



        whichapp  = "carelon"

        rider_id  = resolve_rider_id(mobile_number, rider_id_raw, whichapp)

        recent_joined = get_recent_joined_challenges(rider_id) if rider_id else []



        response_data = {}

        banners = get_scrolling_banners(rider_id, whichapp, recent_joined)

        response_data.update(banners)



        lc_team = get_lc_team_flag(rider_id) if rider_id else "0"

        response_data["lcTeam"] = lc_team



        league_data = get_my_leagues(

            rider_id=rider_id,

            whichapp=whichapp,

            page=page,

            lc_team=lc_team,

            recent_joined=recent_joined,

            limit=PAGE_LIMIT,

        )

        response_data["Data"] = league_data



        return Response(response_data, status=status.HTTP_200_OK)





class LeagueListingOntropiAPIView(APIView):

    authentication_classes = []

    permission_classes     = [permissions.AllowAny]



    @extend_schema(tags=["League"], summary="League Listing - Ontropi", request=LeagueListingRequestSerializer, responses={200: None})

    def post(self, request):

        data          = request.data

        mobile_number = str(data.get("mobileNumber", "") or "").strip()

        rider_id_raw  = data.get("rider_id", "")



        try:

            page = int(data.get("page") or 1)

        except (ValueError, TypeError):

            page = 1



        whichapp  = "ontropi"

        rider_id  = resolve_rider_id(mobile_number, rider_id_raw, whichapp)

        recent_joined = get_recent_joined_challenges(rider_id) if rider_id else []



        response_data = {}

        banners = get_scrolling_banners(rider_id, whichapp, recent_joined)

        response_data.update(banners)



        lc_team = get_lc_team_flag(rider_id) if rider_id else "0"

        response_data["lcTeam"] = lc_team



        league_data = get_my_leagues(

            rider_id=rider_id,

            whichapp=whichapp,

            page=page,

            lc_team=lc_team,

            recent_joined=recent_joined,

            limit=PAGE_LIMIT,

        )

        response_data["Data"] = league_data



        return Response(response_data, status=status.HTTP_200_OK)





class LeagueListingCampuslifeAPIView(APIView):

    """

    POST /api/league/listing/campuslife/

    Handles campuslife-specific league listing.

    Mirrors PHP: include("campuslifeLeagueListingScreen.php"); exit;

    """

    authentication_classes = []

    permission_classes     = [permissions.AllowAny]



    @extend_schema(

        tags=["League"],

        summary="League Listing - Campuslife",

        description="Returns scrolling banners + joined active leagues for Campuslife app riders.",

        request=LeagueListingRequestSerializer,

        responses={200: None},

    )

    def post(self, request):

        data          = request.data

        mobile_number = str(data.get("mobileNumber", "") or "").strip()

        rider_id_raw  = data.get("rider_id", "")



        try:

            page = int(data.get("page") or 1)

        except (ValueError, TypeError):

            page = 1



        whichapp  = "campuslife"

        rider_id  = resolve_rider_id(mobile_number, rider_id_raw, whichapp)

        recent_joined = get_recent_joined_challenges(rider_id) if rider_id else []



        response_data = {}

        banners = get_scrolling_banners(rider_id, whichapp, recent_joined)

        response_data.update(banners)



        lc_team = get_lc_team_flag(rider_id) if rider_id else "0"

        response_data["lcTeam"] = lc_team



        league_data = get_my_leagues(

            rider_id=rider_id,

            whichapp=whichapp,

            page=page,

            lc_team=lc_team,

            recent_joined=recent_joined,

            limit=PAGE_LIMIT,

        )

        response_data["Data"] = league_data



        return Response(response_data, status=status.HTTP_200_OK)





# ---------------------------------------------------------------------------

# Sub-Departments View

# ---------------------------------------------------------------------------



class SubDepartmentsAPIView(APIView):

    """

    POST /api/league/subdepartments/



    Equivalent of departments/subDepartments.php



    POST params:

        eventID       (str)  - challenge/event ID (required)

        riderID       (int)  - rider ID (required)

        masterLeague  (int)  - 1 to force masterLeague flow, 0 otherwise

        whichapp      (str)  - app identifier



    Response:

        displaySearchField  (int)    - 1 for CARELONPASTLEAGUES

        banners             (list)   - rideBanner CSV split to list

        rideName            (str)

        enableExitLeague    (any)

        resultStatus        (list|str) - challenges or department tiles

        upcoming            (dict|str) - popup event or ""

        apprating           (int)    - 1 for TESTCASES only

        exitLeagueDialogueMessage (str)



    Two internal flows:

        masterLeague flow  -> challenges150 sub-challenges

        subDepartment flow -> departments tiles with access control

    """



    authentication_classes = []

    permission_classes     = [permissions.AllowAny]



    @extend_schema(

        tags=["League"],

        summary="Sub Departments",

        description=(

            "Returns department tiles or sub-challenges for a given league.\n\n"

            "Two internal flows:\n"

            "- `masterLeague=1` → returns challenges150 sub-challenges\n"

            "- `masterLeague=0` → returns department tiles with access control"

        ),

        request=SubDepartmentsRequestSerializer,

        responses={200: None},

    )

    def post(self, request):

        data = request.data



        event_id = str(data.get("eventID", "") or "").strip()

        whichapp = str(data.get("whichapp", "") or "").strip() or "Lifecykul"



        try:

            rider_id = int(data.get("riderID") or 0)

        except (ValueError, TypeError):

            rider_id = 0



        try:

            master_league_flag = int(data.get("masterLeague") or 0)

        except (ValueError, TypeError):

            master_league_flag = 0



        if not event_id:

            return Response(

                {"error": "eventID is required"},

                status=status.HTTP_400_BAD_REQUEST,

            )



        response_data = get_sub_departments(

            event_id=event_id,

            rider_id=rider_id,

            master_league_flag=master_league_flag,

            whichapp=whichapp,

        )



        return Response(response_data, status=status.HTTP_200_OK)





# ---------------------------------------------------------------------------

# Multiple Images / Videos Post View

# ---------------------------------------------------------------------------



class MultipleImgsVideosPostAPIView(APIView):

    """

    POST /api/league/post/



    Equivalent of multipleImgsVideosPost.php



    Accepts multipart/form-data with:

        riderID           (int)    - rider ID

        eventID           (str)    - event/challenge ID (auto-resolved if empty)

        departmentID      (str)

        label1Value       (str)

        label2Value       (str)

        label3Value       (str)

        label4Value       (str)    - set to '' if "others"

        otherCity         (str)

        label5Value       (str)

        description       (str)

        category          (str)    - "post" triggers eventID auto-resolution

        title             (str)

        whichapp          (str)    - carelon | swagraam | campuslife | youthforseva | lifecykul

        postVidDurations  (list)   - duration per video

        sequence          (list)   - file sequence order

        saveasdraft       (int)    - 0 = publish, 1 = draft

        action            (str)    - "update" to edit existing post (not yet implemented)



        postVidFiles      (files)  - video files (multiple)

        postVidThumbs     (files)  - video thumbnail files (multiple, same order as videos)

        postImgFiles      (files)  - image files (multiple)



    Response:

        { "resultStatus": "true"|"false", "response": "..." }

    """



    authentication_classes = []

    permission_classes     = [permissions.AllowAny]



    @extend_schema(

        tags=["League"],

        summary="Upload Images / Videos Post",

        description=(

            "Accepts multipart/form-data to create a new post with images and/or videos.\n\n"

            "Supported `whichapp` values: `carelon`, `swagraam`, `campuslife`, `youthforseva`, `lifecykul`.\n\n"

            "Set `saveasdraft=1` to save as draft instead of publishing.\n\n"

            "Use `action=update` to edit an existing post (not yet implemented — returns 501)."

        ),

        request=MultipleImgsVideosPostRequestSerializer,

        responses={200: None, 400: None, 501: None},

    )

    def post(self, request):

        from rest_framework.parsers import MultiPartParser, FormParser

        # Parse multipart manually if needed

        data  = request.data

        files = request.FILES



        # --- action=update: not yet implemented ---

        action = str(data.get("action", "") or "").strip()

        if action == "update":

            return Response(

                {"resultStatus": "false", "response": "Edit post (action=update) is not yet implemented"},

                status=status.HTTP_501_NOT_IMPLEMENTED,

            )



        # --- Parse fields ---

        try:

            rider_id = int(data.get("riderID") or 0)

        except (ValueError, TypeError):

            rider_id = 0



        if not rider_id:

            return Response(

                {"resultStatus": "false", "response": "riderID is required"},

                status=status.HTTP_400_BAD_REQUEST,

            )



        event_id      = str(data.get("eventID", "") or "").strip()

        department_id = str(data.get("departmentID", "") or "").strip()

        label1        = str(data.get("label1Value", "") or "")

        label2        = str(data.get("label2Value", "") or "")

        label3        = str(data.get("label3Value", "") or "")

        label4        = str(data.get("label4Value", "") or "")

        other_village = str(data.get("otherCity", "") or "")

        label5        = str(data.get("label5Value", "") or "")

        description   = str(data.get("description", "") or "")

        category      = str(data.get("category", "") or "")

        title         = str(data.get("title", "") or "")

        whichapp      = str(data.get("whichapp", "") or "").strip() or "lifecykul"

        saveasdraft   = int(data.get("saveasdraft") or 0)



        # sequence may come as a list or comma-separated string

        sequence_raw = data.getlist("sequence") if hasattr(data, "getlist") else data.get("sequence", [])

        if isinstance(sequence_raw, str):

            sequence_list = [s.strip() for s in sequence_raw.split(",") if s.strip()]

        else:

            sequence_list = list(sequence_raw)



        # durations

        durations_raw = data.getlist("postVidDurations") if hasattr(data, "getlist") else data.get("postVidDurations", [])



        # --- Files ---

        video_files = files.getlist("postVidFiles") if hasattr(files, "getlist") else []

        thumb_files = files.getlist("postVidThumbs") if hasattr(files, "getlist") else []

        image_files = files.getlist("postImgFiles") if hasattr(files, "getlist") else []



        # --- Delegate to service ---

        from .post_service import handle_multiple_imgs_videos_post

        result = handle_multiple_imgs_videos_post(

            rider_id=rider_id,

            event_id=event_id,

            department_id=department_id,

            label1=label1, label2=label2, label3=label3, label4=label4,

            other_village=other_village, label5=label5,

            description=description,

            category=category,

            title=title,

            whichapp=whichapp,

            sequence_list=sequence_list,

            saveasdraft=saveasdraft,

            video_files=video_files,

            thumb_files=thumb_files,

            image_files=image_files,

            durations_raw=durations_raw,

        )



        return Response(result, status=status.HTTP_200_OK)





# ---------------------------------------------------------------------------

# Scan Activities View

# ---------------------------------------------------------------------------



class ScanActivitiesAPIView(APIView):

    """

    POST /api/league/scan/



    Equivalent of scanning/scanActivities.php



    POST params:

        eventID       (str)  - event/challenge ID (required)

        departmentID  (str)  - department ID

        riderID       (int)  - rider ID (required)

        qrCode        (str)  - scanned QR code value (required)

        whichapp      (str)  - app identifier



    Response:

        {

            "response":     "true" | "false",

            "resultStatus": "...",

            "time":         "dd Mon HH:MM:SS",   # on success or already-scanned

            "activity":     "..."                 # successMessage or failureMessage

        }



    Sub-app routing (returns 501 for dedicated flows not yet implemented):

        youthforseva  -> yfsScanActivities.php

        campuslife    -> campusLifeScanActivities.php / stationSAttendance.php / foodScanActivities.php

        CARELONBELONGTREASUREHUNT* / CARELONINNOVERSE -> belongScanActivities.php

    """



    authentication_classes = []

    permission_classes     = [permissions.AllowAny]



    @extend_schema(

        tags=["League"],

        summary="Scan Activity QR Code",

        description=(

            "Validates and records a QR code scan for a league activity.\n\n"

            "Returns `response=true` on success, `response=false` on failure or duplicate scan."

        ),

        request=ScanActivityRequestSerializer,

        responses={200: None, 400: None},

    )

    def post(self, request):

        data = request.data



        event_id      = str(data.get("eventID", "") or "").strip()

        department_id = str(data.get("departmentID", "") or "").strip()

        qr_code       = str(data.get("qrCode", "") or "").strip()

        whichapp      = str(data.get("whichapp", "") or "").strip() or "Lifecykul"



        try:

            rider_id = int(data.get("riderID") or 0)

        except (ValueError, TypeError):

            rider_id = 0



        # Basic validation

        if not event_id:

            return Response(

                {"response": "false", "resultStatus": "eventID is required"},

                status=status.HTTP_400_BAD_REQUEST,

            )

        if not rider_id:

            return Response(

                {"response": "false", "resultStatus": "riderID is required"},

                status=status.HTTP_400_BAD_REQUEST,

            )

        if not qr_code:

            return Response(

                {"response": "false", "resultStatus": "qrCode is required"},

                status=status.HTTP_400_BAD_REQUEST,

            )



        from .scan_service import handle_scan_activity

        result = handle_scan_activity(

            event_id=event_id,

            department_id=department_id,

            rider_id=rider_id,

            qr_code=qr_code,

            whichapp=whichapp,

        )



        return Response(result, status=status.HTTP_200_OK)





# ---------------------------------------------------------------------------

# Follow Request Tile View

# ---------------------------------------------------------------------------



class FollowRequestTileAPIView(APIView):

    """

    POST /api/league/follow/requesttile/



    Equivalent of followRequestTile.php



    POST params:

        follower     (str)  - follower mobile number (required, length > 5)

        rider_id     (int)  - rider ID of the requester

        challengeID  (str)  - challenge/league ID to fetch members from

        whichapp     (str)  - app identifier (default: Lifecykul)



    Response:

        {

            "resultStatus": "true" | "false",

            "reportStatus": [

                {

                    "firstName":    str,

                    "lastName":     str,

                    "rider_id":     int,

                    "mobileNumber": str,

                    "following":    "0" | "1",

                    "requestsent":  "0" | "1",

                    "block":        "0" | "1",

                    "lcmember":     "1"

                },

                ...

            ] | "Mobile Numbers has not found"

        }

    """



    authentication_classes = []

    permission_classes     = [permissions.AllowAny]



    @extend_schema(

        tags=["League - Follow"],

        summary="Follow Request Tile",

        description=(

            "Returns members of a challenge with their follow/block/request status for the given follower.\n\n"

            "Returns `resultStatus=false` with message if follower mobile number is too short (≤5 chars)."

        ),

        request=FollowRequestTileRequestSerializer,

        responses={200: None},

    )

    def post(self, request):

        data = request.data



        follower     = str(data.get("follower", "") or "").strip()

        challenge_id = str(data.get("challengeID", "") or "").strip()

        whichapp     = str(data.get("whichapp", "") or "").strip() or "Lifecykul"



        try:

            rider_id = int(data.get("rider_id") or 0)

        except (ValueError, TypeError):

            rider_id = 0



        from .follow_service import get_follow_request_tile

        result = get_follow_request_tile(

            follower=follower,

            rider_id=rider_id,

            challenge_id=challenge_id,

            whichapp=whichapp,

        )



        return Response(result, status=status.HTTP_200_OK)





# ---------------------------------------------------------------------------

# Social Media Content View

# ---------------------------------------------------------------------------



class SocialMediaContentAPIView(APIView):

    """

    POST /api/league/socialmedia/content/



    Equivalent of socialMediaContent.php



    POST params:

        challengeID   (str)  - challenge/league ID (auto-normalized)

        departmentID  (str)  - department ID

        rider_id      (int)  - rider ID (for #refer# substitution + domain check)

        tile          (str)  - tile type: invite | gosocial | activity



    Response:

        {

            "response":     "true" | "false",

            "iconset":      ["sms", "whatsapp", ...],

            "resultStatus": [

                {

                    "socialmedia":     str,

                    "image":           str,

                    "text":            str,

                    "socialmediaIcon": str

                },

                ...

            ],

            "message": str

        }



    challengeID normalization:

        TESTCASES / testcases -> RBL21092020

        Contains COMMUNITY or CORPORATE -> RFGCD0221



    Iconset rules:

        AUJASNUSUMMIT2025ED2 -> ["email"]

        deloitte.com domain  -> ["email", "whatsapp"]

        all others           -> ["sms", "whatsapp", "linkedin", "facebook", "instagram", "twitter"]

    """



    authentication_classes = []

    permission_classes     = [permissions.AllowAny]



    @extend_schema(

        tags=["League"],

        summary="Social Media Content",

        description=(

            "Returns social media sharing content and icon set for a challenge.\n\n"

            "Tile types: `invite`, `gosocial`, `activity`.\n\n"

            "Iconset rules:\n"

            "- `AUJASNUSUMMIT2025ED2` → `[email]`\n"

            "- `deloitte.com` domain → `[email, whatsapp]`\n"

            "- All others → `[sms, whatsapp, linkedin, facebook, instagram, twitter]`"

        ),

        request=SocialMediaContentRequestSerializer,

        responses={200: None, 400: None},

    )

    def post(self, request):

        data = request.data



        challenge_id  = str(data.get("challengeID", "") or "").strip()

        department_id = str(data.get("departmentID", "") or "").strip()

        tile          = str(data.get("tile", "") or "").strip()



        try:

            rider_id = int(data.get("rider_id") or 0)

        except (ValueError, TypeError):

            rider_id = 0



        if not challenge_id:

            return Response(

                {"response": "false", "resultStatus": [], "message": "challengeID is required"},

                status=status.HTTP_400_BAD_REQUEST,

            )



        from .social_media_service import get_social_media_content

        result = get_social_media_content(

            challenge_id=challenge_id,

            department_id=department_id,

            rider_id=rider_id,

            tile=tile,

        )



        return Response(result, status=status.HTTP_200_OK)





# ---------------------------------------------------------------------------

# Search People V2 View

# ---------------------------------------------------------------------------



class SearchPeopleV2APIView(APIView):

    """

    POST /api/league/follow/searchpeople/



    Equivalent of follow/searchPeopleV2.php



    POST params:

        mobileNumbers  (str)  - comma-separated mobile numbers (context, not used in query)

        follower       (str)  - follower's mobile number (required, length > 5)

        whichapp       (str)  - app identifier (default: Lifecykul)



    Response:

        {

            "resultStatus": "true" | "false",

            "reportStatus": [

                {

                    "firstName":    str,

                    "lastName":     str,

                    "rider_id":     int,

                    "mobileNumber": str

                },

                ...

            ] | "Mobile Numbers has not found"

        }



    Query variants by whichapp:

        youthforseva / campuslife -> shared challenges (last 2 years, exclude CAMPUSLIFEOFFCAMPUS)

        swagraam                  -> shared challenges via SWG_tagged_posts (posts from 2020+)

        all others                -> mychallenges self-join (shared leagues, last 1 year)



    Note: following/requestsent/block flags are NOT returned

    (commented out in original PHP -- use followRequestTile for those).

    """



    authentication_classes = []

    permission_classes     = [permissions.AllowAny]



    @extend_schema(

        tags=["League - Follow"],

        summary="Search People V2",

        description=(

            "Searches for people who share challenges with the given follower.\n\n"

            "Query variants by `whichapp`:\n"

            "- `youthforseva` / `campuslife` → shared challenges (last 2 years)\n"

            "- `swagraam` → shared challenges via tagged posts (from 2020+)\n"

            "- All others → mychallenges self-join (shared leagues, last 1 year)"

        ),

        request=SearchPeopleRequestSerializer,

        responses={200: None},

    )

    def post(self, request):

        data = request.data



        mobile_numbers = str(data.get("mobileNumbers", "") or "").strip()

        follower       = str(data.get("follower", "") or "").strip()

        whichapp       = str(data.get("whichapp", "") or "").strip() or "Lifecykul"



        from .follow_service import search_people

        result = search_people(

            mobile_numbers=mobile_numbers,

            follower=follower,

            whichapp=whichapp,

        )



        return Response(result, status=status.HTTP_200_OK)





# ---------------------------------------------------------------------------

# Fetch Follow Requests View

# ---------------------------------------------------------------------------



class FetchFollowRequestsAPIView(APIView):

    """

    POST /api/league/follow/requests/



    Equivalent of follow/fetchFollowRequestsNew.php



    POST params:

        following  (str/int) - the mobile number receiving follow requests (required)

        whichapp   (str)     - app identifier



    Supported whichapp values: campuslife2 | carelon2 | swagraam

    All other whichapp values return "No requests found."



    Response (requests found):

        {

            "resultStatus": "true",

            "reportCount":  "3",

            "reportStatus": [

                {

                    "id":                int,

                    "name":              str,

                    "profileUrl":        str,

                    "mobileNumber":      str,

                    "status":            int,   # 4/5/6 normalized to 4

                    "readStatus":        any,

                    "deleteStatus":      any,

                    "profileReadStatus": any,

                    "date":              "YYYY-MM-DD HH:MM AM/PM"

                },

                ...

            ]

        }



    Response (no requests / unsupported app):

        { "resultStatus": "false", "reportStatus": "No requests found." }



    Status values:

        0 = declined

        1 = accepted

        2 = request sent

        3 = unfollow (excluded)

        4 = normalized (4/5/6 all become 4)

        7 = deleted (excluded)

    """



    authentication_classes = []

    permission_classes     = [permissions.AllowAny]



    @extend_schema(

        tags=["League - Follow"],

        summary="Fetch Follow Requests",

        description=(

            "Returns pending follow requests for the given mobile number.\n\n"

            "Supported `whichapp` values: `campuslife2`, `carelon2`, `swagraam`.\n\n"

            "All other values return `resultStatus=false` with 'No requests found.'"

        ),

        request=FetchFollowRequestsSerializer,

        responses={200: None},

    )

    def post(self, request):

        data = request.data



        following_raw = str(data.get("following", "") or "").strip()

        whichapp      = str(data.get("whichapp", "") or "").strip() or "Lifecykul"



        if not following_raw:

            return Response(

                {"resultStatus": "false", "reportStatus": "Mobile Numbers has not found."},

                status=status.HTTP_200_OK,

            )



        from .follow_service import fetch_follow_requests

        result = fetch_follow_requests(

            following_raw=following_raw,

            whichapp=whichapp,

        )



        return Response(result, status=status.HTTP_200_OK)





# ---------------------------------------------------------------------------

# Fetch Reward Data View

# ---------------------------------------------------------------------------



class FetchRewardDataAPIView(APIView):

    """

    POST /api/league/rewards/



    Equivalent of fetchRewardData.php



    POST params:

        riderID   (int)  - rider ID (required)

        category  (str)  - "all" | "voucher" | "amount" | any category string



    Response (rewards found):

        {

            "resultStatus": "true",

            "reportStatus": [

                {

                    "id":           int,

                    "eventID":      str,

                    "category":     str,

                    "subCategory":  str,

                    "gift":         float|null,

                    "claimed":      int,

                    "logo":         str,

                    "couponImage":  str,

                    "enable":       "1",

                    "enabledText":  "Available on <date>",

                    "description":  str,

                    "brandLogo":    str,

                    "optout":       1,

                    "webviewURLGP": str,

                    "message":      str

                },

                ...

            ],

            "totalGift":    str,

            "totalCount":   str,

            "UPIID":        str,

            "giftsCount":   int,

            "voucherCount": int,

            "trophyCount":  int,

            "bannerText":   ""

        }



    Response (no rewards):

        {

            "resultStatus": "false",

            "reportStatus": "No rewards found",

            "giftsCount":   int,

            "voucherCount": int,

            "trophyCount":  int,

            "bannerText":   ""

        }



    Filter rules:

        claimed=1 -> only shown if category=voucher OR gift value > 0

        claimed=0 -> always shown

    """



    authentication_classes = []

    permission_classes     = [permissions.AllowAny]



    @extend_schema(

        tags=["League"],

        summary="Fetch Reward Data",

        description=(

            "Returns reward items (gifts, vouchers, trophies) for a rider.\n\n"

            "`category` filter: `all` | `voucher` | `amount` | any category string.\n\n"

            "Filter rules:\n"

            "- `claimed=1` → shown only if `category=voucher` OR gift value > 0\n"

            "- `claimed=0` → always shown"

        ),

        request=FetchRewardRequestSerializer,

        responses={200: None, 400: None},

    )

    def post(self, request):

        data = request.data



        try:

            rider_id = int(data.get("riderID") or 0)

        except (ValueError, TypeError):

            rider_id = 0



        category = str(data.get("category", "") or "").strip() or "all"



        if not rider_id:

            return Response(

                {

                    "resultStatus": "false",

                    "reportStatus": "riderID is required",

                    "totalGift":    "0",

                    "bannerText":   "",

                },

                status=status.HTTP_400_BAD_REQUEST,

            )



        from .reward_service import fetch_reward_data

        result = fetch_reward_data(rider_id=rider_id, category=category)



        return Response(result, status=status.HTTP_200_OK)





# ---------------------------------------------------------------------------

# Fetch League Details View

# ---------------------------------------------------------------------------



class FetchLeagueDetailsAPIView(APIView):

    """

    POST /api/league/details/



    Equivalent of fetchLeagueDetails.php



    POST params:

        riderID      (int)  - rider ID (required)

        activityType (str)  - activity mode filter (plank variants normalized to "Plank")

        eventID      (str)  - if provided, reorder so this challenge appears first



    Response:

        {

            "resultStatus": int,   # count of joined challenges (0 if none)

            "reportStatus": str,   # only present when count=0

            "data": [

                {

                    "challengeID": str,

                    "rideName":    str,

                    "rideLogo":    str,

                    "tabsOrder":   str,

                    "header":      str,

                    "leaderboard": str,

                    "eventType":   str

                },

                ...

                // Always includes "Myactivity" entry at end (before reorder)

            ]

        }



    Plank variants normalized to "Plank":

        Elbow Plank, Basic Plank, Elevated Side Plank, Plank Leg Raise,

        Plank Arm Reach, Side Plank, Side Plank Knee Tuck(1),

        Side Plank Leg Lift, Side Plank Knee Tuck(2), Reverse Plank

    """



    authentication_classes = []

    permission_classes     = [permissions.AllowAny]



    # Plank sub-modes that normalize to "Plank"

    PLANK_VARIANTS = {

        "Elbow Plank", "Basic Plank", "Elevated Side Plank",

        "Plank Leg Raise", "Plank Arm Reach", "Side Plank",

        "Side Plank Knee Tuck(1)", "Side Plank Leg Lift",

        "Side Plank Knee Tuck(2)", "Reverse Plank",

    }



    # Hardcoded "Myactivity" entry always appended (mirrors PHP)

    MY_ACTIVITY_ENTRY = {

        "challengeID": "Myactivity",

        "rideName":    "My Activity",

        "tabsOrder":   "Walk,Run,Cycle,Plank,Rubik's Cube,Surya Namaskar,Push-Ups,Flat Foot Squat",

        "header":      "Name,Dist,Location,Rank",

        "rideLogo":    "http://13.126.20.47/app/One50/images/record-activities.png",

        "leaderboard": "Individual",

        "eventType":   "public",

    }



    @extend_schema(

        tags=["League"],

        summary="Fetch League Details",

        description=(

            "Returns joined active challenges for a rider filtered by activity type.\n\n"

            "Plank sub-variants (e.g. Elbow Plank, Side Plank) are normalized to `Plank`.\n\n"

            "Always appends a hardcoded `Myactivity` entry at the end.\n\n"

            "If `eventID` is provided, that challenge is moved to index 0 in the response."

        ),

        request=LeagueDetailsRequestSerializer,

        responses={200: None, 400: None},

    )

    def post(self, request):

        data = request.data



        try:

            rider_id = int(data.get("riderID") or 0)

        except (ValueError, TypeError):

            rider_id = 0



        activity_type = str(data.get("activityType", "") or "").strip()

        event_id      = str(data.get("eventID", "") or "").strip()



        if not rider_id:

            return Response(

                {"resultStatus": 0, "reportStatus": "riderID is required"},

                status=status.HTTP_400_BAD_REQUEST,

            )



        # Normalize plank variants

        if activity_type in self.PLANK_VARIANTS:

            activity_type = "Plank"



        # Step 1: Count joined challenges

        try:

            with connection.cursor() as cursor:

                cursor.execute(

                    "SELECT COUNT(*) FROM mychallenges WHERE rider_id = %s AND status = 1",

                    [rider_id],

                )

                row = cursor.fetchone()

            my_count = int(row[0]) if row else 0

        except Exception as exc:

            logger.error("fetchLeagueDetails count error: %s", exc)

            my_count = 0



        if my_count <= 0:

            return Response(

                {"resultStatus": my_count, "reportStatus": "Sorry! no challenges found."},

                status=status.HTTP_200_OK,

            )



        # Step 2: Fetch matching challenges

        try:

            with connection.cursor() as cursor:

                cursor.execute(

                    """

                    SELECT c.challengeID, c.rideName, c.rideLogo, c.tabsOrder,

                           c.header, c.leaderboard, c.eventType

                    FROM challenges150 AS c

                    LEFT JOIN mychallenges AS m ON m.challengeID = c.challengeID

                    WHERE m.rider_id = %s

                      AND m.status = 1

                      AND c.status = 1

                      AND c.finished = 0

                      AND FIND_IN_SET(%s, c.tabsOrder)

                    ORDER BY m.joinDate DESC

                    """,

                    [rider_id, activity_type],

                )

                columns = ["challengeID", "rideName", "rideLogo", "tabsOrder",

                           "header", "leaderboard", "eventType"]

                rows = cursor.fetchall()

            dataset = [dict(zip(columns, row)) for row in rows]

        except Exception as exc:

            logger.error("fetchLeagueDetails query error: %s", exc)

            dataset = []



        # Step 3: Append Myactivity entry

        dataset.append(dict(self.MY_ACTIVITY_ENTRY))



        # Step 4: Reorder if eventID provided -- move matching challenge to index 0

        if event_id:

            idx = next(

                (i for i, d in enumerate(dataset) if d.get("challengeID") == event_id),

                None,

            )

            if idx is not None and idx != 0:

                item = dataset.pop(idx)

                dataset.insert(0, item)



        return Response(

            {"resultStatus": my_count, "data": dataset},

            status=status.HTTP_200_OK,

        )





# ---------------------------------------------------------------------------

# My Trophies View

# ---------------------------------------------------------------------------



class MyTrophiesAPIView(APIView):

    """

    POST /api/league/trophies/

    Equivalent of myTrophys.php



    Params: rider_id (int)



    Response:

        {

            "resultStatus": "true"|"false",

            "heading": "Trophies",

            "challenges": [...] | "No Rewards found",

            "message": str,

            "certWEBview": str,

            "certWEBviewType": "webview"

        }

    """

    authentication_classes = []

    permission_classes     = [permissions.AllowAny]



    CERT_URL  = "http://cykul.in/app/lifeCykul/webservice/Vfinal/eCertificate.php"



    @extend_schema(

        tags=["League"],

        summary="My Trophies",

        description=(

            "Returns trophy rewards earned by the rider.\n\n"

            "Each trophy includes a congratulatory message and a link to download the E-Certificate."

        ),

        request=MyTrophiesRequestSerializer,

        responses={200: None},

    )

    def post(self, request):

        rider_id = str(request.data.get("rider_id", "") or "").strip()

        if not rider_id:

            return Response({"resultStatus": "false", "message": "rider_id is required",

                             "challenges": [], "heading": "Trophies"})



        try:

            with connection.cursor() as cursor:

                cursor.execute(

                    """

                    SELECT c.rideName AS challengeName, c.challengeID,

                           c.rideLogo AS imageUrl, w.trophyImage, w.createdDate,

                           w.medalImage, w.badges, w.message

                    FROM rewardWinners AS w

                    LEFT JOIN challenges150 AS c ON c.challengeID = w.challengeID

                    WHERE w.category = 'trophy' AND w.status = 1 AND w.riderID = %s

                    """,

                    [rider_id],

                )

                cols = [c[0] for c in cursor.description]

                rows = cursor.fetchall()

        except Exception as exc:

            logger.error("myTrophies error: %s", exc)

            rows = []



        challenges = []

        for row in rows:

            item = dict(zip(cols, row))

            created = item.get("createdDate")

            try:

                month = created.strftime("%B").upper() if hasattr(created, "strftime") else ""

            except Exception:

                month = ""



            msg = item.get("message", "") or ""

            if len(msg) > 5:

                item["text"] = msg

            else:

                item["text"] = (

                    f"Congratualations! you have successfully completed {month} month challenge. "

                    "Click on below button to view and download your E-Certificate."

                )

            item["completed"] = "yes"

            challenges.append(item)



        if challenges:

            return Response({

                "resultStatus":    "true",

                "heading":         "Trophies",

                "challenges":      challenges,

                "message":         "",

                "certWEBview":     self.CERT_URL,

                "certWEBviewType": "webview",

            })

        return Response({

            "resultStatus": "false",

            "heading":      "Trophies",

            "challenges":   "No Rewards found",

            "message":      "No Rewards found",

        })





# ---------------------------------------------------------------------------

# Image Feeds View

# ---------------------------------------------------------------------------



class ImageFeedsPNV2APIView(APIView):

    """

    POST /api/league/imagefeeds/

    Equivalent of imageFeeds/imageFeedsPNV2.php



    Params:

        eventID, riderID, departmentID, key, searchID, whichapp, page

    """

    authentication_classes = []

    permission_classes     = [permissions.AllowAny]



    PAGE_LIMIT = 20

    DEFAULT_PROFILE_PIC = "http://13.126.20.47/app/lifeCykul/images/profile_icon.png"



    @extend_schema(

        tags=["League"],

        summary="Image Feeds",

        description=(

            "Returns paginated image feed for a league department.\n\n"

            "If `key` (length > 5) and `searchID` (length > 3) are provided, returns images for that specific rider.\n\n"

            "Upload button visibility is controlled by league join status, department activity setting, and upload count limits."

        ),

        request=ImageFeedsRequestSerializer,

        responses={200: None},

    )

    def post(self, request):

        d             = request.data

        event_id      = str(d.get("eventID", "") or "")

        rider_id      = str(d.get("riderID", "") or "")

        department_id = str(d.get("departmentID", "") or "")

        key           = str(d.get("key", "") or "")

        search_id     = str(d.get("searchID", "") or "")

        whichapp      = str(d.get("whichapp", "") or "")



        try:

            page  = int(d.get("page") or 1)

            start = 0 if page <= 1 else (page - 1) * self.PAGE_LIMIT

        except (ValueError, TypeError):

            start = 0



        response = {

            "enableImageUploadButton":      0,

            "enableLimitBasedUploadButton": 0,

            "juryEnable":       0,

            "riderEnable":      0,

            "voteEnable":       2,

            "HighResEnable":    0,

            "imageTitleEnable": 0,

            "voteLimit":        500,

            "voteLimitAlertMSG": "You have reached your voting limit",

            "showGallery":      1,

            "showCamera":       1,

            "categoryMandatory": 0,

            "dropdownLabel":    "select your child name",

            "dropdownLabelErrorMessage": "please select your child name",

            "limit":            self.PAGE_LIMIT,

            "alertMessage":     "All images should be related to this challenge",

            "imageWidth":       "820",

            "imageHeight":      "1024",

            "genre":            [],

        }



        # Fetch department activity setting

        try:

            with connection.cursor() as cursor:

                cursor.execute(

                    "SELECT activity, category FROM departments "

                    "WHERE eventID=%s AND departmentID=%s AND status=1 LIMIT 1",

                    [event_id, department_id],

                )

                row = cursor.fetchone()

            dept_activity = row[0] if row else ""

            dept_category = row[1] if row else ""

        except Exception:

            dept_activity = dept_category = ""



        if dept_activity == "disable":

            response["enableImageUploadButton"] = 0

        else:

            response["enableImageUploadButton"] = 1



        # Fetch imageFeedSettings

        total_count = 0

        daily_limit_condition = ""

        from datetime import date as _date

        today_str = _date.today().strftime("%Y-%m-%d")



        try:

            with connection.cursor() as cursor:

                cursor.execute(

                    "SELECT * FROM imageFeedSettings WHERE eventID=%s AND status=1",

                    [event_id],

                )

                cols = [c[0] for c in cursor.description]

                settings_rows = cursor.fetchall()

        except Exception:

            settings_rows = []



        for srow in settings_rows:

            s = dict(zip(cols, srow))

            response["enableImageUploadButton"] = int(s.get("enableUploaButton") or 0)

            total_count = int(s.get("uploadCount") or 0)

            response["voteEnable"]      = int(s.get("enableVote") or 2)

            response["juryEnable"]      = int(s.get("enabelJury") or 0)

            response["HighResEnable"]   = int(s.get("enableHighResUpload") or 0)

            response["imageTitleEnable"]= int(s.get("enableTitle") or 0)

            response["voteLimit"]       = int(s.get("userVotingLimit") or 500)

            response["eventRSVP"]       = int(s.get("eventRSVP") or 0)

            daily_limit = int(s.get("dailyLimit") or 0)



            if event_id in ("ONRPOTOGRAPHY0922", "LEGATOMELANGE2022"):

                total_count = 3

                response["voteEnable"] = 0

                daily_limit_condition = f" AND DATE(created_date) = '{today_str}'"



            if daily_limit > 0:

                daily_limit_condition = f" AND DATE(created_date) = '{today_str}'"



            response["alertDialogueBox"]     = 1

            response["alertDialogueBoxText"] = "Make sure all the images should be taken from GPS Map camera application. "



        # Upload count check

        try:

            with connection.cursor() as cursor:

                cursor.execute(

                    f"SELECT COUNT(id) FROM imageFeed WHERE eventID=%s AND departmentID=%s "

                    f"AND riderID=%s AND status=1 {daily_limit_condition}",

                    [event_id, department_id, rider_id],

                )

                row = cursor.fetchone()

            upload_count = int(row[0]) if row else 0

        except Exception:

            upload_count = 0



        response["enableLimitBasedUploadButton"] = 1 if upload_count < total_count else 0



        # Jury check

        try:

            with connection.cursor() as cursor:

                cursor.execute(

                    "SELECT rider_id FROM mychallenges WHERE remarks='JURY' AND challengeID=%s "

                    "AND status=1 AND rider_id=%s",

                    [event_id, rider_id],

                )

                row = cursor.fetchone()

            if row:

                response["riderEnable"] = 1

        except Exception:

            pass



        # League join check

        try:

            with connection.cursor() as cursor:

                cursor.execute(

                    "SELECT COUNT(id) FROM mychallenges WHERE challengeID=%s AND rider_id=%s AND status=1",

                    [event_id, rider_id],

                )

                row = cursor.fetchone()

            joined = int(row[0]) if row else 0

        except Exception:

            joined = 0



        if not joined:

            response["enableImageUploadButton"] = 0

            try:

                with connection.cursor() as cursor:

                    cursor.execute(

                        "SELECT eventType FROM challenges150 WHERE challengeID=%s AND status=1 LIMIT 1",

                        [event_id],

                    )

                    row = cursor.fetchone()

                if row and row[0] == "public":

                    response["enableImageUploadButton"] = 1

            except Exception:

                pass



        # Special event overrides

        if event_id == "CARELONDAANUTSAVCELEB":

            response["enableImageUploadButton"] = 1

            response["voteEnable"] = 0



        # Fetch images

        if len(key) > 5 and key and len(search_id) > 3:

            fetch_sql = (

                "SELECT riderID, imageID, imageURL, created_date, originalImage, imageTitle, genre "

                f"FROM imageFeed WHERE eventID=%s AND riderID=%s AND status=1 "

                f"ORDER BY id DESC LIMIT {self.PAGE_LIMIT} OFFSET {start}"

            )

            fetch_params = [event_id, search_id]

            for k in ("enableImageUploadButton", "enableLimitBasedUploadButton",

                      "juryEnable", "riderEnable", "voteEnable", "HighResEnable", "imageTitleEnable"):

                response[k] = 0

        else:

            fetch_sql = (

                "SELECT riderID, imageID, imageURL, created_date, originalImage, imageTitle, genre "

                f"FROM imageFeed WHERE eventID=%s AND departmentID=%s AND status=1 "

                f"ORDER BY id DESC LIMIT {self.PAGE_LIMIT} OFFSET {start}"

            )

            fetch_params = [event_id, department_id]



        try:

            with connection.cursor() as cursor:

                cursor.execute(fetch_sql, fetch_params)

                img_cols = [c[0] for c in cursor.description]

                img_rows = cursor.fetchall()

        except Exception as exc:

            logger.error("imageFeed fetch error: %s", exc)

            img_rows = []



        if img_rows:

            response["resultStatus"] = "true"



            # Post count

            try:

                with connection.cursor() as cursor:

                    if event_id == "CARELONKIDSPROGRAMS":

                        cursor.execute(

                            "SELECT COUNT(id) FROM imageFeed WHERE eventID=%s AND departmentID=%s AND status=1",

                            [event_id, department_id],

                        )

                    else:

                        cursor.execute(

                            "SELECT COUNT(id) FROM imageFeed WHERE eventID=%s AND status=1",

                            [event_id],

                        )

                    row = cursor.fetchone()

                response["postcount"] = int(row[0]) if row else 0

            except Exception:

                response["postcount"] = 0



            result_data = []

            for img_row in img_rows:

                img = dict(zip(img_cols, img_row))

                image_id = img["imageID"]



                # Rider profile

                try:

                    with connection.cursor() as cursor:

                        cursor.execute(

                            "SELECT firstName, lastName, profileUrl, mobileNumber FROM registrations "

                            "WHERE rider_id=%s AND status=1 LIMIT 1",

                            [img["riderID"]],

                        )

                        prow = cursor.fetchone()

                    profile_url = (prow[2] or self.DEFAULT_PROFILE_PIC) if prow else self.DEFAULT_PROFILE_PIC

                    full_name   = f"{prow[0] or ''} {prow[1] or ''}".strip() if prow else ""

                    mobile      = prow[3] if prow else ""

                except Exception:

                    profile_url = self.DEFAULT_PROFILE_PIC

                    full_name = mobile = ""



                # Liked by this rider

                try:

                    with connection.cursor() as cursor:

                        cursor.execute(

                            "SELECT COUNT(imageID) FROM imageFeedActivities "

                            "WHERE imageID=%s AND riderID=%s AND eventID=%s",

                            [image_id, rider_id, event_id],

                        )

                        row = cursor.fetchone()

                    liked = 1 if row and int(row[0]) > 0 else 0

                except Exception:

                    liked = 0



                # Likes count

                try:

                    with connection.cursor() as cursor:

                        cursor.execute(

                            "SELECT COUNT(riderID) FROM imageFeedActivities WHERE imageID=%s AND eventID=%s",

                            [image_id, event_id],

                        )

                        row = cursor.fetchone()

                    likes_count = str(row[0]) if row and row[0] else "0"

                except Exception:

                    likes_count = "0"



                # Comment count

                try:

                    with connection.cursor() as cursor:

                        cursor.execute(

                            "SELECT COUNT(id) FROM comment WHERE eventID=%s AND status=1 AND activity_id=%s",

                            [event_id, image_id],

                        )

                        row = cursor.fetchone()

                    comment_count = int(row[0]) if row else 0

                except Exception:

                    comment_count = 0



                # Vote data

                try:

                    with connection.cursor() as cursor:

                        cursor.execute(

                            "SELECT COUNT(id) FROM imageFeedVote WHERE eventID=%s AND riderID=%s AND imageID=%s AND status=1 AND rating>0",

                            [event_id, rider_id, image_id],

                        )

                        row = cursor.fetchone()

                    voted = 1 if row and int(row[0]) > 0 else 0



                    cursor.execute(

                        "SELECT COUNT(id) FROM imageFeedVote WHERE eventID=%s AND riderID=%s AND status=1 AND rating>0",

                        [event_id, rider_id],

                    )

                    row = cursor.fetchone()

                    response["myVotedCount"] = int(row[0]) if row else 0



                    cursor.execute(

                        "SELECT COUNT(id) FROM imageFeedVote WHERE eventID=%s AND imageID=%s AND status=1 AND rating>0",

                        [event_id, image_id],

                    )

                    row = cursor.fetchone()

                    vote_count = int(row[0]) if row else 0

                except Exception:

                    voted = vote_count = 0



                # Format date

                created = img.get("created_date")

                try:

                    date_str = created.strftime("%d %b %Y %I:%M %p") if hasattr(created, "strftime") else str(created)

                except Exception:

                    date_str = str(created)



                genre_str = img.get("genre", "") or ""

                genre_suffix = f" [#{genre_str}]" if genre_str else ""



                entry = {

                    "imageID":       image_id,

                    "imageURL":      img.get("imageURL", ""),

                    "riderID":       img.get("riderID"),

                    "fullName":      full_name,

                    "mobileNumber":  mobile,

                    "profilePic":    profile_url,

                    "likesCount":    likes_count,

                    "liked":         liked,

                    "uploadMsg":     "Image has been uploaded successfully.",

                    "date":          date_str,

                    "imageTitle":    (img.get("imageTitle") or "") + genre_suffix,

                    "commentCount":  comment_count,

                    "shareURL":      "http://cykul.in/SCoGa/activityShare.php?AM=fotolity&AI=",

                    "voted":         voted,

                    "voteCount":     vote_count,

                    "originalImage": img.get("originalImage") or "",

                    "imageStatus":   "true",

                    "imageStatusOI": "true",

                    "jury":          0,

                }

                result_data.append(entry)



            response["resultData"] = result_data

        else:

            response["resultStatus"] = "false"

            response["resultData"]   = "Sorry! no posts found."



        # Genre list

        if event_id in ("IDEALVILLAGECONFE", "HSBCPNT1015G08112022", "HSBCPNT510G08112022",

                        "HSBCPNT35G08112022", "LEGATOMELANGE2022"):

            response["genre"] = ["General", "Poster", "Painting"]

        elif event_id in ("CARELONPHOTOHUNT_ONE", "CARELONPHOTOHUNT_TWO", "CARELONPHOTOHUNT_THREE",

                          "CARELONPHOTOHUNT_FOUR", "CARELONPHOTOHUNT_FIVE", "CARELONPHOTOHUNT_SIX"):

            response["genre"] = ["Photography Hunt", "Think Green", "T-Shirt Painting"]

        elif event_id == "CARELONKIDSPROGRAMS":

            response["genre"] = ["Kid1", "Kid2", "Kid3"]



        # Swagraam labels

        if whichapp == "swagraam":

            response.update({

                "label1Enable": 1, "label1Text": "State",

                "label1Data":   ["Karnataka", "Telangana"],

                "label2Enable": 1, "label2Text": "District", "label2Data": [],

                "label3Enable": 1, "label3Text": "Taluk",    "label3Data": [],

                "label4Enable": 1, "label4Text": "City/Town/Village", "label4Data": [],

                "label5Enable": 1, "label5Text": "Category",

                "label5Data":   ["Famous Personalities", "Built Heritage", "Natural Heritage",

                                 "Art and Crafts", "Traditions and Beliefs", "Vocation Skills"],

            })



        return Response(response, status=status.HTTP_200_OK)



# ---------------------------------------------------------------------------
# Search Posts View
# ---------------------------------------------------------------------------

class SearchPostsAPIView(APIView):
    """
    POST /api/league/search/

    Equivalent of searchPosts.php
    """

    authentication_classes = []
    permission_classes     = [permissions.AllowAny]

    @extend_schema(
        tags=["Social"],
        summary="Search Posts",
        description=(
            "Search posts across swagraam or carelon/campuslife/youthforseva/lifecykul apps.\n\n"
            "**swagraam:** Searches SWG_Text_Stories UNION SWG_tagged_posts\n\n"
            "**carelon/campuslife/youthforseva/lifecykul:** Searches posts table\n\n"
            "**Filters:**\n"
            "- `label1` = state, `label2` = district, `label3` = taluk, `label4` = village\n"
            "- `label5` = tagged categories (comma-separated, uses LOCATE)\n"
            "- `openSearchValue` = free-text search across name, location, title, description\n\n"
            "**eventID empty** -> searches all rider joined leagues\n\n"
            "Returns `totalCount` + `followresultStatus` sorted by date DESC"
        ),
        request=inline_serializer(
            name="SearchPostsRequest",
            fields={
                "whichapp":        serializers.CharField(default="campuslife"),
                "riderID":         serializers.IntegerField(help_text="Rider ID"),
                "eventID":         serializers.CharField(required=False, default="", help_text="Empty = all joined leagues"),
                "departmentID":    serializers.CharField(required=False, default=""),
                "label1Value":     serializers.CharField(required=False, default="", help_text="State filter"),
                "label2Value":     serializers.CharField(required=False, default="", help_text="District filter"),
                "label3Value":     serializers.CharField(required=False, default="", help_text="Taluk filter"),
                "label4Value":     serializers.CharField(required=False, default="", help_text="Village filter"),
                "label5Value":     serializers.CharField(required=False, default="", help_text="Tagged categories (comma-separated)"),
                "openSearchValue": serializers.CharField(required=False, default="", help_text="Free-text search"),
                "page":            serializers.IntegerField(default=1, help_text="20 per page"),
            },
        ),
        responses={200: None},
        examples=[
            OpenApiExample(
                "Search by keyword",
                value={"whichapp": "campuslife", "riderID": 1001, "eventID": "", "openSearchValue": "sports", "page": 1},
                request_only=True,
            ),
            OpenApiExample(
                "Swagraam filter by state",
                value={"whichapp": "swagraam", "riderID": 1001, "eventID": "", "label1Value": "Karnataka", "label2Value": "Bengaluru Urban", "page": 1},
                request_only=True,
            ),
        ],
    )
    def post(self, request):
        from .search_service import search_posts

        d = request.data

        whichapp     = str(d.get("whichapp", "") or "").strip() or "Lifecykul"
        event_id     = str(d.get("eventID", "") or "").strip()
        department_id = str(d.get("departmentID", "") or "").strip()
        label1       = str(d.get("label1Value", "") or "").strip()
        label2       = str(d.get("label2Value", "") or "").strip()
        label3       = str(d.get("label3Value", "") or "").strip()
        label4       = str(d.get("label4Value", "") or "").strip()
        label5       = str(d.get("label5Value", "") or "").strip()
        open_search  = str(d.get("openSearchValue", "") or "").strip()

        try:
            rider_id = int(d.get("riderID") or 0)
        except (ValueError, TypeError):
            rider_id = 0

        try:
            page = int(d.get("page") or 1)
        except (ValueError, TypeError):
            page = 1

        result = search_posts(
            whichapp=whichapp,
            rider_id=rider_id,
            event_id=event_id,
            department_id=department_id,
            label1=label1, label2=label2, label3=label3, label4=label4, label5=label5,
            open_search=open_search,
            page=page,
        )

        return Response(result, status=status.HTTP_200_OK)
