from flask import Blueprint, jsonify, request
import uuid
from datetime import datetime, timezone
import json
from salesflow.models import Deal, Agent, OutboxEvent
from salesflow.database import db
from salesflow.services.event_service import create_deal_event
from salesflow.services.outbox_service import deliver_event

deals_bp = Blueprint('deals', __name__)

@deals_bp.route('', methods=['GET'])
def list_deals():
    deals = Deal.query.all()
    return jsonify([{"id": d.id, "agent_id": d.agent_id, "amount_aed": d.amount_aed, "status": d.status} for d in deals])

@deals_bp.route('/<deal_id>', methods=['GET'])
def get_deal(deal_id):
    deal = Deal.query.get(deal_id)
    if not deal:
        return jsonify({"error": "Deal not found"}), 404
    return jsonify({"id": deal.id, "agent_id": deal.agent_id, "amount_aed": deal.amount_aed, "status": deal.status})

@deals_bp.route('/<deal_id>/book', methods=['POST'])
def book_deal(deal_id):
    data = request.json or {}
    agent_id = data.get('agent_id')
    amount_aed = data.get('amount_aed')
    
    agent = Agent.query.get(agent_id)
    if not agent:
        return jsonify({"status": "REJECTED", "reason": "Unknown agent"}), 400
        
    deal = Deal.query.get(deal_id)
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
    except Exception as e:
        db.session.rollback()
        if "UNIQUE" in str(e) or "IntegrityError" in str(type(e)):
            return jsonify({"status": "NO-OP", "reason": "Duplicate event_id"}), 200
        raise
    
    delivery_success = deliver_event(event)
    
    return jsonify({"message": "Deal booked", "event_id": event.event_id, "delivered": delivery_success})

@deals_bp.route('/<deal_id>/close', methods=['POST'])
def close_deal(deal_id):
    data = request.json or {}
    deal = Deal.query.get(deal_id)
    
    if not deal:
        agent_id = data.get('agent_id')
        amount_aed = data.get('amount_aed')
        if not agent_id or amount_aed is None:
             return jsonify({"error": "Deal not found and missing agent_id/amount_aed to create"}), 404
        deal = Deal(id=deal_id, agent_id=agent_id, amount_aed=amount_aed, status='closed_won')
        db.session.add(deal)
    else:
        if 'amount_aed' in data:
            deal.amount_aed = data['amount_aed']
        deal.status = 'closed_won'
        
    agent = Agent.query.get(deal.agent_id)
    if not agent:
        return jsonify({"status": "REJECTED", "reason": "Unknown agent"}), 400
        
    event = create_deal_event(deal, 'deal.closed_won', data.get('event_id'), data.get('occurred_at'))
    db.session.add(event)
    
    try:
        db.session.commit()
    except Exception as e:
        db.session.rollback()
        if "UNIQUE" in str(e) or "IntegrityError" in str(type(e)):
            return jsonify({"status": "NO-OP", "reason": "Duplicate event_id"}), 200
        raise
    
    delivery_success = deliver_event(event)
    
    return jsonify({
        "message": "Deal closed",
        "deal_id": deal.id,
        "event_id": event.event_id,
        "delivery_status": "delivered" if delivery_success else "pending"
    }), 200
