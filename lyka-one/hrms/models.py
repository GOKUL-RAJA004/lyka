from datetime import datetime, timezone
from hrms.database import db

class Employee(db.Model):
    __tablename__ = 'employees'
    id = db.Column(db.String(50), primary_key=True)
    name = db.Column(db.String(100), nullable=False)

class AgentEmployeeMapping(db.Model):
    __tablename__ = 'agent_employee_mapping'
    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    agent_id = db.Column(db.String(50), nullable=False)
    employee_id = db.Column(db.String(50), db.ForeignKey('employees.id'), nullable=False)

class Commission(db.Model):
    __tablename__ = 'commissions'
    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    deal_id = db.Column(db.String(50), unique=True, nullable=False) # Business idempotency
    employee_id = db.Column(db.String(50), db.ForeignKey('employees.id'), nullable=False)
    amount_aed = db.Column(db.Float, nullable=False)
    out_of_sequence = db.Column(db.Boolean, default=False, nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=lambda: datetime.now(timezone.utc))

class Quarantine(db.Model):
    __tablename__ = 'quarantine'
    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    event_id = db.Column(db.String(50), nullable=False)
    reason = db.Column(db.Text, nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=lambda: datetime.now(timezone.utc))

class ReceivedEvent(db.Model):
    __tablename__ = 'received_events'
    event_id = db.Column(db.String(50), primary_key=True) # Message idempotency
    deal_id = db.Column(db.String(50), nullable=True) # Used to track if a deal was booked
    event_type = db.Column(db.String(50), nullable=False)
    processed_at = db.Column(db.DateTime, nullable=False, default=lambda: datetime.now(timezone.utc))
