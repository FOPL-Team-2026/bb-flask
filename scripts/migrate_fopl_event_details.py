"""Add event columns without resetting existing events."""
from pathlib import Path
from datetime import datetime
import sqlite3
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from __init__ import app, db
from model.fopl_event import FoplEvent
from sqlalchemy import inspect, text

with app.app_context():
    if db.engine.dialect.name != "sqlite":
        raise SystemExit("Stop: this migration is for SQLite.")
    database = db.engine.url.database
    if not database or database == ":memory:":
        raise SystemExit("Stop: expected an on-disk SQLite database.")
    backup = Path(database).with_name(
        Path(database).name + ".before-event-times-" +
        datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    )
    with sqlite3.connect(database) as source, sqlite3.connect(backup) as target:
        source.backup(target)
    FoplEvent.__table__.create(bind=db.engine, checkfirst=True)
    existing = {c["name"] for c in inspect(db.engine).get_columns("fopl_events")}
    columns = {
        "_start_time": "VARCHAR(5)", "_end_time": "VARCHAR(5)",
        "_all_day": "BOOLEAN DEFAULT 0", "_location": "VARCHAR(200)",
        "_audience": "VARCHAR(40)", "_event_type": "VARCHAR(60)"
    }
    with db.engine.begin() as connection:
        for name, definition in columns.items():
            if name not in existing:
                connection.execute(text(
                    "ALTER TABLE fopl_events ADD COLUMN " + name + " " + definition
                ))
    print("Event columns ready. Existing events preserved.")
    print("Database backup:", backup)
