def test_hrms_down_recovery(sf_client, hrms_client):
    hrms_client.post('/_chaos/down')
    
    sf_client.post('/api/deals/D-601/close', json={"event_id": "ev-down-1", "agent_id": "A-01", "amount_aed": 100000})
    sf_client.post('/api/deals/D-602/close', json={"event_id": "ev-down-2", "agent_id": "A-02", "amount_aed": 200000})
    sf_client.post('/api/deals/D-603/close', json={"event_id": "ev-down-3", "agent_id": "A-03", "amount_aed": 300000})
    
    r1 = sf_client.get('/api/outbox')
    pending = [e for e in r1.json if e['status'] == 'pending']
    assert len(pending) >= 3
    
    r2 = hrms_client.get('/api/commissions')
    assert len(r2.json) == 0
    
    hrms_client.post('/_chaos/up')
    
    r3 = sf_client.post('/api/outbox/drain')
    assert r3.json['delivered'] == 3
    
    r4 = hrms_client.get('/api/commissions')
    assert len(r4.json) == 3
    
    r5 = sf_client.post('/api/outbox/drain')
    assert r5.json['attempted'] == 0
    
    r6 = hrms_client.get('/api/commissions')
    assert len(r6.json) == 3
