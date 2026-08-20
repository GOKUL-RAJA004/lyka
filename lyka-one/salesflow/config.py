import os

class Config:
    BASE_DIR = os.path.abspath(os.path.dirname(__file__))
    SQLALCHEMY_DATABASE_URI = 'sqlite:///' + os.path.join(BASE_DIR, 'salesflow.db')
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    HRMS_URL = os.environ.get("HRMS_URL", "http://127.0.0.1:5001")
