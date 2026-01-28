"""
Unit Tests for SafeMode Database Models
Tests multi-tenant isolation, RBAC, and data integrity
"""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pytest
from datetime import datetime, timedelta
import json

from app import app, db
from models import User, Company, Alert, Endpoint, UserSession, AuditLog, AlertNote, generate_api_key, ROLES


@pytest.fixture
def test_app():
    """Setup test Flask app with in-memory database"""
    app.config['TESTING'] = True
    app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///:memory:'
    app.config['SECRET_KEY'] = 'test-secret-key'
    app.config['WTF_CSRF_ENABLED'] = False
    
    with app.app_context():
        db.create_all()
        yield app
        db.session.remove()
        db.drop_all()


@pytest.fixture
def test_db(test_app):
    """Provide database session"""
    with test_app.app_context():
        yield db


@pytest.fixture
def sample_companies(test_db):
    """Create sample companies for testing"""
    company_a = Company(
        name='Company A',
        api_key='COMPANY_A_API_KEY_123',
        is_active=True
    )
    company_b = Company(
        name='Company B',
        api_key='COMPANY_B_API_KEY_456',
        is_active=True
    )
    
    test_db.session.add_all([company_a, company_b])
    test_db.session.commit()
    
    return {'company_a': company_a, 'company_b': company_b}


@pytest.fixture
def sample_users(test_db, sample_companies):
    """Create sample users for testing"""
    company_a = sample_companies['company_a']
    company_b = sample_companies['company_b']
    
    # Super admin
    super_admin = User(
        email='super@admin.com',
        role='super_admin',
        company_id=None,
        is_active=True
    )
    super_admin.set_password('admin123')
    
    # Company A admin
    admin_a = User(
        email='admin@companya.com',
        role='company_admin',
        company_id=company_a.id,
        is_active=True
    )
    admin_a.set_password('password123')
    
    # Company A responder
    responder_a = User(
        email='responder@companya.com',
        role='company_responder',
        company_id=company_a.id,
        is_active=True
    )
    responder_a.set_password('password123')
    
    # Company A viewer
    viewer_a = User(
        email='viewer@companya.com',
        role='company_viewer',
        company_id=company_a.id,
        is_active=True
    )
    viewer_a.set_password('password123')
    
    # Company B admin
    admin_b = User(
        email='admin@companyb.com',
        role='company_admin',
        company_id=company_b.id,
        is_active=True
    )
    admin_b.set_password('password123')
    
    test_db.session.add_all([super_admin, admin_a, responder_a, viewer_a, admin_b])
    test_db.session.commit()
    
    return {
        'super_admin': super_admin,
        'admin_a': admin_a,
        'responder_a': responder_a,
        'viewer_a': viewer_a,
        'admin_b': admin_b
    }


# ========== MODEL CREATION TESTS ==========

def test_company_creation(test_db):
    """Test Company model creation and properties"""
    api_key = generate_api_key()
    company = Company(
        name='Test Corp',
        api_key=api_key,
        is_active=True
    )
    
    test_db.session.add(company)
    test_db.session.commit()
    
    assert company.id is not None
    assert company.name == 'Test Corp'
    assert company.api_key == api_key
    assert company.is_active is True
    assert company.created_at is not None


def test_user_creation(test_db, sample_companies):
    """Test User model creation with password hashing"""
    company = sample_companies['company_a']
    
    user = User(
        email='test@example.com',
        role='company_admin',
        company_id=company.id,
        is_active=True
    )
    user.set_password('secure_password')
    
    test_db.session.add(user)
    test_db.session.commit()
    
    assert user.id is not None
    assert user.email == 'test@example.com'
    assert user.role == 'company_admin'
    assert user.company_id == company.id
    assert user.password_hash != 'secure_password'  # Password should be hashed
    assert user.check_password('secure_password') is True
    assert user.check_password('wrong_password') is False


def test_alert_creation(test_db, sample_companies):
    """Test Alert model creation"""
    company = sample_companies['company_a']
    
    alert = Alert(
        company_id=company.id,
        timestamp=datetime.utcnow(),
        level='critical',
        message='Ransomware detected!',
        process_name='malware.exe',
        honeypot_files=json.dumps(['file1.txt', 'file2.docx']),
        killed=True
    )
    
    test_db.session.add(alert)
    test_db.session.commit()
    
    assert alert.id is not None
    assert alert.company_id == company.id
    assert alert.level == 'critical'
    assert alert.killed is True
    assert alert.acknowledged is False


def test_endpoint_creation(test_db, sample_companies):
    """Test Endpoint model creation"""
    company = sample_companies['company_a']
    
    endpoint = Endpoint(
        company_id=company.id,
        hostname='TEST-PC-01',
        status='active',
        version='1.0.0'
    )
    
    test_db.session.add(endpoint)
    test_db.session.commit()
    
    assert endpoint.id is not None
    assert endpoint.company_id == company.id
    assert endpoint.hostname == 'TEST-PC-01'
    assert endpoint.is_active() is True


# ========== MULTI-TENANT ISOLATION TESTS ==========

def test_multi_tenant_alert_isolation(test_db, sample_companies, sample_users):
    """CRITICAL: Test that companies cannot see each other's alerts"""
    company_a = sample_companies['company_a']
    company_b = sample_companies['company_b']
    
    # Create endpoints for each company
    endpoint_a = Endpoint(
        company_id=company_a.id,
        hostname='PC-A',
        status='active'
    )
    endpoint_b = Endpoint(
        company_id=company_b.id,
        hostname='PC-B',
        status='active'
    )
    test_db.session.add_all([endpoint_a, endpoint_b])
    test_db.session.flush()
    
    # Create alerts for each company
    alert_a1 = Alert(
        company_id=company_a.id,
        endpoint_id=endpoint_a.id,
        message='Company A Alert 1',
        level='critical'
    )
    alert_a2 = Alert(
        company_id=company_a.id,
        endpoint_id=endpoint_a.id,
        message='Company A Alert 2',
        level='warning'
    )
    alert_b = Alert(
        company_id=company_b.id,
        endpoint_id=endpoint_b.id,
        message='Company B Alert',
        level='critical'
    )
    
    test_db.session.add_all([alert_a1, alert_a2, alert_b])
    test_db.session.commit()
    
    # Query alerts for Company A
    company_a_alerts = Alert.query.filter_by(company_id=company_a.id).all()
    assert len(company_a_alerts) == 2
    assert all(a.company_id == company_a.id for a in company_a_alerts)
    
    # Query alerts for Company B
    company_b_alerts = Alert.query.filter_by(company_id=company_b.id).all()
    assert len(company_b_alerts) == 1
    assert company_b_alerts[0].company_id == company_b.id
    
    # CRITICAL: Verify no cross-contamination
    assert alert_b not in company_a_alerts
    assert alert_a1 not in company_b_alerts
    assert alert_a2 not in company_b_alerts


def test_multi_tenant_endpoint_isolation(test_db, sample_companies):
    """Test that companies cannot see each other's endpoints"""
    company_a = sample_companies['company_a']
    company_b = sample_companies['company_b']
    
    # Create endpoints
    endpoint_a = Endpoint(company_id=company_a.id, hostname='A-PC-01', status='active')
    endpoint_b = Endpoint(company_id=company_b.id, hostname='B-PC-01', status='active')
    
    test_db.session.add_all([endpoint_a, endpoint_b])
    test_db.session.commit()
    
    # Query endpoints by company
    a_endpoints = Endpoint.query.filter_by(company_id=company_a.id).all()
    b_endpoints = Endpoint.query.filter_by(company_id=company_b.id).all()
    
    assert len(a_endpoints) == 1
    assert len(b_endpoints) == 1
    assert endpoint_a in a_endpoints
    assert endpoint_b in b_endpoints
    assert endpoint_a not in b_endpoints
    assert endpoint_b not in a_endpoints


def test_multi_tenant_user_isolation(test_db, sample_companies):
    """Test that companies cannot see each other's users"""
    company_a = sample_companies['company_a']
    company_b = sample_companies['company_b']
    
    user_a = User(email='user_a@test.com', role='company_admin', company_id=company_a.id)
    user_a.set_password('password')
    user_b = User(email='user_b@test.com', role='company_admin', company_id=company_b.id)
    user_b.set_password('password')
    
    test_db.session.add_all([user_a, user_b])
    test_db.session.commit()
    
    # Query users by company
    a_users = User.query.filter_by(company_id=company_a.id).all()
    b_users = User.query.filter_by(company_id=company_b.id).all()
    
    assert user_a in a_users
    assert user_b in b_users
    assert user_a not in b_users
    assert user_b not in a_users


# ========== ROLE-BASED ACCESS CONTROL TESTS ==========

def test_super_admin_role(test_db, sample_users):
    """Test super admin role and permissions"""
    super_admin = sample_users['super_admin']
    
    assert super_admin.is_super_admin() is True
    assert super_admin.company_id is None  # Platform-level user
    
    # Super admin should have all permissions
    from models import has_permission
    assert has_permission(super_admin, 'manage_users') is True
    assert has_permission(super_admin, 'manage_companies') is True
    assert has_permission(super_admin, 'any_permission') is True


def test_company_admin_permissions(test_db, sample_users):
    """Test company admin role and permissions"""
    admin = sample_users['admin_a']
    
    from models import has_permission
    
    assert admin.is_super_admin() is False
    assert admin.company_id is not None
    assert admin.role == 'company_admin'
    
    # Company admin should have management permissions
    assert has_permission(admin, 'manage_users') is True
    assert has_permission(admin, 'acknowledge_alerts') is True
    assert has_permission(admin, 'view_alerts') is True


def test_company_responder_permissions(test_db, sample_users):
    """Test company responder role and permissions"""
    responder = sample_users['responder_a']
    
    from models import has_permission
    
    assert responder.role == 'company_responder'
    
    # Responder can handle alerts but not manage users
    assert has_permission(responder, 'acknowledge_alerts') is True
    assert has_permission(responder, 'view_alerts') is True
    assert has_permission(responder, 'add_notes') is True
    assert has_permission(responder, 'manage_users') is False


def test_company_viewer_permissions(test_db, sample_users):
    """Test company viewer role (read-only)"""
    viewer = sample_users['viewer_a']
    
    from models import has_permission
    
    assert viewer.role == 'company_viewer'
    
    # Viewer can only view alerts
    assert has_permission(viewer, 'view_alerts') is True
    assert has_permission(viewer, 'acknowledge_alerts') is False
    assert has_permission(viewer, 'manage_users') is False


# ========== RELATIONSHIP TESTS ==========

def test_company_user_relationship(test_db, sample_companies):
    """Test Company <-> User relationship"""
    company = sample_companies['company_a']
    
    user1 = User(email='user1@test.com', role='company_admin', company_id=company.id)
    user2 = User(email='user2@test.com', role='company_responder', company_id=company.id)
    user1.set_password('pass')
    user2.set_password('pass')
    
    test_db.session.add_all([user1, user2])
    test_db.session.commit()
    
    # Test relationship from company side
    company_users = User.query.filter_by(company_id=company.id).all()
    assert len(company_users) == 2
    assert user1 in company_users
    assert user2 in company_users


def test_company_alert_cascade_delete(test_db, sample_companies):
    """Test that deleting company deletes all its alerts (cascade)"""
    company = sample_companies['company_a']
    
    # Create alerts for company
    alert1 = Alert(company_id=company.id, message='Alert 1', level='critical')
    alert2 = Alert(company_id=company.id, message='Alert 2', level='warning')
    
    test_db.session.add_all([alert1, alert2])
    test_db.session.commit()
    
    alert_ids = [alert1.id, alert2.id]
    
    # Delete company
    test_db.session.delete(company)
    test_db.session.commit()
    
    # Alerts should be deleted due to cascade
    for alert_id in alert_ids:
        assert Alert.query.get(alert_id) is None


# ========== BUSINESS LOGIC TESTS ==========

def test_endpoint_is_active(test_db, sample_companies):
    """Test endpoint active status based on last_seen"""
    company = sample_companies['company_a']
    
    # Active endpoint (last seen 1 minute ago)
    active_endpoint = Endpoint(
        company_id=company.id,
        hostname='ACTIVE-PC',
        last_seen=datetime.utcnow() - timedelta(minutes=1)
    )
    
    # Inactive endpoint (last seen 10 minutes ago)
    inactive_endpoint = Endpoint(
        company_id=company.id,
        hostname='INACTIVE-PC',
        last_seen=datetime.utcnow() - timedelta(minutes=10)
    )
    
    test_db.session.add_all([active_endpoint, inactive_endpoint])
    test_db.session.commit()
    
    # Default threshold is 300 seconds (5 minutes)
    assert active_endpoint.is_active() is True
    assert inactive_endpoint.is_active() is False


def test_endpoint_heartbeat_update(test_db, sample_companies):
    """Test endpoint heartbeat updates last_seen"""
    company = sample_companies['company_a']
    
    endpoint = Endpoint(
        company_id=company.id,
        hostname='TEST-PC',
        last_seen=datetime.utcnow() - timedelta(hours=1)
    )
    test_db.session.add(endpoint)
    test_db.session.commit()
    
    old_last_seen = endpoint.last_seen
    
    # Simulate heartbeat
    endpoint.update_heartbeat()
    
    assert endpoint.last_seen > old_last_seen
    assert endpoint.status == 'active'


def test_alert_acknowledgment_workflow(test_db, sample_companies, sample_users):
    """Test alert acknowledgment workflow"""
    company = sample_companies['company_a']
    admin = sample_users['admin_a']
    
    alert = Alert(
        company_id=company.id,
        message='Test Alert',
        level='critical',
        acknowledged=False
    )
    test_db.session.add(alert)
    test_db.session.commit()
    
    # Initially not acknowledged
    assert alert.acknowledged is False
    assert alert.acknowledged_by is None
    assert alert.acknowledged_at is None
    
    # Acknowledge alert
    alert.acknowledged = True
    alert.acknowledged_by = admin.id
    alert.acknowledged_at = datetime.utcnow()
    test_db.session.commit()
    
    # Verify acknowledgment
    assert alert.acknowledged is True
    assert alert.acknowledged_by == admin.id
    assert alert.acknowledged_at is not None


# ========== UNIQUE CONSTRAINT TESTS ==========

def test_unique_email_constraint(test_db, sample_companies):
    """Test that email addresses must be unique"""
    company = sample_companies['company_a']
    
    user1 = User(email='duplicate@test.com', role='company_admin', company_id=company.id)
    user1.set_password('pass')
    test_db.session.add(user1)
    test_db.session.commit()
    
    # Try to create user with same email
    user2 = User(email='duplicate@test.com', role='company_responder', company_id=company.id)
    user2.set_password('pass')
    test_db.session.add(user2)
    
    with pytest.raises(Exception):  # Should raise IntegrityError
        test_db.session.commit()


def test_unique_api_key_constraint(test_db):
    """Test that API keys must be unique"""
    company1 = Company(name='Company 1', api_key='DUPLICATE_KEY')
    test_db.session.add(company1)
    test_db.session.commit()
    
    # Try to create company with same API key
    company2 = Company(name='Company 2', api_key='DUPLICATE_KEY')
    test_db.session.add(company2)
    
    with pytest.raises(Exception):  # Should raise IntegrityError
        test_db.session.commit()


def test_unique_company_hostname_constraint(test_db, sample_companies):
    """Test that hostname must be unique within a company (but can repeat across companies)"""
    company_a = sample_companies['company_a']
    company_b = sample_companies['company_b']
    
    # Create endpoint in Company A
    endpoint_a = Endpoint(company_id=company_a.id, hostname='SHARED-PC', status='active')
    test_db.session.add(endpoint_a)
    test_db.session.commit()
    
    # Same hostname in Company B should be OK
    endpoint_b = Endpoint(company_id=company_b.id, hostname='SHARED-PC', status='active')
    test_db.session.add(endpoint_b)
    test_db.session.commit()  # Should succeed
    
    assert endpoint_a.hostname == endpoint_b.hostname
    assert endpoint_a.company_id != endpoint_b.company_id


# ========== API KEY GENERATION TEST ==========

def test_api_key_generation(test_db):
    """Test API key generation is unique and secure"""
    keys = set()
    
    for _ in range(10):
        key = generate_api_key()
        assert len(key) > 20  # Should be reasonably long
        assert key not in keys  # Should be unique
        keys.add(key)


# ========== AUDIT LOG TESTS ==========

def test_audit_log_creation(test_db, sample_companies, sample_users):
    """Test audit log creation for compliance"""
    company = sample_companies['company_a']
    user = sample_users['admin_a']
    
    audit = AuditLog(
        user_id=user.id,
        company_id=company.id,
        action='user_login',
        resource_type='user',
        resource_id=user.id,
        details=json.dumps({'ip': '192.168.1.1'}),
        ip_address='192.168.1.1'
    )
    
    test_db.session.add(audit)
    test_db.session.commit()
    
    assert audit.id is not None
    assert audit.user_id == user.id
    assert audit.company_id == company.id
    assert audit.action == 'user_login'


# ========== SESSION TRACKING TESTS ==========

def test_user_session_tracking(test_db, sample_users):
    """Test user session tracking for multi-admin awareness"""
    user = sample_users['admin_a']
    
    session = UserSession(
        user_id=user.id,
        current_page='dashboard',
        ip_address='192.168.1.1'
    )
    test_db.session.add(session)
    test_db.session.commit()
    
    assert session.id is not None
    assert session.is_active() is True  # Just created, should be active
    
    # Update activity
    session.update_activity(page='alerts')
    assert session.current_page == 'alerts'


if __name__ == '__main__':
    pytest.main([__file__, '-v', '--tb=short'])
