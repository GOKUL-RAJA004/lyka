from salesflow.app import create_app
from salesflow.database import db
from salesflow.models import Agent

def seed_agents():
    agents = [
        {"id": "A-01", "name": "Ravi Kumar"},
        {"id": "A-02", "name": "Priya Menon"},
        {"id": "A-03", "name": "Bikash Thapa"},
        {"id": "A-04", "name": "Deepa Reddy"},
        {"id": "A-05", "name": "Anand Raj"},
    ]
    
    app = create_app()
    with app.app_context():
        db.create_all()
        if Agent.query.first() is not None:
            print("SalesFlow database already seeded. Skipping.")
            return

        for a_data in agents:
            agent = Agent(**a_data)
            db.session.add(agent)
        
        db.session.commit()
        print("SalesFlow seeded successfully.")

if __name__ == '__main__':
    seed_agents()
