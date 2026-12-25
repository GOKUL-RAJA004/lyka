import logging
import os
from flask import Flask, jsonify, render_template, session, redirect, request
from flask_cors import CORS
from sqlalchemy import text
from werkzeug.exceptions import HTTPException
from hrms.config import Config
from hrms.database import db
from hrms.routes.events import events_bp
from hrms.routes.commissions import commissions_bp
from hrms.routes.quarantine import quarantine_bp
from hrms.routes.reconciliation import reconciliation_bp
from hrms.routes.chaos import chaos_bp
from hrms.routes.workspace import workspace_bp
from hrms.routes.auth import auth_bp
from hrms.models import Employee, AgentEmployeeMapping


def _configure_logging():
    if not logging.getLogger().handlers:
        logging.basicConfig(
            level=logging.INFO,
            format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        )


def _register_error_handlers(app):
    @app.errorhandler(HTTPException)
    def handle_http_exception(err):
        if request.path.startswith('/api/') or request.is_json:
            return jsonify({"error": err.description, "code": err.code}), err.code
        return err

    @app.errorhandler(Exception)
    def handle_unexpected_error(err):
        app.logger.exception("Unhandled exception on %s: %s", request.path, err)
        if request.path.startswith('/api/') or request.is_json:
            return jsonify({"error": "Internal server error"}), 500
        return "Internal server error", 500


def create_app(test_config=None):
    _configure_logging()
    app = Flask(__name__)
    if test_config:
        app.config.update(test_config)
    else:
        app.config.from_object(Config)

    frontend_url = app.config.get('FRONTEND_URL', '*')
    if frontend_url != '*':
        origins = [url.strip() for url in frontend_url.split(',') if url.strip()]
        CORS(app, resources={r"/*": {"origins": origins}}, supports_credentials=True)
    else:
        CORS(app)

    db.init_app(app)
    _register_error_handlers(app)

    app.register_blueprint(events_bp, url_prefix='/api/events')
    app.register_blueprint(commissions_bp, url_prefix='/api/commissions')
    app.register_blueprint(quarantine_bp, url_prefix='/api/quarantine')
    app.register_blueprint(reconciliation_bp, url_prefix='/api/reconciliation')
    app.register_blueprint(chaos_bp, url_prefix='/_chaos')
    app.register_blueprint(workspace_bp, url_prefix='/api/workspace')
    app.register_blueprint(auth_bp)

    @app.route('/api/employees', methods=['GET'])
    def list_employees():
        employees = Employee.query.all()
        return jsonify([{"id": e.id, "name": e.name} for e in employees])

    @app.route('/api/mappings', methods=['GET'])
    def list_mappings():
        mappings = AgentEmployeeMapping.query.all()
        return jsonify([{"agent_id": m.agent_id, "employee_id": m.employee_id} for m in mappings])

    @app.route('/health', methods=['GET'])
    def health():
        try:
            db.session.execute(text('SELECT 1'))
            return jsonify({"status": "healthy", "service": "hrms", "database": "connected"}), 200
        except Exception as exc:
            app.logger.error("Healthcheck DB failure: %s", exc)
            return jsonify({"status": "unhealthy", "service": "hrms", "database": "error"}), 503

    @app.route('/', methods=['GET'])
    def index():
        if not session.get('authenticated'):
            return redirect('/login')
        return render_template(
            'index.html',
            salesflow_url=app.config.get('SALESFLOW_URL'),
            hrms_url=app.config.get('HRMS_URL'),
        )

    return app


if __name__ == '__main__':
    app = create_app()
    with app.app_context():
        db.create_all()
    port = int(os.environ.get('PORT', 5001))
    app.run(host='0.0.0.0', port=port)
