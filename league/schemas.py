"""
league/schemas.py
Request serializers for drf-spectacular @extend_schema decorators.
"""
from rest_framework import serializers


class LeagueListingRequestSerializer(serializers.Serializer):
    mobileNumber = serializers.CharField(required=False, default="", help_text="Rider mobile number")
    rider_id     = serializers.IntegerField(required=False, default=0, help_text="Rider ID (skips DB lookup if provided)")
    whichapp     = serializers.CharField(default="Lifecykul", help_text="Lifecykul | carelon | ontropi | campuslife")
    page         = serializers.IntegerField(default=1, help_text="Page number (20 per page)")


class SubDepartmentsRequestSerializer(serializers.Serializer):
    eventID      = serializers.CharField(help_text="Challenge/event ID (required)")
    riderID      = serializers.IntegerField(default=0, help_text="Rider ID")
    masterLeague = serializers.IntegerField(default=0, help_text="1 = masterLeague flow, 0 = department tiles")
    whichapp     = serializers.CharField(default="Lifecykul")


class MultipleImgsVideosPostRequestSerializer(serializers.Serializer):
    riderID          = serializers.IntegerField(help_text="Rider ID (required)")
    eventID          = serializers.CharField(required=False, default="", help_text="Event/challenge ID")
    departmentID     = serializers.CharField(required=False, default="")
    label1Value      = serializers.CharField(required=False, default="")
    label2Value      = serializers.CharField(required=False, default="")
    label3Value      = serializers.CharField(required=False, default="")
    label4Value      = serializers.CharField(required=False, default="")
    otherCity        = serializers.CharField(required=False, default="")
    label5Value      = serializers.CharField(required=False, default="")
    description      = serializers.CharField(required=False, default="")
    category         = serializers.CharField(required=False, default="", help_text="'post' triggers eventID auto-resolution")
    title            = serializers.CharField(required=False, default="")
    whichapp         = serializers.CharField(default="lifecykul", help_text="carelon | swagraam | campuslife | youthforseva | lifecykul")
    saveasdraft      = serializers.IntegerField(default=0, help_text="0 = publish, 1 = draft")
    action           = serializers.CharField(required=False, default="", help_text="'update' = edit (not yet implemented)")
    postVidFiles     = serializers.ListField(child=serializers.FileField(), required=False, help_text="Video files")
    postVidThumbs    = serializers.ListField(child=serializers.FileField(), required=False, help_text="Video thumbnail files")
    postImgFiles     = serializers.ListField(child=serializers.FileField(), required=False, help_text="Image files")
    postVidDurations = serializers.ListField(child=serializers.CharField(), required=False)
    sequence         = serializers.ListField(child=serializers.CharField(), required=False)


class ScanActivityRequestSerializer(serializers.Serializer):
    eventID      = serializers.CharField(help_text="Event ID (required)")
    departmentID = serializers.CharField(required=False, default="")
    riderID      = serializers.IntegerField(help_text="Rider ID (required)")
    qrCode       = serializers.CharField(help_text="Scanned QR code value (required)")
    whichapp     = serializers.CharField(default="Lifecykul")


class FollowRequestTileRequestSerializer(serializers.Serializer):
    follower    = serializers.CharField(help_text="Follower mobile number (length > 5)")
    rider_id    = serializers.IntegerField(required=False, default=0)
    challengeID = serializers.CharField(help_text="Challenge ID to fetch members from")
    whichapp    = serializers.CharField(default="Lifecykul")


class SocialMediaContentRequestSerializer(serializers.Serializer):
    challengeID  = serializers.CharField(help_text="Challenge ID")
    departmentID = serializers.CharField(required=False, default="")
    rider_id     = serializers.IntegerField(default=0, help_text="Rider ID (for #refer# substitution)")
    tile         = serializers.ChoiceField(choices=["invite", "gosocial", "activity"], help_text="Tile type")


class SearchPeopleRequestSerializer(serializers.Serializer):
    mobileNumbers = serializers.CharField(required=False, default="", help_text="Comma-separated mobile numbers")
    follower      = serializers.CharField(help_text="Follower mobile number (length > 5)")
    whichapp      = serializers.CharField(default="Lifecykul", help_text="youthforseva | campuslife | swagraam | others")


class FetchFollowRequestsSerializer(serializers.Serializer):
    following = serializers.CharField(help_text="Mobile number receiving follow requests (required)")
    whichapp  = serializers.CharField(default="Lifecykul", help_text="campuslife2 | carelon2 | swagraam")


class FetchRewardRequestSerializer(serializers.Serializer):
    riderID  = serializers.IntegerField(help_text="Rider ID (required)")
    category = serializers.CharField(default="all", help_text="all | voucher | amount | trophy")


class LeagueDetailsRequestSerializer(serializers.Serializer):
    riderID      = serializers.IntegerField(help_text="Rider ID (required)")
    activityType = serializers.CharField(help_text="Walk | Run | Cycle | Plank | Steps | ...")
    eventID      = serializers.CharField(required=False, default="", help_text="If provided, reorder to index 0")


class MyTrophiesRequestSerializer(serializers.Serializer):
    rider_id = serializers.IntegerField(help_text="Rider ID (required)")


class ImageFeedsRequestSerializer(serializers.Serializer):
    eventID      = serializers.CharField(help_text="Event/challenge ID")
    riderID      = serializers.IntegerField(help_text="Rider ID")
    departmentID = serializers.CharField(required=False, default="")
    key          = serializers.CharField(required=False, default="", help_text="If length > 5, filters by searchID")
    searchID     = serializers.CharField(required=False, default="", help_text="Rider ID to search images for")
    whichapp     = serializers.CharField(default="Lifecykul")
    page         = serializers.IntegerField(default=1, help_text="20 per page")
