def test_employee_cannot_access_admin_permissions(hrms_client):
    res = hrms_client.get('/api/workspace/admin/permissions', headers={'X-User-Role': 'EMPLOYEE', 'X-User-Id': 'U-EMP'})
    assert res.status_code == 403
    assert 'Forbidden' in res.json['error']

def test_hr_cannot_access_admin_permissions(hrms_client):
    res = hrms_client.get('/api/workspace/admin/permissions', headers={'X-User-Role': 'HR', 'X-User-Id': 'U-HR'})
    assert res.status_code == 403
    assert 'Forbidden' in res.json['error']

def test_client_cannot_access_internal_employee_data(hrms_client):
    res = hrms_client.get('/api/workspace/users', headers={'X-User-Role': 'CLIENT', 'X-User-Id': 'U-CLIENT'})
    assert res.status_code == 403
    assert 'Forbidden' in res.json['error']

def test_admin_can_access_admin_permissions(hrms_client):
    res = hrms_client.get('/api/workspace/admin/permissions', headers={'X-User-Role': 'ADMIN', 'X-User-Id': 'U-ADMIN'})
    assert res.status_code == 200
    assert 'roles' in res.json

def test_unauthorized_role_switch_rejected(hrms_client):
    # U-EMP only has EMPLOYEE role
    res = hrms_client.post('/api/workspace/user/switch-role', json={'user_id': 'U-EMP', 'role': 'ADMIN'})
    assert res.status_code == 403
    assert 'Forbidden' in res.json['error']

def test_authorized_role_switch_allowed(hrms_client):
    # U-HR has HR and MANAGER roles
    res = hrms_client.post('/api/workspace/user/switch-role', json={'user_id': 'U-HR', 'role': 'MANAGER'})
    assert res.status_code == 200
    assert res.json['active_role'] == 'MANAGER'
