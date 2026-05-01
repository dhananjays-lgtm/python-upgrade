from django.urls import path
from .views import getLeaguemainlistAPIView,getLeagueDepartmentlistAPIView,updateLeaguemainlistAPIView,LeagueToggleActiveAPIView,DepartmentToggleActiveAPIView,ChallengeCategoryListAPIView,CreateLeagueTileAPIView,getLeagueMasterList,CreateSubLeagueTileAPIView,UploadLeagueLogoAPIView,UploadLeagueBannerAPIView,RemoveImageAPIView,LeagueDeleteAPIView,LeagueMainMoveListAPIView,LeagueSubMoveListAPIView,CreateTimelineAPIView,UpdateTimelineAPIView,getTimeLineListAPIView,ChallengeEentListAPIView,ChallengeToggleActiveAPIView,UploadTimelineImageAPIView,timelineDeleteAPIView,DepartmentCategoryListAPIView,DepartmentActivityListAPIView,UpdateDepartmentAPIView,CreateDepartmentAPIView,CreateOrUpdateAccessTileAPIView,ImportUserAccessTileAPIView,SearchRiderAPIView,AccessTileDataTableAPIView,DeleteAccessTile

urlpatterns = [
    path(
        "league/main-list/",
        getLeaguemainlistAPIView.as_view(),
        name="league-main-list"
    ),
     path(
        "department/department-list/",
        getLeagueDepartmentlistAPIView.as_view(),
        name="league-main-list"
    ),

    path(
        "league/update/<str:pk>/",
        updateLeaguemainlistAPIView.as_view(),
        name="league-update-list"
    ),


path("department/create/", CreateDepartmentAPIView.as_view()),
path("department/update/<str:pk>/", UpdateDepartmentAPIView.as_view()),



   path(
    "league/toggle-active/<str:id>/",
    LeagueToggleActiveAPIView.as_view(),
    name="league-toggle-active"
),


  path(
    "department/toggle-active/<str:id>/",
    DepartmentToggleActiveAPIView.as_view(),
    name="department-toggle-active"
),


  path(
    "league/createmainleague/",
    CreateLeagueTileAPIView.as_view(),
    name="create-league"
),


path(
    "league/createsubleague/",
    CreateSubLeagueTileAPIView.as_view(),
    name="create-subleague"
),


  path('league/category/list/', ChallengeCategoryListAPIView.as_view(), name='category-list'),
  path('league/master/list/', getLeagueMasterList.as_view(), name='master-list'),
  path('league/mainmove/list/', LeagueMainMoveListAPIView.as_view(), name='mainmove-list'),
  path('league/submove/list/', LeagueSubMoveListAPIView.as_view(), name='sumove-list'),

  path(
    "league/upload-league-logo-image/",
    UploadLeagueLogoAPIView.as_view(),
    name="upload-league-logo"
),


path(
    "createUserAccessTile/",
    CreateOrUpdateAccessTileAPIView.as_view(),
    name="createUserAccessTile"
),

path(
    "importUserAccessTile/",
    ImportUserAccessTileAPIView.as_view(),
    name="importUserAccessTile"
),

path(
    "searchRider/",
    SearchRiderAPIView.as_view(),
    name="searchRider"
),

 path('accessTile/datatable/', AccessTileDataTableAPIView.as_view(), name='accessTile-datatable'),
path(
    "delete_access_tile/<str:id>/",
    DeleteAccessTile.as_view(),
    name="delete_access_tile"
),

  path(
    "league/upload-league-banner-image/",
    UploadLeagueBannerAPIView.as_view(),
    name="upload-league-banner"
),
  path('league/remove-image/', RemoveImageAPIView.as_view(), name='Remove-Image'),
  path(
      "league/delete/<str:challengeid>/<str:category>/",
      LeagueDeleteAPIView.as_view(),
      name="league-delete"
  ),

  
#   path(
#       "league/updatemove/<str:pk>/",
#       LeagueMoveListAPIView.as_view(),
#       name="league-update-move"
#   ),


  path('department/category/list/', DepartmentCategoryListAPIView.as_view(), name='category-list'),
    path('department/activity/list/', DepartmentActivityListAPIView.as_view(), name='activity-list'),

  path(
    "timeline/createtimeline/",
    CreateTimelineAPIView.as_view(),
    name="create-timeline"
),

path(
    "timeline/updatetimeline/<str:pk>/",
    UpdateTimelineAPIView.as_view(),
    name="league-update-list"
),

 path('timeline/main-list/', getTimeLineListAPIView.as_view(), name='timeline-list'),

 path('league/challenegeevent/list/', ChallengeEentListAPIView.as_view(), name='challenge-list'),


 path('timeline/toggle-active/<int:id>/', ChallengeToggleActiveAPIView.as_view(), name='challenge-toggle-active'),


  
  path(
    "timeline/upload-timeline-image/",
    UploadTimelineImageAPIView.as_view(),
    name="upload-timeline-image"
),

 path(
      "timeline/delete/<int:id>/",
      timelineDeleteAPIView.as_view(),
      name="timeline-delete"
  ),
]
