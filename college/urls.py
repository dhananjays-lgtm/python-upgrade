from django.urls import path
from .views import (
    CollegeCreateAPIView,
    CollegeUpdateAPIView,
    CollegeDetailAPIView,
    CollegeByUniversityAPIView,
    CollegeDataTableAPIView,
    CollegeDeleteAPIView,
    CollegeToggleActiveAPIView,
    CollegeListAPIView,
    CollegeImportListAPIView,
    ChangeCollegeCreateAPIView
)
from .certificate_view import (
    GenerateCollegeCertificateAPIView,
    CollegeCertificateDataTableAPIView,
    GetCollegeCertificateAPIView,
    
)

urlpatterns = [
    # 1. Add College
    path('', CollegeCreateAPIView.as_view(), name='college-add'),

    # 2. Update College
    path('update/<int:id>/', CollegeUpdateAPIView.as_view(), name='college-update'),

    # 3. Get College By ID
    path('detail/<int:id>/', CollegeDetailAPIView.as_view(), name='college-detail'),

    # 4. Get All Colleges by University
    path('university/<int:university_id>/', CollegeByUniversityAPIView.as_view(), name='college-by-university'),

    # 5. College Data Table (pagination + search)
    path('datatable/', CollegeDataTableAPIView.as_view(), name='college-datatable'),

    # 6. Delete College
    path('delete/<int:id>/', CollegeDeleteAPIView.as_view(), name='college-delete'),

    # 7. Toggle Active / Deactive College
    path('toggle-active/<int:id>/', CollegeToggleActiveAPIView.as_view(), name='college-toggle-active'),
    
    path('list/', CollegeListAPIView.as_view(), name='college-list'),

    path('import/', CollegeImportListAPIView.as_view(), name='college-import'),   

    path('generatecertificate/', GenerateCollegeCertificateAPIView.as_view(), name='generatecertificate'),

    path('certificatedatatable/', CollegeCertificateDataTableAPIView.as_view(), name='certificate-datatable'),

     path('getcollegecertificate/', GetCollegeCertificateAPIView.as_view(), name='getcollegecertificate'),
     
      path('updatechangecollege/', ChangeCollegeCreateAPIView.as_view(), name='change-college'),
]
