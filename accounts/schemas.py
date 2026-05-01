"""
accounts/schemas.py

OpenAPI request/response serializers for drf-spectacular.
Used with @extend_schema decorators on all views.
"""

from rest_framework import serializers


# ─────────────────────────────────────────────
# Shared / common
# ─────────────────────────────────────────────

class SuccessFalseSerializer(serializers.Serializer):
    resultStatus = serializers.CharField(default="false")
    reportStatus = serializers.CharField()


class SuccessTrueSerializer(serializers.Serializer):
    resultStatus = serializers.CharField(default="true")
    reportStatus = serializers.CharField()


# ─────────────────────────────────────────────
# Admin Auth
# ─────────────────────────────────────────────

class AdminLoginRequestSerializer(serializers.Serializer):
    username = serializers.EmailField(help_text="Admin email address")
    password = serializers.CharField(help_text="Admin password")


class TokenPairSerializer(serializers.Serializer):
    access  = serializers.CharField()
    refresh = serializers.CharField()
    token_expiretime = serializers.DictField()


class AdminLoginResponseSerializer(serializers.Serializer):
    message = serializers.CharField()
    token   = TokenPairSerializer()
    user    = serializers.DictField()


class AdminLogoutRequestSerializer(serializers.Serializer):
    refresh = serializers.CharField(help_text="Refresh token to blacklist")


class OTPRequestSerializer(serializers.Serializer):
    email = serializers.EmailField(help_text="Admin email address")
    otp   = serializers.CharField(max_length=6, help_text="6-digit OTP")


class ResendOTPRequestSerializer(serializers.Serializer):
    email = serializers.EmailField(help_text="Admin email address")


class UpdatePasswordRequestSerializer(serializers.Serializer):
    email    = serializers.EmailField(help_text="Admin email address")
    password = serializers.CharField(help_text="New password")


# ─────────────────────────────────────────────
# one50Login
# ─────────────────────────────────────────────

class One50LoginRequestSerializer(serializers.Serializer):
    mobileNumber = serializers.CharField(help_text="User mobile number")
    code         = serializers.CharField(default="91", help_text="Country ISD code (91 for India)")
    type         = serializers.ChoiceField(
        choices=["login", "register", "issueList"],
        help_text="Operation type"
    )
    whichapp     = serializers.CharField(
        default="Lifecykul",
        help_text="App identifier: Lifecykul | campuslife | carelon | thub | swagraam | ..."
    )
    emailID      = serializers.EmailField(required=False, help_text="Required for type=register")
    issueList    = serializers.CharField(required=False, help_text="Required for type=issueList")


class One50LoginResponseSerializer(serializers.Serializer):
    resultStatus = serializers.CharField()
    reportStatus = serializers.CharField()
    timer        = serializers.CharField(default="600")
    issuesList   = serializers.ListField(child=serializers.CharField())
    filters      = serializers.DictField(required=False)
    customLeague = serializers.IntegerField(required=False)
    mobileNumber = serializers.CharField(required=False)
    reportStatusNew = serializers.CharField(required=False)


# ─────────────────────────────────────────────
# validateOTP
# ─────────────────────────────────────────────

class ValidateOTPRequestSerializer(serializers.Serializer):
    mobileNumber  = serializers.CharField(help_text="User mobile number")
    generatedOTP  = serializers.CharField(max_length=6, help_text="OTP entered by user (master: 888602, 777502, 368368)")
    type          = serializers.ChoiceField(choices=["login", "register"], help_text="login or register")
    code          = serializers.CharField(default="91", help_text="Country ISD code")
    id            = serializers.CharField(help_text="Device push token")
    os            = serializers.CharField(help_text="Device OS: Android | iOS")
    uuid          = serializers.CharField(help_text="Device UUID")
    whichapp      = serializers.CharField(default="campuslife")
    firstName     = serializers.CharField(required=False, help_text="Required for type=register")
    lastName      = serializers.CharField(required=False)
    emailID       = serializers.EmailField(required=False)
    dob           = serializers.CharField(required=False, help_text="Date of birth YYYY-MM-DD")
    location      = serializers.CharField(required=False)
    function      = serializers.CharField(required=False, help_text="Deloitte function")
    serviceline   = serializers.CharField(required=False, help_text="Deloitte service line")
    referenceCode = serializers.CharField(required=False)
    referralcode  = serializers.CharField(required=False)


class RiderDataSerializer(serializers.Serializer):
    rider_id     = serializers.CharField()
    firstName    = serializers.CharField()
    lastName     = serializers.CharField()
    mobileNumber = serializers.CharField()
    profileUrl   = serializers.CharField()
    userType     = serializers.CharField()
    gender       = serializers.CharField(required=False)
    height       = serializers.CharField(required=False)


class ValidateOTPResponseSerializer(serializers.Serializer):
    resultStatus      = serializers.CharField()
    reportStatus      = serializers.CharField()
    riderData         = RiderDataSerializer(required=False)
    login             = serializers.CharField(required=False, help_text="SHA1 hashed login token")
    duration          = serializers.IntegerField(required=False)
    profileBackground = serializers.CharField(required=False)
    removeMyAccount   = serializers.IntegerField(default=1)


# ─────────────────────────────────────────────
# Timeline Activities
# ─────────────────────────────────────────────

class TimelineActivitiesRequestSerializer(serializers.Serializer):
    rider_id     = serializers.IntegerField(help_text="Rider ID")
    user_id      = serializers.IntegerField(help_text="Logged-in user ID (for like-by-me check)")
    key          = serializers.ChoiceField(
        choices=["myActivities", "leaderBoard", "menu", "following"],
        help_text="Feed type"
    )
    activity     = serializers.CharField(
        required=False, default="",
        help_text="Filter: Walking | Running | Cycling | Plank | Steps | All | (empty)"
    )
    challengeID  = serializers.CharField(required=False, default="")
    departmentID = serializers.CharField(required=False, default="", help_text="For date-range filter")
    whichapp     = serializers.CharField(default="campuslife")
    page         = serializers.IntegerField(default=1, help_text="Page number (10 per page)")


# ─────────────────────────────────────────────
# Save Activity
# ─────────────────────────────────────────────

class SaveActivityRequestSerializer(serializers.Serializer):
    rider_id      = serializers.CharField(help_text="Rider ID")
    challengeID   = serializers.CharField(default="Myactivity", help_text="'Myactivity' for auto-resolve")
    rideMode      = serializers.CharField(help_text="Walking | Running | Cycling | Plank | Steps | ...")
    speed         = serializers.CharField(default="0")
    avgSpeed      = serializers.CharField(default="0")
    distance      = serializers.CharField(default="0", help_text="Distance in km")
    elapsedTime   = serializers.CharField(help_text="HH:MM:SS or MM:SS")
    movingTime    = serializers.CharField(help_text="HH:MM:SS or MM:SS")
    startTime     = serializers.CharField(help_text="YYYY-MM-DD HH:MM:SS")
    endTime       = serializers.CharField(help_text="YYYY-MM-DD HH:MM:SS")
    latitude      = serializers.CharField(default="[]", help_text="JSON array string")
    longitude     = serializers.CharField(default="[]", help_text="JSON array string")
    altitude      = serializers.CharField(default="[]", help_text="JSON array string")
    speedArray    = serializers.CharField(default="[]", help_text="JSON array string")
    locTime       = serializers.CharField(default="[]", help_text="JSON array string")
    pauseResumeArray = serializers.CharField(default="[]")
    activityName  = serializers.CharField(required=False, default="")
    description   = serializers.CharField(required=False, default="")
    pedSteps      = serializers.CharField(default="0")
    accessType    = serializers.CharField(default="public")
    mapRestrict   = serializers.CharField(default="no")
    dataRestrict  = serializers.CharField(default="no")
    uuid          = serializers.CharField(required=False, default="")
    deviceInfo    = serializers.CharField(required=False, default="")
    appVersion    = serializers.CharField(required=False, default="")
    aiFlag        = serializers.CharField(default="0")
    sets          = serializers.CharField(default="0")
    pace          = serializers.CharField(default="0")
    myScore       = serializers.CharField(default="0")
    whichapp      = serializers.CharField(default="campuslife")


class SaveActivityResponseSerializer(serializers.Serializer):
    resultStatus = serializers.CharField()
    reportStatus = serializers.CharField()


# ─────────────────────────────────────────────
# Update Profile
# ─────────────────────────────────────────────

class UpdateProfileRequestSerializer(serializers.Serializer):
    rider_id     = serializers.IntegerField(help_text="Rider ID (required)")
    firstName    = serializers.CharField()
    lastName     = serializers.CharField()
    displayName  = serializers.CharField(required=False, default="")
    organization = serializers.CharField(required=False, default="")
    mobileNumber = serializers.CharField()
    weight       = serializers.CharField(required=False, default="")
    height       = serializers.CharField(required=False, default="")
    gender       = serializers.ChoiceField(choices=["Male", "Female", "Other"], required=False)
    dob          = serializers.CharField(help_text="YYYY-MM-DD")
    email        = serializers.EmailField()
    country      = serializers.CharField(required=False, default="India")
    state        = serializers.CharField(required=False, default="")
    district     = serializers.CharField(required=False, default="")
    taluk        = serializers.CharField(required=False, default="")
    city         = serializers.CharField(required=False, default="")
    pincode      = serializers.CharField(required=False, default="")
    privacy      = serializers.ChoiceField(choices=["public", "private"], default="public")
    location     = serializers.CharField(required=False, default="", help_text="'Bengaluru Bagmane' auto-splits city+building")
    address      = serializers.CharField(required=False, default="")
    otherCity    = serializers.CharField(required=False, default="")
    lichessID    = serializers.CharField(required=False, default="")
    building     = serializers.CharField(required=False, default="")
    community    = serializers.CharField(required=False, default="")
    levelHide    = serializers.CharField(required=False, default="0")
    operation    = serializers.CharField(required=False, default="update")


# ─────────────────────────────────────────────
# Delete Activity
# ─────────────────────────────────────────────

class DeleteActivityRequestSerializer(serializers.Serializer):
    activityID   = serializers.CharField(help_text="Activity ID to soft-delete")
    activityMode = serializers.CharField(
        help_text="textStory | mivPosts | wordGames | Walking | Running | ..."
    )
    rider_id     = serializers.IntegerField(help_text="Rider ID (used as filter if > 0)")
    whichapp     = serializers.CharField(default="campuslife", help_text="swagraam routes to SWG_tagged_posts")


# ─────────────────────────────────────────────
# Update Activity Mode
# ─────────────────────────────────────────────

class UpdateActivityModeRequestSerializer(serializers.Serializer):
    rider_id     = serializers.IntegerField(help_text="Rider ID")
    activityID   = serializers.IntegerField(help_text="Activity ID to update")
    activityMode = serializers.CharField(help_text="New activity mode value")


# ─────────────────────────────────────────────
# Update Privacy Status
# ─────────────────────────────────────────────

class UpdatePrivacyRequestSerializer(serializers.Serializer):
    activityID    = serializers.CharField(help_text="Activity ID")
    mapRestrict   = serializers.ChoiceField(choices=["yes", "no"], default="no")
    dataRestrict  = serializers.ChoiceField(choices=["yes", "no"], default="no")
    activityName  = serializers.CharField(required=False, default="")
    description   = serializers.CharField(required=False, default="")
    flagDuplicate = serializers.ChoiceField(
        choices=["0", "1", "2"], default="0",
        help_text="0=normal, 1=duplicate(reset challengeID+name), 2=offline duplicate"
    )


# ─────────────────────────────────────────────
# Step Profile
# ─────────────────────────────────────────────

class StepProfileRequestSerializer(serializers.Serializer):
    rider_id = serializers.CharField(help_text="Rider ID (required)")
    weight   = serializers.CharField(required=False, default="")
    height   = serializers.CharField(help_text="Height in cm")
    gender   = serializers.ChoiceField(choices=["Male", "Female", "Other"])


# ─────────────────────────────────────────────
# Total Activities
# ─────────────────────────────────────────────

class TotalActivitiesRequestSerializer(serializers.Serializer):
    rider_id = serializers.IntegerField(help_text="Rider ID")


# ─────────────────────────────────────────────
# League
# ─────────────────────────────────────────────

class LeagueListingRequestSerializer(serializers.Serializer):
    mobileNumber = serializers.CharField(required=False, default="")
    rider_id     = serializers.IntegerField(required=False, default=0)
    whichapp     = serializers.CharField(default="campuslife")
    page         = serializers.IntegerField(default=1, help_text="20 per page")


class SubDepartmentsRequestSerializer(serializers.Serializer):
    eventID      = serializers.CharField(help_text="Challenge/event ID (required)")
    riderID      = serializers.IntegerField(help_text="Rider ID")
    masterLeague = serializers.IntegerField(default=0, help_text="1 to force masterLeague flow")
    whichapp     = serializers.CharField(default="campuslife")


class ScanActivityRequestSerializer(serializers.Serializer):
    eventID      = serializers.CharField(help_text="Event ID (required)")
    departmentID = serializers.CharField(required=False, default="")
    riderID      = serializers.IntegerField(help_text="Rider ID (required)")
    qrCode       = serializers.CharField(help_text="Scanned QR code value (required)")
    whichapp     = serializers.CharField(default="campuslife")


class ScanActivityResponseSerializer(serializers.Serializer):
    response     = serializers.ChoiceField(choices=["true", "false"])
    resultStatus = serializers.CharField()
    time         = serializers.CharField(required=False)
    activity     = serializers.CharField(required=False)


class FetchRewardRequestSerializer(serializers.Serializer):
    riderID  = serializers.IntegerField(help_text="Rider ID")
    category = serializers.ChoiceField(
        choices=["all", "voucher", "amount", "trophy"],
        help_text="all | voucher | amount | trophy"
    )


class LeagueDetailsRequestSerializer(serializers.Serializer):
    riderID      = serializers.IntegerField(help_text="Rider ID")
    activityType = serializers.CharField(
        help_text="Walking | Running | Cycling | Plank | Steps | ..."
    )
    eventID      = serializers.CharField(required=False, default="", help_text="If provided, reorder to first")


class ImageFeedsRequestSerializer(serializers.Serializer):
    eventID      = serializers.CharField(help_text="Event/challenge ID")
    riderID      = serializers.IntegerField(help_text="Rider ID")
    departmentID = serializers.CharField(required=False, default="")
    key          = serializers.CharField(required=False, default="")
    searchID     = serializers.CharField(required=False, default="")
    whichapp     = serializers.CharField(default="campuslife")
    page         = serializers.IntegerField(default=1, help_text="20 per page")


class FollowRequestTileRequestSerializer(serializers.Serializer):
    follower    = serializers.CharField(help_text="Follower mobile number (length > 5)")
    rider_id    = serializers.IntegerField(required=False, default=0)
    challengeID = serializers.CharField(help_text="Challenge ID to fetch members from")
    whichapp    = serializers.CharField(default="campuslife")


class SearchPeopleRequestSerializer(serializers.Serializer):
    mobileNumbers = serializers.CharField(required=False, default="")
    follower      = serializers.CharField(help_text="Follower mobile number (length > 5)")
    whichapp      = serializers.CharField(
        default="campuslife",
        help_text="youthforseva/campuslife | swagraam | others"
    )


class FetchFollowRequestsSerializer(serializers.Serializer):
    following = serializers.CharField(help_text="Mobile number receiving follow requests")
    whichapp  = serializers.ChoiceField(
        choices=["campuslife2", "carelon2", "swagraam"],
        help_text="Only supported for: campuslife2 | carelon2 | swagraam"
    )


class SocialMediaContentRequestSerializer(serializers.Serializer):
    challengeID  = serializers.CharField(help_text="Challenge ID (TESTCASES→RBL21092020, COMMUNITY*→RFGCD0221)")
    departmentID = serializers.CharField(required=False, default="")
    rider_id     = serializers.IntegerField(help_text="Rider ID (for #refer# substitution)")
    tile         = serializers.ChoiceField(
        choices=["invite", "gosocial", "activity"],
        help_text="Tile type"
    )


# ─────────────────────────────────────────────
# Tambola
# ─────────────────────────────────────────────

class TambolaBaseRequestSerializer(serializers.Serializer):
    eventID      = serializers.CharField(help_text="Challenge/event ID")
    departmentID = serializers.CharField(required=False, default="")
    riderID      = serializers.IntegerField(help_text="Rider ID")


class TambolaTicketRequestSerializer(TambolaBaseRequestSerializer):
    pass


class TambolaGameRequestSerializer(TambolaBaseRequestSerializer):
    ticketID = serializers.IntegerField(help_text="Ticket ID")
    gameID   = serializers.IntegerField(help_text="Game ID")


class CaptureStrikeRequestSerializer(TambolaGameRequestSerializer):
    number = serializers.IntegerField(help_text="Number clicked by user")
    rowID  = serializers.CharField(required=False, default="", help_text="row1 | row2 | row3")
    cellID = serializers.CharField(required=False, default="")


class ClaimWinRequestSerializer(TambolaGameRequestSerializer):
    number = serializers.IntegerField(required=False, default=0)
    rowID  = serializers.CharField(required=False, default="")
    btnID  = serializers.ChoiceField(
        choices=["JD5", "FHOUSE", "TROW", "MROW", "BROW", "QCORN"],
        help_text="Win condition button ID"
    )


class TambolaTicketResponseSerializer(serializers.Serializer):
    status      = serializers.BooleanField()
    response    = serializers.CharField()
    row1        = serializers.ListField(child=serializers.CharField(), required=False)
    row2        = serializers.ListField(child=serializers.CharField(), required=False)
    row3        = serializers.ListField(child=serializers.CharField(), required=False)
    ticketID    = serializers.IntegerField(required=False)
    gameID      = serializers.IntegerField(required=False)
    refreshTime = serializers.CharField(required=False, default="15000")
    buttons     = serializers.ListField(required=False)


# ─────────────────────────────────────────────
# Cricket
# ─────────────────────────────────────────────

class FetchPlayersRequestSerializer(serializers.Serializer):
    eventID = serializers.CharField(help_text="Event ID (required)")
    teamID  = serializers.CharField(
        required=False, default="",
        help_text="Team ID — empty = all teams sorted by stats"
    )
    type    = serializers.ChoiceField(
        choices=["batting", "bowling"],
        help_text="batting | bowling (used when teamID is empty)"
    )


# ─────────────────────────────────────────────
# Tambola
# ─────────────────────────────────────────────

class TambolaBaseSerializer(serializers.Serializer):
    eventID      = serializers.CharField(help_text="Challenge/event ID")
    departmentID = serializers.CharField(required=False, default="")
    riderID      = serializers.IntegerField(help_text="Rider ID")


class TambolaGameSerializer(TambolaBaseSerializer):
    ticketID = serializers.IntegerField(help_text="Ticket ID")
    gameID   = serializers.IntegerField(help_text="Game ID")


class CaptureStrikeSerializer(TambolaGameSerializer):
    number = serializers.IntegerField(help_text="Number clicked by user")
    rowID  = serializers.CharField(required=False, default="")
    cellID = serializers.CharField(required=False, default="")


class ClaimWinSerializer(TambolaGameSerializer):
    number = serializers.IntegerField(required=False, default=0)
    rowID  = serializers.CharField(required=False, default="")
    btnID  = serializers.ChoiceField(
        choices=["JD5", "FHOUSE", "TROW", "MROW", "BROW", "QCORN"],
        help_text="Win condition: JD5=Jaldi Five, FHOUSE=Full House, TROW=Top Row, MROW=Middle Row, BROW=Bottom Row, QCORN=Corners"
    )
