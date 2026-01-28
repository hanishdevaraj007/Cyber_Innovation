"""
Integration Tests for SafeMode API Routes
Tests authentication, authorization, multi-tenant isolation, and API endpoints
"""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pytest
import json
from datetime import datetime

from app import app, db
from models import User, Company, Alert, Endpoint, generate_api_key


@pytest.fixture
def client():
    """Setup test Flask client"""
    app.config['TESTING'] = True
    app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///:memory:'
    app.config['SECRET_KEY'] = 'test-secret'
    app.config['WTF_CSRF_ENABLED'] = False
    
    with app.test_client() as client:
        with app.app_context():
            db.create_all()
            yield client
            db.session.remove()
            db.drop_all()


@pytest.fixture
def setup_test_data(client):
    """Create test companies and users"""
    with app.app_context():
        # Create companies
        company_a = Company(name='Company A', api_key='TEST_KEY_A_123')
        company_b = Company(name='Company B', api_key='TEST_KEY_B_456')
        db.session.add_all([company_a, company_b])
        db.session.commit()
        
        # Create users
        super_admin = User(email='super@admin.com', role='super_admin', company_id=None)
        super_admin.set_password('admin123')
        
        admin_a = User(email='admin@a.com', role='company_admin', company_id=company_a.id)
        admin_a.set_password('password')
        
        responder_a = User(email='responder@a.com', role='company_responder', company_id=company_a.id)
        responder_a.set_password('password')
        
        viewer_a = User(email='viewer@a.com', role='company_viewer', company_id=company_a.id)
        viewer_a.set_password('password')
        
        admin_b = User(email='admin@b.com', role='company_admin', company_id=company_b.id)
        admin_b.set_password('password')
        
        db.session.add_all([super_admin, admin_a, responder_a, viewer_a, admin_b])
        db.session.commit()
        
        # Create endpoints
        endpoint_a = Endpoint(company_id=company_a.id, hostname='PC-A', status='active')
        endpoint_b = Endpoint(company_id=company_b.id, hostname='PC-B', status='active')
        db.session.add_all([endpoint_a, endpoint_b])
        db.session.commit()
        
        # Create alerts
        alert_a = Alert(
            company_id=company_a.id,
            endpoint_id=endpoint_a.id,
            message='Company A Alert',
            level='critical',
            process_name='malware.exe',
            killed=True
        )
        alert_b = Alert(
            company_id=company_b.id,
            endpoint_id=endpoint_b.id,
            message='Company B Alert',
            level='critical',
            process_name='ransomware.exe',
            killed=True
        )
        db.session.add_all([alert_a, alert_b])
        db.session.commit()
        
        return {
            'company_a': company_a,
            'company_b': company_b,
            'super_admin': super_admin,
            'admin_a': admin_a,
            'admin_b': admin_b,
            'responder_a': responder_a,
            'viewer_a': viewer_a,
            'endpoint_a': endpoint_a,
            'endpoint_b': endpoint_b,
            'alert_a': alert_a,
            'alert_b': alert_b
        }


def login(client, email, password):
    """Helper function to login a user"""
    return client.post('/login', data={
        'email': email,
        'password': password
    }, follow_redirects=True)


def logout(client):
    """Helper function to logout"""
    return client.get('/logout', follow_redirects=True)


# ========== AUTHENTICATION TESTS ==========

def test_login_success(client, setup_test_data):
    """Test successful login"""
    response = login(client, 'admin@a.com', 'password')
    assert response.status_code == 200
    assert b'admin@a.com' in response.data or b'Welcome' in response.data


def test_login_invalid_credentials(client, setup_test_data):
    """Test login with invalid credentials"""
    response = login(client, 'admin@a.com', 'wrongpassword')
    assert b'Invalid' in response.data or b'password' in response.data


def test_login_nonexistent_user(client, setup_test_data):
    """Test login with nonexistent user"""
    response = login(client, 'nonexistent@test.com', 'password')
    assert b'Invalid' in response.data


def test_logout(client, setup_test_data):
    """Test logout"""
    login(client, 'admin@a.com', 'password')
    response = logout(client)
    assert response.status_code == 200
    assert b'logged out' in response.data or b'login' in response.data.lower()


def test_protected_route_without_login(client, setup_test_data):
    """Test accessing protected route without login redirects to login"""
    response = client.get('/dashboard')
    assert response.status_code == 302  # Redirect
    assert b'/login' in response.data or response.headers.get('Location', '').endswith('/login')


# ========== AUTHORIZATION TESTS ==========

def test_super_admin_platform_access(client, setup_test_data):
    """Test super admin can access platform dashboard"""
    login(client, 'super@admin.com', 'admin123')
    response = client.get('/admin/platform')
    assert response.status_code == 200


def test_company_admin_cannot_access_platform(client, setup_test_data):
    """Test company admin cannot access super admin platform"""
    login(client, 'admin@a.com', 'password')
    response = client.get('/admin/platform')
    assert response.status_code == 302 or response.status_code == 403


def test_viewer_cannot_acknowledge_alerts(client, setup_test_data):
    """Test viewer role cannot acknowledge alerts"""
    with app.app_context():
        alert = Alert.query.first()
        alert_id = alert.id
    
    login(client, 'viewer@a.com', 'password')
    response = client.post(f'/api/alerts/{alert_id}/acknowledge')
    
    # Should be denied (403) or redirected
    assert response.status_code in [403, 302]


# ========== MULTI-TENANT ISOLATION TESTS ==========

def test_company_a_cannot_see_company_b_alerts(client, setup_test_data):
    """CRITICAL: Test Company A admin cannot see Company B alerts"""
    login(client, 'admin@a.com', 'password')
    
    response = client.get('/dashboard')
    assert response.status_code == 200
    
    # Should see Company A Alert, not Company B Alert
    assert b'Company A Alert' in response.data
    assert b'Company B Alert' not in response.data


def test_company_b_cannot_see_company_a_alerts(client, setup_test_data):
    """CRITICAL: Test Company B admin cannot see Company A alerts"""
    login(client, 'admin@b.com', 'password')
    
    response = client.get('/dashboard')
    assert response.status_code == 200
    
    # Should see Company B Alert, not Company A Alert
    assert b'Company B Alert' in response.data
    assert b'Company A Alert' not in response.data


def test_super_admin_sees_no_customer_alerts(client, setup_test_data):
    """CRITICAL: Test super admin sees company stats but NO customer alerts"""
    login(client, 'super@admin.com', 'admin123')
    
    response = client.get('/admin/platform')
    assert response.status_code == 200
    
    # Should see company names
    assert b'Company A' in response.data
    assert b'Company B' in response.data
    
    # Should NOT see alert details (privacy requirement)
    assert b'malware.exe' not in response.data
    assert b'ransomware.exe' not in response.data


# ========== AGENT API TESTS ==========

def test_agent_heartbeat_with_valid_api_key(client, setup_test_data):
    """Test agent heartbeat with valid API key"""
    response = client.post('/api/heartbeat',
        json={
            'hostname': 'TEST-PC',
            'version': '1.0.0'
        },
        headers={'X-API-Key': 'TEST_KEY_A_123'}
    )
    
    assert response.status_code == 200
    data = json.loads(response.data)
    assert data['status'] == 'success'


def test_agent_heartbeat_without_api_key(client, setup_test_data):
    """Test agent heartbeat without API key fails"""
    response = client.post('/api/heartbeat',
        json={
            'hostname': 'TEST-PC',
            'version': '1.0.0'
        }
    )
    
    assert response.status_code == 401
    data = json.loads(response.data)
    assert 'error' in data


def test_agent_heartbeat_with_invalid_api_key(client, setup_test_data):
    """Test agent heartbeat with invalid API key fails"""
    response = client.post('/api/heartbeat',
        json={
            'hostname': 'TEST-PC',
            'version': '1.0.0'
        },
        headers={'X-API-Key': 'INVALID_KEY'}
    )
    
    assert response.status_code == 401


def test_agent_alert_creation(client, setup_test_data):
    """Test agent can create alerts via API"""
    response = client.post('/api/alert',
        json={
            'hostname': 'TEST-PC',
            'message': 'Ransomware detected!',
            'level': 'critical',
            'process_name': 'malware.exe',
            'honeypot_files': ['file1.txt', 'file2.docx'],
            'killed': True,
            'version': '1.0.0'
        },
        headers={'X-API-Key': 'TEST_KEY_A_123'}
    )
    
    assert response.status_code == 200
    data = json.loads(response.data)
    assert data['status'] == 'success'
    assert 'alert_id' in data
    
    # Verify alert was created in database
    with app.app_context():
        alert = Alert.query.get(data['alert_id'])
        assert alert is not None
        assert alert.message == 'Ransomware detected!'
        assert alert.company_id == setup_test_data['company_a'].id  # Correct company


def test_agent_alert_without_required_fields(client, setup_test_data):
    """Test agent alert creation fails without required fields"""
    response = client.post('/api/alert',
        json={
            'hostname': 'TEST-PC'
            # Missing message and level
        },
        headers={'X-API-Key': 'TEST_KEY_A_123'}
    )
    
    assert response.status_code == 400
    data = json.loads(response.data)
    assert 'error' in data


# ========== ALERT ACKNOWLEDGMENT TESTS ==========

def test_acknowledge_alert_success(client, setup_test_data):
    """Test successful alert acknowledgment"""
    with app.app_context():
        alert = Alert.query.filter_by(company_id=setup_test_data['company_a'].id).first()
        alert_id = alert.id
    
    login(client, 'admin@a.com', 'password')
    
    response = client.post(f'/api/alerts/{alert_id}/acknowledge')
    assert response.status_code == 200
    
    data = json.loads(response.data)
    assert data['success'] is True
    assert 'acknowledged_by' in data
    
    # Verify in database
    with app.app_context():
        alert = Alert.query.get(alert_id)
        assert alert.acknowledged is True
        assert alert.acknowledged_by is not None


def test_acknowledge_alert_cross_company_denied(client, setup_test_data):
    """CRITICAL: Test Company A cannot acknowledge Company B's alerts"""
    with app.app_context():
        alert_b = Alert.query.filter_by(company_id=setup_test_data['company_b'].id).first()
        alert_b_id = alert_b.id
    
    login(client, 'admin@a.com', 'password')
    
    response = client.post(f'/api/alerts/{alert_b_id}/acknowledge')
    assert response.status_code == 403  # Forbidden


def test_acknowledge_already_acknowledged_alert(client, setup_test_data):
    """Test acknowledging an already acknowledged alert"""
    with app.app_context():
        alert = Alert.query.filter_by(company_id=setup_test_data['company_a'].id).first()
        alert.acknowledged = True
        alert.acknowledged_by = setup_test_data['admin_a'].id
        alert.acknowledged_at = datetime.utcnow()
        db.session.commit()
        alert_id = alert.id
    
    login(client, 'responder@a.com', 'password')
    
    response = client.post(f'/api/alerts/{alert_id}/acknowledge')
    data = json.loads(response.data)
    
    assert data['success'] is False
    assert 'already acknowledged' in data['message'].lower()


# ========== USER MANAGEMENT TESTS ==========

def test_company_admin_can_create_user(client, setup_test_data):
    """Test company admin can create users in their company"""
    login(client, 'admin@a.com', 'password')
    
    response = client.post('/admin/users/add', data={
        'email': 'newuser@a.com',
        'password': 'password123',
        'role': 'company_responder'
    })
    
    assert response.status_code == 200 or response.status_code == 302
    
    # Verify user was created
    with app.app_context():
        new_user = User.query.filter_by(email='newuser@a.com').first()
        assert new_user is not None
        assert new_user.role == 'company_responder'
        assert new_user.company_id == setup_test_data['company_a'].id


def test_company_admin_cannot_create_super_admin(client, setup_test_data):
    """CRITICAL: Test company admin cannot create super admin users"""
    login(client, 'admin@a.com', 'password')
    
    response = client.post('/admin/users/add', data={
        'email': 'hacker@test.com',
        'password': 'password123',
        'role': 'super_admin'
    })
    
    # Should be denied
    with app.app_context():
        hacker = User.query.filter_by(email='hacker@test.com').first()
        if hacker:
            assert hacker.role != 'super_admin'


# ========== COMPANY MANAGEMENT TESTS ==========

def test_super_admin_can_create_company(client, setup_test_data):
    """Test super admin can create new companies"""
    login(client, 'super@admin.com', 'admin123')
    
    response = client.post('/companies/add', data={
        'name': 'New Company Inc'
    })
    
    assert response.status_code == 200 or response.status_code == 302
    
    # Verify company was created
    with app.app_context():
        new_company = Company.query.filter_by(name='New Company Inc').first()
        assert new_company is not None
        assert new_company.api_key is not None


def test_company_admin_cannot_create_company(client, setup_test_data):
    """Test company admin cannot create companies"""
    login(client, 'admin@a.com', 'password')
    
    response = client.post('/companies/add', data={
        'name': 'Unauthorized Company'
    })
    
    # Should be denied (403 or 302 redirect)
    assert response.status_code in [403, 302]


# ========== ENDPOINT LISTING TESTS ==========

def test_company_admin_sees_only_own_endpoints(client, setup_test_data):
    """Test company admin sees only their company's endpoints"""
    login(client, 'admin@a.com', 'password')
    
    response = client.get('/endpoints')
    assert response.status_code == 200
    
    # Should see Company A's endpoint
    assert b'PC-A' in response.data
    # Should NOT see Company B's endpoint
    assert b'PC-B' not in response.data


def test_super_admin_sees_all_endpoints(client, setup_test_data):
    """Test super admin sees all endpoints across all companies"""
    login(client, 'super@admin.com', 'admin123')
    
    response = client.get('/endpoints')
    assert response.status_code == 200
    
    # Should see endpoints from both companies
    assert b'PC-A' in response.data
    assert b'PC-B' in response.data


# ========== RATE LIMITING TESTS ==========

def test_api_rate_limiting(client, setup_test_data):
    """Test API rate limiting on alert endpoint"""
    # Make multiple rapid requests
    for i in range(15):  # Limit is 10 per minute
        response = client.post('/api/alert',
            json={
                'hostname': f'TEST-PC-{i}',
                'message': f'Test alert {i}',
                'level': 'critical'
            },
            headers={'X-API-Key': 'TEST_KEY_A_123'}
        )
        
        if i < 10:
            assert response.status_code == 200
        else:
            # Should be rate limited after 10
            assert response.status_code == 429


if __name__ == '__main__':
    pytest.main([__file__, '-v', '--tb=short'])
