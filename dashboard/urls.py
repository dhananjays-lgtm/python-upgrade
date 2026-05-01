from django.urls import path
from . import views,overview_views

urlpatterns = [
    path('displaycount/', views.DashboardCountAPIView.as_view(), name='dashboard-count'),
    path('overviewcount/', overview_views.OverviewCountAPIView.as_view(), name='overview-count'),
]
