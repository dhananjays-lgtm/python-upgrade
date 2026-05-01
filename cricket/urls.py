from django.urls import path
from .views import FetchPlayersAPIView

app_name = "cricket"

urlpatterns = [
    path("players/", FetchPlayersAPIView.as_view(), name="fetch-players"),
]
