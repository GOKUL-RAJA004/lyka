import json
import logging
from datetime import datetime, timezone
import requests as http_requests
from flask import Blueprint, jsonify, request, session, current_app
from sqlalchemy import func
from hrms.database import db
from hrms.state import AppState
from hrms.models import (
    Employee, EmployeeProfile, AttendanceRecord, EodReport,
    LeaveRequest, ExpenseClaim, EmployeeTask, EmployeeAsset,
    Announcement, Grievance, SalarySlip, SystemUser,
    TaskUpdate, ClientProject, ServiceRequest, Notification,
    Commission, Quarantine
)
from hrms.routes.auth import generate_sso_token
from hrms.utils.email import send_email, generate_html_template, check_preferences
from hrms.config import Config

logger = logging.getLogger(__name__)
workspace_bp = Blueprint('workspace', __name__)


def check_chaos():
    if AppState.is_down:
        return jsonify({"error": "Failed to load latest dashboard data. Please refresh once."}), 503
    return None


def _resolve_caller():
    """Returns (user_id, user_role) bound to session when authenticated, or headers in TESTING."""
    if session.get('authenticated'):
        uid = session.get('user_id')
        role = request.headers.get('X-User-Role') or session.get('role') or 'EMPLOYEE'
        return uid, role

    if not current_app.config.get('TESTING'):
        return None, None

    user_role = request.headers.get('X-User-Role') or request.args.get('role') or 'EMPLOYEE'
    user_id = request.headers.get('X-User-Id') or request.args.get('user_id')
    return user_id, user_role


def verify_role(allowed_roles):
    """
    Enforces backend Role-Based Access Control (RBAC).
    In production, requires an authenticated Flask session.
    In TESTING mode, validates X-User-Id and X-User-Role against SystemUser.
    """
    user_id, user_role = _resolve_caller()
    if not user_id:
        return jsonify({"error": "Authentication required"}), 401

    user = db.session.get(SystemUser, user_id)
    if not user:
        return jsonify({"error": f"Forbidden: Unknown user {user_id}"}), 403

    authorized = [r.strip() for r in user.authorized_roles.split(',') if r.strip()]
    if user_role not in authorized and 'ADMIN' not in authorized:
        return jsonify({"error": f"Forbidden: User {user_id} is not authorized for role {user_role}"}), 403

    allowed_list = [allowed_roles] if isinstance(allowed_roles, str) else allowed_roles
    if user_role == 'ADMIN' or user_role in allowed_list:
        return None

    return jsonify({"error": f"Forbidden: Access denied for role {user_role}"}), 403


def _calculate_duration_str(check_in_str, check_out_str):
    try:
        t_in = datetime.strptime(check_in_str, '%I:%M %p')
        t_out = datetime.strptime(check_out_str, '%I:%M %p')
        diff_seconds = int((t_out - t_in).total_seconds())
        if diff_seconds < 0:
            diff_seconds += 24 * 3600
        hours, rem = divmod(diff_seconds, 3600)
        minutes = rem // 60
        return f"{hours}h {minutes}m"
    except (ValueError, TypeError):
        return "0h 0m"


@workspace_bp.route('/user/me', methods=['GET'])
def get_current_user():
    err = verify_role(['ADMIN', 'HR', 'MANAGER', 'EMPLOYEE', 'SALES', 'CLIENT'])
    if err:
        return err

    user_id, _ = _resolve_caller()
    user = db.session.get(SystemUser, user_id)
    if not user:
        return jsonify({"error": "User not found"}), 404

    roles_list = [r.strip() for r in user.authorized_roles.split(',') if r.strip()]
    return jsonify({
        "id": user.id,
        "username": user.username,
        "email": user.email,
        "title": user.title,
        "authorized_roles": roles_list,
        "active_role": session.get('role') or user.default_role,
        "avatar_initials": user.avatar_initials
    })


@workspace_bp.route('/users', methods=['GET'])
def list_system_users():
    err = verify_role(['ADMIN', 'HR'])
    if err:
        return err
    users = SystemUser.query.all()
    return jsonify([{
        "id": u.id,
        "username": u.username,
        "email": u.email,
        "title": u.title,
        "authorized_roles": [r.strip() for r in u.authorized_roles.split(',') if r.strip()],
        "default_role": u.default_role
    } for u in users])


@workspace_bp.route('/user/switch-role', methods=['POST'])
def switch_user_role():
    data = request.get_json(silent=True) or {}
    target_role = data.get('role')
    if not target_role:
        return jsonify({"error": "Target role is required"}), 400

    if session.get('authenticated'):
        user_id = session.get('user_id')
    elif current_app.config.get('TESTING'):
        user_id = data.get('user_id')
    else:
        return jsonify({"error": "Authentication required"}), 401

    if not user_id:
        return jsonify({"error": "user_id is required"}), 400

    user = db.session.get(SystemUser, user_id)
    if not user:
        return jsonify({"error": "User not found"}), 404

    authorized = [r.strip() for r in user.authorized_roles.split(',') if r.strip()]
    if target_role not in authorized and 'ADMIN' not in authorized:
        return jsonify({"error": f"Forbidden: Role {target_role} is not authorized for user {user_id}"}), 403

    user.default_role = target_role
    if session.get('authenticated'):
        session['role'] = target_role
    db.session.commit()

    resp = {
        "message": f"Successfully switched to {target_role} workspace",
        "active_role": target_role,
        "user_id": user.id
    }
    if target_role == 'SALES':
        token = generate_sso_token(user, active_role='SALES')
        resp["sso_url"] = f"{Config.SALESFLOW_URL.rstrip('/')}/?sso={token}"
    return jsonify(resp)


@workspace_bp.route('/dashboard', methods=['GET'])
def get_dashboard():
    chaos_err = check_chaos()
    if chaos_err:
        return chaos_err
    err = verify_role(['ADMIN', 'HR', 'MANAGER', 'EMPLOYEE', 'SALES', 'CLIENT'])
    if err:
        return err

    caller_id, caller_role = _resolve_caller()
    emp_id = request.args.get('employee_id') or caller_id or 'E-101'
    emp = db.session.get(Employee, emp_id)
    if not emp:
        # Non-employee system users (like ADMIN/HR/CLIENT) still have a dashboard view
        user = db.session.get(SystemUser, emp_id) or db.session.get(SystemUser, caller_id)
        emp_name = user.username if user else "Workspace User"
        emp_dept = "Management" if caller_role in ('ADMIN', 'HR', 'MANAGER') else "Operations"
        emp_desig = user.title if user else caller_role
    else:
        emp_name = emp.name
        profile = db.session.get(EmployeeProfile, emp_id)
        emp_dept = profile.department if profile else "Engineering"
        emp_desig = profile.designation if profile else "Software Engineer"

    today_str = datetime.now(timezone.utc).strftime('%Y-%m-%d')
    attendance = AttendanceRecord.query.filter_by(employee_id=emp_id, date_str=today_str).first()
    eod = EodReport.query.filter_by(employee_id=emp_id, date_str=today_str).first()

    pending_tasks = EmployeeTask.query.filter_by(employee_id=emp_id, status='Pending').count()
    in_progress_tasks = EmployeeTask.query.filter_by(employee_id=emp_id, status='In Progress').count()
    completed_tasks = EmployeeTask.query.filter_by(employee_id=emp_id, status='Completed').count()

    assigned_assets = EmployeeAsset.query.filter_by(employee_id=emp_id).count()
    unread_announcements = Announcement.query.filter_by(is_unread=True).count()

    checklist = [
        {
            "id": "checkin",
            "title": "Check-in",
            "status": "Checked in" if (attendance and attendance.check_in) else "Not yet",
            "color": "green" if (attendance and attendance.check_in) else "gray"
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
            "id": emp_id,
            "name": emp_name,
            "department": emp_dept,
            "designation": emp_desig,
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
            "work_duration": attendance.work_duration if attendance else "0h 0m"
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


@workspace_bp.route('/attendance/check-in', methods=['POST'])
def check_in():
    chaos_err = check_chaos()
    if chaos_err:
        return chaos_err
    err = verify_role(['ADMIN', 'HR', 'MANAGER', 'EMPLOYEE'])
    if err:
        return err

    caller_id, _ = _resolve_caller()
    data = request.get_json(silent=True) or {}
    emp_id = data.get('employee_id') or caller_id or 'E-101'
    mode = data.get('mode', 'Office')
    if mode not in ('Office', 'Remote', 'Hybrid'):
        return jsonify({"error": "Invalid attendance mode"}), 400

    today_str = datetime.now(timezone.utc).strftime('%Y-%m-%d')
    now_str = datetime.now(timezone.utc).strftime('%I:%M %p')

    rec = AttendanceRecord.query.filter_by(employee_id=emp_id, date_str=today_str).first()
    if not rec:
        rec = AttendanceRecord(employee_id=emp_id, date_str=today_str)
        db.session.add(rec)

    rec.check_in = now_str
    rec.mode = mode
    rec.status = 'Checked in'
    rec.work_duration = '0h 0m'
    db.session.commit()

    return jsonify({"message": "Checked in successfully", "status": rec.status, "check_in": rec.check_in, "mode": rec.mode})


@workspace_bp.route('/attendance/check-out', methods=['POST'])
def check_out():
    chaos_err = check_chaos()
    if chaos_err:
        return chaos_err
    err = verify_role(['ADMIN', 'HR', 'MANAGER', 'EMPLOYEE'])
    if err:
        return err

    caller_id, _ = _resolve_caller()
    data = request.get_json(silent=True) or {}
    emp_id = data.get('employee_id') or caller_id or 'E-101'
    today_str = datetime.now(timezone.utc).strftime('%Y-%m-%d')
    now_str = datetime.now(timezone.utc).strftime('%I:%M %p')

    rec = AttendanceRecord.query.filter_by(employee_id=emp_id, date_str=today_str).first()
    if not rec or not rec.check_in:
        return jsonify({"error": "Check-in record not found"}), 400

    rec.check_out = now_str
    rec.status = 'Checked out'
    rec.work_duration = _calculate_duration_str(rec.check_in, now_str)
    db.session.commit()

    return jsonify({"message": "Checked out successfully", "status": rec.status, "check_out": rec.check_out, "work_duration": rec.work_duration})


@workspace_bp.route('/eod', methods=['POST'])
def save_eod():
    chaos_err = check_chaos()
    if chaos_err:
        return chaos_err
    err = verify_role(['ADMIN', 'HR', 'MANAGER', 'EMPLOYEE'])
    if err:
        return err

    caller_id, _ = _resolve_caller()
    data = request.get_json(silent=True) or {}
    emp_id = data.get('employee_id') or caller_id or 'E-101'
    today_str = datetime.now(timezone.utc).strftime('%Y-%m-%d')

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


@workspace_bp.route('/profile', methods=['GET', 'PUT'])
def profile():
    chaos_err = check_chaos()
    if chaos_err:
        return chaos_err
    err = verify_role(['ADMIN', 'HR', 'MANAGER', 'EMPLOYEE', 'SALES', 'CLIENT'])
    if err:
        return err

    caller_id, caller_role = _resolve_caller()
    req_data = (request.get_json(silent=True) or {}) if request.method == 'PUT' else {}
    emp_id = request.args.get('employee_id') if request.method == 'GET' else req_data.get('employee_id')
    emp_id = emp_id or caller_id

    if emp_id != caller_id and caller_role not in ('ADMIN', 'HR'):
        return jsonify({"error": "Forbidden: Cannot access another user's profile"}), 403

    prof = db.session.get(EmployeeProfile, emp_id)
    if not prof and db.session.get(Employee, emp_id):
        prof = EmployeeProfile(employee_id=emp_id)
        db.session.add(prof)
        db.session.commit()

    if request.method == 'PUT':
        if prof:
            for key in ('dob', 'gender', 'permanent_address', 'bio', 'emergency_contact', 'blood_group', 'account_holder', 'bank_name', 'ifsc_swift', 'branch'):
                if key in req_data:
                    setattr(prof, key, req_data[key])

        user = db.session.get(SystemUser, emp_id)
        if user:
            if 'email' in req_data and req_data['email']:
                user.email = req_data['email'].strip().lower()
            if 'notification_preferences' in req_data:
                user.notification_preferences = json.dumps(req_data['notification_preferences'])
            if 'avatar_url' in req_data:
                user.avatar_url = req_data['avatar_url']

        db.session.commit()
        return jsonify({"message": "Profile updated successfully"})

    emp = db.session.get(Employee, emp_id)
    user = db.session.get(SystemUser, emp_id)
    return jsonify({
        "employee_id": emp_id,
        "name": emp.name if emp else (user.username if user else "Workspace User"),
        "dob": prof.dob if prof else "",
        "gender": prof.gender if prof else "",
        "permanent_address": prof.permanent_address if prof else "",
        "bio": prof.bio if prof else "",
        "department": prof.department if prof else "",
        "designation": prof.designation if prof else (user.title if user else ""),
        "joining_date": prof.joining_date if prof else "",
        "employment_type": prof.employment_type if prof else "",
        "reporting_manager": prof.reporting_manager if prof else "",
        "work_location": prof.work_location if prof else "",
        "shift": prof.shift if prof else "",
        "govt_id": prof.govt_id if prof else "",
        "pan_tax_id": prof.pan_tax_id if prof else "",
        "national_id": prof.national_id if prof else "",
        "emergency_contact": prof.emergency_contact if prof else "",
        "blood_group": prof.blood_group if prof else "",
        "account_holder": prof.account_holder if prof else "",
        "bank_name": prof.bank_name if prof else "",
        "account_number_masked": prof.account_number_masked if prof else "",
        "ifsc_swift": prof.ifsc_swift if prof else "",
        "branch": prof.branch if prof else "",
        "profile_completion_pct": prof.profile_completion_pct if prof else 50
    })


@workspace_bp.route('/leaves', methods=['GET', 'POST'])
def leaves():
    chaos_err = check_chaos()
    if chaos_err:
        return chaos_err
    err = verify_role(['ADMIN', 'HR', 'MANAGER', 'EMPLOYEE'])
    if err:
        return err

    caller_id, caller_role = _resolve_caller()
    data = (request.get_json(silent=True) or {}) if request.method == 'POST' else {}
    emp_id = request.args.get('employee_id') if request.method == 'GET' else data.get('employee_id')
    emp_id = emp_id or caller_id

    if request.method == 'POST':
        start_date = (data.get('start_date') or '').strip()
        end_date = (data.get('end_date') or '').strip()
        reason = (data.get('reason') or '').strip()
        if not start_date or not end_date or not reason:
            return jsonify({"error": "start_date, end_date, and reason are required"}), 400

        req = LeaveRequest(
            employee_id=emp_id,
            leave_type=data.get('leave_type', 'Casual'),
            start_date=start_date,
            end_date=end_date,
            reason=reason,
            status='Pending'
        )
        db.session.add(req)
        db.session.commit()

        user = db.session.get(SystemUser, emp_id)
        if user and user.email and check_preferences(user.notification_preferences, 'leave_updates'):
            html = generate_html_template(
                title="Leave Request Submitted",
                body=f"Your {req.leave_type} leave request from {req.start_date} to {req.end_date} has been submitted successfully.",
                action_url=f"{Config.HRMS_URL.rstrip('/')}/",
                action_text="View Leave Status"
            )
            send_email(user.email, "Leave Request Submitted", html)

        return jsonify({"message": "Leave application submitted successfully", "id": req.id})

    if caller_role in ('ADMIN', 'HR', 'MANAGER') and not request.args.get('employee_id'):
        items = LeaveRequest.query.order_by(LeaveRequest.id.desc()).all()
    else:
        items = LeaveRequest.query.filter_by(employee_id=emp_id).order_by(LeaveRequest.id.desc()).all()

    available = 14
    used = len([l for l in items if l.status == 'Approved'])
    pending = len([l for l in items if l.status == 'Pending'])

    return jsonify({
        "summary": {"available": max(available - used, 0), "used": used, "pending": pending, "total": available},
        "requests": [{
            "id": l.id,
            "employee_id": l.employee_id,
            "leave_type": l.leave_type,
            "start_date": l.start_date,
            "end_date": l.end_date,
            "reason": l.reason,
            "status": l.status
        } for l in items]
    })


@workspace_bp.route('/leaves/<int:leave_id>/status', methods=['PUT'])
def update_leave_status(leave_id):
    err = verify_role(['ADMIN', 'HR', 'MANAGER'])
    if err:
        return err
    data = request.get_json(silent=True) or {}
    new_status = data.get('status')
    if new_status not in ('Approved', 'Rejected', 'Pending'):
        return jsonify({"error": "Invalid leave status"}), 400

    req = db.session.get(LeaveRequest, leave_id)
    if not req:
        return jsonify({"error": "Leave request not found"}), 404

    req.status = new_status
    db.session.commit()
    return jsonify({"message": f"Leave request {new_status.lower()}", "status": req.status})


@workspace_bp.route('/expenses', methods=['GET', 'POST'])
def expenses():
    chaos_err = check_chaos()
    if chaos_err:
        return chaos_err
    err = verify_role(['ADMIN', 'HR', 'MANAGER', 'EMPLOYEE'])
    if err:
        return err

    caller_id, caller_role = _resolve_caller()
    data = (request.get_json(silent=True) or {}) if request.method == 'POST' else {}
    emp_id = request.args.get('employee_id') if request.method == 'GET' else data.get('employee_id')
    emp_id = emp_id or caller_id

    if request.method == 'POST':
        try:
            amount_aed = float(data.get('amount_aed', 0))
            if amount_aed <= 0:
                raise ValueError("amount_aed must be greater than 0")
        except (TypeError, ValueError) as exc:
            return jsonify({"error": f"Invalid amount_aed: {exc}"}), 400

        description = (data.get('description') or '').strip()
        if not description:
            return jsonify({"error": "description is required"}), 400

        exp = ExpenseClaim(
            employee_id=emp_id,
            expense_type=data.get('expense_type', 'Office Supplies'),
            amount_aed=amount_aed,
            claim_date=data.get('claim_date', datetime.now(timezone.utc).strftime('%Y-%m-%d')),
            description=description,
            receipt_filename=data.get('receipt_filename', 'receipt.pdf'),
            status='Pending'
        )
        db.session.add(exp)
        db.session.commit()
        return jsonify({"message": "Expense claim submitted successfully", "id": exp.id})

    if caller_role in ('ADMIN', 'HR', 'MANAGER') and not request.args.get('employee_id'):
        items = ExpenseClaim.query.order_by(ExpenseClaim.id.desc()).all()
    else:
        items = ExpenseClaim.query.filter_by(employee_id=emp_id).order_by(ExpenseClaim.id.desc()).all()

    total_amount = sum(e.amount_aed for e in items)
    pending_count = len([e for e in items if e.status == 'Pending'])
    approved_count = len([e for e in items if e.status in ('Approved', 'Paid')])

    return jsonify({
        "summary": {"total_claims": len(items), "total_amount_aed": round(total_amount, 2), "pending": pending_count, "approved": approved_count},
        "claims": [{
            "id": e.id,
            "employee_id": e.employee_id,
            "expense_type": e.expense_type,
            "amount_aed": e.amount_aed,
            "claim_date": e.claim_date,
            "description": e.description,
            "status": e.status
        } for e in items]
    })


@workspace_bp.route('/expenses/<int:expense_id>/status', methods=['PUT'])
def update_expense_status(expense_id):
    err = verify_role(['ADMIN', 'HR', 'MANAGER'])
    if err:
        return err
    data = request.get_json(silent=True) or {}
    new_status = data.get('status')
    if new_status not in ('Approved', 'Rejected', 'Paid', 'Pending'):
        return jsonify({"error": "Invalid expense status"}), 400

    exp = db.session.get(ExpenseClaim, expense_id)
    if not exp:
        return jsonify({"error": "Expense claim not found"}), 404

    exp.status = new_status
    db.session.commit()
    return jsonify({"message": f"Expense claim updated to {new_status}", "status": exp.status})


@workspace_bp.route('/tasks', methods=['GET', 'POST', 'PUT'])
def tasks():
    chaos_err = check_chaos()
    if chaos_err:
        return chaos_err

    caller_id, caller_role = _resolve_caller()

    if request.method == 'POST':
        err = verify_role(['HR', 'MANAGER', 'ADMIN'])
        if err:
            return err
        data = request.get_json(silent=True) or {}
        target_emp = data.get('employee_id')
        title = (data.get('title') or '').strip()
        due_date = (data.get('due_date') or '').strip()
        if not target_emp or not title or not due_date:
            return jsonify({"error": "employee_id, title, and due_date are required"}), 400

        task = EmployeeTask(
            employee_id=target_emp,
            title=title,
            description=data.get('description', ''),
            priority=data.get('priority', 'Medium'),
            due_date=due_date,
            assigned_by=caller_id or 'U-HR',
            status='Pending'
        )
        db.session.add(task)
        db.session.commit()

        user = db.session.get(SystemUser, task.employee_id)
        if user and user.email and check_preferences(user.notification_preferences, 'task_assignments'):
            html = generate_html_template(
                title="New Task Assigned",
                body=f"You have been assigned a new task: {task.title}. Priority: {task.priority}. Due: {task.due_date}.",
                action_url=f"{Config.HRMS_URL.rstrip('/')}/",
                action_text="View Task"
            )
            send_email(user.email, "New Task Assigned", html)

        return jsonify({"message": "Task assigned successfully", "id": task.id})

    if request.method == 'PUT':
        err = verify_role(['EMPLOYEE', 'HR', 'MANAGER', 'ADMIN'])
        if err:
            return err
        data = request.get_json(silent=True) or {}
        task_id = data.get('task_id')
        task = db.session.get(EmployeeTask, task_id)
        if not task:
            return jsonify({"error": "Task not found"}), 404
        task.status = data.get('status', task.status)
        db.session.commit()
        return jsonify({"message": "Task status updated", "status": task.status})

    err = verify_role(['EMPLOYEE', 'HR', 'MANAGER', 'ADMIN'])
    if err:
        return err

    emp_id = request.args.get('employee_id') or caller_id or 'E-101'
    if caller_role in ('ADMIN', 'HR', 'MANAGER') and request.args.get('all') == 'true':
        items = EmployeeTask.query.order_by(EmployeeTask.id.desc()).all()
    else:
        items = EmployeeTask.query.filter_by(employee_id=emp_id).order_by(EmployeeTask.id.desc()).all()

    task_ids = [t.id for t in items]
    updates_by_task = {}
    if task_ids:
        all_updates = TaskUpdate.query.filter(TaskUpdate.task_id.in_(task_ids)).all()
        for u in all_updates:
            updates_by_task.setdefault(u.task_id, []).append({
                "id": u.id,
                "status": u.status,
                "progress": u.progress,
                "comment": u.comment,
                "client_visible": u.client_visible,
                "updated_at": u.updated_at.isoformat()
            })

    return jsonify([{
        "id": t.id,
        "employee_id": t.employee_id,
        "title": t.title,
        "description": t.description,
        "priority": t.priority,
        "due_date": t.due_date,
        "assigned_by": t.assigned_by,
        "status": t.status,
        "updates": updates_by_task.get(t.id, [])
    } for t in items])


@workspace_bp.route('/tasks/<int:task_id>/updates', methods=['POST'])
def add_task_update(task_id):
    err = verify_role(['EMPLOYEE', 'HR', 'MANAGER', 'ADMIN'])
    if err:
        return err
    data = request.get_json(silent=True) or {}

    task = db.session.get(EmployeeTask, task_id)
    if not task:
        return jsonify({"error": "Task not found"}), 404

    update = TaskUpdate(
        task_id=task_id,
        status=data.get('status', 'In Progress'),
        progress=int(data.get('progress', 0)),
        comment=data.get('comment', ''),
        client_visible=bool(data.get('client_visible', False))
    )
    db.session.add(update)
    task.status = data.get('status', 'In Progress')
    db.session.commit()
    return jsonify({"message": "Task updated successfully", "id": update.id})


@workspace_bp.route('/tasks/<int:task_id>/updates/<int:update_id>/visibility', methods=['PUT'])
def update_task_visibility(task_id, update_id):
    err = verify_role(['HR', 'MANAGER', 'ADMIN'])
    if err:
        return err
    data = request.get_json(silent=True) or {}
    update = db.session.get(TaskUpdate, update_id)
    if not update or update.task_id != task_id:
        return jsonify({"error": "Update not found"}), 404

    update.client_visible = bool(data.get('client_visible', True))
    db.session.commit()
    return jsonify({"message": "Visibility updated successfully"})


@workspace_bp.route('/assets', methods=['GET'])
def assets():
    chaos_err = check_chaos()
    if chaos_err:
        return chaos_err
    err = verify_role(['ADMIN', 'HR', 'MANAGER', 'EMPLOYEE'])
    if err:
        return err

    caller_id, _ = _resolve_caller()
    emp_id = request.args.get('employee_id') or caller_id or 'E-101'
    items = EmployeeAsset.query.filter_by(employee_id=emp_id).all()
    return jsonify([{
        "id": a.id,
        "asset_name": a.asset_name,
        "asset_code": a.asset_code,
        "assigned_date": a.assigned_date,
        "condition": a.condition,
        "status": a.status
    } for a in items])


@workspace_bp.route('/announcements', methods=['GET'])
def announcements():
    chaos_err = check_chaos()
    if chaos_err:
        return chaos_err
    err = verify_role(['ADMIN', 'HR', 'MANAGER', 'EMPLOYEE', 'SALES', 'CLIENT'])
    if err:
        return err

    items = Announcement.query.order_by(Announcement.id.desc()).all()
    return jsonify([{
        "id": a.id,
        "title": a.title,
        "category": a.category,
        "content": a.content,
        "published_date": a.published_date,
        "is_unread": a.is_unread
    } for a in items])


@workspace_bp.route('/salary-slip', methods=['GET'])
def salary_slip():
    chaos_err = check_chaos()
    if chaos_err:
        return chaos_err
    err = verify_role(['ADMIN', 'HR', 'MANAGER', 'EMPLOYEE'])
    if err:
        return err

    caller_id, caller_role = _resolve_caller()
    emp_id = request.args.get('employee_id') or caller_id or 'E-101'
    if emp_id != caller_id and caller_role not in ('ADMIN', 'HR'):
        return jsonify({"error": "Forbidden: Cannot view another employee's salary slip"}), 403

    total_commissions = db.session.query(func.coalesce(func.sum(Commission.amount_aed), 0.0)).filter(
        Commission.employee_id == emp_id
    ).scalar() or 0.0

    slip = SalarySlip.query.filter_by(employee_id=emp_id).order_by(SalarySlip.id.desc()).first()
    if not slip:
        basic = 12000.0
        allowances = 3500.0
        deductions = 500.0
        return jsonify({
            "employee_id": emp_id,
            "month": datetime.now(timezone.utc).strftime('%B %Y'),
            "basic_salary": basic,
            "allowances": allowances,
            "commissions_aed": round(float(total_commissions), 2),
            "deductions": deductions,
            "net_salary": round(basic + allowances + float(total_commissions) - deductions, 2)
        })

    return jsonify({
        "id": slip.id,
        "employee_id": slip.employee_id,
        "month": slip.month,
        "year": slip.year,
        "basic_salary": slip.basic_salary,
        "allowances": slip.allowances,
        "commissions_aed": round(float(total_commissions), 2),
        "deductions": slip.deductions,
        "net_salary": round(slip.net_salary + float(total_commissions), 2)
    })


@workspace_bp.route('/grievance', methods=['GET', 'POST'])
def grievance():
    chaos_err = check_chaos()
    if chaos_err:
        return chaos_err
    err = verify_role(['ADMIN', 'HR', 'MANAGER', 'EMPLOYEE'])
    if err:
        return err

    caller_id, _ = _resolve_caller()
    data = (request.get_json(silent=True) or {}) if request.method == 'POST' else {}
    emp_id = (request.args.get('employee_id') if request.method == 'GET' else data.get('employee_id')) or caller_id

    if request.method == 'POST':
        subject = (data.get('subject') or '').strip()
        description = (data.get('description') or '').strip()
        if not subject or not description:
            return jsonify({"error": "subject and description are required"}), 400

        g = Grievance(
            employee_id=emp_id,
            subject=subject,
            category=data.get('category', 'General'),
            description=description,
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


@workspace_bp.route('/policies', methods=['GET'])
def policies():
    chaos_err = check_chaos()
    if chaos_err:
        return chaos_err

    return jsonify([
        {"id": 1, "title": "HR & Code of Conduct Policy", "category": "HR", "updated_date": "01 Jan 2026", "description": "Guidelines for professional conduct, workplace standards, and core values."},
        {"id": 2, "title": "Leave & Time-Off Policy", "category": "Attendance", "updated_date": "15 Jan 2026", "description": "Comprehensive details on annual leave accrual, casual leave, and sick leave guidelines."},
        {"id": 3, "title": "Remote & Hybrid Work Policy", "category": "Workplace", "updated_date": "01 Feb 2026", "description": "Rules and eligibility criteria for remote check-ins and flexible working hours."},
        {"id": 4, "title": "Expense Reimbursement Policy", "category": "Finance", "updated_date": "10 Feb 2026", "description": "Eligible business expense categories, receipt requirements, and claim SLAs."},
        {"id": 5, "title": "IT & Cybersecurity Guidelines", "category": "IT", "updated_date": "01 Mar 2026", "description": "Device usage, password security, VPN requirements, and data safety protocols."}
    ])


@workspace_bp.route('/offboarding', methods=['GET'])
def offboarding():
    chaos_err = check_chaos()
    if chaos_err:
        return chaos_err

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


@workspace_bp.route('/admin/permissions', methods=['GET'])
def admin_permissions():
    err = verify_role(['ADMIN'])
    if err:
        return err

    return jsonify({
        "roles": [
            {"name": "ADMIN", "description": "Full system governance and configuration"},
            {"name": "HR", "description": "Employee management, attendance, leave & HR reports"},
            {"name": "MANAGER", "description": "Team oversight, leave approvals & task allocation"},
            {"name": "EMPLOYEE", "description": "Personal workspace, attendance, leaves & salary slips"},
            {"name": "SALES", "description": "CRM pipeline, deals, agents & customers"},
            {"name": "CLIENT", "description": "Client portal, assigned projects & notifications"}
        ]
    })


@workspace_bp.route('/reports', methods=['GET'])
def workspace_reports():
    err = verify_role(['ADMIN', 'HR', 'MANAGER', 'SALES'])
    if err:
        return err

    headcount = Employee.query.count()
    total_attendance = AttendanceRecord.query.count()
    checked_in_count = AttendanceRecord.query.filter(AttendanceRecord.check_in.isnot(None)).count()
    attendance_rate = f"{(checked_in_count / total_attendance * 100):.1f}%" if total_attendance > 0 else "0.0%"

    total_leaves = LeaveRequest.query.count()
    approved_leaves = LeaveRequest.query.filter_by(status='Approved').count()
    leave_utilization = f"{(approved_leaves / total_leaves * 100):.1f}%" if total_leaves > 0 else "0.0%"

    commissions_paid_aed = db.session.query(func.coalesce(func.sum(Commission.amount_aed), 0.0)).scalar() or 0.0

    open_deals_value_aed = 0.0
    try:
        resp = http_requests.get(f"{Config.SALESFLOW_URL.rstrip('/')}/api/deals", timeout=2.0)
        if resp.ok:
            deals = resp.json()
            open_deals_value_aed = sum(
                float(d.get('amount_aed', 0)) for d in deals if d.get('status') == 'booked'
            )
    except Exception as exc:
        logger.debug("Could not fetch live SalesFlow deals for report: %s", exc)

    return jsonify({
        "headcount": headcount,
        "attendance_rate": attendance_rate,
        "leave_utilization": leave_utilization,
        "open_deals_value_aed": round(open_deals_value_aed, 2),
        "commissions_paid_aed": round(float(commissions_paid_aed), 2)
    })


@workspace_bp.route('/analytics', methods=['GET'])
def workspace_analytics():
    """Real-time aggregated analytics across HRMS commissions, tasks, leaves, and quarantine."""
    err = verify_role(['ADMIN', 'HR', 'MANAGER'])
    if err:
        return err

    commissions_by_emp = db.session.query(
        Employee.id,
        Employee.name,
        func.count(Commission.id),
        func.coalesce(func.sum(Commission.amount_aed), 0.0)
    ).outerjoin(Commission, Employee.id == Commission.employee_id).group_by(Employee.id, Employee.name).all()

    task_counts = dict(
        db.session.query(EmployeeTask.status, func.count(EmployeeTask.id)).group_by(EmployeeTask.status).all()
    )
    leave_counts = dict(
        db.session.query(LeaveRequest.status, func.count(LeaveRequest.id)).group_by(LeaveRequest.status).all()
    )

    return jsonify({
        "commissions_leaderboard": [
            {"employee_id": eid, "name": ename, "deals_count": int(cnt), "total_aed": round(float(total), 2)}
            for eid, ename, cnt, total in commissions_by_emp
        ],
        "tasks_by_status": {k: int(v) for k, v in task_counts.items()},
        "leaves_by_status": {k: int(v) for k, v in leave_counts.items()},
        "quarantined_events": Quarantine.query.count(),
        "out_of_sequence_commissions": Commission.query.filter_by(out_of_sequence=True).count(),
        "total_commissions_aed": round(float(db.session.query(func.coalesce(func.sum(Commission.amount_aed), 0.0)).scalar() or 0.0), 2),
    })


@workspace_bp.route('/client/projects', methods=['GET'])
def client_projects():
    err = verify_role(['CLIENT', 'ADMIN', 'HR', 'MANAGER'])
    if err:
        return err

    email = request.args.get('client_email', 'client@lykaone.local')
    projects = ClientProject.query.filter_by(client_email=email).all()

    return jsonify([{
        "id": p.id,
        "service_name": p.service_name,
        "status": p.status,
        "progress": p.progress,
        "project_manager": p.project_manager,
        "next_milestone": p.next_milestone,
        "due_date": p.due_date
    } for p in projects])


@workspace_bp.route('/client/updates', methods=['GET'])
def client_updates():
    err = verify_role(['CLIENT', 'ADMIN'])
    if err:
        return err

    updates = TaskUpdate.query.filter_by(client_visible=True).all()
    return jsonify([{
        "id": u.id,
        "task_id": u.task_id,
        "status": u.status,
        "progress": u.progress,
        "comment": u.comment,
        "updated_at": u.updated_at.isoformat()
    } for u in updates])


@workspace_bp.route('/client/requests', methods=['GET', 'POST'])
def client_requests():
    err = verify_role(['CLIENT', 'ADMIN', 'HR', 'MANAGER'])
    if err:
        return err

    data = (request.get_json(silent=True) or {}) if request.method == 'POST' else {}
    email = request.args.get('client_email', 'client@lykaone.local') if request.method == 'GET' else data.get('client_email', 'client@lykaone.local')

    if request.method == 'POST':
        subject = (data.get('subject') or '').strip()
        category = (data.get('category') or '').strip()
        description = (data.get('description') or '').strip()
        if not subject or not category or not description:
            return jsonify({"error": "subject, category, and description are required"}), 400

        req = ServiceRequest(
            client_email=email,
            subject=subject,
            category=category,
            priority=data.get('priority', 'Normal'),
            description=description,
            status='OPEN'
        )
        db.session.add(req)
        db.session.commit()
        return jsonify({"message": "Service request submitted successfully", "id": req.id})

    reqs = ServiceRequest.query.filter_by(client_email=email).all()
    return jsonify([{
        "id": r.id,
        "subject": r.subject,
        "category": r.category,
        "priority": r.priority,
        "description": r.description,
        "status": r.status,
        "created_at": r.created_at.isoformat()
    } for r in reqs])


@workspace_bp.route('/client/requests/<int:req_id>', methods=['PUT'])
def update_client_request(req_id):
    err = verify_role(['HR', 'MANAGER', 'ADMIN'])
    if err:
        return err
    data = request.get_json(silent=True) or {}
    req = db.session.get(ServiceRequest, req_id)
    if not req:
        return jsonify({"error": "Request not found"}), 404

    req.status = data.get('status', req.status)
    db.session.commit()

    if req.client_email:
        html = generate_html_template(
            title="Service Request Updated",
            body=f"Your service request '{req.subject}' has been updated. The new status is: {req.status}.",
            action_url=f"{Config.HRMS_URL.rstrip('/')}/",
            action_text="View Request"
        )
        send_email(req.client_email, f"Update on your request: {req.subject}", html)

    return jsonify({"message": "Request status updated successfully"})


@workspace_bp.route('/notifications', methods=['GET'])
def get_notifications():
    err = verify_role(['ADMIN', 'HR', 'MANAGER', 'EMPLOYEE', 'SALES', 'CLIENT'])
    if err:
        return err

    email = request.args.get('email', 'client@lykaone.local')
    notifs = Notification.query.filter_by(recipient_email=email).order_by(Notification.created_at.desc()).all()
    return jsonify([{
        "id": n.id,
        "title": n.title,
        "message": n.message,
        "type": n.type,
        "is_read": n.is_read,
        "created_at": n.created_at.isoformat()
    } for n in notifs])
