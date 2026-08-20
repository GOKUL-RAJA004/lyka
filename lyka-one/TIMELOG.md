# Lyka One - Time Log

## Part A: Planning & Setup
- Read requirements, design architecture, outline implementation plan: 30 minutes
- Scaffold project structure and set up dependencies: 15 minutes
- Define database schemas and SQLAlchemy models for both services: 20 minutes

## Part B: SalesFlow Implementation
- Implement agents and deals routes, outbox event generation: 45 minutes
- Implement outbox delivery and drain logic: 30 minutes
- Implement seed script for initial agents: 10 minutes

## Part C: HRMS Implementation
- Implement event consumption and message-level idempotency: 30 minutes
- Implement business-level idempotency and sequence tracking: 25 minutes
- Implement agent resolution, quarantine, and employee auto-creation: 35 minutes
- Implement chaos testing endpoints and reconciliation script: 25 minutes
- Implement seed script for employees and mappings: 10 minutes

## Part D: Testing & Documentation
- Write pytest suite for all scenarios (idempotency, quarantine, chaos, sequence): 45 minutes
- Debug import issues and test failures: 20 minutes
- Write README.md and extensive NOTES.md: 40 minutes

**Total Duration:** ~6.5 hours
