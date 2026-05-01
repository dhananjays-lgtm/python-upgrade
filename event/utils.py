# event/utils.py
from django.utils import timezone
from datetime import datetime

def parse_datetime_safe(value):
    """
    Safely parse a datetime value.
    - If value is already a datetime, returns it.
    - If value is a string, tries to parse it.
    - Returns None if parsing fails or value is None.
    """
    if not value:
        return None

    if isinstance(value, datetime):
        return value

    try:
        # Try ISO format first
        return datetime.fromisoformat(value)
    except (ValueError, TypeError):
        pass

    try:
        # fallback to Django timezone-aware parsing
        from django.utils.dateparse import parse_datetime
        dt = parse_datetime(value)
        if dt:
            # If naive, make it aware using current timezone
            if timezone.is_naive(dt):
                dt = timezone.make_aware(dt, timezone.get_current_timezone())
            return dt
    except Exception:
        pass

    return None