from flask import Blueprint, jsonify
from hrms.services.reconciliation_service import perform_reconciliation

reconciliation_bp = Blueprint('reconciliation', __name__)

@reconciliation_bp.route('', methods=['GET'])
def reconcile():
    result, status_code = perform_reconciliation()
    return jsonify(result), status_code
