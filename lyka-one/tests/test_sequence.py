def test_out_of_sequence(sf_client, hrms_client):
    sf_client.post('/api/deals/D-400/book', json={"event_id": "ev-s-1", "agent_id": "A-01", "amount_aed": 100000})
    sf_client.post('/api/deals/D-400/close', json={"event_id": "ev-s-2", "agent_id": "A-01", "amount_aed": 100000})
    
    r1 = hrms_client.get('/api/commissions')
    c1 = next(c for c in r1.json if c['deal_id'] == 'D-400')
    assert c1['out_of_sequence'] == False
    
    sf_client.post('/api/deals/D-500/close', json={"event_id": "ev-s-3", "agent_id": "A-01", "amount_aed": 100000})
    r2 = hrms_client.get('/api/commissions')
    c2 = next(c for c in r2.json if c['deal_id'] == 'D-500')
    assert c2['out_of_sequence'] == True
