"""FOPL Event Model — Single responsibility: calendar event schema and CRUD."""
from datetime import datetime
from __init__ import db


class FoplEvent(db.Model):
    __tablename__ = 'fopl_events'

    id           = db.Column(db.Integer,     primary_key=True)
    _title       = db.Column(db.String(255), nullable=False)
    _date        = db.Column(db.String(10),  nullable=False)   # YYYY-MM-DD
    _description = db.Column(db.Text,        nullable=True)
    _color       = db.Column(db.String(20),  nullable=False, default='#023b0f')
    _start_time  = db.Column(db.String(5), nullable=True)
    _end_time    = db.Column(db.String(5), nullable=True)
    _all_day     = db.Column(db.Boolean, default=False)
    _location    = db.Column(db.String(200), nullable=True)
    _audience    = db.Column(db.String(40), nullable=True)
    _event_type  = db.Column(db.String(60), nullable=True)
    created_at   = db.Column(db.DateTime,    nullable=False, default=datetime.utcnow)

    def __init__(self, title, date, description='', color='#023b0f', **details):
        self._title       = title.strip()
        self._date        = date          # expects 'YYYY-MM-DD'
        self._description = (description or '').strip()
        self._color       = color or '#023b0f'
        for key in ("start_time", "end_time", "all_day", "location", "audience", "event_type"):
            if key in details:
                setattr(self, "_" + key, details[key])

    def read(self):
        return {
            "start_time": self._start_time,
            "end_time": self._end_time,
            "all_day": bool(self._all_day),
            "location": self._location or "Poway Library",
            "audience": self._audience or "All ages",
            "event_type": self._event_type or "General",
            'id':          self.id,
            'title':       self._title,
            'date':        self._date,
            'description': self._description,
            'color':       self._color,
        }

    def create(self):
        db.session.add(self)
        db.session.commit()
        return self

    def update(self, data):
        for key in ("start_time", "end_time", "all_day", "location", "audience", "event_type"):
            if key in data:
                setattr(self, "_" + key, data[key])
        if 'title'       in data: self._title       = data['title'].strip()
        if 'date'        in data: self._date         = data['date']
        if 'description' in data: self._description  = (data['description'] or '').strip()
        if 'color'       in data: self._color        = data['color'] or '#023b0f'
        db.session.commit()

    def delete(self):
        db.session.delete(self)
        db.session.commit()
