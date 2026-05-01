from django.urls import path
from .views import StairClimbingLoginAPIView, StairClimbingChallengeAPIView, StairClimbingUpdateFloorAPIView

app_name = "stairclimbing"

urlpatterns = [
    path("login/",     StairClimbingLoginAPIView.as_view(),     name="sc-login"),
    path("challenge/", StairClimbingChallengeAPIView.as_view(), name="sc-challenge"),
    path("updatefloor/", StairClimbingUpdateFloorAPIView.as_view(), name="sc-updatefloor"),
]
