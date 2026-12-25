import logging
import os
from flask import Flask, jsonify, render_template, request, session, redirect
from flask_cors import CORS
from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer
from sqlalchemy import func, text
from werkzeug.exceptions import HTTPException
from salesflow.config import Config
from salesflow.database import db
from salesflow.models import Agent, Deal, OutboxEvent
from salesflow.routes.agents import agents_bp
from salesflow.routes.deals import deals_bp
from salesflow.routes.outbox import outbox_bp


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

    app.register_blueprint(agents_bp, url_prefix='/api/agents')
    app.register_blueprint(deals_bp, url_prefix='/api/deals')
    app.register_blueprint(outbox_bp, url_prefix='/api/outbox')

    @app.route('/api/analytics', methods=['GET'])
    def pipeline_analytics():
        deals = Deal.query.all()
        booked_value = sum(d.amount_aed for d in deals if d.status == 'booked')
        won_value = sum(d.amount_aed for d in deals if d.status == 'closed_won')
        total_deals = len(deals)
        won_deals = sum(1 for d in deals if d.status == 'closed_won')
        conversion_rate = round((won_deals / total_deals * 100), 1) if total_deals > 0 else 0.0

        agent_rows = db.session.query(
            Agent.id,
            Agent.name,
            func.count(Deal.id),
            func.coalesce(func.sum(Deal.amount_aed), 0.0)
        ).outerjoin(Deal, Agent.id == Deal.agent_id).group_by(Agent.id, Agent.name).all()

        outbox_counts = dict(
            db.session.query(OutboxEvent.status, func.count(OutboxEvent.id)).group_by(OutboxEvent.status).all()
        )

        return jsonify({
            "pipeline_booked_aed": round(booked_value, 2),
            "closed_won_aed": round(won_value, 2),
            "estimated_commission_aed": round(won_value * 0.015, 2),
            "conversion_rate_pct": conversion_rate,
            "agent_leaderboard": [
                {"agent_id": aid, "name": aname, "deals_count": int(cnt), "total_aed": round(float(total), 2)}
                for aid, aname, cnt, total in agent_rows
            ],
            "outbox_health": {k: int(v) for k, v in outbox_counts.items()},
        })

    @app.route('/health', methods=['GET'])
    def health():
        try:
            db.session.execute(text('SELECT 1'))
            return jsonify({"status": "healthy", "service": "salesflow", "database": "connected"}), 200
        except Exception as exc:
            app.logger.error("Healthcheck DB failure: %s", exc)
            return jsonify({"status": "unhealthy", "service": "salesflow", "database": "error"}), 503

    @app.route('/logout', methods=['GET'])
    def logout():
        session.clear()
        hrms_url = (app.config.get('HRMS_URL') or 'http://127.0.0.1:5001').rstrip('/')
        return redirect(f"{hrms_url}/logout")

    @app.route('/', methods=['GET'])
    def index():
        sso_token = request.args.get('sso')
        if sso_token:
            serializer = URLSafeTimedSerializer(app.config['SECRET_KEY'], salt='lyka-sso')
            try:
                user_data = serializer.loads(sso_token, max_age=120)
                session['sso_user'] = user_data
                return redirect('/')
            except (BadSignature, SignatureExpired) as exc:
                app.logger.warning("Invalid or expired SSO token: %s", exc)

        sso_user = session.get('sso_user')
        return render_template(
            'index.html',
            hrms_url=app.config.get('HRMS_URL'),
            salesflow_url=app.config.get('SALESFLOW_URL'),
            sso_user=sso_user,
        )

    return app


if __name__ == '__main__':
    app = create_app()
    with app.app_context():
        db.create_all()
    port = int(os.environ.get('PORT', 5000))
    app.run(host='0.0.0.0', port=port)
