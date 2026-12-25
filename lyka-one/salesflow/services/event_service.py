import uuid
import json
from datetime import datetime, timezone
from salesflow.models import OutboxEvent, Agent
from salesflow.database import db

def create_deal_event(deal, event_type, custom_event_id=None, custom_occurred_at=None):
    event_id = custom_event_id or f"ev-{uuid.uuid4().hex[:8]}"
    occurred_at = custom_occurred_at or datetime.now(timezone.utc).isoformat()
    
    payload = {
        "event_id": event_id,
        "type": event_type,
        "agent_id": deal.agent_id,
        "agent_name": deal.agent.name if deal.agent else db.session.get(Agent, deal.agent_id).name,
        "deal_id": deal.id,
        "amount_aed": deal.amount_aed,
        "occurred_at": occurred_at
    }
    
    event = OutboxEvent(
        event_id=event_id,
        event_type=event_type,
        payload=json.dumps(payload),
        status="pending"
    )
    return event
