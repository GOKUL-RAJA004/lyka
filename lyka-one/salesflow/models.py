import uuid
from datetime import datetime, timezone
from salesflow.database import db

class Agent(db.Model):
    __tablename__ = 'agents'
    id = db.Column(db.String(50), primary_key=True)
    name = db.Column(db.String(100), nullable=False)

class Deal(db.Model):
    __tablename__ = 'deals'
    id = db.Column(db.String(50), primary_key=True)
    agent_id = db.Column(db.String(50), db.ForeignKey('agents.id'), nullable=False, index=True)
    amount_aed = db.Column(db.Float, nullable=False)
    status = db.Column(db.String(20), nullable=False, default="booked", index=True) # booked, closed_won

    agent = db.relationship("Agent", backref="deals")

class OutboxEvent(db.Model):
    __tablename__ = 'outbox_events'
    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    event_id = db.Column(db.String(50), unique=True, nullable=False)
    event_type = db.Column(db.String(50), nullable=False)
    payload = db.Column(db.Text, nullable=False) # JSON payload string
    status = db.Column(db.String(20), nullable=False, default="pending", index=True) # pending, delivered, failed
    created_at = db.Column(db.DateTime, nullable=False, default=lambda: datetime.now(timezone.utc))
