"""
league/utils.py

Shared DB utility functions reused across league services.
"""
import logging
from django.db import connection

logger = logging.getLogger(__name__)


def fetch_one(sql: str, params: list = None):
    """Execute a SELECT and return the first row or None."""
    try:
        with connection.cursor() as cursor:
            cursor.execute(sql, params or [])
            return cursor.fetchone()
    except Exception as exc:
        logger.error("fetch_one error [%s]: %s", sql[:60], exc)
        return None


def fetch_all(sql: str, params: list = None) -> list:
    """Execute a SELECT and return all rows as list of dicts."""
    try:
        with connection.cursor() as cursor:
            cursor.execute(sql, params or [])
            cols = [c[0] for c in cursor.description]
            rows = cursor.fetchall()
        return [dict(zip(cols, row)) for row in rows]
    except Exception as exc:
        logger.error("fetch_all error [%s]: %s", sql[:60], exc)
        return []


def execute(sql: str, params: list = None) -> int:
    """Execute INSERT/UPDATE/DELETE. Returns rowcount."""
    try:
        with connection.cursor() as cursor:
            cursor.execute(sql, params or [])
            return cursor.rowcount
    except Exception as exc:
        logger.error("execute error [%s]: %s", sql[:60], exc)
        return 0


def get_rider_name(rider_id: int) -> str:
    """Fetch 'firstName lastName' from registrations."""
    row = fetch_one(
        "SELECT firstName, lastName FROM registrations WHERE rider_id=%s AND status=1 LIMIT 1",
        [rider_id],
    )
    return f"{row[0] or ''} {row[1] or ''}".strip() if row else ""


def get_rider_email(rider_id: int) -> str:
    """Fetch emailID from registrations."""
    row = fetch_one(
        "SELECT emailID FROM registrations WHERE rider_id=%s AND status=1 LIMIT 1",
        [rider_id],
    )
    return (row[0] or "").strip() if row else ""


def get_rider_whichapp(rider_id: int) -> str:
    """Fetch whichApp from registrations."""
    row = fetch_one(
        "SELECT whichApp FROM registrations WHERE rider_id=%s AND status=1 LIMIT 1",
        [rider_id],
    )
    return (row[0] or "").strip() if row else ""


def format_date(dt, fmt: str = "%d %b %Y %I:%M %p") -> str:
    """Safely format a datetime object or string."""
    if not dt:
        return ""
    try:
        if hasattr(dt, "strftime"):
            return dt.strftime(fmt)
        from datetime import datetime
        return datetime.strptime(str(dt), "%Y-%m-%d %H:%M:%S").strftime(fmt)
    except Exception:
        return str(dt)
