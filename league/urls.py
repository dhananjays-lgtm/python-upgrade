from django.urls import path
from .views import (
    LeagueListingAPIView,
    LeagueListingCarelonAPIView,
    LeagueListingOntropiAPIView,
    LeagueListingCampuslifeAPIView,
    SubDepartmentsAPIView,
    MultipleImgsVideosPostAPIView,
    ScanActivitiesAPIView,
    FollowRequestTileAPIView,
    SocialMediaContentAPIView,
    SearchPeopleV2APIView,
    FetchFollowRequestsAPIView,
    FetchRewardDataAPIView,
    FetchLeagueDetailsAPIView,
    MyTrophiesAPIView,
    ImageFeedsPNV2APIView,
    SearchPostsAPIView,
)

app_name = "league"

urlpatterns = [
    path('listing/', LeagueListingAPIView.as_view(), name='league-listing'),
    path('listing/carelon/',    LeagueListingCarelonAPIView.as_view(),    name='league-listing-carelon'),
    path('listing/ontropi/',    LeagueListingOntropiAPIView.as_view(),    name='league-listing-ontropi'),
    path('listing/campuslife/', LeagueListingCampuslifeAPIView.as_view(), name='league-listing-campuslife'),
    path('subdepartments/', SubDepartmentsAPIView.as_view(), name='subdepartments'),
    path('post/', MultipleImgsVideosPostAPIView.as_view(), name='multiple-imgs-videos-post'),
    path('scan/', ScanActivitiesAPIView.as_view(), name='scan-activities'),
    path('follow/requesttile/', FollowRequestTileAPIView.as_view(), name='follow-request-tile'),
    path('follow/searchpeople/', SearchPeopleV2APIView.as_view(), name='search-people'),
    path('follow/requests/', FetchFollowRequestsAPIView.as_view(), name='fetch-follow-requests'),
    path('socialmedia/content/', SocialMediaContentAPIView.as_view(), name='social-media-content'),
    path('rewards/', FetchRewardDataAPIView.as_view(), name='fetch-reward-data'),
    path('details/', FetchLeagueDetailsAPIView.as_view(), name='fetch-league-details'),
    path('trophies/', MyTrophiesAPIView.as_view(), name='my-trophies'),
    path('imagefeeds/', ImageFeedsPNV2APIView.as_view(), name='image-feeds'),
    path('search/', SearchPostsAPIView.as_view(), name='search-posts'),
]
