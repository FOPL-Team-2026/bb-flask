# Original filter by Nathan Trieu. The optional date window was co-created with ChatGPT.
from datetime import date, timedelta


def select_upcoming_events(
    events, maximum, query, today, next_seven_days=False
):
    selected = []
    query = query.strip().casefold()

    cutoff = (
        date.fromisoformat(today) + timedelta(days=7)
    ).isoformat()

    for event in events:
        if len(selected) >= maximum:
            break

        if next_seven_days and event["date"] > cutoff:
            continue

        if event["date"] >= today and query in event["title"].casefold():
            selected.append(event)

    return selected
