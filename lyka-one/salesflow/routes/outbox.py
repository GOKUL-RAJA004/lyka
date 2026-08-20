from flask import Blueprint, jsonify
from salesflow.models import OutboxEvent
from salesflow.services.outbox_service import drain_outbox
import json

outbox_bp = Blueprint('outbox', __name__)

@outbox_bp.route('', methods=['GET'])
def list_outbox():
    events = OutboxEvent.query.order_by(OutboxEvent.id).all()
    return jsonify([{
        "id": e.id,
        "event_id": e.event_id,
        "type": e.event_type,
        "payload": json.loads(e.payload),
        "status": e.status,
        "created_at": e.created_at.isoformat()
    } for e in events])

@outbox_bp.route('/drain', methods=['POST'])
def drain():
    results = drain_outbox()
    return jsonify(results)
