from hrms.app import create_app
from hrms.database import db
from hrms.models import (
    Employee, AgentEmployeeMapping, EmployeeProfile, AttendanceRecord,
    EodReport, LeaveRequest, ExpenseClaim, EmployeeTask, EmployeeAsset,
    Announcement, SalarySlip
)

def seed_hrms():
    employees = [
        {"id": "E-101", "name": "Mathew Jacob"},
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

        # Seed profile for E-101 (Mathew Jacob)
        profile = EmployeeProfile(
            employee_id="E-101",
            dob="30/01/2005",
            gender="Male",
            permanent_address="Building 4, Business Bay, Dubai, UAE",
            bio="Junior Design Engineer passionate about user experience and responsive architecture.",
            department="Designteam",
            designation="Junior Design Engineer",
            joining_date="15/01/2024",
            employment_type="Full Time",
            reporting_manager="Ravi Kumar",
            work_location="Dubai Main Office",
            shift="09:00 AM - 06:00 PM GST",
            govt_id="AE-784-2024-998811",
            pan_tax_id="TAX-UAE-990812",
            national_id="784-1995-1234567-1",
            emergency_contact="+971 50 123 4567 (Brother)",
            blood_group="O+",
            account_holder="Mathew Jacob",
            bank_name="Emirates NBD",
            account_number_masked="XXXX XXXX 1234",
            ifsc_swift="EBILAEADXXX",
            branch="Downtown Branch, Dubai",
            profile_completion_pct=46
        )
        db.session.add(profile)

        # Seed tasks for E-101
        tasks = [
            EmployeeTask(employee_id="E-101", title="Review UI Component Specs", description="Inspect and align dashboard design with corporate identity guidelines.", priority="High", due_date="2026-08-22", status="Pending"),
            EmployeeTask(employee_id="E-101", title="Submit Weekly Progress Summary", description="Compile design team deliverables and share with engineering lead.", priority="Medium", due_date="2026-08-25", status="In Progress"),
            EmployeeTask(employee_id="E-101", title="Complete Security Awareness Training", description="Mandatory annual IT policy and data protection module.", priority="Low", due_date="2026-08-18", status="Completed")
        ]
        for t in tasks:
            db.session.add(t)

        # Seed asset for E-101
        asset = EmployeeAsset(employee_id="E-101", asset_name="MacBook Pro 16\"", asset_code="LT-001", assigned_date="2024-01-16", condition="Good condition", status="Assigned")
        db.session.add(asset)

        # Seed announcements
        announcements = [
            Announcement(title="Q3 All-Hands Company Townhall", category="general", content="Join us this Thursday at 4 PM GST for the quarterly company updates and leadership Q&A.", published_date="14 Aug 2026", is_unread=True),
            Announcement(title="Updated Remote Work Guidelines", category="HR", content="Please review the revised policy regarding hybrid check-ins and core collaboration hours.", published_date="10 Aug 2026", is_unread=False)
        ]
        for a in announcements:
            db.session.add(a)

        # Seed salary slip
        slip = SalarySlip(employee_id="E-101", month="July", year=2026, basic_salary=12000.0, allowances=3500.0, deductions=500.0, net_salary=15000.0)
        db.session.add(slip)

        # Seed Leave request
        leave = LeaveRequest(employee_id="E-101", leave_type="Annual", start_date="2026-09-01", end_date="2026-09-05", reason="Family vacation", status="Approved")
        db.session.add(leave)

        # Seed Expense claim
        expense = ExpenseClaim(employee_id="E-101", expense_type="Office Supplies", amount_aed=450.0, claim_date="2026-08-12", description="Ergonomic mouse and desk setup accessories", receipt_filename="receipt_450.pdf", status="Approved")
        db.session.add(expense)

        db.session.commit()
        print("HRMS seeded successfully.")

if __name__ == '__main__':
    seed_hrms()
