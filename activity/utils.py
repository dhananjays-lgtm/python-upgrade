"""
activity/utils.py
Shared DB helpers for the activity app.
"""
import logging
from django.db import connection

logger = logging.getLogger(__name__)


def db_fetch_one(sql: str, params: list = None):
    try:
        with connection.cursor() as cursor:
            cursor.execute(sql, params or [])
            return cursor.fetchone()
    except Exception as exc:
        logger.error("db_fetch_one [%s]: %s", sql[:50], exc)
        return None


def db_fetch_all(sql: str, params: list = None) -> list:
    try:
        with connection.cursor() as cursor:
            cursor.execute(sql, params or [])
            cols = [c[0] for c in cursor.description]
            return [dict(zip(cols, r)) for r in cursor.fetchall()]
    except Exception as exc:
        logger.error("db_fetch_all [%s]: %s", sql[:50], exc)
        return []


def db_execute(sql: str, params: list = None) -> int:
    try:
        with connection.cursor() as cursor:
            cursor.execute(sql, params or [])
            return cursor.rowcount
    except Exception as exc:
        logger.error("db_execute [%s]: %s", sql[:50], exc)
        return 0


def format_date(dt, fmt: str = "%d %b %Y %I:%M %p") -> str:
    if not dt:
        return ""
    try:
        return dt.strftime(fmt) if hasattr(dt, "strftime") else str(dt)
    except Exception:
        return str(dt)
