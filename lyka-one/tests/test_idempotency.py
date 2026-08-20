def test_message_idempotency(sf_client, hrms_client):
    payload1 = {
        "event_id": "ev-test-1",
        "agent_id": "A-01",
        "amount_aed": 1000000
    }
    r1 = sf_client.post('/api/deals/D-100/close', json=payload1)
    assert r1.status_code == 200
    
    r2 = hrms_client.get('/api/commissions')
    assert len(r2.json) == 1
    
    payload_hrms = {
        "event_id": "ev-test-1",
        "type": "deal.closed_won",
        "agent_id": "A-01",
        "deal_id": "D-100",
        "amount_aed": 1000000
    }
    r3 = hrms_client.post('/api/events', json=payload_hrms)
    assert r3.status_code == 200
    assert r3.json['status'] == 'NO-OP'
    
    r4 = hrms_client.get('/api/commissions')
    assert len(r4.json) == 1

def test_business_idempotency(sf_client, hrms_client):
    sf_client.post('/api/deals/D-200/close', json={"event_id": "ev-b-1", "agent_id": "A-01", "amount_aed": 500000})
    
    r2 = hrms_client.get('/api/commissions')
    assert len(r2.json) == 1
    
    # Same deal, different event ID
    r_dup = sf_client.post('/api/deals/D-200/close', json={"event_id": "ev-b-2", "agent_id": "A-01", "amount_aed": 500000})
    
    r3 = hrms_client.get('/api/commissions')
    assert len(r3.json) == 1
