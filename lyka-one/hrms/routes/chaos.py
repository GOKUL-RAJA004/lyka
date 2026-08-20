from flask import Blueprint, jsonify
from hrms.state import AppState

chaos_bp = Blueprint('chaos', __name__)

@chaos_bp.route('/down', methods=['POST'])
def bring_down():
    AppState.is_down = True
    return jsonify({"message": "HRMS is now DOWN"}), 200

@chaos_bp.route('/up', methods=['POST'])
def bring_up():
    AppState.is_down = False
    return jsonify({"message": "HRMS is now UP"}), 200
