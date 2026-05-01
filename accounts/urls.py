from django.urls import path

from .adminlogin_views import (
    AdminLoginAPIView,
    AdminLogoutAPIView,
    AdminVerifyOTPAPIView,
    AdminResendOTPAPIView,
    AdminUpdatePasswordAPIView,
)
from .one50login_views import One50LoginAPIView
from .validate_otp_views import ValidateOTPAPIView
from .timeline_activities_views import TimelineActivitiesAPIView
from .save_activity_views import SaveActivityV2APIView
from .update_profile_views import UpdateProfileAPIView
from .delete_activity_views import DeleteActivityAPIView
from .update_activity_mode_views import UpdateActivityModeAPIView
from .update_privacy_views import UpdatePrivacyStatusAPIView
from .step_profile_views import StepProfileReqsAPIView
from .total_activities_views import MyTotalActivitiesAPIView

urlpatterns = [
    path('adminlogin/', AdminLoginAPIView.as_view(), name='adminlogin'),
    path('adminlogout/', AdminLogoutAPIView.as_view(), name='adminlogout'),
    path('adminverifyotp/', AdminVerifyOTPAPIView.as_view(), name='adminverifyotp'),
    path('adminresendotp/', AdminResendOTPAPIView.as_view(), name='adminresendotp'),
    path('adminupdatepassword/', AdminUpdatePasswordAPIView.as_view(), name='adminupdatepassword'),
    path('one50login/', One50LoginAPIView.as_view(), name='one50login'),
    path('validateotp/', ValidateOTPAPIView.as_view(), name='validateotp'),
    path('timelineactivities/', TimelineActivitiesAPIView.as_view(), name='timelineactivities'),
    path('saveactivity/', SaveActivityV2APIView.as_view(), name='saveactivity'),
    path('updateprofile/', UpdateProfileAPIView.as_view(), name='updateprofile'),
    path('deleteactivity/', DeleteActivityAPIView.as_view(), name='deleteactivity'),
    path('updateactivitymode/', UpdateActivityModeAPIView.as_view(), name='updateactivitymode'),
    path('updateprivacy/', UpdatePrivacyStatusAPIView.as_view(), name='updateprivacy'),
    path('stepprofile/', StepProfileReqsAPIView.as_view(), name='stepprofile'),
    path('totalactivities/', MyTotalActivitiesAPIView.as_view(), name='totalactivities'),
]
