import logging
import requests
from hrms.config import Config
from hrms.models import Commission, Quarantine

logger = logging.getLogger(__name__)
_http_session = requests.Session()


def perform_reconciliation():
    try:
        sf_resp = _http_session.get(f"{Config.SALESFLOW_URL.rstrip('/')}/api/deals", timeout=5.0)
        sf_resp.raise_for_status()
        deals = sf_resp.json()
    except Exception as exc:
        logger.error("Reconciliation failed fetching SalesFlow deals: %s", exc)
        return {"error": f"Failed to fetch deals from SalesFlow: {exc}"}, 502

    closed_deals_sf = {d['id']: d for d in deals if d.get('status') == 'closed_won'}

    commissions = Commission.query.all()
    commission_deals_hrms = {c.deal_id: c for c in commissions}

    missing_commissions = [
        deal_id for deal_id in closed_deals_sf if deal_id not in commission_deals_hrms
    ]
    missing_deals = [
        deal_id for deal_id in commission_deals_hrms if deal_id not in closed_deals_sf
    ]
    quarantined = [{"event_id": q.event_id, "reason": q.reason} for q in Quarantine.query.all()]

    has_mismatch = bool(missing_commissions or missing_deals or quarantined)
    status_str = "MISMATCH" if has_mismatch else "OK"
    status_code = 409 if has_mismatch else 200

    return {
        "status": status_str,
        "summary": {
            "closed_deals_salesflow": len(closed_deals_sf),
            "commissions_hrms": len(commission_deals_hrms),
            "matched": len(set(closed_deals_sf) & set(commission_deals_hrms)),
            "quarantined_count": len(quarantined),
        },
        "deals_without_commission": missing_commissions,
        "commissions_without_deal": missing_deals,
        "quarantined_records": quarantined,
    }, status_code
