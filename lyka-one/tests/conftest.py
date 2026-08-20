import sys
import os
import pytest
from unittest.mock import patch

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '../salesflow')))
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '../hrms')))

import salesflow.app
import salesflow.database
import hrms.app
import hrms.database
from hrms.state import AppState

@pytest.fixture
def hrms_app():
    test_config = {
        "TESTING": True,
        "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:"
    }
    app = hrms.app.create_app(test_config=test_config)
    AppState.is_down = False
    with app.app_context():
        hrms.database.db.create_all()
        from hrms.models import Employee, AgentEmployeeMapping
        employees = [{"id": "E-101", "name": "Ravi Kumar"}, {"id": "E-102", "name": "Priya Menon"},
                     {"id": "E-104", "name": "Deepa Reddy"}, {"id": "E-105", "name": "Anand Raj"},
                     {"id": "E-109", "name": "Anand Raj"}]
        mappings = [{"agent_id": "A-01", "employee_id": "E-101"}, {"agent_id": "A-02", "employee_id": "E-102"},
                    {"agent_id": "A-04", "employee_id": "E-104"}, {"agent_id": "A-05", "employee_id": "E-105"},
                    {"agent_id": "A-05", "employee_id": "E-109"}]
        for e in employees:
            hrms.database.db.session.add(Employee(**e))
        for m in mappings:
            hrms.database.db.session.add(AgentEmployeeMapping(**m))
        hrms.database.db.session.commit()
        
        yield app
        hrms.database.db.session.remove()
        hrms.database.db.drop_all()

@pytest.fixture
def hrms_client(hrms_app):
    return hrms_app.test_client()

@pytest.fixture
def salesflow_app():
    test_config = {
        "TESTING": True,
        "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:"
    }
    app = salesflow.app.create_app(test_config=test_config)
    with app.app_context():
        salesflow.database.db.create_all()
        from salesflow.models import Agent
        agents = [{"id": "A-01", "name": "Ravi Kumar"}, {"id": "A-02", "name": "Priya Menon"},
                  {"id": "A-03", "name": "Bikash Thapa"}, {"id": "A-04", "name": "Deepa Reddy"},
                  {"id": "A-05", "name": "Anand Raj"}]
        for a in agents:
            salesflow.database.db.session.add(Agent(**a))
        salesflow.database.db.session.commit()
        
        yield app
        salesflow.database.db.session.remove()
        salesflow.database.db.drop_all()

@pytest.fixture
def sf_client(salesflow_app):
    return salesflow_app.test_client()

class MockResponse:
    def __init__(self, json_data, status_code):
        self.json_data = json_data
        self.status_code = status_code
    def json(self):
        return self.json_data

@pytest.fixture(autouse=True)
def patch_requests(hrms_client):
    def mock_post(url, data, headers, timeout=2.0):
        if "api/events" in url:
            response = hrms_client.post('/api/events', data=data, headers=headers)
            return MockResponse(response.get_json(), response.status_code)
        return MockResponse({}, 404)
        
    with patch('requests.post', side_effect=mock_post):
        yield
