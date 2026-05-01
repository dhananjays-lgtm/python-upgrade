from django.urls import path
from .views import (
    LikeAndCommentAPIView,
    CommentsAPIView,
    LikedNamesAPIView,
    ActivityDetailsAPIView,
    UpdateTokenAPIView,
    UpdateActivityImageAPIView,
    MyRidesUpdateAPIView,
    SearchActivityDynamicAPIView,
)

app_name = "activity"

urlpatterns = [
    path("like/",            LikeAndCommentAPIView.as_view(),    name="like-comment"),
    path("comments/",        CommentsAPIView.as_view(),           name="comments"),
    path("likednames/",      LikedNamesAPIView.as_view(),         name="liked-names"),
    path("details/",         ActivityDetailsAPIView.as_view(),    name="activity-details"),
    path("updatetoken/",     UpdateTokenAPIView.as_view(),        name="update-token"),
    path("updatemultiimage/",UpdateActivityImageAPIView.as_view(),name="update-multi-image"),
    path("myridesupdate/",   MyRidesUpdateAPIView.as_view(),      name="my-rides-update"),
    path("searchdynamic/",   SearchActivityDynamicAPIView.as_view(), name="search-dynamic"),
]
