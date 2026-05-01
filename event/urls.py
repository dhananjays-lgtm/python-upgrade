from django.urls import path
from . import event_views, eventcategory_views, event_info_views

app_name = "events"  # <-- important for namespace if needed

urlpatterns = [
    # Event Info Webview (public page for app)
    path('event-info/', event_info_views.event_info, name='event-info'),


    # 1. Add event
    path('', event_views.EventCreateAPIView.as_view(), name='event-create'),
    path('update/<str:id>/', event_views.EventUpdateAPIView.as_view(), name='event-update'),
    path('detail/<int:pk>/', event_views.EventDetailAPIView.as_view(), name='event-detail'),
    path('datatable/', event_views.EventDataTableAPIView.as_view(), name='event-datatable'),
    path('list/', event_views.EventListAPIView.as_view(), name='event-list'),
    path('delete/<str:eventID>/', event_views.EventDeleteAPIView.as_view(), name='event-delete'),
    path('toggle-active/<int:pk>/', event_views.EventToggleActiveAPIView.as_view(), name='event-toggle-active'),  
    path('import/', event_views.EventImportListAPIView.as_view(), name='event-import'),    
    path('checkinandcheckoutdatatable/', event_views.EventVolunteeringListAPIView.as_view(), name='checkinandcheckoutdatatable'),

    # Event Locations
    path('locations/events/', event_views.EventLocationListAPIView.as_view(), name='event-location-events'),
    path('locations/datatable/', event_views.EventLocationDataTableAPIView.as_view(), name='event-location-datatable'),
    path('locations/create/', event_views.EventLocationCreateAPIView.as_view(), name='event-location-create'),
    path('locations/update/<int:pk>/', event_views.EventLocationUpdateAPIView.as_view(), name='event-location-update'),
    path('locations/delete/<int:pk>/', event_views.EventLocationDeleteAPIView.as_view(), name='event-location-delete'),
    path('locations/byevent/', event_views.EventLocationsByEventAPIView.as_view(), name='event-locations-by-event'),

    #2. Event category
   
    path('eventcategory/',eventcategory_views.EventCategoryCreateAPIView.as_view(), name='eventcategorycreate'),
    path('eventcategory/<int:pk>/',eventcategory_views.EventCategoryUpdateAPIView.as_view(), name='eventcategoryupdate'),
    path('eventcategory/detail/<int:pk>/',eventcategory_views.EventCategoryDetailAPIView.as_view(), name='eventcategorydetail'),
    path('eventcategory/list/',eventcategory_views.EventCategoryListAPIView.as_view(), name='eventcategorylist'),
    path('eventcategory/datatable/',eventcategory_views.EventCategoryDataTableAPIView.as_view(), name='eventcategorydatatable'),
    path('eventcategory/delete/<int:pk>/',eventcategory_views.EventCategoryDeleteAPIView.as_view(), name='eventcategorydelete'),
    path('eventcategory/toggle-active/<int:pk>/',eventcategory_views.EventCategoryToggleActiveAPIView.as_view(), name='eventcategorytoggle-active'),    
    path('eventcategory/import/', eventcategory_views.EventCategoryImportListAPIView.as_view(), name='eventcategory-import'),  
    path('eventcategory/college/',eventcategory_views.EventCategoryCollegeListAPIView.as_view(), name='eventcategorycollegelist'),  

    path('updateimagetiles/<str:id>/', event_views.EventImageTilesUpdateAPIView.as_view(), name='updateimagetiles'),

    # Cron job — auto logout
    path('cron/auto-without-logout/', event_views.EventAutoLogoutCronAPIView.as_view(), name='auto-without-logout'),
]
