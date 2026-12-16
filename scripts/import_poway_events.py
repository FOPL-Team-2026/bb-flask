"""Import publicly listed Poway events into local FOPL SQLite."""
import argparse
import json
import re
import sqlite3
import sys
import time
from datetime import datetime
from html import unescape
from html.parser import HTMLParser
from pathlib import Path
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo

SOURCE = "https://sdcl.bibliocommons.com/v2/events"
ZONE = ZoneInfo("America/Los_Angeles")
SOURCE_ID = re.compile(
    r"https://sdcl\.bibliocommons\.com/v2/events/([0-9a-f]{24})\b"
)

class StateParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.active = False
        self.parts = []

    def handle_starttag(self, tag, attrs):
        if tag == "script" and dict(attrs).get("data-iso-key") == "_0":
            self.active = True

    def handle_data(self, data):
        if self.active:
            self.parts.append(data)

    def handle_endtag(self, tag):
        if tag == "script":
            self.active = False


def fetch_page(page):
    request = Request(
        SOURCE + "?locations=27&page=" + str(page),
        headers={"User-Agent": "FOPL calendar import (public event metadata)"}
    )
    with urlopen(request, timeout=30) as response:
        parser = StateParser()
        parser.feed(response.read().decode("utf-8"))

    if not parser.parts:
        raise ValueError("The source page format changed. Nothing imported.")

    state = json.loads("".join(parser.parts))
    search = state["events"]["eventsSearch"]

    if int(search["pagination"]["page"]) != page:
        raise ValueError("The source did not return the requested page.")
    if str(search["query"].get("locations")) != "27":
        raise ValueError("The source is not filtered to Poway.")

    return state


def convert(state, event_id):
    entities = state["entities"]
    definition = entities["events"][event_id]["definition"]

    if not re.fullmatch(r"[0-9a-f]{24}", event_id):
        raise ValueError("Unexpected source event identifier.")
    if str(definition.get("branchLocationId")) != "27":
        raise ValueError("A result belongs to a different branch.")

    start = datetime.fromisoformat(definition["start"])
    end = (
        datetime.fromisoformat(definition["end"])
        if definition.get("end") else None
    )

    if start.tzinfo:
        start = start.astimezone(ZONE)
    if end and end.tzinfo:
        end = end.astimezone(ZONE)

    if end and (end.date() != start.date() or end <= start):
        raise ValueError(
            "A multi-day or invalid-time event needs manual handling: "
            + definition["title"]
        )
    if start.second or (end and end.second):
        raise ValueError("An event needs second-level time support.")

    audiences = [
        entities["eventAudiences"][key]["name"].strip()
        for key in definition.get("audienceIds", [])
    ]
    types = [
        entities["eventTypes"][key]["name"].strip()
        for key in definition.get("typeIds", [])
    ]

    groups = set()
    for name in audiences:
        name = name.casefold()
        if "adult" in name:
            groups.add("Adults")
        elif "teen" in name:
            groups.add("Teens")
        elif "kid" in name or "birth" in name or "preschool" in name:
            groups.add("Kids")
        elif name == "all ages":
            groups.add("All ages")
        else:
            raise ValueError("Unmapped audience needs review: " + name)

    if len(groups) > 1:
        raise ValueError(
            "Mixed audiences need review: " + ", ".join(audiences)
        )

    category_map = {
        "book club": "Book club",
        "storytime": "Storytime",
        "book sale": "Book sale",
        "workshop": "Workshop"
    }
    category = next(
        (
            category_map[t.casefold()]
            for t in types if t.casefold() in category_map
        ),
        "General"
    )

    cancelled = definition.get("isCancelled") is True
    title = unescape(definition["title"]).strip()
    if cancelled:
        title = "CANCELED — " + title

    if not title or len(title) > 255:
        raise ValueError("A title needs manual review.")

    notes = [
        "CANCELED by the library."
        if cancelled else "Official San Diego County Library event.",
        "Check the official listing for details, registration, accessibility, and schedule changes.",
        "Audience: " + (", ".join(audiences) or "Not specified"),
        "Event type: " + (", ".join(types) or "Not specified"),
        "Official listing: " + SOURCE + "/" + event_id
    ]

    return {
        "source_id": event_id,
        "title": title,
        "date": start.date().isoformat(),
        "start_time": start.strftime("%H:%M"),
        "end_time": end.strftime("%H:%M") if end else None,
        "all_day": False,
        "location": "Poway Library",
        "audience": next(iter(groups), "All ages"),
        "event_type": category,
        "description": "\n".join(notes),
        "color": "#24583b"
    }


def collect():
    first = fetch_page(1)
    pagination = first["events"]["eventsSearch"]["pagination"]
    count = int(pagination["count"])
    pages = int(pagination["pages"])

    if not 1 <= pages <= 100:
        raise ValueError("Unexpected source page count. Nothing imported.")

    records = {}
    for page in range(1, pages + 1):
        if page > 1:
            time.sleep(0.5)

        state = first if page == 1 else fetch_page(page)
        search = state["events"]["eventsSearch"]

        if (
            int(search["pagination"]["count"]) != count or
            int(search["pagination"]["pages"]) != pages
        ):
            raise ValueError("The listing changed during download. Run again.")

        for event_id in search["results"]:
            if event_id in records:
                raise ValueError("Repeated source result. Nothing imported; run again.")
            records[event_id] = convert(state, event_id)

        print("Fetched page", page, "of", pages)

    if len(records) != count:
        raise ValueError("The source count does not match the downloaded events.")

    return list(records.values())


def apply(records):
    root = Path(__file__).resolve().parents[1]
    sys.path.insert(0, str(root))

    from __init__ import app, db
    from model.fopl_event import FoplEvent
    from api.fopl_event_details import validate_event_details
    from sqlalchemy import inspect

    with app.app_context():
        if db.engine.dialect.name != "sqlite":
            raise ValueError("This importer is intended for local SQLite testing.")

        columns = {
            c["name"]
            for c in inspect(db.engine).get_columns("fopl_events")
        }
        required = {
            "_start_time", "_end_time", "_all_day",
            "_audience", "_event_type", "_location"
        }
        if not required <= columns:
            raise ValueError("Run the event-details database migration first.")

        for record in records:
            validate_event_details(record)

        database = db.engine.url.database
        if not database or database == ":memory:":
            raise ValueError("Expected an on-disk local database.")

        backup = Path(database).with_name(
            Path(database).name + ".before-poway-import-" +
            datetime.now().strftime("%Y%m%d-%H%M%S-%f")
        )
        with sqlite3.connect(database) as source, sqlite3.connect(backup) as target:
            source.backup(target)

        by_source = {}
        manual_keys = set()

        for row in FoplEvent.query.all():
            source_id = SOURCE_ID.search(row._description or "")
            if source_id:
                key = source_id.group(1)
                if key in by_source:
                    raise ValueError("Existing duplicate source IDs need review.")
                by_source[key] = row
            else:
                manual_keys.add((
                    row._title.strip().casefold(),
                    row._date,
                    row._start_time or None
                ))

        added = updated = skipped = 0
        try:
            for record in records:
                source_id = record["source_id"]
                body = {
                    key: value for key, value in record.items()
                    if key != "source_id"
                }

                row = by_source.get(source_id)
                key = (
                    body["title"].casefold(),
                    body["date"],
                    body["start_time"]
                )

                if row is None and (
                    key in manual_keys or
                    (key[0], key[1], None) in manual_keys
                ):
                    skipped += 1
                    continue

                if row is None:
                    db.session.add(FoplEvent(**body))
                    added += 1
                else:
                    for field, value in body.items():
                        setattr(row, "_" + field, value)
                    updated += 1

            db.session.commit()
        except Exception:
            db.session.rollback()
            raise

        print("Added:", added)
        print("Updated:", updated)
        print("Matching manual events left unchanged:", skipped)
        print("Database backup:", backup)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--apply", action="store_true",
        help="Save into the local database"
    )
    args = parser.parse_args()

    records = collect()
    for record in records:
        print(record["date"], record["start_time"], record["title"])
    print("Total listed Poway events:", len(records))

    if args.apply:
        apply(records)
    else:
        print("Preview only. Add --apply to save this snapshot locally.")


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        raise SystemExit("Import stopped: " + str(error))
