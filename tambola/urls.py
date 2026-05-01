"""
tambola/urls.py  —  URL patterns for the Tambola app
"""

from django.urls import path
from .views import (
    TambolaTicketAPIView,
    CaptureStrikesAPIView,
    ClaimWinAPIView,
    ExitGameAPIView,
    TambolaWinnersAPIView,
    NumberGridAPIView,
)

app_name = "tambola"

urlpatterns = [
    # tambolaTicket.php
    path("ticket/",     TambolaTicketAPIView.as_view(),  name="tambola-ticket"),
    # captureStrikes.php
    path("strikes/",    CaptureStrikesAPIView.as_view(), name="capture-strikes"),
    # claimWin.php
    path("claim/",      ClaimWinAPIView.as_view(),       name="claim-win"),
    # exitGame.php
    path("exit/",       ExitGameAPIView.as_view(),       name="exit-game"),
    # tambolaWinners.php
    path("winners/",    TambolaWinnersAPIView.as_view(), name="tambola-winners"),
    # numberGrid.php
    path("numbergrid/", NumberGridAPIView.as_view(),     name="number-grid"),
]
