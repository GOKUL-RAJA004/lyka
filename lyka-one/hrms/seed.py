from hrms.app import create_app
from hrms.database import db
from hrms.models import Employee, AgentEmployeeMapping

def seed_hrms():
    employees = [
        {"id": "E-101", "name": "Ravi Kumar"},
        {"id": "E-102", "name": "Priya Menon"},
        {"id": "E-104", "name": "Deepa Reddy"},
        {"id": "E-105", "name": "Anand Raj"},
        {"id": "E-109", "name": "Anand Raj"},
    ]
    
    mappings = [
        {"agent_id": "A-01", "employee_id": "E-101"},
        {"agent_id": "A-02", "employee_id": "E-102"},
        {"agent_id": "A-04", "employee_id": "E-104"},
        {"agent_id": "A-05", "employee_id": "E-105"},
        {"agent_id": "A-05", "employee_id": "E-109"},
    ]
    
    app = create_app()
    with app.app_context():
        db.drop_all()
        db.create_all()
        
        for e_data in employees:
            db.session.add(Employee(**e_data))
            
        for m_data in mappings:
            db.session.add(AgentEmployeeMapping(**m_data))
            
        db.session.commit()
        print("HRMS seeded successfully.")

if __name__ == '__main__':
    seed_hrms()
