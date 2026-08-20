from flask import Blueprint, jsonify
from hrms.models import Commission

commissions_bp = Blueprint('commissions', __name__)

@commissions_bp.route('', methods=['GET'])
def list_commissions():
    commissions = Commission.query.all()
    return jsonify([{
        "id": c.id,
        "deal_id": c.deal_id,
        "employee_id": c.employee_id,
        "amount_aed": c.amount_aed,
        "out_of_sequence": c.out_of_sequence,
        "created_at": c.created_at.isoformat()
    } for c in commissions])
