from flask import Blueprint, jsonify
from hrms.models import Quarantine

quarantine_bp = Blueprint('quarantine', __name__)

@quarantine_bp.route('', methods=['GET'])
def list_quarantine():
    items = Quarantine.query.all()
    return jsonify([{
        "id": q.id,
        "event_id": q.event_id,
        "reason": q.reason,
        "created_at": q.created_at.isoformat()
    } for q in items])
