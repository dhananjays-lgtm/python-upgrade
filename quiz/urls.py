"""
quiz/urls.py — URL patterns for the Quiz app.
"""

from django.urls import path
from .views import LoadQuizMCQAPIView, SubmitQuizMCQAPIView

app_name = "quiz"

urlpatterns = [
    # loadQuizMCQ.php equivalent
    path("load/",   LoadQuizMCQAPIView.as_view(),   name="load-quiz-mcq"),
    # submitQuizMCQ.php equivalent
    path("submit/", SubmitQuizMCQAPIView.as_view(), name="submit-quiz-mcq"),
]
