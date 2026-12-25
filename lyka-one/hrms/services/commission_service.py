import logging
import uuid
from sqlalchemy.exc import IntegrityError
from hrms.database import db
from hrms.models import Employee, AgentEmployeeMapping, Commission, Quarantine, ReceivedEvent, SystemUser
from hrms.utils.email import send_email, generate_html_template, check_preferences
from hrms.config import Config

logger = logging.getLogger(__name__)
COMMISSION_RATE = 0.015


def process_event(payload):
    event_id = payload.get('event_id')
    event_type = payload.get('type')
    agent_id = payload.get('agent_id')
    agent_name = payload.get('agent_name') or f'Unknown Agent {agent_id}'
    deal_id = payload.get('deal_id')
    raw_amount = payload.get('amount_aed')

    try:
        if isinstance(raw_amount, bool):
            raise ValueError("Invalid boolean amount")
        amount_aed = float(raw_amount)
        if amount_aed <= 0:
            raise ValueError("amount_aed must be positive")
    except (TypeError, ValueError) as exc:
        return {"error": f"Invalid amount_aed: {exc}"}, 400

    # 1. Message-level idempotency
    existing_event = db.session.get(ReceivedEvent, event_id)
    if existing_event:
        logger.info("Duplicate event_id=%s ignored (NO-OP)", event_id)
        return {"status": "NO-OP", "message": "Duplicate event_id"}, 200

    received = ReceivedEvent(event_id=event_id, deal_id=deal_id, event_type=event_type)
    db.session.add(received)

    if event_type == 'deal.booked':
        db.session.commit()
        logger.info("Recorded deal.booked event_id=%s deal_id=%s", event_id, deal_id)
        return {"status": "SUCCESS", "message": "Booking recorded"}, 200

    if event_type == 'deal.closed_won':
        mappings = AgentEmployeeMapping.query.filter_by(agent_id=agent_id).all()

        if len(mappings) > 1:
            q = Quarantine(
                event_id=event_id,
                reason=f"Agent {agent_id} maps to {len(mappings)} employees"
            )
            db.session.add(q)
            db.session.commit()
            logger.warning("Quarantined event_id=%s agent_id=%s (multiple mappings)", event_id, agent_id)
            return {"status": "QUARANTINED", "message": "Multiple employee mappings"}, 200

        if len(mappings) == 0:
            new_emp_id = f"E-{uuid.uuid4().hex[:4].upper()}"
            emp = Employee(id=new_emp_id, name=agent_name)
            db.session.add(emp)
            db.session.flush()
            mapping = AgentEmployeeMapping(agent_id=agent_id, employee_id=new_emp_id)
            db.session.add(mapping)
            employee_id = new_emp_id
            logger.info("Auto-provisioned employee_id=%s for agent_id=%s", new_emp_id, agent_id)
        else:
            employee_id = mappings[0].employee_id

        commission_amount = round(amount_aed * COMMISSION_RATE, 2)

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
        except IntegrityError:
            db.session.rollback()
            # Record message idempotency if business idempotency rejected duplicate deal_id
            if not db.session.get(ReceivedEvent, event_id):
                db.session.add(ReceivedEvent(event_id=event_id, deal_id=deal_id, event_type=event_type))
                db.session.commit()
            logger.info("Business idempotency NO-OP for deal_id=%s event_id=%s", deal_id, event_id)
            return {"status": "NO-OP", "message": "Duplicate commission for deal_id"}, 200

        logger.info(
            "Commission created deal_id=%s employee_id=%s amount_aed=%.2f out_of_sequence=%s",
            deal_id, employee_id, commission_amount, out_of_sequence
        )

        # Email Trigger: CRM Update
        user = db.session.get(SystemUser, employee_id)
        if user and user.email and check_preferences(user.notification_preferences, 'crm_updates'):
            html = generate_html_template(
                title="New Commission Earned",
                body=f"Congratulations! You earned a commission of {commission_amount:,.2f} AED from deal {deal_id}.",
                action_url=f"{Config.HRMS_URL.rstrip('/')}/",
                action_text="View Commissions"
            )
            send_email(user.email, "New Commission Earned", html)

        return {"status": "PAID", "message": "Commission created"}, 200

    db.session.commit()
    logger.info("Ignored unknown event_type=%s event_id=%s", event_type, event_id)
    return {"status": "IGNORED", "message": "Unknown event type"}, 200
