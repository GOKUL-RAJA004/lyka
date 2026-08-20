from flask import Blueprint, jsonify
import requests
from hrms.config import Config
from hrms.models import Commission, Quarantine

reconciliation_bp = Blueprint('reconciliation', __name__)

@reconciliation_bp.route('', methods=['GET'])
def reconcile():
    try:
        sf_resp = requests.get(f"{Config.SALESFLOW_URL}/api/deals", timeout=5.0)
        sf_resp.raise_for_status()
        deals = sf_resp.json()
    except Exception as e:
        return jsonify({"error": f"Failed to fetch deals from SalesFlow: {str(e)}"}), 500

    closed_deals_sf = {d['id']: d for d in deals if d['status'] == 'closed_won'}
    
    commissions = Commission.query.all()
    commission_deals_hrms = {c.deal_id: c for c in commissions}
    
    missing_commissions = []
    for deal_id, deal in closed_deals_sf.items():
        if deal_id not in commission_deals_hrms:
            missing_commissions.append(deal_id)
            
    missing_deals = []
    for deal_id, comm in commission_deals_hrms.items():
        if deal_id not in closed_deals_sf:
            missing_deals.append(deal_id)
            
    quarantined = [{"event_id": q.event_id, "reason": q.reason} for q in Quarantine.query.all()]
    
    return jsonify({
        "deals_without_commission": missing_commissions,
        "commissions_without_deal": missing_deals,
        "quarantined_records": quarantined
    })
