import sys
import os
import time
import pytest
import threading
import tempfile
import requests
from werkzeug.serving import make_server

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '../salesflow')))
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '../hrms')))

import salesflow.app
import salesflow.database
import hrms.app
import hrms.database
from salesflow.config import Config as SalesflowConfig
from hrms.config import Config as HrmsConfig
from hrms.state import AppState

class ServerThread(threading.Thread):
    def __init__(self, app, port):
        super().__init__()
        self.server = make_server('127.0.0.1', port, app, threaded=True)
        self.port = port
        self.app = app

    def run(self):
        self.server.serve_forever()

    def shutdown(self):
        self.server.shutdown()

class ResponseWrapper:
    def __init__(self, response):
        self._response = response
        self.status_code = response.status_code
        self.headers = response.headers
        try:
            self.json = response.json()
        except Exception:
            self.json = None

    def __getattr__(self, name):
        return getattr(self._response, name)

class RealHTTPTestClient:
    def __init__(self, base_url):
        self.base_url = base_url
        self.session = requests.Session()

    def get(self, path, **kwargs):
        resp = self.session.get(f"{self.base_url}{path}", **kwargs)
        return ResponseWrapper(resp)

    def post(self, path, **kwargs):
        resp = self.session.post(f"{self.base_url}{path}", **kwargs)
        return ResponseWrapper(resp)

    def put(self, path, **kwargs):
        resp = self.session.put(f"{self.base_url}{path}", **kwargs)
        return ResponseWrapper(resp)

@pytest.fixture(scope="session")
def test_temp_dir():
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmpdir:
        yield tmpdir

@pytest.fixture
def hrms_app(test_temp_dir):
    db_path = os.path.join(test_temp_dir, f"hrms_test_{time.time_ns()}.db")
    test_config = {
        "TESTING": True,
        "SQLALCHEMY_DATABASE_URI": f"sqlite:///{db_path}"
    }
    app = hrms.app.create_app(test_config=test_config)
    AppState.is_down = False
    with app.app_context():
        hrms.database.db.create_all()
        from hrms.models import Employee, AgentEmployeeMapping, SystemUser
        employees = [
            {"id": "E-101", "name": "Ravi Kumar"},
            {"id": "E-102", "name": "Priya Menon"},
            {"id": "E-104", "name": "Deepa Reddy"},
            {"id": "E-105", "name": "Anand Raj"},
            {"id": "E-109", "name": "Anand Raj"}
        ]
        mappings = [
            {"agent_id": "A-01", "employee_id": "E-101"},
            {"agent_id": "A-02", "employee_id": "E-102"},
            {"agent_id": "A-04", "employee_id": "E-104"},
            {"agent_id": "A-05", "employee_id": "E-105"},
            {"agent_id": "A-05", "employee_id": "E-109"}
        ]
        for e in employees:
            hrms.database.db.session.add(Employee(**e))
        for m in mappings:
            hrms.database.db.session.add(AgentEmployeeMapping(**m))
            
        users = [
            SystemUser(id="U-ADMIN", username="GOKUL", email="gokul@lyka.com", title="System Administrator", authorized_roles="ADMIN,HR,MANAGER,SALES,CLIENT", default_role="ADMIN", avatar_initials="GK"),
            SystemUser(id="U-HR", username="Ravi Kumar", email="ravi.hr@lyka.com", title="HR Director", authorized_roles="HR,MANAGER", default_role="HR", avatar_initials="RK"),
            SystemUser(id="U-EMP", username="Priya Menon", email="priya@lyka.com", title="Software Engineer", authorized_roles="EMPLOYEE", default_role="EMPLOYEE", avatar_initials="PM"),
            SystemUser(id="U-MGR", username="Deepa Reddy", email="deepa@lyka.com", title="Engineering Lead", authorized_roles="MANAGER,EMPLOYEE", default_role="MANAGER", avatar_initials="DR"),
            SystemUser(id="U-CRM", username="Anand Raj", email="anand.sales@lyka.com", title="Senior Sales Manager", authorized_roles="SALES", default_role="SALES", avatar_initials="AR"),
            SystemUser(id="U-CLIENT", username="Acme Corp", email="client@acme.com", title="Enterprise Client Representative", authorized_roles="CLIENT", default_role="CLIENT", avatar_initials="AC")
        ]
        for u in users:
            hrms.database.db.session.add(u)

        hrms.database.db.session.commit()
        
        yield app
        hrms.database.db.session.remove()
        hrms.database.db.drop_all()
        hrms.database.db.engine.dispose()

@pytest.fixture
def hrms_client(hrms_app):
    port = 50091
    server = ServerThread(hrms_app, port)
    server.start()
    time.sleep(0.1)
    
    client = RealHTTPTestClient(f"http://127.0.0.1:{port}")
    yield client
    
    server.shutdown()
    server.join()

@pytest.fixture
def salesflow_app(test_temp_dir):
    db_path = os.path.join(test_temp_dir, f"salesflow_test_{time.time_ns()}.db")
    test_config = {
        "TESTING": True,
        "SQLALCHEMY_DATABASE_URI": f"sqlite:///{db_path}"
    }
    app = salesflow.app.create_app(test_config=test_config)
    with app.app_context():
        salesflow.database.db.create_all()
        from salesflow.models import Agent
        agents = [
            {"id": "A-01", "name": "Ravi Kumar"},
            {"id": "A-02", "name": "Priya Menon"},
            {"id": "A-03", "name": "Bikash Thapa"},
            {"id": "A-04", "name": "Deepa Reddy"},
            {"id": "A-05", "name": "Anand Raj"}
        ]
        for a in agents:
            salesflow.database.db.session.add(Agent(**a))
        salesflow.database.db.session.commit()
        
        yield app
        salesflow.database.db.session.remove()
        salesflow.database.db.drop_all()
        salesflow.database.db.engine.dispose()

@pytest.fixture
def sf_client(hrms_client, salesflow_app):
    SalesflowConfig.HRMS_URL = hrms_client.base_url

    port = 50090
    HrmsConfig.SALESFLOW_URL = f"http://127.0.0.1:{port}"
    server = ServerThread(salesflow_app, port)
    server.start()
    time.sleep(0.1)
    
    client = RealHTTPTestClient(f"http://127.0.0.1:{port}")
    yield client
    
    server.shutdown()
    server.join()
