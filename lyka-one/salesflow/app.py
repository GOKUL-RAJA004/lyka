from flask import Flask, render_template
from salesflow.config import Config
from salesflow.database import db
from salesflow.routes.agents import agents_bp
from salesflow.routes.deals import deals_bp
from salesflow.routes.outbox import outbox_bp

def create_app(test_config=None):
    app = Flask(__name__)
    if test_config:
        app.config.update(test_config)
    else:
        app.config.from_object(Config)

    db.init_app(app)

    app.register_blueprint(agents_bp, url_prefix='/api/agents')
    app.register_blueprint(deals_bp, url_prefix='/api/deals')
    app.register_blueprint(outbox_bp, url_prefix='/api/outbox')

    @app.route('/', methods=['GET'])
    def index():
        return render_template('index.html')

    return app

if __name__ == '__main__':
    app = create_app()
    with app.app_context():
        db.create_all()
    app.run(port=5000)
