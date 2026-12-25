from datetime import datetime, timezone
from hrms.database import db

class Employee(db.Model):
    __tablename__ = 'employees'
    id = db.Column(db.String(50), primary_key=True)
    name = db.Column(db.String(100), nullable=False)

class AgentEmployeeMapping(db.Model):
    __tablename__ = 'agent_employee_mapping'
    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    agent_id = db.Column(db.String(50), nullable=False, index=True)
    employee_id = db.Column(db.String(50), db.ForeignKey('employees.id'), nullable=False)

class Commission(db.Model):
    __tablename__ = 'commissions'
    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    deal_id = db.Column(db.String(50), unique=True, nullable=False) # Business idempotency
    employee_id = db.Column(db.String(50), db.ForeignKey('employees.id'), nullable=False)
    amount_aed = db.Column(db.Float, nullable=False)
    out_of_sequence = db.Column(db.Boolean, default=False, nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=lambda: datetime.now(timezone.utc))

class Quarantine(db.Model):
    __tablename__ = 'quarantine'
    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    event_id = db.Column(db.String(50), nullable=False)
    reason = db.Column(db.Text, nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=lambda: datetime.now(timezone.utc))

class ReceivedEvent(db.Model):
    __tablename__ = 'received_events'
    event_id = db.Column(db.String(50), primary_key=True) # Message idempotency
    deal_id = db.Column(db.String(50), nullable=True, index=True) # Used to track if a deal was booked
    event_type = db.Column(db.String(50), nullable=False)
    processed_at = db.Column(db.DateTime, nullable=False, default=lambda: datetime.now(timezone.utc))

# Workspace Models
class EmployeeProfile(db.Model):
    __tablename__ = 'employee_profiles'
    employee_id = db.Column(db.String(50), db.ForeignKey('employees.id'), primary_key=True)
    dob = db.Column(db.String(20), default='30/01/2005')
    gender = db.Column(db.String(20), default='Male')
    permanent_address = db.Column(db.Text, default='Building 4, Business Bay, Dubai, UAE')
    bio = db.Column(db.Text, default='Passionate about building scalable UI and systems.')
    department = db.Column(db.String(100), default='Designteam')
    designation = db.Column(db.String(100), default='Junior Design Engineer')
    joining_date = db.Column(db.String(20), default='15/01/2024')
    employment_type = db.Column(db.String(50), default='Full Time')
    reporting_manager = db.Column(db.String(100), default='Ravi Kumar')
    work_location = db.Column(db.String(100), default='Dubai Main Office')
    shift = db.Column(db.String(50), default='09:00 AM - 06:00 PM GST')
    govt_id = db.Column(db.String(50), default='AE-784-2024-998811')
    pan_tax_id = db.Column(db.String(50), default='TAX-UAE-990812')
    national_id = db.Column(db.String(50), default='784-1995-1234567-1')
    emergency_contact = db.Column(db.String(100), default='+971 50 123 4567 (Brother)')
    blood_group = db.Column(db.String(10), default='O+')
    account_holder = db.Column(db.String(100), default='Mathew Jacob')
    bank_name = db.Column(db.String(100), default='Emirates NBD')
    account_number_masked = db.Column(db.String(50), default='XXXX XXXX 1234')
    ifsc_swift = db.Column(db.String(50), default='EBILAEADXXX')
    branch = db.Column(db.String(100), default='Downtown Branch, Dubai')
    profile_completion_pct = db.Column(db.Integer, default=46)

class AttendanceRecord(db.Model):
    __tablename__ = 'attendance_records'
    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    employee_id = db.Column(db.String(50), db.ForeignKey('employees.id'), nullable=False, index=True)
    date_str = db.Column(db.String(20), nullable=False, index=True) # e.g. 2026-08-20
    check_in = db.Column(db.String(30), nullable=True) # e.g. 09:00 AM
    check_out = db.Column(db.String(30), nullable=True)
    mode = db.Column(db.String(20), default='Office') # Office, Remote, Hybrid
    work_duration = db.Column(db.String(50), default='0s')
    status = db.Column(db.String(50), default='Not checked in') # Not checked in, Checked in, Checked out

class EodReport(db.Model):
    __tablename__ = 'eod_reports'
    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    employee_id = db.Column(db.String(50), db.ForeignKey('employees.id'), nullable=False)
    date_str = db.Column(db.String(20), nullable=False)
    today_work = db.Column(db.Text, nullable=True)
    completed_tasks = db.Column(db.Text, nullable=True)
    challenges = db.Column(db.Text, nullable=True)
    tomorrow_plan = db.Column(db.Text, nullable=True)
    notes = db.Column(db.Text, nullable=True)
    status = db.Column(db.String(20), default='Draft') # Draft, Submitted

class LeaveRequest(db.Model):
    __tablename__ = 'leave_requests'
    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    employee_id = db.Column(db.String(50), db.ForeignKey('employees.id'), nullable=False)
    leave_type = db.Column(db.String(50), nullable=False) # Annual, Casual, Sick
    start_date = db.Column(db.String(20), nullable=False)
    end_date = db.Column(db.String(20), nullable=False)
    reason = db.Column(db.Text, nullable=False)
    status = db.Column(db.String(20), default='Pending') # Pending, Approved, Rejected
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))

class ExpenseClaim(db.Model):
    __tablename__ = 'expense_claims'
    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    employee_id = db.Column(db.String(50), db.ForeignKey('employees.id'), nullable=False)
    expense_type = db.Column(db.String(50), nullable=False) # Travel, Meals, Office Supplies, Client Meeting
    amount_aed = db.Column(db.Float, nullable=False)
    claim_date = db.Column(db.String(20), nullable=False)
    description = db.Column(db.Text, nullable=False)
    receipt_filename = db.Column(db.String(255), nullable=True)
    status = db.Column(db.String(20), default='Pending') # Pending, Approved, Rejected, Paid
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))

class EmployeeTask(db.Model):
    __tablename__ = 'employee_tasks'
    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    employee_id = db.Column(db.String(50), db.ForeignKey('employees.id'), nullable=False)
    title = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text, nullable=True)
    priority = db.Column(db.String(20), default='Medium') # High, Medium, Low
    due_date = db.Column(db.String(20), nullable=False)
    assigned_by = db.Column(db.String(100), default='Ravi Kumar')
    status = db.Column(db.String(20), default='Pending') # Pending, In Progress, Completed

class EmployeeAsset(db.Model):
    __tablename__ = 'employee_assets'
    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    employee_id = db.Column(db.String(50), db.ForeignKey('employees.id'), nullable=False)
    asset_name = db.Column(db.String(100), nullable=False)
    asset_code = db.Column(db.String(50), nullable=False)
    assigned_date = db.Column(db.String(20), nullable=False)
    condition = db.Column(db.String(50), default='Good condition')
    status = db.Column(db.String(20), default='Assigned')

class Announcement(db.Model):
    __tablename__ = 'announcements'
    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    title = db.Column(db.String(200), nullable=False)
    category = db.Column(db.String(50), default='General')
    content = db.Column(db.Text, nullable=False)
    published_date = db.Column(db.String(20), nullable=False)
    is_unread = db.Column(db.Boolean, default=True)

class Grievance(db.Model):
    __tablename__ = 'grievances'
    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    employee_id = db.Column(db.String(50), db.ForeignKey('employees.id'), nullable=False)
    subject = db.Column(db.String(200), nullable=False)
    category = db.Column(db.String(50), nullable=False)
    description = db.Column(db.Text, nullable=False)
    priority = db.Column(db.String(20), default='Medium')
    attachment = db.Column(db.String(255), nullable=True)
    status = db.Column(db.String(30), default='Open') # Open, Under Review, Resolved, Closed
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))

class SalarySlip(db.Model):
    __tablename__ = 'salary_slips'
    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    employee_id = db.Column(db.String(50), db.ForeignKey('employees.id'), nullable=False)
    month = db.Column(db.String(20), nullable=False) # e.g. July 2026
    year = db.Column(db.Integer, nullable=False)
    basic_salary = db.Column(db.Float, nullable=False)
    allowances = db.Column(db.Float, nullable=False)
    deductions = db.Column(db.Float, nullable=False)
    net_salary = db.Column(db.Float, nullable=False)

class SystemUser(db.Model):
    __tablename__ = 'system_users'
    id = db.Column(db.String(50), primary_key=True)
    username = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(100), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False, default='')
    title = db.Column(db.String(100), nullable=False)
    authorized_roles = db.Column(db.String(200), nullable=False)
    default_role = db.Column(db.String(50), nullable=False, default="EMPLOYEE")
    avatar_initials = db.Column(db.String(5), default="GK")
    avatar_url = db.Column(db.String(255), nullable=True)
    notification_preferences = db.Column(db.Text, default='{"email_notifications": true, "task_assignments": true, "task_updates": true, "leave_updates": true, "announcements": true, "client_updates": true, "crm_updates": true}')

class RolePermission(db.Model):
    __tablename__ = 'role_permissions'
    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    role = db.Column(db.String(50), nullable=False)
    permission = db.Column(db.String(100), nullable=False)

class TaskUpdate(db.Model):
    __tablename__ = 'task_updates'
    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    task_id = db.Column(db.Integer, db.ForeignKey('employee_tasks.id'), nullable=False)
    status = db.Column(db.String(30), nullable=False)
    progress = db.Column(db.Integer, default=0)
    comment = db.Column(db.Text, nullable=True)
    client_visible = db.Column(db.Boolean, default=False)
    updated_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))

class ClientProject(db.Model):
    __tablename__ = 'client_projects'
    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    client_email = db.Column(db.String(100), nullable=False)
    service_name = db.Column(db.String(100), nullable=False)
    status = db.Column(db.String(50), default='In Progress')
    progress = db.Column(db.Integer, default=0)
    project_manager = db.Column(db.String(100), nullable=True)
    next_milestone = db.Column(db.String(200), nullable=True)
    due_date = db.Column(db.String(20), nullable=True)
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))

class ServiceRequest(db.Model):
    __tablename__ = 'service_requests'
    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    client_email = db.Column(db.String(100), nullable=False)
    subject = db.Column(db.String(200), nullable=False)
    category = db.Column(db.String(50), nullable=False)
    priority = db.Column(db.String(20), default='Normal')
    description = db.Column(db.Text, nullable=False)
    status = db.Column(db.String(30), default='OPEN') # OPEN, IN PROGRESS, RESOLVED, CLOSED
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))

class Notification(db.Model):
    __tablename__ = 'notifications'
    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    recipient_email = db.Column(db.String(100), nullable=False)
    title = db.Column(db.String(200), nullable=False)
    message = db.Column(db.Text, nullable=False)
    type = db.Column(db.String(50), nullable=False)
    is_read = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))
