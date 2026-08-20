from flask import Flask, jsonify, render_template
from hrms.config import Config
from hrms.database import db
from hrms.routes.events import events_bp
from hrms.routes.commissions import commissions_bp
from hrms.routes.quarantine import quarantine_bp
from hrms.routes.reconciliation import reconciliation_bp
from hrms.routes.chaos import chaos_bp
from hrms.routes.workspace import workspace_bp
from hrms.models import Employee, AgentEmployeeMapping

def create_app(test_config=None):
    app = Flask(__name__)
    if test_config:
        app.config.update(test_config)
    else:
        app.config.from_object(Config)
    
    db.init_app(app)
    
    app.register_blueprint(events_bp, url_prefix='/api/events')
    app.register_blueprint(commissions_bp, url_prefix='/api/commissions')
    app.register_blueprint(quarantine_bp, url_prefix='/api/quarantine')
    app.register_blueprint(reconciliation_bp, url_prefix='/api/reconciliation')
    app.register_blueprint(chaos_bp, url_prefix='/_chaos')
    app.register_blueprint(workspace_bp, url_prefix='/api/workspace')
    
    @app.route('/api/employees', methods=['GET'])
    def list_employees():
        employees = Employee.query.all()
        return jsonify([{"id": e.id, "name": e.name} for e in employees])
        
    @app.route('/api/mappings', methods=['GET'])
    def list_mappings():
        mappings = AgentEmployeeMapping.query.all()
        return jsonify([{"agent_id": m.agent_id, "employee_id": m.employee_id} for m in mappings])

    @app.route('/', methods=['GET'])
    def index():
        return render_template('index.html')

    return app

if __name__ == '__main__':
    app = create_app()
    with app.app_context():
        db.create_all()
    app.run(port=5001)
