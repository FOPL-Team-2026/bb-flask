"""Account-owned preferences; separate table leaves existing user rows intact."""
from datetime import datetime
from __init__ import db

class FoplPreferences(db.Model):
    __tablename__ = 'fopl_preferences'
    user_id = db.Column(db.Integer, db.ForeignKey('fopl_users.id'), primary_key=True)
    settings = db.Column(db.JSON, nullable=False, default=dict)
    updated_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
