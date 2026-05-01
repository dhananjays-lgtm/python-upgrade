"""
tambola/views.py  —  All Tambola API views
"""

import logging
from drf_spectacular.utils import extend_schema
from rest_framework import permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView
from accounts.schemas import (
    TambolaTicketRequestSerializer, CaptureStrikeRequestSerializer,
    ClaimWinRequestSerializer, TambolaGameRequestSerializer,
    TambolaTicketResponseSerializer,
)

from .services import (
    get_tambola_ticket,
    capture_strike,
    claim_win,
    exit_game,
    get_tambola_winners,
    get_number_grid,
)

logger = logging.getLogger(__name__)


def _int(val, default=0):
    try:
        return int(val or default)
    except (ValueError, TypeError):
        return default


# ---------------------------------------------------------------------------
# 1. Tambola Ticket
# ---------------------------------------------------------------------------

class TambolaTicketAPIView(APIView):
    """
    POST /api/tambola/ticket/
    Equivalent of tambola/API/tambolaTicket.php

    Params: eventID, departmentID, riderID
    """
    authentication_classes = []
    permission_classes     = [permissions.AllowAny]

    @extend_schema(
        tags=["Tambola"],
        summary="Get Tambola Ticket",
        description="Fetch or generate a Tambola ticket for the rider. Returns ticket rows, gameID, and win condition buttons.",
        request=TambolaTicketRequestSerializer,
        responses={200: TambolaTicketResponseSerializer, 400: None},
    )
    def post(self, request):
        d = request.data
        event_id = str(d.get("eventID", "") or "").strip()
        dept_id  = str(d.get("departmentID", "") or "").strip()
        rider_id = _int(d.get("riderID"))

        if not event_id:
            return Response({"status": False, "response": "eventID is required"},
                            status=status.HTTP_400_BAD_REQUEST)
        if not rider_id:
            return Response({"status": False, "response": "riderID is required"},
                            status=status.HTTP_400_BAD_REQUEST)

        return Response(get_tambola_ticket(event_id, dept_id, rider_id))


# ---------------------------------------------------------------------------
# 2. Capture Strikes
# ---------------------------------------------------------------------------

class CaptureStrikesAPIView(APIView):
    """
    POST /api/tambola/strikes/
    Equivalent of tambola/API/captureStrikes.php

    Params: eventID, departmentID, riderID, ticketID, number, rowID, cellID, gameID
    """
    authentication_classes = []
    permission_classes     = [permissions.AllowAny]

    @extend_schema(
        tags=["Tambola"],
        summary="Capture Strike",
        description="Record a number strike on the rider's Tambola ticket.",
        request=CaptureStrikeRequestSerializer,
        responses={200: None, 400: None},
    )
    def post(self, request):
        d = request.data
        challenge_id = str(d.get("eventID", "") or "").strip()
        dept_id      = str(d.get("departmentID", "") or "").strip()
        rider_id     = _int(d.get("riderID"))
        ticket_id    = _int(d.get("ticketID"))
        number       = _int(d.get("number"))
        row_num      = str(d.get("rowID", "") or "").strip()
        cell_id      = str(d.get("cellID", "") or "").strip()
        game_id      = _int(d.get("gameID"))

        if not all([challenge_id, rider_id, ticket_id, number, game_id]):
            return Response(
                {"status": False, "response": "eventID, riderID, ticketID, number, gameID are required"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        return Response(capture_strike(
            challenge_id, dept_id, rider_id,
            ticket_id, number, row_num, cell_id, game_id,
        ))


# ---------------------------------------------------------------------------
# 3. Claim Win
# ---------------------------------------------------------------------------

class ClaimWinAPIView(APIView):
    """
    POST /api/tambola/claim/
    Equivalent of tambola/API/claimWin.php

    Params: eventID, departmentID, riderID, ticketID, number, rowID, gameID, btnID
    """
    authentication_classes = []
    permission_classes     = [permissions.AllowAny]

    @extend_schema(
        tags=["Tambola"],
        summary="Claim Win",
        description="Submit a win claim for a Tambola condition (Jaldi Five, Full House, Top/Middle/Bottom Row, Corners).",
        request=ClaimWinRequestSerializer,
        responses={200: None, 400: None},
    )
    def post(self, request):
        d = request.data
        event_id  = str(d.get("eventID", "") or "").strip()
        dept_id   = str(d.get("departmentID", "") or "").strip()
        rider_id  = _int(d.get("riderID"))
        ticket_id = _int(d.get("ticketID"))
        number    = _int(d.get("number"))
        row_num   = str(d.get("rowID", "") or "").strip()
        game_id   = _int(d.get("gameID"))
        btn_id    = str(d.get("btnID", "") or "").strip()

        if not all([event_id, rider_id, ticket_id, game_id, btn_id]):
            return Response(
                {"status": False, "response": "eventID, riderID, ticketID, gameID, btnID are required"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        return Response(claim_win(
            event_id, dept_id, rider_id,
            ticket_id, number, row_num, game_id, btn_id,
        ))


# ---------------------------------------------------------------------------
# 4. Exit Game
# ---------------------------------------------------------------------------

class ExitGameAPIView(APIView):
    """
    POST /api/tambola/exit/
    Equivalent of tambola/API/exitGame.php

    Params: eventID, departmentID, riderID, ticketID, gameID
    """
    authentication_classes = []
    permission_classes     = [permissions.AllowAny]

    @extend_schema(
        tags=["Tambola"],
        summary="Exit Game",
        description="Exit the current Tambola game session for the rider.",
        request=TambolaGameRequestSerializer,
        responses={200: None, 400: None},
    )
    def post(self, request):
        d = request.data
        challenge_id = str(d.get("eventID", "") or "").strip()
        dept_id      = str(d.get("departmentID", "") or "").strip()
        rider_id     = _int(d.get("riderID"))
        ticket_id    = _int(d.get("ticketID"))
        game_id      = _int(d.get("gameID"))

        if not all([rider_id, ticket_id, game_id]):
            return Response(
                {"status": False, "response": "riderID, ticketID, gameID are required"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        return Response(exit_game(challenge_id, dept_id, rider_id, ticket_id, game_id))


# ---------------------------------------------------------------------------
# 5. Tambola Winners
# ---------------------------------------------------------------------------

class TambolaWinnersAPIView(APIView):
    """
    POST /api/tambola/winners/
    Equivalent of tambola/API/tambolaWinners.php

    Params: eventID, departmentID, riderID, ticketID, gameID
    """
    authentication_classes = []
    permission_classes     = [permissions.AllowAny]

    @extend_schema(
        tags=["Tambola"],
        summary="Tambola Winners",
        description="Fetch the list of winners for the current Tambola game.",
        request=TambolaGameRequestSerializer,
        responses={200: None, 400: None},
    )
    def post(self, request):
        d = request.data
        challenge_id = str(d.get("eventID", "") or "").strip()
        dept_id      = str(d.get("departmentID", "") or "").strip()
        rider_id     = _int(d.get("riderID"))
        ticket_id    = _int(d.get("ticketID"))
        game_id      = _int(d.get("gameID"))

        if not game_id:
            return Response(
                {"status": False, "response": "gameID is required"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        return Response(get_tambola_winners(
            challenge_id, dept_id, rider_id, ticket_id, game_id,
        ))


# ---------------------------------------------------------------------------
# 6. Number Grid
# ---------------------------------------------------------------------------

class NumberGridAPIView(APIView):
    """
    POST /api/tambola/numbergrid/
    Equivalent of tambola/API/numberGrid.php

    Params: eventID, departmentID, riderID, ticketID, gameID
    """
    authentication_classes = []
    permission_classes     = [permissions.AllowAny]

    @extend_schema(
        tags=["Tambola"],
        summary="Number Grid",
        description="Fetch the called numbers grid for the current Tambola game.",
        request=TambolaGameRequestSerializer,
        responses={200: None, 400: None},
    )
    def post(self, request):
        d = request.data
        challenge_id = str(d.get("eventID", "") or "").strip()
        dept_id      = str(d.get("departmentID", "") or "").strip()
        rider_id     = _int(d.get("riderID"))
        ticket_id    = _int(d.get("ticketID"))
        game_id      = _int(d.get("gameID"))

        if not game_id:
            return Response(
                {"status": False, "response": "gameID is required"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        return Response(get_number_grid(
            challenge_id, dept_id, rider_id, ticket_id, game_id,
        ))
