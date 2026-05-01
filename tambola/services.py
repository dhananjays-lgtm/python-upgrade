"""
tambola/services.py

All business logic for the Tambola app.
Covers: tambolaTicket, captureStrikes, claimWin, exitGame, tambolaWinners, numberGrid

Shared DB helpers are defined once and reused across all service functions.
"""

import logging
import requests
from django.db import connection
from django.utils import timezone

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

TICKET_STATUS_ACTIVE = 1
TICKET_STATUS_EXITED = 3
REFRESH_TIME = "15000"
REFRESH_FAST = "1"

CLAIM_CARD_IMAGES = {
    "JD5":   "img/Tambola-Milestone-Card-Jaldi5-Winner(784x500).jpg",
    "TROW":  "img/Tambola-Milestone-Card-Top-Row-Winner-V2(784x500).jpg",
    "MROW":  "img/Tambola-Milestone-Card-Middle-Row-Winner-V2(784x500).jpg",
    "BROW":  "img/Tambola-Milestone-Card-Bottom-Row-Winner-V2(784x500).jpg",
    "QCORN": "img/Tambola-Milestone-Card-Corners-Winner-V2(784x500).jpg",
}

CLAIM_TYPES = {
    "JD5":   "Jaldifive",
    "TROW":  "toprow",
    "MROW":  "middlerow",
    "BROW":  "bottomrow",
    "QCORN": "corners",
}

MIN_STRIKES = {
    "JD5": 5, "FHOUSE": 15, "TROW": 5, "MROW": 5, "BROW": 5, "QCORN": 4,
}

WIN_TEXT = {
    "JD5":    "{name} has won the Jaldi Five",
    "QCORN":  "{name} has claimed the Corners",
    "TROW":   "{name} has won the Top row",
    "BROW":   "{name} has won the Bottom row",
    "MROW":   "{name} has won the Middle row",
    "FHOUSE": "{name} has won the Full House",
}

TAMBOLA_BUTTONS = [
    {"btnID": "JD5",    "text": "Jaldi Five",  "enableCount": "5"},
    {"btnID": "FHOUSE", "text": "Full House",   "enableCount": "15"},
    {"btnID": "TROW",   "text": "Top Row",      "enableCount": ""},
    {"btnID": "MROW",   "text": "Middle Row",   "enableCount": ""},
    {"btnID": "BROW",   "text": "Bottom Row",   "enableCount": ""},
    {"btnID": "QCORN",  "text": "Corners",      "enableCount": ""},
]

CREATE_CLAIM_CARDS_URL = "https://cykul.in/app/lifeCykul/tambola/createClaimCards.php"


# ---------------------------------------------------------------------------
# Shared DB helpers
# ---------------------------------------------------------------------------

def _parse_row(csv_value):
    return [v.strip() for v in str(csv_value).split(",")]


def _get_game_id(event_id):
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT gameID FROM tambolaGames WHERE challengeID=%s AND status=1 LIMIT 1",
                [event_id],
            )
            row = cursor.fetchone()
        return int(row[0]) if row else None
    except Exception as exc:
        logger.error("_get_game_id: %s", exc)
        return None


def _get_ticket(rider_id, ticket_id):
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT ticketID,row1,row2,row3,status FROM tambolaTickets "
                "WHERE riderID=%s AND ticketID=%s AND status=1 LIMIT 1",
                [rider_id, ticket_id],
            )
            row = cursor.fetchone()
        if row:
            return {"ticketID": int(row[0]), "row1": _parse_row(row[1] or ""),
                    "row2": _parse_row(row[2] or ""), "row3": _parse_row(row[3] or ""),
                    "status": int(row[4])}
    except Exception as exc:
        logger.error("_get_ticket: %s", exc)
    return None


def _get_ticket_by_game(rider_id, game_id):
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT ticketID,row1,row2,row3,status FROM tambolaTickets "
                "WHERE riderID=%s AND gameID=%s AND status=1 LIMIT 1",
                [rider_id, game_id],
            )
            row = cursor.fetchone()
        if row:
            return {"ticketID": int(row[0]), "row1": _parse_row(row[1] or ""),
                    "row2": _parse_row(row[2] or ""), "row3": _parse_row(row[3] or ""),
                    "status": int(row[4])}
    except Exception as exc:
        logger.error("_get_ticket_by_game: %s", exc)
    return None


def _get_struck_numbers(rider_id, game_id, ticket_id):
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT GROUP_CONCAT(struckValue) FROM tambolaCapturedStrikes "
                "WHERE riderID=%s AND gameID=%s AND status=1 AND ticketID=%s",
                [rider_id, game_id, ticket_id],
            )
            row = cursor.fetchone()
        if row and row[0]:
            return [v.strip() for v in str(row[0]).split(",") if v.strip()]
    except Exception as exc:
        logger.error("_get_struck_numbers: %s", exc)
    return []


def _get_struck_count(rider_id, ticket_id):
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT COUNT(id) FROM tambolaCapturedStrikes "
                "WHERE riderID=%s AND ticketID=%s AND status=1",
                [rider_id, ticket_id],
            )
            row = cursor.fetchone()
        return int(row[0]) if row else 0
    except Exception as exc:
        logger.error("_get_struck_count: %s", exc)
        return 0


def _is_already_claimed(game_id, btn_id):
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT COUNT(*) FROM tambolaWinners "
                "WHERE gameID=%s AND winningPointID=%s AND status=1",
                [game_id, btn_id],
            )
            row = cursor.fetchone()
        return bool(row and int(row[0]) > 0)
    except Exception as exc:
        logger.error("_is_already_claimed: %s", exc)
        return False


def _insert_winner(game_id, ticket_id, rider_id, btn_id, claim_card_id=""):
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                "INSERT INTO tambolaWinners "
                "(gameID,ticketID,riderID,winningPointID,status,createdDate,claimCardID) "
                "VALUES (%s,%s,%s,%s,1,%s,%s)",
                [game_id, ticket_id, rider_id, btn_id, timezone.now(), claim_card_id],
            )
        return True
    except Exception as exc:
        logger.error("_insert_winner: %s", exc)
        return False


def _get_rider_name(rider_id):
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT CONCAT(firstName,' ',lastName) FROM registrations "
                "WHERE rider_id=%s AND status=1 LIMIT 1",
                [rider_id],
            )
            row = cursor.fetchone()
        return (row[0] or "").strip() if row else ""
    except Exception as exc:
        logger.warning("_get_rider_name: %s", exc)
    return ""


def _get_corners(row1, row3):
    top    = [v for v in row1 if v and v != "0"]
    bottom = [v for v in row3 if v and v != "0"]
    if not top or not bottom:
        return []
    return [top[0], top[-1], bottom[0], bottom[-1]]


def _get_all_winners(game_id):
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT winningPointID,riderID,claimCardID FROM tambolaWinners "
                "WHERE gameID=%s AND status=1",
                [game_id],
            )
            rows = cursor.fetchall()
        return [{"winningPointID": r[0], "riderID": r[1], "claimCardID": r[2] or ""} for r in rows]
    except Exception as exc:
        logger.error("_get_all_winners: %s", exc)
        return []


def _call_create_claim_cards(game_id, event_id, rider_id, timeline_card, claim_type):
    try:
        resp = requests.post(
            CREATE_CLAIM_CARDS_URL,
            data={"gameID": game_id, "eventID": event_id, "riderID": rider_id,
                  "timelineCard": timeline_card, "claimtype": claim_type},
            timeout=10,
        )
        return resp.text.strip()
    except Exception as exc:
        logger.warning("_call_create_claim_cards: %s", exc)
        return ""


# ---------------------------------------------------------------------------
# 1. tambolaTicket
# ---------------------------------------------------------------------------

def get_tambola_ticket(event_id, department_id, rider_id):
    response = {}
    game_id  = _get_game_id(event_id)
    if game_id is None:
        response["status"]   = False
        response["response"] = "The game is yet to start. Stay tuned!"
        response["buttons"]  = TAMBOLA_BUTTONS
        return response

    ticket = _get_ticket_by_game(rider_id, game_id)
    if ticket is None:
        response["status"]   = False
        response["response"] = "The game is yet to start. Stay tuned!"
        response["buttons"]  = TAMBOLA_BUTTONS
        return response

    if ticket["status"] == TICKET_STATUS_ACTIVE:
        response["status"]      = True
        response["response"]    = "Ticket fetching successful!"
        response["row1"]        = ticket["row1"]
        response["row2"]        = ticket["row2"]
        response["row3"]        = ticket["row3"]
        response["ticketID"]    = ticket["ticketID"]
        response["gameID"]      = game_id
        response["refreshTime"] = REFRESH_TIME
    elif ticket["status"] == TICKET_STATUS_EXITED:
        response["status"]   = False
        response["response"] = "You have exited from the game. Please wait for the next game."
    else:
        response["status"]   = False
        response["response"] = "The game is yet to start. Stay tuned!"

    response["buttons"] = TAMBOLA_BUTTONS
    return response


# ---------------------------------------------------------------------------
# 2. captureStrikes
# ---------------------------------------------------------------------------

def capture_strike(challenge_id, department_id, rider_id,
                   ticket_id, number, row_num, cell_id, game_id):
    response = {"refreshTime": "0"}

    # Verify number was called
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT randNum FROM tambolaNumCalled "
                "WHERE challengeID=%s AND gameID=%s AND status=1 AND randNum=%s LIMIT 1",
                [challenge_id, game_id, number],
            )
            row = cursor.fetchone()
        confirmed = int(row[0]) if row else None
    except Exception as exc:
        logger.error("captureStrikes verify: %s", exc)
        confirmed = None

    if confirmed != number:
        response["status"]   = False
        response["response"] = "Clicked number did not match with the number called."
        return response

    # Insert strike
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                "INSERT INTO tambolaCapturedStrikes "
                "(challengeID,gameID,riderID,ticketID,rowID,struckValue,status,createdDate) "
                "VALUES (%s,%s,%s,%s,%s,%s,1,%s)",
                [challenge_id, game_id, rider_id, ticket_id, row_num, number, timezone.now()],
            )
        inserted = True
    except Exception as exc:
        logger.error("captureStrikes insert: %s", exc)
        inserted = False

    if not inserted:
        response["status"]   = False
        response["response"] = "Click capture failed!"
        return response

    response["status"]   = True
    response["response"] = "Click captured successfully!"

    ticket = _get_ticket(rider_id, ticket_id)
    if not ticket:
        return response

    row1    = ticket["row1"]
    row2    = ticket["row2"]
    row3    = ticket["row3"]
    corners = _get_corners(row1, row3)

    user_row     = _get_struck_numbers(rider_id, game_id, ticket_id)
    struck_count = _get_struck_count(rider_id, ticket_id)

    # Enable buttons based on completions
    buttons = []
    nz = {"0", ""}
    if struck_count >= 5:
        if len(set(row1) - nz & set(user_row)) >= 5:
            buttons.append({"btnID": "TROW", "enable": 1})
        if len(set(row2) - nz & set(user_row)) >= 5:
            buttons.append({"btnID": "MROW", "enable": 1})
        if len(set(row3) - nz & set(user_row)) >= 5:
            buttons.append({"btnID": "BROW", "enable": 1})
    if struck_count >= 4:
        if len(set(corners) - nz & set(user_row)) >= 4:
            buttons.append({"btnID": "QCORN", "enable": 1})
    if buttons:
        response["buttons"] = buttons

    # Existing winners → claims
    winners  = _get_all_winners(game_id)
    claims   = []
    two_rows = 0
    for w in winners:
        wpt  = w["winningPointID"]
        name = _get_rider_name(w["riderID"])
        text = WIN_TEXT.get(wpt, "{name} has won").format(name=name)
        if wpt in ("TROW", "MROW", "BROW"):
            two_rows += 1
        claims.append({"text": text, "activityID": w["claimCardID"], "userID": w["riderID"]})

    if two_rows >= 2:
        response["refreshTime"] = REFRESH_FAST
    if claims:
        response["giveShabshEnable"] = "1"
    response["activities"] = claims
    return response


# ---------------------------------------------------------------------------
# 3. claimWin
# ---------------------------------------------------------------------------

def claim_win(event_id, department_id, rider_id,
              ticket_id, number, row_num, game_id, btn_id):
    ticket = _get_ticket(rider_id, ticket_id)
    if not ticket:
        return {"status": False, "response": "Ticket not found."}

    row1    = ticket["row1"]
    row2    = ticket["row2"]
    row3    = ticket["row3"]
    corners = _get_corners(row1, row3)
    all_nums = [v for v in row1 + row2 + row3 if v and v != "0"]

    user_row     = _get_struck_numbers(rider_id, game_id, ticket_id)
    struck_count = _get_struck_count(rider_id, ticket_id)

    if struck_count < MIN_STRIKES.get(btn_id, 5):
        return {"status": False, "response": "Claim failed!"}

    if _is_already_claimed(game_id, btn_id):
        return {"status": False, "response": "Claim failed!"}

    nz = {"0", ""}
    valid = False
    if btn_id == "JD5":
        valid = True
    elif btn_id == "FHOUSE":
        valid = len(set(all_nums) & set(user_row)) >= 15
    elif btn_id == "TROW":
        valid = len(set(row1) - nz & set(user_row)) >= 5
    elif btn_id == "MROW":
        valid = len(set(row2) - nz & set(user_row)) >= 5
    elif btn_id == "BROW":
        valid = len(set(row3) - nz & set(user_row)) >= 5
    elif btn_id == "QCORN":
        valid = len(set(corners) - nz & set(user_row)) >= 4

    if not valid:
        return {"status": False, "response": "Claim failed!"}

    claim_card_id = ""
    if btn_id in CLAIM_CARD_IMAGES:
        claim_card_id = _call_create_claim_cards(
            game_id, event_id, rider_id,
            CLAIM_CARD_IMAGES[btn_id], CLAIM_TYPES[btn_id],
        )

    inserted = _insert_winner(game_id, ticket_id, rider_id, btn_id, claim_card_id)
    if inserted:
        return {"status": True, "response": "Claim Successful"}
    return {"status": False, "response": "Claim failed!"}


# ---------------------------------------------------------------------------
# 4. exitGame
# ---------------------------------------------------------------------------

def exit_game(challenge_id, department_id, rider_id, ticket_id, game_id):
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                "UPDATE tambolaTickets SET status=3 "
                "WHERE ticketID=%s AND riderID=%s AND gameID=%s AND status=1",
                [ticket_id, rider_id, game_id],
            )
            affected = cursor.rowcount
        if affected > 0:
            return {"status": True,  "response": "Exited the game successfully!"}
        return {"status": False, "response": "Exiting the game failed!"}
    except Exception as exc:
        logger.error("exit_game: %s", exc)
        return {"status": False, "response": "Exiting the game failed!"}


# ---------------------------------------------------------------------------
# 5. tambolaWinners
# ---------------------------------------------------------------------------

def get_tambola_winners(challenge_id, department_id, rider_id, ticket_id, game_id):
    winners_raw = _get_all_winners(game_id)
    winner_map  = {"FHOUSE": "-", "JD5": "-", "TROW": "-",
                   "MROW": "-", "BROW": "-", "QCORN": "-"}
    game_over   = False

    for w in winners_raw:
        wpt  = w["winningPointID"]
        name = _get_rider_name(w["riderID"]) or "-"
        if wpt in winner_map:
            winner_map[wpt] = name
        if wpt == "FHOUSE":
            game_over = True

    winners_list = [
        {"text": "Jaldi Five",  "winner": winner_map["JD5"]},
        {"text": "Corners",     "winner": winner_map["QCORN"]},
        {"text": "Full House",  "winner": winner_map["FHOUSE"]},
        {"text": "Top Row",     "winner": winner_map["TROW"]},
        {"text": "Middle Row",  "winner": winner_map["MROW"]},
        {"text": "Bottom Row",  "winner": winner_map["BROW"]},
    ]

    if winners_raw:
        return {
            "status":   True,
            "response": "Game Over",
            "winners":  winners_list,
            "gameOver": {"status": 1, "text": "Game Over"} if game_over
                        else {"status": 0, "text": "Game is still on!"},
        }
    return {
        "status":   False,
        "response": "Game is still on.",
        "winners":  winners_list,
    }


# ---------------------------------------------------------------------------
# 6. numberGrid
# ---------------------------------------------------------------------------

def get_number_grid(challenge_id, department_id, rider_id, ticket_id, game_id):
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT randNum FROM tambolaNumCalled WHERE gameID=%s AND status=1",
                [game_id],
            )
            rows = cursor.fetchall()
        if rows:
            return {"status": True, "numbers": [int(r[0]) for r in rows]}
        return {"status": False, "response": "Yet to start"}
    except Exception as exc:
        logger.error("get_number_grid: %s", exc)
        return {"status": False, "response": "Yet to start"}
