from hrms.database import db
from hrms.models import Employee, AgentEmployeeMapping, Commission, Quarantine, ReceivedEvent
import uuid

def process_event(payload):
    event_id = payload.get('event_id')
    event_type = payload.get('type')
    agent_id = payload.get('agent_id')
    agent_name = payload.get('agent_name', f'Unknown Agent {agent_id}')
    deal_id = payload.get('deal_id')
    amount_aed = payload.get('amount_aed')

    # 1. Message-level idempotency
    existing_event = ReceivedEvent.query.get(event_id)
    if existing_event:
        return {"status": "NO-OP", "message": "Duplicate event_id"}, 200

    # Record the event for message-level idempotency
    received = ReceivedEvent(event_id=event_id, deal_id=deal_id, event_type=event_type)
    db.session.add(received)
    
    # Process based on type
    if event_type == 'deal.booked':
        db.session.commit()
        return {"status": "SUCCESS", "message": "Booking recorded"}, 200
        
    elif event_type == 'deal.closed_won':
        # Resolve mapping
        mappings = AgentEmployeeMapping.query.filter_by(agent_id=agent_id).all()
        
        if len(mappings) > 1:
            q = Quarantine(event_id=event_id, reason=f"Agent {agent_id} maps to {len(mappings)} employees")
            db.session.add(q)
            db.session.commit()
            return {"status": "QUARANTINED", "message": "Multiple employee mappings"}, 200
            
        elif len(mappings) == 0:
            new_emp_id = f"E-{uuid.uuid4().hex[:4].upper()}"
            emp = Employee(id=new_emp_id, name=agent_name)
            db.session.add(emp)
            mapping = AgentEmployeeMapping(agent_id=agent_id, employee_id=new_emp_id)
            db.session.add(mapping)
            db.session.flush()
            employee_id = new_emp_id
        else:
            employee_id = mappings[0].employee_id

        commission_amount = amount_aed * 0.015
        
        booked_event = ReceivedEvent.query.filter_by(deal_id=deal_id, event_type='deal.booked').first()
        out_of_sequence = booked_event is None
        
        commission = Commission(
            deal_id=deal_id,
            employee_id=employee_id,
            amount_aed=commission_amount,
            out_of_sequence=out_of_sequence
        )
        db.session.add(commission)
        
        try:
            db.session.commit()
            return {"status": "PAID", "message": "Commission created"}, 200
        except Exception as e:
            db.session.rollback()
            # Catch business idempotency unique constraint violation
            if "UNIQUE" in str(e) or "IntegrityError" in str(type(e)):
                # Re-record message idempotency since we rolled back
                received2 = ReceivedEvent(event_id=event_id, deal_id=deal_id, event_type=event_type)
                db.session.add(received2)
                db.session.commit()
                return {"status": "NO-OP", "message": "Duplicate commission for deal_id"}, 200
            raise
    else:
        db.session.commit()
        return {"status": "IGNORED", "message": "Unknown event type"}, 200
