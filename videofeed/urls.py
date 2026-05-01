from django.urls import path
from .views import JuryQuestionsAPIView, JuryResultSubmitAPIView

app_name = "videofeed"

urlpatterns = [
    path("juryquestions/", JuryQuestionsAPIView.as_view(),   name="jury-questions"),
    path("jurysubmit/",    JuryResultSubmitAPIView.as_view(), name="jury-submit"),
]
