from django.urls import path
from .views import (
    StaffCreateAPIView,
    StaffUpdateAPIView,
    StaffDetailAPIView,
    StaffDataTableAPIView,
    StaffListAPIView,
    StaffDeleteAPIView,
    getAllMentorUser,
    StaffToggleActiveAPIView,
    ImportStaffAPIView,
)

urlpatterns = [
        # Staff APIs
    path('add/', StaffCreateAPIView.as_view(), name='Staff-create'),
    path('update/<int:pk>/', StaffUpdateAPIView.as_view(), name='Staff-update'),
    path('detail/<int:pk>/', StaffDetailAPIView.as_view(), name='Staff-detail'),
    path('datatable/', StaffDataTableAPIView.as_view(), name='Staff-datatable'),
    path('list/', StaffListAPIView.as_view(), name='Staff-list'),
    path('mentorlist/department/<int:id_college>/<int:id_department>/', getAllMentorUser.as_view(), name='Staff-Mentorlist'),
    path('delete/<int:pk>/', StaffDeleteAPIView.as_view(), name='Staff-delete'),
    path('toggle-active/<int:pk>/', StaffToggleActiveAPIView.as_view(), name='Staff-toggle-active'),
    path('import/', ImportStaffAPIView.as_view(), name='staff-import')
 
]

