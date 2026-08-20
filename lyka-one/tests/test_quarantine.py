def test_quarantine_multiple_employees(sf_client, hrms_client):
    sf_client.post('/api/deals/D-300/close', json={
        "event_id": "ev-q-1",
        "agent_id": "A-05",
        "amount_aed": 1000000
    })
    
    r2 = hrms_client.get('/api/commissions')
    assert len(r2.json) == 0
    
    r3 = hrms_client.get('/api/quarantine')
    assert len(r3.json) == 1
    assert r3.json[0]['event_id'] == "ev-q-1"
