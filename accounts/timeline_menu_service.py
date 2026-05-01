"""
timeline_menu_service.py
Handles key=menu — returns per-activity summary counts/distances.
Mirrors the $key == "menu" block in timelineActivitiesV20.php.
"""

import logging
from django.db import connection

logger = logging.getLogger(__name__)

PLANK_IN_CLAUSE = (
    "'Plank','Elbow Plank','Basic Plank','Elevated Side Plank',"
    "'Plank Leg Raise','Plank Arm Reach','Side Plank',"
    "'Side Plank Knee Tuck(1)','Side Plank Leg Lift',"
    "'Side Plank Knee Tuck(2)','Reverse Plank'"
)


def _q(sql: str, params: list) -> dict:
    """Run a single-row aggregate query and return the row as a dict."""
    try:
        with connection.cursor() as cursor:
            cursor.execute(sql, params)
            columns = [col[0] for col in cursor.description]
            row = cursor.fetchone()
        return dict(zip(columns, row)) if row else {}
    except Exception as exc:
        logger.error("menu query error: %s", exc)
        return {}


def build_menu_data(rider_id: int) -> dict:
    """
    Returns activityData list + individual count keys for the menu screen.
    Mirrors all the per-activity queries in the PHP menu block.
    """
    activity_data = []
    response = {}

    # --- Walking ---
    row = _q(
        "SELECT COUNT(*) AS count, ROUND(SUM(distance),2) AS distance "
        "FROM one50activites WHERE rider_id=%s AND activityMode IN ('Walking','histogram','Steps') AND status=1",
        [rider_id],
    )
    walk_count    = int(row.get("count") or 0)
    walk_distance = str(row.get("distance") or "0")
    response["walkingCount"] = walk_count
    activity_data.append({"count": walk_count, "activity": "Walking", "distance": walk_distance, "loose": "", "points": ""})

    # --- Steps ---
    row = _q(
        "SELECT COUNT(*) AS count, ROUND(SUM(pedoCount),2) AS totalSteps "
        "FROM one50activites WHERE rider_id=%s AND activityMode IN ('Walking','histogram','Steps') AND status=1",
        [rider_id],
    )
    steps_count = int(row.get("count") or 0)
    total_steps = str(row.get("totalSteps") or "0")
    response["stepsCount"] = steps_count
    activity_data.append({"count": steps_count, "activity": "Steps", "distance": total_steps, "loose": "", "points": ""})

    # --- Running ---
    row = _q(
        "SELECT COUNT(*) AS count, ROUND(SUM(distance),2) AS distance "
        "FROM one50activites WHERE rider_id=%s AND activityMode='Running' AND status=1",
        [rider_id],
    )
    run_count    = int(row.get("count") or 0)
    run_distance = str(row.get("distance") or "0")
    response["runCount"] = run_count
    activity_data.append({"count": run_count, "activity": "Running", "distance": run_distance, "loose": "", "points": ""})

    # --- Cycling ---
    row = _q(
        "SELECT COUNT(*) AS count, ROUND(SUM(distance),2) AS distance "
        "FROM one50activites WHERE rider_id=%s AND activityMode='Cycling' AND status=1",
        [rider_id],
    )
    cycle_count    = int(row.get("count") or 0)
    cycle_distance = str(row.get("distance") or "0")
    response["cyclingCount"] = cycle_count
    activity_data.append({"count": cycle_count, "activity": "Cycling", "distance": cycle_distance, "loose": "", "points": ""})

    # --- Stair Climbing ---
    row = _q(
        "SELECT COUNT(*) AS count, ROUND(SUM(distance),0) AS steps "
        "FROM one50activites WHERE rider_id=%s AND activityMode='Stair Climbing' AND status=1",
        [rider_id],
    )
    stair_count = int(row.get("count") or 0)
    stair_steps = str(row.get("steps") or "0")
    response["stairCount"] = stair_count
    activity_data.append({"count": stair_count, "activity": "Stair Climbing", "distance": stair_steps, "loose": "", "points": ""})

    # --- Plank (all variants) ---
    row = _q(
        f"SELECT COUNT(*) AS count, SEC_TO_TIME(SUM(TIME_TO_SEC(elapsedTime))) AS duration "
        f"FROM one50activites WHERE rider_id=%s AND activityMode IN ({PLANK_IN_CLAUSE}) AND status=1",
        [rider_id],
    )
    plank_count    = int(row.get("count") or 0)
    plank_duration = str(row.get("duration") or "00:00:00")
    activity_data.append({"count": plank_count, "activity": "Plank", "distance": plank_duration, "loose": "", "points": ""})

    # --- Ashta Chamma (from leaderboardCB) ---
    row = _q(
        "SELECT matches, wins, looses FROM leaderboardCB "
        "WHERE rider_id=%s AND status=1 AND matches>0 ORDER BY wins DESC, points DESC LIMIT 1",
        [rider_id],
    )
    ashta_count  = str(row.get("matches") or "0")
    ashta_won    = str(row.get("wins") or "0")
    ashta_lost   = str(row.get("looses") or "0")
    ashta_points = str((int(row.get("wins") or 0) * 3) + (int(row.get("looses") or 0) * 1))
    activity_data.append({"count": ashta_count, "activity": "Ashta Chamma", "distance": ashta_won, "loose": ashta_lost, "points": ashta_points})

    # --- Flat Foot Squat ---
    row = _q(
        "SELECT COUNT(*) AS count, SEC_TO_TIME(SUM(TIME_TO_SEC(elapsedTime))) AS duration "
        "FROM one50activites WHERE rider_id=%s AND activityMode='Flat Foot Squat' AND status=1",
        [rider_id],
    )
    flat_count    = int(row.get("count") or 0)
    flat_duration = str(row.get("duration") or "00:00:00")
    activity_data.append({"count": flat_count, "activity": "Flat Foot Squat", "distance": flat_duration, "loose": "", "points": ""})

    # --- Surya Namaskar ---
    row = _q(
        "SELECT COUNT(*) AS count, SUM(sets) AS sets "
        "FROM one50activites WHERE rider_id=%s AND activityMode='Surya Namaskar' AND status=1",
        [rider_id],
    )
    sury_count    = int(row.get("count") or 0)
    sury_sets     = str(row.get("sets") or "0")
    activity_data.append({"count": sury_count, "activity": "Surya Namaskar", "distance": sury_sets, "loose": "", "points": ""})

    # --- Push-Ups ---
    row = _q(
        "SELECT COUNT(*) AS count, SUM(sets) AS sets "
        "FROM one50activites WHERE rider_id=%s AND activityMode='Push-Ups' AND status=1",
        [rider_id],
    )
    pus_count = int(row.get("count") or 0)
    pus_sets  = str(row.get("sets") or "0")
    activity_data.append({"count": pus_count, "activity": "Push-Ups", "distance": pus_sets, "loose": "", "points": ""})

    # --- Rubik's Cube ---
    row = _q(
        "SELECT COUNT(*) AS count, SEC_TO_TIME(SUM(TIME_TO_SEC(elapsedTime))) AS duration "
        "FROM one50activites WHERE rider_id=%s AND activityMode=\"Rubik's Cube\" AND status=1",
        [rider_id],
    )
    cube_count    = int(row.get("count") or 0)
    cube_duration = str(row.get("duration") or "00:00:00")
    activity_data.append({"count": cube_count, "activity": "Rubik's Cube", "distance": cube_duration, "loose": "", "points": ""})

    response["activityData"] = activity_data
    return response
