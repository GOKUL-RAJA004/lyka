from hrms.app import create_app
from hrms.database import db
from hrms.models import (
    Employee, AgentEmployeeMapping, EmployeeProfile, AttendanceRecord,
    EodReport, LeaveRequest, ExpenseClaim, EmployeeTask, EmployeeAsset,
    Announcement, SalarySlip, SystemUser, TaskUpdate, ClientProject, ServiceRequest, Notification
)
from werkzeug.security import generate_password_hash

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
        db.create_all()
        if Employee.query.first() is not None:
            print("HRMS database already seeded. Skipping.")
            return

        
        for e_data in employees:
            db.session.add(Employee(**e_data))
        for m_data in mappings:
            db.session.add(AgentEmployeeMapping(**m_data))

        # Seed profile for Arun
        profile1 = EmployeeProfile(
            employee_id="E-101",
            dob="30/01/1995",
            gender="Male",
            permanent_address="Building 4, Business Bay, Dubai, UAE",
            department="Engineering",
            designation="Software Engineer",
            joining_date="15/01/2024",
            employment_type="Full Time",
            reporting_manager="Rahul Manager",
            account_holder="Arun Kumar",
            profile_completion_pct=100
        )
        db.session.add(profile1)

        # Seed profile for Priya
        profile2 = EmployeeProfile(
            employee_id="E-102",
            dob="15/05/1996",
            gender="Female",
            permanent_address="Dubai Marina, UAE",
            department="QA",
            designation="QA Engineer",
            joining_date="01/03/2024",
            employment_type="Full Time",
            reporting_manager="Rahul Manager",
            account_holder="Priya Kumar",
            profile_completion_pct=100
        )
        db.session.add(profile2)

        # Seed tasks for Arun
        task1 = EmployeeTask(employee_id="E-101", title="ABC Website Homepage", description="Prepare Client Website Homepage", priority="High", due_date="2026-08-25", status="Assigned")
        task2 = EmployeeTask(employee_id="E-101", title="Backend API Integration", description="Implement auth endpoints", priority="Medium", due_date="2026-08-28", status="Pending")
        db.session.add(task1)
        db.session.add(task2)

        db.session.flush() # to get task1.id

        # Seed attendance for Arun
        attendance = AttendanceRecord(employee_id="E-101", date_str="2026-08-20", check_in="09:00 AM", check_out="05:30 PM", mode="Office", work_duration="8h 30m", status="Checked out")
        db.session.add(attendance)

        # Seed System Users
        # ADMIN, HR, EMPLOYEE 1, EMPLOYEE 2, MANAGER, CLIENT, SALES / CRM
        hashed_pw = generate_password_hash("Demo@123")
        
        users = [
            SystemUser(id="U-ADMIN", username="System Administrator", email="admin@lykaone.local", password_hash=hashed_pw, title="System Administrator", authorized_roles="ADMIN", default_role="ADMIN", avatar_initials="SA"),
            SystemUser(id="U-HR", username="Anitha HR", email="hr@lykaone.local", password_hash=hashed_pw, title="HR Manager", authorized_roles="HR", default_role="HR", avatar_initials="AH"),
            SystemUser(id="E-101", username="Arun Kumar", email="employee1@lykaone.local", password_hash=hashed_pw, title="Software Engineer", authorized_roles="EMPLOYEE", default_role="EMPLOYEE", avatar_initials="AK"),
            SystemUser(id="E-102", username="Priya Kumar", email="employee2@lykaone.local", password_hash=hashed_pw, title="QA Engineer", authorized_roles="EMPLOYEE", default_role="EMPLOYEE", avatar_initials="PK"),
            SystemUser(id="U-MGR", username="Rahul Manager", email="manager@lykaone.local", password_hash=hashed_pw, title="Engineering Manager", authorized_roles="MANAGER", default_role="MANAGER", avatar_initials="RM"),
            SystemUser(id="U-CLIENT", username="ABC Client", email="client@lykaone.local", password_hash=hashed_pw, title="Enterprise Client", authorized_roles="CLIENT", default_role="CLIENT", avatar_initials="AC"),
            SystemUser(id="U-SALES", username="Sales Executive", email="sales@lykaone.local", password_hash=hashed_pw, title="Sales Executive", authorized_roles="SALES", default_role="SALES", avatar_initials="SE")
        ]
        for u in users:
            db.session.add(u)

        # Sample Client Project
        project = ClientProject(
            client_email="client@lykaone.local",
            service_name="ABC Website Development",
            status="In Progress",
            progress=65,
            project_manager="Rahul Manager",
            next_milestone="Homepage + Mobile Responsive Design",
            due_date="2026-08-25"
        )
        db.session.add(project)

        # Sample task update for ABC Website Homepage (Visible to client)
        update1 = TaskUpdate(
            task_id=task1.id,
            status="IN PROGRESS",
            progress=65,
            comment="Homepage development has been completed and is now under review.",
            client_visible=True
        )
        db.session.add(update1)

        # Sample internal employee update (Not visible to client)
        update2 = TaskUpdate(
            task_id=task2.id,
            status="IN PROGRESS",
            progress=20,
            comment="Waiting for API credentials from internal team.",
            client_visible=False
        )
        db.session.add(update2)

        # Sample Service Request
        request1 = ServiceRequest(
            client_email="client@lykaone.local",
            subject="Update company contact details",
            category="Website",
            priority="Normal",
            description="Please update our contact number to +971 4 123 4567 on the website footer.",
            status="OPEN"
        )
        db.session.add(request1)

        # Sample Notification for client
        notif1 = Notification(
            recipient_email="client@lykaone.local",
            title="Project Update",
            message="Your website project has reached 65% completion.",
            type="System",
            is_read=False
        )
        db.session.add(notif1)

        db.session.commit()
        print("HRMS seeded successfully with demo users and realistic data.")

if __name__ == '__main__':
    seed_hrms()
