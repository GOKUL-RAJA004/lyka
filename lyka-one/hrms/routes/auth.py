from flask import Blueprint, jsonify, request, render_template, redirect, url_for, session, current_app
from itsdangerous import URLSafeTimedSerializer
from werkzeug.security import check_password_hash
from hrms.models import SystemUser
from hrms.config import Config

auth_bp = Blueprint('auth', __name__)


def generate_sso_token(user, active_role=None):
    serializer = URLSafeTimedSerializer(current_app.config['SECRET_KEY'], salt='lyka-sso')
    roles_list = [r.strip() for r in user.authorized_roles.split(',') if r.strip()]
    return serializer.dumps({
        "id": user.id,
        "username": user.username,
        "email": user.email,
        "title": user.title,
        "authorized_roles": roles_list,
        "active_role": active_role or user.default_role,
        "avatar_initials": user.avatar_initials,
    })


def get_role_redirect(role, user=None):
    if role == 'SALES':
        sales_url = Config.SALESFLOW_URL.rstrip('/')
        if user is not None:
            token = generate_sso_token(user, active_role='SALES')
            return f"{sales_url}/?sso={token}"
        return f"{sales_url}/"
    return '/'


@auth_bp.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'GET':
        if session.get('authenticated'):
            return redirect(url_for('index'))
        return render_template('login.html')

    if request.is_json:
        data = request.get_json(silent=True) or {}
        email = (data.get('email') or '').strip().lower()
        password = data.get('password') or ''
    else:
        email = (request.form.get('email') or '').strip().lower()
        password = request.form.get('password') or ''

    if not email or not password:
        if request.is_json:
            return jsonify({"error": "Email and password are required"}), 400
        return render_template('login.html', error="Email and password are required"), 400

    user = SystemUser.query.filter(SystemUser.email.ilike(email)).first()
    if not user or not user.password_hash or not check_password_hash(user.password_hash, password):
        if request.is_json:
            return jsonify({"error": "Invalid email or password"}), 401
        return render_template('login.html', error="Invalid email or password"), 401

    roles_list = [r.strip() for r in user.authorized_roles.split(',') if r.strip()]
    session['user_id'] = user.id
    session['user_name'] = user.username
    session['email'] = user.email
    session['role'] = user.default_role
    session['authorized_roles'] = roles_list
    session['authenticated'] = True

    redirect_target = get_role_redirect(user.default_role, user=user)

    if request.is_json:
        return jsonify({
            "message": "Login successful",
            "redirect_url": redirect_target,
            "user": {
                "id": user.id,
                "username": user.username,
                "email": user.email,
                "title": user.title,
                "authorized_roles": roles_list,
                "active_role": user.default_role,
                "avatar_initials": user.avatar_initials
            }
        })

    return redirect(redirect_target)


@auth_bp.route('/logout', methods=['GET', 'POST'])
def logout():
    session.clear()
    if request.is_json:
        return jsonify({"message": "Logout successful", "redirect_url": "/login"})
    return redirect('/login')
