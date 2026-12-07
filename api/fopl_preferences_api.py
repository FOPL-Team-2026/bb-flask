"""FOPL preferences API: use the authenticated account, never a client user ID."""
import re
from datetime import datetime
from flask import Blueprint, request, jsonify, g
from sqlalchemy.exc import SQLAlchemyError
from __init__ import db
from api.fopl_auth_api import fopl_token_required
from model.fopl_preferences import FoplPreferences

fopl_preferences_api = Blueprint('fopl_preferences_api', __name__, url_prefix='/api/fopl')
COLORS = {'bg', 'text', 'accent', 'selectionColor'}
RANGES = {'size': (12, 28), 'ttsRate': (0.5, 2), 'ttsPitch': (0, 2),
          'ttsVolume': (0, 1), 'headSensitivity': (0.1, 0.9)}
FONTS = {'system-ui, sans-serif', 'Georgia, serif', 'Arial, sans-serif', 'monospace'}
LANGUAGES = {'', 'es', 'fr', 'de', 'it', 'pt', 'ru', 'zh-CN', 'zh-TW', 'ja', 'ko', 'ar', 'hi', 'vi', 'th', 'nl', 'pl', 'tr', 'uk', 'he', 'fa'}

def validate_settings(body):
    if not isinstance(body, dict):
        raise ValueError('Settings must be a JSON object')
    known = COLORS | set(RANGES) | {'font', 'language', 'buttonStyle', 'ttsVoice', 'reducedMotion'}
    if set(body) - known:
        raise ValueError('Unknown settings: ' + ', '.join(sorted(set(body) - known)))
    clean = {}
    for key, value in body.items():
        if key in COLORS:
            if not isinstance(value, str) or not re.fullmatch(r'#[0-9a-fA-F]{6}', value):
                raise ValueError(key + ' must be a six-digit hex color')
        elif key in RANGES:
            low, high = RANGES[key]
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not low <= value <= high:
                raise ValueError(key + ' is out of range')
        elif key == 'font' and (not isinstance(value, str) or value not in FONTS):
            raise ValueError('Unsupported font')
        elif key == 'language' and (not isinstance(value, str) or value not in LANGUAGES):
            raise ValueError('Unsupported language')
        elif key == 'buttonStyle' and (not isinstance(value, str) or value not in {'rounded', 'square', 'pill'}):
            raise ValueError('Unsupported button style')
        elif key == 'ttsVoice' and (not isinstance(value, str) or len(value) > 200):
            raise ValueError('Invalid voice')
        elif key == 'reducedMotion' and not isinstance(value, bool):
            raise ValueError('reducedMotion must be true or false')
        clean[key] = value
    return clean

@fopl_preferences_api.route('/preferences', methods=['GET', 'PUT', 'DELETE'])
@fopl_token_required
def preferences():
    row = db.session.get(FoplPreferences, g.fopl_user.id)
    if request.method == 'GET':
        return jsonify({'preferences': row.settings if row else None})
    if request.method == 'PUT':
        if request.content_length and request.content_length > 8192:
            return jsonify({'message': 'Settings payload is too large'}), 413
        try:
            settings = validate_settings(request.get_json(silent=True))
        except ValueError as error:
            return jsonify({'message': str(error)}), 400
        if row is None:
            row = FoplPreferences(user_id=g.fopl_user.id)
            db.session.add(row)
        row.settings = settings
        row.updated_at = datetime.utcnow()
    elif row is not None:
        db.session.delete(row)
    try:
        db.session.commit()
    except SQLAlchemyError:
        db.session.rollback()
        return jsonify({'message': 'Could not save preferences'}), 500
    return jsonify({'preferences': row.settings if request.method == 'PUT' else None})
