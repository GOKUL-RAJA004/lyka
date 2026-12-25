from flask import Blueprint, jsonify, request
from hrms.state import AppState
from hrms.services.commission_service import process_event

events_bp = Blueprint('events', __name__)


@events_bp.route('', methods=['POST'])
def receive_event():
    if AppState.is_down:
        return jsonify({"error": "Service Unavailable"}), 503

    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify({"error": "Invalid JSON payload"}), 400

    required = ('event_id', 'type', 'agent_id', 'deal_id', 'amount_aed')
    if not all(k in payload and payload[k] is not None and payload[k] != '' for k in required):
        return jsonify({"error": "Missing required fields"}), 400

    response_body, status_code = process_event(payload)
    return jsonify(response_body), status_code
