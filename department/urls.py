from django.urls import path
from . import views

urlpatterns = [
    # 1. Add Department
    path('', views.DepartmentCreateAPIView.as_view(), name='department-create'),

    # 2. Update Department
    path('update/<int:id_department>/', views.DepartmentUpdateAPIView.as_view(), name='department-update'),

    # 3. Get Department By ID
    path('detail/<int:pk>/', views.DepartmentDetailAPIView.as_view(), name='department-detail'),

    # 4. Department Data Table (pagination + search)
    path('datatable/', views.DepartmentDataTableAPIView.as_view(), name='department-datatable'),

    # 5. Get All Department List (active only)
    path('list/', views.DepartmentListAPIView.as_view(), name='department-list'),

    # 6. Delete Department
    path('delete/<int:pk>/', views.DepartmentDeleteAPIView.as_view(), name='department-delete'),

    # 7. Toggle Active / Deactive Department
    path('toggle-active/<int:pk>/', views.DepartmentToggleActiveAPIView.as_view(), name='department-toggle-active'),

    # 8. Get All Departments by College
    path('college/<int:college_id>/', views.DepartmentByCollegeAPIView.as_view(), name='department-by-college'),

    path('import/', views.DepartmentImportListAPIView.as_view(), name='department-import'),    
    

    path('updatechangedepartment/', views.UpdateChangeDepartment.as_view(), name='change-department'),
]
