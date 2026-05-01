from django.urls import path
from .views import (
    ImageFeedsByUserAPIView,
    ImageFeedLikedByAPIView,
    ImageFeedsByRiderAPIView,
    ImageFeedVotesAPIView,
    ImageUploadAPIView,
)

app_name = "imagefeeds"

urlpatterns = [
    path("byuser/",  ImageFeedsByUserAPIView.as_view(),  name="imagefeeds-byuser"),
    path("likedby/", ImageFeedLikedByAPIView.as_view(),  name="imagefeeds-likedby"),
    path("byrider/", ImageFeedsByRiderAPIView.as_view(),  name="imagefeeds-byrider"),
    path("votes/",   ImageFeedVotesAPIView.as_view(),    name="imagefeeds-votes"),
    path("upload/",  ImageUploadAPIView.as_view(),       name="imagefeeds-upload"),
]
