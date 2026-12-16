"""FOPL Calendar API — Single responsibility: calendar event CRUD endpoints."""
from datetime import datetime
from functools import wraps
from zoneinfo import ZoneInfo
from flask import Blueprint, request, jsonify, g
from flask_restful import Api, Resource

from __init__ import db
from api.fopl_auth_api import fopl_token_required
from api.fopl_event_filter import select_upcoming_events
from model.fopl_event import FoplEvent
from api.fopl_event_details import validate_event_details

fopl_calendar_api = Blueprint('fopl_calendar_api', __name__, url_prefix='/api/fopl/events')
api = Api(fopl_calendar_api)

ADMIN_EMAIL = 'admin@powayfriends.org'
POWAY_TIMEZONE = ZoneInfo('America/Los_Angeles')


def _admin_required(func):
    @wraps(func)
    @fopl_token_required
    def wrapper(*args, **kwargs):
        if g.fopl_user.email != ADMIN_EMAIL and not g.fopl_user.is_admin():
            return {'message': 'Admin access required'}, 403
        return func(*args, **kwargs)
    return wrapper


class _Events(Resource):
    def get(self):
        """Public — return all events sorted by date."""
        events = FoplEvent.query.order_by(FoplEvent._date).all()
        return jsonify([e.read() for e in events])

    @_admin_required
    def post(self):
        """Admin — create a new event."""
        body = request.get_json(silent=True)
        try:
            details = validate_event_details(body)
        except ValueError as error:
            return {"message": str(error)}, 400
        title = (body.get('title') or '').strip()
        date  = (body.get('date')  or '').strip()
        if not title:
            return {'message': 'Title is required'}, 400
        if not date:
            return {'message': 'Date is required'}, 400
        event = FoplEvent(
            title=title,
            date=date,
            description=body.get('description', ''),
            color=body.get('color', '#023b0f'),
            **details,
        ).create()
        return jsonify(event.read())


# The upcoming endpoint was generated with OpenAI Codex assistance.
class _UpcomingEvents(Resource):
    def get(self):
        """Public — return upcoming events whose titles match the search."""
        parameters = ('limit', 'query', 'next_seven_days')
        if any(len(request.args.getlist(key)) > 1 for key in parameters):
            return {'message': 'Specify limit, query, and next_seven_days at most once each.'}, 400

        raw_limit = request.args.get('limit', '5')
        if not (raw_limit.isascii() and raw_limit.isdecimal() and len(raw_limit) <= 2):
            return {'message': 'Limit must be a whole number from 1 to 20.'}, 400

        limit = int(raw_limit)
        if not 1 <= limit <= 20:
            return {'message': 'Limit must be a whole number from 1 to 20.'}, 400

        query = request.args.get('query', '')
        if len(query) > 100:
            return {'message': 'Search must be 100 characters or fewer.'}, 400

        next_seven_days = request.args.get('next_seven_days', 'false').casefold()
        if next_seven_days not in ('true', 'false'):
            return {'message': 'next_seven_days must be true or false.'}, 400

        today = datetime.now(POWAY_TIMEZONE).date().isoformat()
        rows = FoplEvent.query.order_by(FoplEvent._date, FoplEvent.id).all()
        events = [event.read() for event in rows]
        return jsonify(select_upcoming_events(
            events, limit, query, today, next_seven_days=next_seven_days == 'true'
        ))


class _Event(Resource):
    @_admin_required
    def put(self, event_id):
        """Admin — update an existing event."""
        event = FoplEvent.query.get(event_id)
        if not event:
            return {'message': 'Event not found'}, 404
        body = request.get_json(silent=True)
        try:
            details = validate_event_details(body, event.read())
        except ValueError as error:
            return {"message": str(error)}, 400
        event.update({**body, **details})
        return jsonify(event.read())

    @_admin_required
    def delete(self, event_id):
        """Admin — delete an event."""
        event = FoplEvent.query.get(event_id)
        if not event:
            return {'message': 'Event not found'}, 404
        event.delete()
        return jsonify({'message': 'Event deleted'})


api.add_resource(_Events, '')
api.add_resource(_UpcomingEvents, '/upcoming')
api.add_resource(_Event,  '/<int:event_id>')
