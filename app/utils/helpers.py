# app/utils/helpers.py
from datetime import datetime, date, time

def parse_datetime(dt_str):
    """
    Parses a string into a datetime.datetime object, handling various formats.
    Returns None if parsing fails or input is empty/None.
    """
    if not dt_str:
        return None
    dt_str = str(dt_str).strip()
    if not dt_str:
        return None

    formats = [
        "%Y-%m-%d %H:%M:%S",  # e.g., "2025-10-23 10:06:06"
        "%Y-%m-%d %H:%M",     # e.g., "2025-10-23 10:06"
        "%y/%m/%d %H:%M",     # e.g., "22/10/25 4:15" (from frontend sample)
        "%Y-%m-%d",           # Fallback for date-only if passed
        "%y/%m/%d",           # Fallback for date-only if passed
    ]
    for fmt in formats:
        try:
            return datetime.strptime(dt_str, fmt)
        except ValueError:
            continue
    return None

def parse_date(date_str):
    """
    Parses a string into a datetime.date object, handling various formats.
    Returns None if parsing fails or input is empty/None.
    """
    if not date_str:
        return None
    date_str = str(date_str).strip()
    if not date_str:
        return None

    formats = [
        "%Y-%m-%d",  # e.g., "2025-10-23"
        "%y/%m/%d",  # e.g., "22/10/25" (from frontend sample)
    ]
    for fmt in formats:
        try:
            return datetime.strptime(date_str, fmt).date()
        except ValueError:
            continue
    return None

def parse_time(time_str):
    """
    Parses a string into a datetime.time object, handling various formats.
    Returns None if parsing fails or input is empty/None.
    """
    if not time_str:
        return None
    time_str = str(time_str).strip()
    if not time_str:
        return None

    formats = [
        "%H:%M:%S",  # e.g., "00:58:04"
        "%H:%M",     # e.g., "00:58"
    ]
    for fmt in formats:
        try:
            return datetime.strptime(time_str, fmt).time()
        except ValueError:
            continue
    return None

def safe_float(value):
    """Safely converts a value to float, returns None on failure."""
    if value is None or value == '':
        return None
    try:
        return float(value)
    except (ValueError, TypeError):
        return None

def safe_int(value):
    """
    Safely converts a value to integer. Handles floats as strings (e.g., "10.0")
    by converting to float first, then truncating to int. Returns None on failure.
    """
    if value is None or value == '':
        return None
    try:
        return int(float(value))
    except (ValueError, TypeError):
        return None

