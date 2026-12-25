from flask import Blueprint, jsonify
from salesflow.models import Agent
from salesflow.database import db

agents_bp = Blueprint('agents', __name__)

@agents_bp.route('', methods=['GET'])
def list_agents():
    agents = Agent.query.all()
    return jsonify([{"id": a.id, "name": a.name} for a in agents])

@agents_bp.route('/<agent_id>', methods=['GET'])
def get_agent(agent_id):
    agent = db.session.get(Agent, agent_id)
    if not agent:
        return jsonify({"error": "Agent not found"}), 404
    return jsonify({"id": agent.id, "name": agent.name})
