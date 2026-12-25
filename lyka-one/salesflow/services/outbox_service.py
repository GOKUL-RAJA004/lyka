import logging
import requests
from salesflow.config import Config
from salesflow.database import db
from salesflow.models import OutboxEvent

logger = logging.getLogger(__name__)
_http_session = requests.Session()


def deliver_event(event):
    """
    Attempts to deliver a single event to HRMS.
    Returns (success: bool, is_retryable: bool).
    """
    url = f"{Config.HRMS_URL.rstrip('/')}/api/events"
    headers = {'Content-Type': 'application/json'}
    try:
        response = _http_session.post(url, data=event.payload, headers=headers, timeout=2.0)

        if response.status_code == 200:
            event.status = 'delivered'
            logger.info("Delivered outbox event_id=%s", event.event_id)
            return (True, False)
        if 400 <= response.status_code < 500:
            event.status = 'failed'
            logger.warning(
                "Outbox event_id=%s failed permanently status=%s body=%s",
                event.event_id, response.status_code, response.text[:200]
            )
            return (False, False)

        logger.warning("Transient error delivering event_id=%s status=%s", event.event_id, response.status_code)
        return (False, True)
    except requests.RequestException as exc:
        logger.warning("Connection error delivering event_id=%s error=%s", event.event_id, exc)
        return (False, True)


def drain_outbox():
    pending_events = OutboxEvent.query.filter_by(status='pending').order_by(OutboxEvent.id).all()
    results = {"attempted": len(pending_events), "delivered": 0, "failed": 0, "remaining": 0}

    for idx, event in enumerate(pending_events):
        success, is_retryable = deliver_event(event)
        if success:
            results["delivered"] += 1
            db.session.commit()
        elif not is_retryable:
            results["failed"] += 1
            db.session.commit()
        else:
            results["failed"] += 1
            results["remaining"] = len(pending_events) - idx
            break

    return results
