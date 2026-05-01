"""
cricket/views.py
Equivalent of boxCricketLeagues/fetchPlayersNew.php
POST /api/cricket/players/
"""
import logging
from django.db import connection
from drf_spectacular.utils import extend_schema
from rest_framework import permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView
from accounts.schemas import FetchPlayersRequestSerializer

logger = logging.getLogger(__name__)


def _ucfirst(s):
    s = str(s or "")
    return s[0].upper() + s[1:] if s else ""


class FetchPlayersAPIView(APIView):
    """
    POST /api/cricket/players/

    Equivalent of boxCricketLeagues/fetchPlayersNew.php

    Params:
        eventID  (str) – event ID
        teamID   (str) – team ID (empty = all teams, sorted by batting/bowling stats)
        type     (str) – "batting" | "bowling" (used when teamID is empty)

    Two flows:
        teamID provided → fetch playerIDs from boxTeam → fetch player details
        teamID empty    → fetch all teams' playerIDs → sort by runs/wickets → return ranked list
    """
    authentication_classes = []
    permission_classes     = [permissions.AllowAny]

    @extend_schema(
        tags=["Cricket"],
        summary="Fetch Cricket Players",
        description=(
            "Returns players for a box cricket event.\n\n"
            "**Two flows:**\n"
            "- `teamID` provided → returns players for that specific team\n"
            "- `teamID` empty → returns all players across all teams sorted by `batting` (runs) or `bowling` (wickets)"
        ),
        request=FetchPlayersRequestSerializer,
        responses={200: None, 400: None},
    )
    def post(self, request):
        d        = request.data
        event_id = str(d.get("eventID", "") or "")
        team_id  = str(d.get("teamID", "") or "").strip()
        ptype    = str(d.get("type", "") or "").strip()  # batting | bowling

        if not event_id:
            return Response({"response": "false", "resultStatus": "eventID is required"},
                            status=status.HTTP_400_BAD_REQUEST)

        if team_id:
            return self._fetch_by_team(event_id, team_id)
        else:
            return self._fetch_all_sorted(event_id, ptype)

    # ------------------------------------------------------------------
    def _fetch_by_team(self, event_id, team_id):
        """Fetch players for a specific team."""
        try:
            with connection.cursor() as cursor:
                cursor.execute(
                    "SELECT playerIDs FROM boxTeam WHERE eventID=%s AND teamID=%s AND status=1",
                    [event_id, team_id],
                )
                row = cursor.fetchone()
        except Exception as exc:
            logger.error("_fetch_by_team error: %s", exc)
            return Response({"response": "false", "resultStatus": "Sorry! no players found..."})

        if not row:
            return Response({"response": "false", "resultStatus": "Sorry! no players found..."})

        player_ids_csv = row[0] or ""
        if not player_ids_csv:
            return Response({"response": "false", "resultStatus": "Sorry! no players found..."})

        player_ids = [p.strip() for p in player_ids_csv.split(",") if p.strip()]
        result = []
        for pid in player_ids:
            try:
                with connection.cursor() as cursor:
                    cursor.execute(
                        "SELECT id, eventID, departmentID, teamID, playerID, firstName, lastName, "
                        "pic, mobileNumber, city, status, createdDate, role AS organization, role "
                        "FROM boxPlayers WHERE playerID=%s AND status=1 ORDER BY firstName ASC",
                        [pid],
                    )
                    cols = [c[0] for c in cursor.description]
                    prow = cursor.fetchone()
                if prow:
                    item = dict(zip(cols, prow))
                    if not item.get("organization"):
                        item["organization"] = ""
                    item["firstName"] = _ucfirst(item.get("firstName", ""))
                    item["eventID"]   = event_id
                    result.append(item)
            except Exception as exc:
                logger.warning("player fetch error for %s: %s", pid, exc)

        if result:
            return Response({"response": "true", "resultStatus": result})
        return Response({"response": "false", "resultStatus": "Sorry! no players found..."})

    # ------------------------------------------------------------------
    def _fetch_all_sorted(self, event_id, ptype):
        """Fetch all players across all teams, sorted by batting/bowling stats."""
        # Collect all unique playerIDs from all teams
        try:
            with connection.cursor() as cursor:
                cursor.execute(
                    "SELECT playerIDs FROM boxTeam WHERE eventID=%s AND status=1",
                    [event_id],
                )
                rows = cursor.fetchall()
        except Exception as exc:
            logger.error("_fetch_all_sorted teams error: %s", exc)
            return Response({"response": "false", "resultStatus": "Data not found"})

        all_player_ids = []
        for row in rows:
            for pid in (row[0] or "").split(","):
                pid = pid.strip()
                if pid:
                    all_player_ids.append(pid)
        final_player_ids = list(dict.fromkeys(all_player_ids))  # unique, preserve order

        if not final_player_ids:
            return Response({"response": "false", "resultStatus": "Data not found"})

        # Fetch stats per player
        player_scores = {}
        for pid in final_player_ids:
            try:
                with connection.cursor() as cursor:
                    if ptype == "batting":
                        cursor.execute(
                            "SELECT SUM(runScored) AS runScore FROM boxBattingScorecard "
                            "WHERE eventID=%s AND playerID=%s AND status=1",
                            [event_id, pid],
                        )
                    else:  # bowling
                        cursor.execute(
                            "SELECT SUM(wickets) AS wickets FROM boxBowlingScorecard "
                            "WHERE eventID=%s AND playerID=%s AND status=1",
                            [event_id, pid],
                        )
                    row = cursor.fetchone()
                val = int(row[0] or 0) if row else 0
                player_scores[pid] = str(max(val, 0))
            except Exception as exc:
                logger.warning("stats error for player %s: %s", pid, exc)
                player_scores[pid] = "0"

        # Sort descending by score
        sorted_players = sorted(player_scores.items(), key=lambda x: int(x[1]), reverse=True)

        result = []
        for pid, score in sorted_players:
            try:
                with connection.cursor() as cursor:
                    cursor.execute(
                        "SELECT id, eventID, departmentID, teamID, playerID, firstName, lastName, "
                        "pic, mobileNumber, city, status, createdDate, role AS organization, "
                        "organization AS org, role FROM boxPlayers WHERE status=1 AND playerID=%s",
                        [pid],
                    )
                    cols = [c[0] for c in cursor.description]
                    prow = cursor.fetchone()
                if not prow:
                    continue
                item = dict(zip(cols, prow))

                # Team name lookup
                try:
                    with connection.cursor() as cursor:
                        cursor.execute(
                            "SELECT teamName FROM boxTeam WHERE FIND_IN_SET(%s, playerIDs) "
                            "AND status=1 AND eventID=%s",
                            [pid, event_id],
                        )
                        trow = cursor.fetchone()
                    item["teamName"] = _ucfirst(trow[0]) if trow else ""
                except Exception:
                    item["teamName"] = ""

                if not item.get("organization"):
                    item["organization"] = ""
                item["firstName"] = _ucfirst(item.get("firstName", ""))
                item["city"]      = _ucfirst(item.get("org", ""))  # real organization
                item["eventID"]   = event_id
                result.append(item)
            except Exception as exc:
                logger.warning("player profile error for %s: %s", pid, exc)

        if result:
            return Response({"response": "true", "resultStatus": result})
        return Response({"response": "false", "resultStatus": "Data not found"})
