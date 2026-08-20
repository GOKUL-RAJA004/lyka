import os
import time
import requests
import subprocess
import signal
import sys

SALESFLOW_URL = "http://127.0.0.1:5000"
HRMS_URL = "http://127.0.0.1:5001"

def print_step(msg):
    print(f"\n{'='*50}\n{msg}\n{'='*50}")

def run_tests():
    print_step("1. PYTEST OUTPUT")
    subprocess.run([sys.executable, "-m", "pytest", "tests/"])

def start_services():
    print_step("2. STARTING SERVICES AND SEEDING")
    
    # Initialize and seed databases
    subprocess.run([sys.executable, "-m", "salesflow.seed"])
    subprocess.run([sys.executable, "-m", "hrms.seed"])

    sf_proc = subprocess.Popen([sys.executable, "-m", "salesflow.app"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    hrms_proc = subprocess.Popen([sys.executable, "-m", "hrms.app"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    
    # Wait for services to start
    time.sleep(3)
    
    try:
        requests.get(f"{SALESFLOW_URL}/api/agents")
        requests.get(f"{HRMS_URL}/api/employees")
        print("Both services started successfully.")
    except Exception as e:
        print(f"Failed to start services: {e}")
        
    return sf_proc, hrms_proc

def run_ten_events():
    print_step("3. TEN-EVENT LEDGER")
    events = [
        ("ev-01", "D-5001", "A-01", 1200000, "book", "2026-08-18T06:00:00Z"),
        ("ev-02", "D-5001", "A-01", 1200000, "close", "2026-08-19T07:00:00Z"),
        ("ev-03", "D-5002", "A-02", 850000, "close", "2026-08-19T08:00:00Z"),
        ("ev-03", "D-5002", "A-02", 850000, "close", "2026-08-19T08:00:00Z"), # duplicate event
        ("ev-05", "D-5003", "A-03", 2000000, "close", "2026-08-19T09:00:00Z"),
        ("ev-06", "D-5004", "A-04", 640000, "close", "2026-08-19T10:00:00Z"),
        ("ev-07", "D-5005", "A-05", 990000, "book", "2026-08-19T11:00:00Z"),
        ("ev-08", "D-5005", "A-05", 1150000, "close", "2026-08-19T12:00:00Z"),
        ("ev-09", "D-5006", "A-06", 700000, "close", "2026-08-19T13:00:00Z"),
        ("ev-10", "D-5001", "A-01", 1200000, "close", "2026-08-20T05:00:00Z"), # duplicate deal
    ]
    
    for i, e in enumerate(events):
        event_id, deal_id, agent_id, amount, action, occurred_at = e
        print(f"[{i+1}] Sending {action} for {deal_id} (Agent: {agent_id}, Event: {event_id})")
        payload = {
            "event_id": event_id,
            "agent_id": agent_id,
            "amount_aed": amount,
            "occurred_at": occurred_at
        }
        r = requests.post(f"{SALESFLOW_URL}/api/deals/{deal_id}/{action}", json=payload)
        
        if r.status_code >= 400:
            print(f"  SalesFlow rejected: {r.json()}")
        else:
            print(f"  SalesFlow accepted: {r.json()}")
            
    time.sleep(1) # wait for all events to settle
    
    # Fetch HRMS state to verify
    commissions = requests.get(f"{HRMS_URL}/api/commissions").json()
    print(f"\nFinal Commissions: {len(commissions)}")
    for c in commissions:
        print(f"  Deal: {c['deal_id']}, Amount: {c['amount_aed']}, Out of Sequence: {c['out_of_sequence']}")
        
def verify_duplicate_event():
    print_step("4. DUPLICATE EVENT BEHAVIOR (Message Idempotency)")
    # This was tested in event 4 (ev-03), check HRMS outbox directly to confirm
    r = requests.post(f"{HRMS_URL}/api/events", json={
        "event_id": "ev-03",
        "type": "deal.closed_won",
        "agent_id": "A-02",
        "deal_id": "D-5002",
        "amount_aed": 850000
    })
    print(f"Response for duplicate ev-03: {r.json()}")
    
def verify_duplicate_deal():
    print_step("5. DUPLICATE DEAL BEHAVIOR (Business Idempotency)")
    # This was tested in event 10 (ev-10, D-5001). We try again with a new event ID just in case
    r = requests.post(f"{HRMS_URL}/api/events", json={
        "event_id": "ev-new-dup",
        "type": "deal.closed_won",
        "agent_id": "A-01",
        "deal_id": "D-5001",
        "amount_aed": 1200000
    })
    print(f"Response for duplicate deal D-5001 with new event_id: {r.json()}")

def verify_a05_quarantine():
    print_step("6. A-05 QUARANTINE BEHAVIOR")
    q = requests.get(f"{HRMS_URL}/api/quarantine").json()
    print(f"Quarantine records: {len(q)}")
    for item in q:
        print(f"  Event: {item['event_id']}, Reason: {item['reason']}")

def verify_a03_employee():
    print_step("7. A-03 AUTOMATIC EMPLOYEE CREATION")
    employees = requests.get(f"{HRMS_URL}/api/employees").json()
    # A-03 name is Bikash Thapa
    auto_emp = [e for e in employees if e['name'] == "Bikash Thapa"]
    print(f"Found employee created for A-03: {auto_emp}")

def verify_a06_rejection():
    print_step("8. A-06 REJECTION")
    # This was event 9
    r = requests.post(f"{SALESFLOW_URL}/api/deals/D-5006/close", json={
        "event_id": "ev-test-a06",
        "agent_id": "A-06",
        "amount_aed": 1000
    })
    print(f"SalesFlow response for A-06: {r.json()} (Status: {r.status_code})")

def verify_hrms_down():
    print_step("9. HRMS-DOWN -> THREE DEALS -> RECOVERY -> DRAIN")
    
    print("Simulating HRMS DOWN...")
    requests.post(f"{HRMS_URL}/_chaos/down")
    
    print("Closing three deals in SalesFlow...")
    requests.post(f"{SALESFLOW_URL}/api/deals/D-9001/close", json={"agent_id": "A-01", "amount_aed": 100})
    requests.post(f"{SALESFLOW_URL}/api/deals/D-9002/close", json={"agent_id": "A-01", "amount_aed": 200})
    requests.post(f"{SALESFLOW_URL}/api/deals/D-9003/close", json={"agent_id": "A-01", "amount_aed": 300})
    
    outbox = requests.get(f"{SALESFLOW_URL}/api/outbox").json()
    pending = [e for e in outbox if e['status'] == 'pending']
    print(f"Outbox pending events: {len(pending)}")
    
    print("Bringing HRMS UP...")
    requests.post(f"{HRMS_URL}/_chaos/up")
    
    print("Draining Outbox...")
    drain_res = requests.post(f"{SALESFLOW_URL}/api/outbox/drain").json()
    print(f"Drain result: {drain_res}")
    
    commissions = requests.get(f"{HRMS_URL}/api/commissions").json()
    d9k = [c for c in commissions if c['deal_id'].startswith("D-9")]
    print(f"Commissions created from drained events: {len(d9k)}")

def verify_reconciliation():
    print_step("10. RECONCILIATION RESULT")
    r = requests.get(f"{HRMS_URL}/api/reconciliation").json()
    import json
    print(json.dumps(r, indent=2))

if __name__ == "__main__":
    run_tests()
    sf_proc, hrms_proc = start_services()
    try:
        run_ten_events()
        verify_duplicate_event()
        verify_duplicate_deal()
        verify_a05_quarantine()
        verify_a03_employee()
        verify_a06_rejection()
        verify_hrms_down()
        verify_reconciliation()
    finally:
        print_step("CLEANUP")
        sf_proc.terminate()
        hrms_proc.terminate()
        sf_proc.wait()
        hrms_proc.wait()
        print("Services stopped.")
