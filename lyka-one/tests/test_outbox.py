def test_unknown_agent_rejection(sf_client):
    r = sf_client.post('/api/deals/D-999/close', json={"event_id": "ev-u-1", "agent_id": "A-06", "amount_aed": 100000})
    assert r.status_code == 400
    assert r.json['status'] == 'REJECTED'
