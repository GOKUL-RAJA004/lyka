# Lyka One - CRM & HRMS Assessment

This repository contains the solution for the Lyka One one-day practical assessment.

## Project Overview

The project consists of two separate Flask microservices:
1. **SalesFlow**: A CRM service that manages Agents, Deals, and an Event Outbox.
2. **HRMS**: An HR service that manages Employees, mappings, Commissions, and Idempotency tracking.

### Why Two Services?
To demonstrate microservice isolation. They communicate strictly via HTTP REST APIs.

### Why Two Databases?
To ensure strict data boundaries. SalesFlow cannot access HRMS data and vice-versa, preventing tight coupling and shared-database traps.

## Folder Structure
```
lyka-one/
├── salesflow/          # CRM Service
├── hrms/               # HRMS Service
├── tests/              # Pytest suite
├── README.md           # Instructions
├── NOTES.md            # Assessment questions and notes
├── TIMELOG.md          # Time log
└── requirements.txt    # Project dependencies
```

## Prerequisites
- Python 3.9+

## Installation

1. Create a virtual environment:
   ```bash
   python -m venv venv
   source venv/bin/activate  # On Windows: .\venv\Scripts\Activate.ps1
   ```
2. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```

## Initialization & Seeding

1. Seed SalesFlow (creates `salesflow.db` and populates Agents):
   ```bash
   python -m salesflow.seed
   ```
2. Seed HRMS (creates `hrms.db` and populates Employees & Mappings):
   ```bash
   python -m hrms.seed
   ```

## Running the Services

Open two separate terminal windows.

**Terminal 1 (SalesFlow):**
```bash
source venv/bin/activate
python -m salesflow.app
# Runs on port 5000
```

**Terminal 2 (HRMS):**
```bash
source venv/bin/activate
python -m hrms.app
# Runs on port 5001
```

## Running Tests
To run the automated test suite covering all business scenarios:
```bash
python -m pytest tests/
```

## API List

**SalesFlow (Port 5000):**
- `GET /health`
- `GET /api/agents`
- `GET /api/deals`
- `POST /api/deals/<deal_id>/book`
- `POST /api/deals/<deal_id>/close`
- `GET /api/outbox`
- `POST /api/outbox/drain`
- `GET /api/analytics`

**HRMS (Port 5001):**
- `GET /health`
- `GET /api/employees`
- `GET /api/mappings`
- `GET /api/commissions`
- `GET /api/quarantine`
- `POST /api/quarantine/<id>/resolve`
- `GET /api/reconciliation`
- `POST /api/events`
- `GET /api/workspace/analytics`
- `GET /api/workspace/reports`
- `PUT /api/workspace/leaves/<id>/status`
- `PUT /api/workspace/expenses/<id>/status`
- `POST /_chaos/down`
- `POST /_chaos/up`

## Example CURL Commands

**Book a deal in SalesFlow:**
```bash
curl -X POST http://127.0.0.1:5000/api/deals/D-5001/book \
-H "Content-Type: application/json" \
-d '{"agent_id": "A-01", "amount_aed": 1200000}'
```

**Close a deal in SalesFlow:**
```bash
curl -X POST http://127.0.0.1:5000/api/deals/D-5001/close \
-H "Content-Type: application/json" \
-d '{"agent_id": "A-01", "amount_aed": 1200000}'
```

**Drain the outbox:**
```bash
curl -X POST http://127.0.0.1:5000/api/outbox/drain
```

**View Commissions:**
```bash
curl http://127.0.0.1:5001/api/commissions
```

**Simulate HRMS Downtime:**
```bash
curl -X POST http://127.0.0.1:5001/_chaos/down
```
