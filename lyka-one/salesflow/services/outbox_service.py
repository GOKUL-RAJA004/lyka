import requests
from salesflow.config import Config
from salesflow.database import db
from salesflow.models import OutboxEvent

def deliver_event(event):
    """
    Attempts to deliver a single event. 
    Does not commit to DB (assumes caller or drain will do it).
    """
    try:
        url = f"{Config.HRMS_URL}/api/events"
        headers = {'Content-Type': 'application/json'}
        
        response = requests.post(url, data=event.payload, headers=headers, timeout=2.0)
        
        # 503 means HRMS is down, keep pending
        if response.status_code == 200:
            event.status = 'delivered'
            return True
        else:
            return False
    except requests.RequestException:
        return False

def drain_outbox():
    pending_events = OutboxEvent.query.filter_by(status='pending').order_by(OutboxEvent.id).all()
    results = {"attempted": len(pending_events), "delivered": 0, "failed": 0}
    
    for event in pending_events:
        success = deliver_event(event)
        if success:
            results["delivered"] += 1
            db.session.commit()
        else:
            results["failed"] += 1
            # Stop draining if one fails to maintain sequence
            break
            
    return results
