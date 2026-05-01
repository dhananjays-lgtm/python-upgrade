from django.urls import path
from .views import (
    CreateStudentAPIView, UpdateStudentAPIView, StudentDeleteAPIView,CreateUsnStudentAPIView,updatecapslockusnAPIView,
    StudentProfileDataTableAPIView, StudentToggleActiveAPIView,ImportUsnStudentAPIView,ImportStudentAPIViewstAPIView,CheckImportExcelDataStudentAPIView,UpdateProfileStudentAPIView,ImportExcelSheetChangeMobileStudentAPIView,DuplicateStudentDeleteAPIView,MentorStudentProfileDataTableAPIView,
     ImportCollectEmailContactimportAPIView,updatestudentimportusnexcelsheetAPIView,FixDeletedCollegeMychallengesAPIView
)
from .volunteering_views import (
    StudentVolunteeringSummaryAPIView,
    StudentVolunteeringDetailsAPIView,
    VolunteeringEventsListAPIView,
    ApproveCertificateAPIView
)
from .assign_views import (
    CreateAssignStudentAPIView, UpdateAssignStudentAPIView, 
    AssignStudentProfileDataTableAPIView
)

from . import student_portal_views
urlpatterns = [
    path('add/', CreateStudentAPIView.as_view(), name='student-add'),
    path('update/<int:pk>/', UpdateStudentAPIView.as_view(), name='student-update'),
    # path('<int:pk>/', StudentProfileDetailAPIView.as_view(), name='student-detail'),    
    path('datatable/', StudentProfileDataTableAPIView.as_view(), name='student-datatable'),
    path('delete/<int:pk>/', StudentDeleteAPIView.as_view(), name='student-delete'),
    path('toggle-active/<int:rider_id>/', StudentToggleActiveAPIView.as_view(), name='student-toggle'),
    path('import/', ImportStudentAPIViewstAPIView.as_view(), name='student-import'),
    path('duplicatedstudentelete/<int:pk>/', DuplicateStudentDeleteAPIView.as_view(), name='duplicatedstudentelete'),
    path('addusnstudent/', CreateUsnStudentAPIView.as_view(), name='addusnstudent'),
    path('importusnstudent/', ImportUsnStudentAPIView.as_view(), name='importusnstudent'),

    path('assignstudent/add/', CreateAssignStudentAPIView.as_view(), name='student-add'),
    path('assignstudent/update/<int:pk>/', UpdateAssignStudentAPIView.as_view(), name='student-update'), 
    path('assignstudent/datatable/', AssignStudentProfileDataTableAPIView.as_view(), name='student-datatable'),
    
    # Volunteering Tracker
    path('volunteering/summary/', StudentVolunteeringSummaryAPIView.as_view(), name='volunteering-summary'),
    path('volunteering/details/', StudentVolunteeringDetailsAPIView.as_view(), name='volunteering-details'),
    path('volunteering/events/', VolunteeringEventsListAPIView.as_view(), name='volunteering-events'),

    path('volunteering/updateapprovecertificate/', ApproveCertificateAPIView.as_view(), name='updateapprove-certificate'),

    path('journey/', student_portal_views.my_volunteer_journey, name='journey'),
    path('api/journey/', student_portal_views.volunteer_journey_api, name='journey_api'),
    path('college-events/', student_portal_views.college_events_details, name='college_events'),
    path('college-events-details/', student_portal_views.college_events_details, name='college_events_details'),
    path('api/college-events/', student_portal_views.college_events_api, name='college_events_api'),
    path('instructions/', student_portal_views.instructions, name='instructions'),
    path('verifyexceldata/', CheckImportExcelDataStudentAPIView.as_view(), name='student-import'),
    path('updateprofilestudentmissingdata/', UpdateProfileStudentAPIView.as_view(), name='updateprofilestudentmissingdata'),
    path('updatechangemobilestudent/', ImportExcelSheetChangeMobileStudentAPIView.as_view(), name='updatechangemobilestudent'),

    path('mentorstudentdatatable/', MentorStudentProfileDataTableAPIView.as_view(), name='mentorstudentdatatable'),

    path('updatecapslockusn/', updatecapslockusnAPIView.as_view(), name='updatecapslockusn'),

    path('faq/', student_portal_views.students_faq_page, name='students_faq_page'),

    path('collectemailcontactimport/', ImportCollectEmailContactimportAPIView.as_view(), name='collectemailcontactimport'),


     path('updatestudentusnexcelsheet/', updatestudentimportusnexcelsheetAPIView.as_view(), name='updatestudentusnexcelsheet'),
     path('fixdeletedcollegemychallenges/', FixDeletedCollegeMychallengesAPIView.as_view(), name='fixdeletedcollegemychallenges'),

]
