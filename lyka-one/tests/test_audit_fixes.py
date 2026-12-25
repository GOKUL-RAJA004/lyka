def test_salesflow_deal_validation(sf_client):
    r_neg = sf_client.post('/api/deals/D-VAL-1/book', json={"agent_id": "A-01", "amount_aed": -500})
    assert r_neg.status_code == 400

    r_zero = sf_client.post('/api/deals/D-VAL-2/close', json={"agent_id": "A-01", "amount_aed": 0})
    assert r_zero.status_code == 400

    r_bool = sf_client.post('/api/deals/D-VAL-3/book', json={"agent_id": "A-01", "amount_aed": True})
    assert r_bool.status_code == 400


def test_hrms_event_validation(hrms_client):
    r_missing = hrms_client.post('/api/events', json={"event_id": "ev-bad-1"})
    assert r_missing.status_code == 400

    r_neg = hrms_client.post('/api/events', json={
        "event_id": "ev-bad-2",
        "type": "deal.closed_won",
        "agent_id": "A-01",
        "deal_id": "D-BAD",
        "amount_aed": -100,
    })
    assert r_neg.status_code == 400


def test_unknown_user_rbac_rejected(hrms_client):
    r = hrms_client.get('/api/workspace/admin/permissions', headers={'X-User-Role': 'ADMIN', 'X-User-Id': 'U-GHOST'})
    assert r.status_code == 403


def test_health_endpoints(sf_client, hrms_client):
    r_sf = sf_client.get('/health')
    assert r_sf.status_code == 200
    assert r_sf.json['database'] == 'connected'

    r_hr = hrms_client.get('/health')
    assert r_hr.status_code == 200
    assert r_hr.json['database'] == 'connected'


def test_real_reports_and_analytics(sf_client, hrms_client):
    sf_client.post('/api/deals/D-AN-1/book', json={"event_id": "ev-an-1", "agent_id": "A-01", "amount_aed": 100000})
    sf_client.post('/api/deals/D-AN-2/close', json={"event_id": "ev-an-2", "agent_id": "A-01", "amount_aed": 200000})

    sf_ana = sf_client.get('/api/analytics')
    assert sf_ana.status_code == 200
    assert sf_ana.json['pipeline_booked_aed'] == 100000.0
    assert sf_ana.json['closed_won_aed'] == 200000.0
    assert sf_ana.json['estimated_commission_aed'] == 3000.0

    hr_ana = hrms_client.get('/api/workspace/analytics', headers={'X-User-Role': 'ADMIN', 'X-User-Id': 'U-ADMIN'})
    assert hr_ana.status_code == 200
    assert hr_ana.json['total_commissions_aed'] == 3000.0

    hr_rep = hrms_client.get('/api/workspace/reports', headers={'X-User-Role': 'ADMIN', 'X-User-Id': 'U-ADMIN'})
    assert hr_rep.status_code == 200
    assert hr_rep.json['headcount'] == 5
    assert hr_rep.json['commissions_paid_aed'] == 3000.0


def test_salary_slip_includes_commissions(sf_client, hrms_client):
    sf_client.post('/api/deals/D-SAL-1/close', json={"event_id": "ev-sal-1", "agent_id": "A-01", "amount_aed": 100000})
    r = hrms_client.get('/api/workspace/salary-slip?employee_id=E-101', headers={'X-User-Role': 'ADMIN', 'X-User-Id': 'U-ADMIN'})
    assert r.status_code == 200
    assert r.json['commissions_aed'] == 1500.0
    assert r.json['net_salary'] == 16500.0


def test_reconciliation_ok_and_mismatch(sf_client, hrms_client):
    sf_client.post('/api/deals/D-REC-1/close', json={"event_id": "ev-rec-1", "agent_id": "A-01", "amount_aed": 100000})
    r_ok = hrms_client.get('/api/reconciliation')
    assert r_ok.status_code == 200
    assert r_ok.json['status'] == 'OK'
    assert r_ok.json['summary']['matched'] == 1

    # Simulate HRMS down while closing a deal -> mismatch until drained
    hrms_client.post('/_chaos/down')
    sf_client.post('/api/deals/D-REC-2/close', json={"event_id": "ev-rec-2", "agent_id": "A-01", "amount_aed": 50000})
    hrms_client.post('/_chaos/up')

    r_mis = hrms_client.get('/api/reconciliation')
    assert r_mis.status_code == 409
    assert r_mis.json['status'] == 'MISMATCH'
    assert 'D-REC-2' in r_mis.json['deals_without_commission']


def test_leave_and_expense_approval_workflow(hrms_client):
    r_lv = hrms_client.post(
        '/api/workspace/leaves',
        json={"employee_id": "E-101", "leave_type": "Annual", "start_date": "2026-09-01", "end_date": "2026-09-02", "reason": "Travel"},
        headers={'X-User-Role': 'EMPLOYEE', 'X-User-Id': 'U-EMP'}
    )
    assert r_lv.status_code == 200
    leave_id = r_lv.json['id']

    # Employee cannot approve own leave
    r_forbid = hrms_client.put(
        f'/api/workspace/leaves/{leave_id}/status',
        json={"status": "Approved"},
        headers={'X-User-Role': 'EMPLOYEE', 'X-User-Id': 'U-EMP'}
    )
    assert r_forbid.status_code == 403

    # HR can approve
    r_ok = hrms_client.put(
        f'/api/workspace/leaves/{leave_id}/status',
        json={"status": "Approved"},
        headers={'X-User-Role': 'HR', 'X-User-Id': 'U-HR'}
    )
    assert r_ok.status_code == 200
    assert r_ok.json['status'] == 'Approved'


def test_quarantine_resolution(sf_client, hrms_client):
    sf_client.post('/api/deals/D-QRES-1/close', json={
        "event_id": "ev-qres-1",
        "agent_id": "A-05",
        "amount_aed": 100000
    })

    q_list = hrms_client.get('/api/quarantine').json
    assert len(q_list) == 1
    q_id = q_list[0]['id']

    # Employee cannot resolve quarantine
    r_forbid = hrms_client.post(
        f'/api/quarantine/{q_id}/resolve',
        json={"employee_id": "E-105", "amount_aed": 100000},
        headers={'X-User-Role': 'EMPLOYEE', 'X-User-Id': 'U-EMP'}
    )
    assert r_forbid.status_code == 403

    # HR can resolve quarantine -> creates commission and clears quarantine
    r_ok = hrms_client.post(
        f'/api/quarantine/{q_id}/resolve',
        json={"employee_id": "E-105", "amount_aed": 100000},
        headers={'X-User-Role': 'HR', 'X-User-Id': 'U-HR'}
    )
    assert r_ok.status_code == 200
    assert r_ok.json['commission_aed'] == 1500.0
    assert len(hrms_client.get('/api/quarantine').json) == 0
    assert any(c['deal_id'] == 'D-QRES-1' and c['employee_id'] == 'E-105' for c in hrms_client.get('/api/commissions').json)
