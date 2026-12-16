"""Validate event details. Times are local to Poway."""
import re
from datetime import date

AUDIENCES = {"All ages", "Kids", "Teens", "Adults"}
EVENT_TYPES = {"General", "Book sale", "Storytime", "Book club", "Workshop", "Community"}

def validate_event_details(body, existing=None):
    if not isinstance(body, dict):
        raise ValueError("Send a JSON object.")
    data = {**(existing or {}), **body}
    title = data.get("title", "")
    if not isinstance(title, str) or not title.strip() or len(title) > 255:
        raise ValueError("Enter an event title of 1–255 characters.")
    raw_date = data.get("date")
    if not isinstance(raw_date, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", raw_date):
        raise ValueError("Enter a date in YYYY-MM-DD format.")
    try:
        date.fromisoformat(raw_date)
    except ValueError:
        raise ValueError("Enter a valid calendar date.") from None
    if not isinstance(data.get("description", ""), str):
        raise ValueError("Description must be text.")
    color = data.get("color", "#023b0f")
    if not isinstance(color, str) or not re.fullmatch(r"#[0-9a-fA-F]{6}", color):
        raise ValueError("Choose a valid event color.")
    all_day = data.get("all_day", False)
    if not isinstance(all_day, bool):
        raise ValueError("All-day must be true or false.")
    start, end = data.get("start_time"), data.get("end_time")
    for value in (start, end):
        if value is not None and (
            not isinstance(value, str) or
            (value and not re.fullmatch(r"(?:[01]\d|2[0-3]):[0-5]\d", value))
        ):
            raise ValueError("Times must use HH:MM format.")
    start, end = start or None, end or None
    if all_day:
        start, end = None, None
    elif end and (not start or end <= start):
        raise ValueError("End time must be after start time on the same day.")
    location = data.get("location", "Poway Library")
    audience = data.get("audience", "All ages")
    event_type = data.get("event_type", "General")
    if not isinstance(location, str) or not location.strip() or len(location) > 200:
        raise ValueError("Enter a location of 1–200 characters.")
    if (
        not isinstance(audience, str) or not isinstance(event_type, str) or
        audience not in AUDIENCES or event_type not in EVENT_TYPES
    ):
        raise ValueError("Choose a supported audience and event type.")
    return dict(
        start_time=start, end_time=end, all_day=all_day,
        location=location.strip(), audience=audience, event_type=event_type
    )
