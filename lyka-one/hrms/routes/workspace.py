from datetime import datetime, timezone
from flask import Blueprint, jsonify, request
from hrms.database import db
from hrms.state import AppState
from hrms.models import (
    Employee, EmployeeProfile, AttendanceRecord, EodReport,
    LeaveRequest, ExpenseClaim, EmployeeTask, EmployeeAsset,
    Announcement, Grievance, SalarySlip
)

workspace_bp = Blueprint('workspace', __name__)

def check_chaos():
    if AppState.is_down:
        return jsonify({"error": "Failed to load latest dashboard data. Please refresh once."}), 503
    return None

@workspace_bp.route('/dashboard', methods=['GET'])
def get_dashboard():
    chaos_err = check_chaos()
    if chaos_err: return chaos_err

    emp_id = request.args.get('employee_id', 'E-101')
    emp = Employee.query.get(emp_id)
    if not emp:
        return jsonify({"error": "Employee not found"}), 404

    profile = EmployeeProfile.query.get(emp_id)
    today_str = datetime.now().strftime('%Y-%m-%d')
    attendance = AttendanceRecord.query.filter_by(employee_id=emp_id, date_str=today_str).first()
    eod = EodReport.query.filter_by(employee_id=emp_id, date_str=today_str).first()

    pending_tasks = EmployeeTask.query.filter_by(employee_id=emp_id, status='Pending').count()
    in_progress_tasks = EmployeeTask.query.filter_by(employee_id=emp_id, status='In Progress').count()
    completed_tasks = EmployeeTask.query.filter_by(employee_id=emp_id, status='Completed').count()

    assigned_assets = EmployeeAsset.query.filter_by(employee_id=emp_id).count()
    unread_announcements = Announcement.query.filter_by(is_unread=True).count()

    # Build checklist
    checklist = [
        {
            "id": "checkin",
            "title": "Check-in",
            "status": "Checked in" if (attendance and attendance.check_in) else "Not yet",
            "color": "green" if (attendance and attendance.check_in) else "gray"
        },
        {
            "id": "lunch",
            "title": "Lunch",
            "status": "Pending",
            "color": "orange"
        },
        {
            "id": "eod",
            "title": "EOD",
            "status": eod.status if eod else "Draft",
            "color": "blue" if (eod and eod.status == 'Submitted') else "orange"
        },
        {
            "id": "tasks",
            "title": "Tasks",
            "status": f"{pending_tasks} pending",
            "color": "orange" if pending_tasks > 0 else "green"
        },
        {
            "id": "announcements",
            "title": "Announcements",
            "status": f"{unread_announcements} unread",
            "color": "blue" if unread_announcements > 0 else "gray"
        }
    ]

    return jsonify({
        "employee": {
            "id": emp.id,
            "name": emp.name,
            "department": profile.department if profile else "Designteam",
            "designation": profile.designation if profile else "Junior",
            "status": "Active"
        },
        "header_stats": {
            "pending": pending_tasks,
            "assets": assigned_assets,
            "unread": unread_announcements
        },
        "task_stats": {
            "pending": pending_tasks,
            "in_progress": in_progress_tasks,
            "completed": completed_tasks
        },
        "attendance_today": {
            "status": attendance.status if attendance else "Not started",
            "check_in": attendance.check_in if (attendance and attendance.check_in) else "-",
            "check_out": attendance.check_out if (attendance and attendance.check_out) else "-",
            "mode": attendance.mode if attendance else "Office",
            "work_duration": attendance.work_duration if attendance else "0s"
        },
        "eod_today": {
            "status": eod.status if eod else "Draft saved",
            "work_summary": eod.today_work if eod else "",
            "completed_tasks": eod.completed_tasks if eod else "",
            "challenges": eod.challenges if eod else "",
            "tomorrow_plan": eod.tomorrow_plan if eod else "",
            "notes": eod.notes if eod else ""
        },
        "checklist": checklist
    })

# Attendance Check In / Out
@workspace_bp.route('/attendance/check-in', methods=['POST'])
def check_in():
    chaos_err = check_chaos()
    if chaos_err: return chaos_err

    data = request.json or {}
    emp_id = data.get('employee_id', 'E-101')
    mode = data.get('mode', 'Office')
    today_str = datetime.now().strftime('%Y-%m-%d')
    now_str = datetime.now().strftime('%I:%M %p')

    rec = AttendanceRecord.query.filter_by(employee_id=emp_id, date_str=today_str).first()
    if not rec:
        rec = AttendanceRecord(employee_id=emp_id, date_str=today_str)
        db.session.add(rec)

    rec.check_in = now_str
    rec.mode = mode
    rec.status = 'Checked in'
    rec.work_duration = '0h 15m'
    db.session.commit()

    return jsonify({"message": "Checked in successfully", "status": rec.status, "check_in": rec.check_in, "mode": rec.mode})

@workspace_bp.route('/attendance/check-out', methods=['POST'])
def check_out():
    chaos_err = check_chaos()
    if chaos_err: return chaos_err

    data = request.json or {}
    emp_id = data.get('employee_id', 'E-101')
    today_str = datetime.now().strftime('%Y-%m-%d')
    now_str = datetime.now().strftime('%I:%M %p')

    rec = AttendanceRecord.query.filter_by(employee_id=emp_id, date_str=today_str).first()
    if not rec:
        return jsonify({"error": "Check-in record not found"}), 400

    rec.check_out = now_str
    rec.status = 'Checked out'
    rec.work_duration = '8h 30m'
    db.session.commit()

    return jsonify({"message": "Checked out successfully", "status": rec.status, "check_out": rec.check_out, "work_duration": rec.work_duration})

# EOD Report
@workspace_bp.route('/eod', methods=['POST'])
def save_eod():
    chaos_err = check_chaos()
    if chaos_err: return chaos_err

    data = request.json or {}
    emp_id = data.get('employee_id', 'E-101')
    today_str = datetime.now().strftime('%Y-%m-%d')

    rec = EodReport.query.filter_by(employee_id=emp_id, date_str=today_str).first()
    if not rec:
        rec = EodReport(employee_id=emp_id, date_str=today_str)
        db.session.add(rec)

    rec.today_work = data.get('today_work', '')
    rec.completed_tasks = data.get('completed_tasks', '')
    rec.challenges = data.get('challenges', '')
    rec.tomorrow_plan = data.get('tomorrow_plan', '')
    rec.notes = data.get('notes', '')
    rec.status = data.get('status', 'Submitted')
    db.session.commit()

    return jsonify({"message": "EOD report saved successfully", "status": rec.status})

# Profile Details
@workspace_bp.route('/profile', methods=['GET', 'PUT'])
def profile():
    chaos_err = check_chaos()
    if chaos_err: return chaos_err

    emp_id = request.args.get('employee_id', 'E-101') if request.method == 'GET' else (request.json or {}).get('employee_id', 'E-101')
    prof = EmployeeProfile.query.get(emp_id)
    if not prof:
        prof = EmployeeProfile(employee_id=emp_id)
        db.session.add(prof)
        db.session.commit()

    if request.method == 'PUT':
        data = request.json or {}
        for key in ('dob', 'gender', 'permanent_address', 'bio', 'emergency_contact', 'blood_group', 'account_holder', 'bank_name', 'ifsc_swift', 'branch'):
            if key in data:
                setattr(prof, key, data[key])
        db.session.commit()
        return jsonify({"message": "Profile updated successfully"})

    emp = Employee.query.get(emp_id)
    return jsonify({
        "employee_id": emp_id,
        "name": emp.name if emp else "Mathew Jacob",
        "dob": prof.dob,
        "gender": prof.gender,
        "permanent_address": prof.permanent_address,
        "bio": prof.bio,
        "department": prof.department,
        "designation": prof.designation,
        "joining_date": prof.joining_date,
        "employment_type": prof.employment_type,
        "reporting_manager": prof.reporting_manager,
        "work_location": prof.work_location,
        "shift": prof.shift,
        "govt_id": prof.govt_id,
        "pan_tax_id": prof.pan_tax_id,
        "national_id": prof.national_id,
        "emergency_contact": prof.emergency_contact,
        "blood_group": prof.blood_group,
        "account_holder": prof.account_holder,
        "bank_name": prof.bank_name,
        "account_number_masked": prof.account_number_masked,
        "ifsc_swift": prof.ifsc_swift,
        "branch": prof.branch,
        "profile_completion_pct": prof.profile_completion_pct
    })

# Leaves
@workspace_bp.route('/leaves', methods=['GET', 'POST'])
def leaves():
    chaos_err = check_chaos()
    if chaos_err: return chaos_err

    emp_id = request.args.get('employee_id', 'E-101') if request.method == 'GET' else (request.json or {}).get('employee_id', 'E-101')

    if request.method == 'POST':
        data = request.json or {}
        req = LeaveRequest(
            employee_id=emp_id,
            leave_type=data.get('leave_type', 'Casual'),
            start_date=data.get('start_date', ''),
            end_date=data.get('end_date', ''),
            reason=data.get('reason', ''),
            status='Pending'
        )
        db.session.add(req)
        db.session.commit()
        return jsonify({"message": "Leave application submitted successfully", "id": req.id})

    items = LeaveRequest.query.filter_by(employee_id=emp_id).all()
    available = 14
    used = len([l for l in items if l.status == 'Approved'])
    pending = len([l for l in items if l.status == 'Pending'])

    return jsonify({
        "summary": {"available": available - used, "used": used, "pending": pending, "total": available},
        "requests": [{
            "id": l.id,
            "leave_type": l.leave_type,
            "start_date": l.start_date,
            "end_date": l.end_date,
            "reason": l.reason,
            "status": l.status
        } for l in items]
    })

# Expenses
@workspace_bp.route('/expenses', methods=['GET', 'POST'])
def expenses():
    chaos_err = check_chaos()
    if chaos_err: return chaos_err

    emp_id = request.args.get('employee_id', 'E-101') if request.method == 'GET' else (request.json or {}).get('employee_id', 'E-101')

    if request.method == 'POST':
        data = request.json or {}
        exp = ExpenseClaim(
            employee_id=emp_id,
            expense_type=data.get('expense_type', 'Office Supplies'),
            amount_aed=float(data.get('amount_aed', 0)),
            claim_date=data.get('claim_date', datetime.now().strftime('%Y-%m-%d')),
            description=data.get('description', ''),
            receipt_filename=data.get('receipt_filename', 'receipt.pdf'),
            status='Pending'
        )
        db.session.add(exp)
        db.session.commit()
        return jsonify({"message": "Expense claim submitted successfully", "id": exp.id})

    items = ExpenseClaim.query.filter_by(employee_id=emp_id).all()
    total_amount = sum(e.amount_aed for e in items)
    pending_count = len([e for e in items if e.status == 'Pending'])
    approved_count = len([e for e in items if e.status in ('Approved', 'Paid')])

    return jsonify({
        "summary": {"total_claims": len(items), "total_amount_aed": total_amount, "pending": pending_count, "approved": approved_count},
        "claims": [{
            "id": e.id,
            "expense_type": e.expense_type,
            "amount_aed": e.amount_aed,
            "claim_date": e.claim_date,
            "description": e.description,
            "status": e.status
        } for e in items]
    })

# Tasks
@workspace_bp.route('/tasks', methods=['GET', 'PUT'])
def tasks():
    chaos_err = check_chaos()
    if chaos_err: return chaos_err

    emp_id = request.args.get('employee_id', 'E-101') if request.method == 'GET' else (request.json or {}).get('employee_id', 'E-101')

    if request.method == 'PUT':
        data = request.json or {}
        task_id = data.get('task_id')
        task = EmployeeTask.query.get(task_id)
        if task:
            task.status = data.get('status', task.status)
            db.session.commit()
            return jsonify({"message": "Task status updated", "status": task.status})
        return jsonify({"error": "Task not found"}), 404

    items = EmployeeTask.query.filter_by(employee_id=emp_id).all()
    return jsonify([{
        "id": t.id,
        "title": t.title,
        "description": t.description,
        "priority": t.priority,
        "due_date": t.due_date,
        "assigned_by": t.assigned_by,
        "status": t.status
    } for t in items])

# Assets
@workspace_bp.route('/assets', methods=['GET'])
def assets():
    chaos_err = check_chaos()
    if chaos_err: return chaos_err

    emp_id = request.args.get('employee_id', 'E-101')
    items = EmployeeAsset.query.filter_by(employee_id=emp_id).all()
    return jsonify([{
        "id": a.id,
        "asset_name": a.asset_name,
        "asset_code": a.asset_code,
        "assigned_date": a.assigned_date,
        "condition": a.condition,
        "status": a.status
    } for a in items])

# Announcements
@workspace_bp.route('/announcements', methods=['GET'])
def announcements():
    chaos_err = check_chaos()
    if chaos_err: return chaos_err

    items = Announcement.query.order_by(Announcement.id.desc()).all()
    return jsonify([{
        "id": a.id,
        "title": a.title,
        "category": a.category,
        "content": a.content,
        "published_date": a.published_date,
        "is_unread": a.is_unread
    } for a in items])

# Salary Slip
@workspace_bp.route('/salary-slip', methods=['GET'])
def salary_slip():
    chaos_err = check_chaos()
    if chaos_err: return chaos_err

    emp_id = request.args.get('employee_id', 'E-101')
    slip = SalarySlip.query.filter_by(employee_id=emp_id).order_by(SalarySlip.id.desc()).first()
    if not slip:
        return jsonify({
            "employee_id": emp_id,
            "month": "July 2026",
            "basic_salary": 12000.0,
            "allowances": 3500.0,
            "deductions": 500.0,
            "net_salary": 15000.0
        })

    return jsonify({
        "id": slip.id,
        "employee_id": slip.employee_id,
        "month": slip.month,
        "year": slip.year,
        "basic_salary": slip.basic_salary,
        "allowances": slip.allowances,
        "deductions": slip.deductions,
        "net_salary": slip.net_salary
    })

# Grievance
@workspace_bp.route('/grievance', methods=['GET', 'POST'])
def grievance():
    chaos_err = check_chaos()
    if chaos_err: return chaos_err

    emp_id = request.args.get('employee_id', 'E-101') if request.method == 'GET' else (request.json or {}).get('employee_id', 'E-101')

    if request.method == 'POST':
        data = request.json or {}
        g = Grievance(
            employee_id=emp_id,
            subject=data.get('subject', ''),
            category=data.get('category', 'General'),
            description=data.get('description', ''),
            priority=data.get('priority', 'Medium'),
            status='Open'
        )
        db.session.add(g)
        db.session.commit()
        return jsonify({"message": "Grievance submitted successfully", "id": g.id})

    items = Grievance.query.filter_by(employee_id=emp_id).all()
    return jsonify([{
        "id": g.id,
        "subject": g.subject,
        "category": g.category,
        "description": g.description,
        "priority": g.priority,
        "status": g.status,
        "created_at": g.created_at.isoformat()
    } for g in items])

# Policies
@workspace_bp.route('/policies', methods=['GET'])
def policies():
    chaos_err = check_chaos()
    if chaos_err: return chaos_err

    return jsonify([
        {"id": 1, "title": "HR & Code of Conduct Policy", "category": "HR", "updated_date": "01 Jan 2026", "description": "Guidelines for professional conduct, workplace standards, and core values."},
        {"id": 2, "title": "Leave & Time-Off Policy", "category": "Attendance", "updated_date": "15 Jan 2026", "description": "Comprehensive details on annual leave accrual, casual leave, and sick leave guidelines."},
        {"id": 3, "title": "Remote & Hybrid Work Policy", "category": "Workplace", "updated_date": "01 Feb 2026", "description": "Rules and eligibility criteria for remote check-ins and flexible working hours."},
        {"id": 4, "title": "Expense Reimbursement Policy", "category": "Finance", "updated_date": "10 Feb 2026", "description": "Eligible business expense categories, receipt requirements, and claim SLAs."},
        {"id": 5, "title": "IT & Cybersecurity Guidelines", "category": "IT", "updated_date": "01 Mar 2026", "description": "Device usage, password security, VPN requirements, and data safety protocols."}
    ])

# Offboarding
@workspace_bp.route('/offboarding', methods=['GET'])
def offboarding():
    chaos_err = check_chaos()
    if chaos_err: return chaos_err

    return jsonify({
        "status": "Not Initiated",
        "notice_period": "30 Days",
        "last_working_day": "-",
        "checklist": [
            {"step": "Resignation Submission", "status": "Not Started"},
            {"step": "Manager Exit Interview", "status": "Not Started"},
            {"step": "IT Asset Return", "status": "Not Started"},
            {"step": "Finance & No Dues Clearance", "status": "Not Started"},
            {"step": "HR Final Settlement", "status": "Not Started"}
        ]
    })
