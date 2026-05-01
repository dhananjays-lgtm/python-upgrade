from django.urls import path
from .views import (
    UniversityCreateUpdateAPIView,
    UniversityUpdateAPIView,
    UniversityDetailAPIView,
    UniversityListAPIView,
    UniversityDataTableAPIView,
    UniversityDeleteAPIView,
    UniversityToggleActiveAPIView,
    UniversityImportListAPIView
)

urlpatterns = [
    path('', UniversityCreateUpdateAPIView.as_view(), name='university-add'),                     # Add University
    path('update/<int:pk>/', UniversityUpdateAPIView.as_view(), name='university-update'),   # Update University
    path('detail/<int:pk>/', UniversityDetailAPIView.as_view(), name='university-detail'),   # Get by ID
    path('list/', UniversityListAPIView.as_view(), name='university-list'),                  # All universities
    path('datatable/', UniversityDataTableAPIView.as_view(), name='university-datatable'),   # DataTable
    path('delete/<int:pk>/', UniversityDeleteAPIView.as_view(), name='university-delete'),   # Delete
    path('toggle-active/<int:pk>/', UniversityToggleActiveAPIView.as_view(), name='university-toggle-active'),  # Activate/Deactivate
    path('import/', UniversityImportListAPIView.as_view(), name='university-import'),  # import with universities
]
