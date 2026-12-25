import logging
from flask import Blueprint, jsonify, request
from sqlalchemy.exc import IntegrityError
from salesflow.models import Deal, Agent
from salesflow.database import db
from salesflow.services.event_service import create_deal_event
from salesflow.services.outbox_service import deliver_event
from salesflow.utils.email import send_email, generate_html_template
from salesflow.config import Config

logger = logging.getLogger(__name__)
deals_bp = Blueprint('deals', __name__)


def _parse_positive_amount(raw_amount):
    if raw_amount is None or isinstance(raw_amount, bool):
        raise ValueError("amount_aed is required")
    amount = float(raw_amount)
    if amount <= 0:
        raise ValueError("amount_aed must be greater than 0")
    return amount


@deals_bp.route('', methods=['GET'])
def list_deals():
    deals = Deal.query.all()
    return jsonify([
        {"id": d.id, "agent_id": d.agent_id, "amount_aed": d.amount_aed, "status": d.status}
        for d in deals
    ])


@deals_bp.route('/<deal_id>', methods=['GET'])
def get_deal(deal_id):
    deal = db.session.get(Deal, deal_id)
    if not deal:
        return jsonify({"error": "Deal not found"}), 404
    return jsonify({"id": deal.id, "agent_id": deal.agent_id, "amount_aed": deal.amount_aed, "status": deal.status})


@deals_bp.route('/<deal_id>/book', methods=['POST'])
def book_deal(deal_id):
    data = request.get_json(silent=True) or {}
    agent_id = data.get('agent_id')
    if not agent_id:
        return jsonify({"status": "REJECTED", "reason": "agent_id is required"}), 400

    try:
        amount_aed = _parse_positive_amount(data.get('amount_aed'))
    except (TypeError, ValueError) as exc:
        return jsonify({"status": "REJECTED", "reason": str(exc)}), 400

    agent = db.session.get(Agent, agent_id)
    if not agent:
        return jsonify({"status": "REJECTED", "reason": "Unknown agent"}), 400

    deal = db.session.get(Deal, deal_id)
    if deal and deal.status == 'closed_won':
        return jsonify({"status": "REJECTED", "reason": "Deal already closed_won, cannot re-book"}), 409

    if not deal:
        deal = Deal(id=deal_id, agent_id=agent_id, amount_aed=amount_aed, status='booked')
        db.session.add(deal)
    else:
        deal.amount_aed = amount_aed
        deal.status = 'booked'

    event = create_deal_event(deal, 'deal.booked', data.get('event_id'), data.get('occurred_at'))
    db.session.add(event)

    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return jsonify({"status": "NO-OP", "reason": "Duplicate event_id"}), 200

    success, is_retryable = deliver_event(event)
    if success or not is_retryable:
        db.session.commit()

    html = generate_html_template(
        title="Deal Booked",
        body=f"Deal {deal.id} has been successfully booked for {deal.amount_aed:,.2f} AED by {agent.name}.",
        action_url=f"{Config.SALESFLOW_URL.rstrip('/')}/",
        action_text="View Deal"
    )
    send_email(f"{agent.id.lower()}@lyka.local", f"Deal Booked: {deal.id}", html)

    return jsonify({"message": "Deal booked", "deal_id": deal.id, "event_id": event.event_id, "delivered": success})


@deals_bp.route('/<deal_id>/close', methods=['POST'])
def close_deal(deal_id):
    data = request.get_json(silent=True) or {}
    deal = db.session.get(Deal, deal_id)

    if not deal:
        agent_id = data.get('agent_id')
        if not agent_id:
            return jsonify({"error": "Deal not found and missing agent_id to create"}), 404
        try:
            amount_aed = _parse_positive_amount(data.get('amount_aed'))
        except (TypeError, ValueError) as exc:
            return jsonify({"status": "REJECTED", "reason": str(exc)}), 400
        deal = Deal(id=deal_id, agent_id=agent_id, amount_aed=amount_aed, status='closed_won')
        db.session.add(deal)
    else:
        if 'amount_aed' in data and data['amount_aed'] is not None:
            try:
                deal.amount_aed = _parse_positive_amount(data['amount_aed'])
            except (TypeError, ValueError) as exc:
                return jsonify({"status": "REJECTED", "reason": str(exc)}), 400
        deal.status = 'closed_won'

    agent = db.session.get(Agent, deal.agent_id)
    if not agent:
        db.session.rollback()
        return jsonify({"status": "REJECTED", "reason": "Unknown agent"}), 400

    event = create_deal_event(deal, 'deal.closed_won', data.get('event_id'), data.get('occurred_at'))
    db.session.add(event)

    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return jsonify({"status": "NO-OP", "reason": "Duplicate event_id"}), 200

    success, is_retryable = deliver_event(event)
    if success or not is_retryable:
        db.session.commit()

    html = generate_html_template(
        title="Deal Closed Won",
        body=f"Congratulations! Deal {deal.id} has been closed won for {deal.amount_aed:,.2f} AED by {agent.name}.",
        action_url=f"{Config.SALESFLOW_URL.rstrip('/')}/",
        action_text="View Deal"
    )
    send_email(f"{agent.id.lower()}@lyka.local", f"Deal Closed: {deal.id}", html)

    return jsonify({
        "message": "Deal closed",
        "deal_id": deal.id,
        "event_id": event.event_id,
        "delivery_status": "delivered" if success else "pending"
    }), 200
