from flask import Blueprint, jsonify, request
from sqlalchemy.exc import IntegrityError
from hrms.database import db
from hrms.models import Commission, Employee, Quarantine, ReceivedEvent
from hrms.routes.workspace import verify_role
from hrms.services.commission_service import COMMISSION_RATE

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


@quarantine_bp.route('/<int:quarantine_id>/resolve', methods=['POST'])
def resolve_quarantine(quarantine_id):
    err = verify_role(['ADMIN', 'HR'])
    if err:
        return err

    q = db.session.get(Quarantine, quarantine_id)
    if not q:
        return jsonify({"error": "Quarantine record not found"}), 404

    data = request.get_json(silent=True) or {}
    employee_id = data.get('employee_id')
    if not employee_id or not db.session.get(Employee, employee_id):
        return jsonify({"error": "Valid employee_id is required"}), 400

    received = db.session.get(ReceivedEvent, q.event_id)
    deal_id = data.get('deal_id') or (received.deal_id if received else None)
    if not deal_id:
        return jsonify({"error": "deal_id is required"}), 400

    try:
        amount_aed = float(data.get('amount_aed', 0))
        if amount_aed <= 0:
            raise ValueError("amount_aed must be positive")
    except (TypeError, ValueError) as exc:
        return jsonify({"error": f"Invalid amount_aed: {exc}"}), 400

    commission = Commission(
        deal_id=deal_id,
        employee_id=employee_id,
        amount_aed=round(amount_aed * COMMISSION_RATE, 2),
        out_of_sequence=False,
    )
    db.session.add(commission)
    db.session.delete(q)

    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return jsonify({"error": "Commission already exists for this deal_id"}), 409

    return jsonify({
        "message": "Quarantine resolved and commission created",
        "deal_id": deal_id,
        "employee_id": employee_id,
        "commission_aed": commission.amount_aed,
    }), 200
