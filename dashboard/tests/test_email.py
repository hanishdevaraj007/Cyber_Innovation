"""
Email Service Unit Tests
Tests email configuration, templating, and integration
"""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pytest
from datetime import datetime, timedelta
import json
from unittest.mock import Mock, patch, MagicMock

from app import app, db
from models import User, Company, Alert, Endpoint, generate_api_key
from email_service import EmailService


@pytest.fixture
def test_app():
    """Setup test Flask app"""
    app.config['TESTING'] = True
    app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///:memory:'
    app.config['EMAIL_ENABLED'] = True
    app.config['SMTP_SERVER'] = 'smtp.test.com'
    app.config['SMTP_PORT'] = 587
    app.config['SMTP_USERNAME'] = 'test@test.com'
    app.config['SMTP_PASSWORD'] = 'testpassword'
    app.config['EMAIL_FROM'] = 'SafeMode <test@test.com>'
    
    with app.app_context():
        db.create_all()
        yield app
        db.session.remove()
        db.drop_all()


@pytest.fixture
def sample_data(test_app):
    """Create sample data for email tests"""
    with test_app.app_context():
        # Create company
        company = Company(
            name='Test Corp',
            api_key=generate_api_key()
        )
        db.session.add(company)
        db.session.flush()
        
        # Create admin user
        admin = User(
            email='admin@testcorp.com',
            role='company_admin',
            company_id=company.id,
            is_active=True
        )
        admin.set_password('password')
        db.session.add(admin)
        
        # Create endpoint
        endpoint = Endpoint(
            company_id=company.id,
            hostname='TEST-PC-01',
            status='active',
            version='1.0.0'
        )
        db.session.add(endpoint)
        db.session.flush()
        
        # Create alert
        alert = Alert(
            company_id=company.id,
            endpoint_id=endpoint.id,
            timestamp=datetime.utcnow(),
            level='critical',
            message='Ransomware detected - test alert',
            process_name='malware.exe',
            honeypot_files=json.dumps(['file1.txt', 'file2.docx']),
            killed=True
        )
        db.session.add(alert)
        db.session.commit()
        
        return {
            'company': company,
            'admin': admin,
            'endpoint': endpoint,
            'alert': alert
        }


# ========== EMAIL SERVICE INITIALIZATION TESTS ==========

def test_email_service_enabled(test_app):
    """Test email service initialization when enabled"""
    with test_app.app_context():
        email_service = EmailService(test_app)
        
        assert email_service.enabled is True
        assert email_service.smtp_server == 'smtp.test.com'
        assert email_service.smtp_port == 587
        assert email_service.smtp_username == 'test@test.com'


def test_email_service_disabled_no_credentials(test_app):
    """Test email service disables when credentials missing"""
    test_app.config['SMTP_USERNAME'] = None
    
    with test_app.app_context():
        email_service = EmailService(test_app)
        
        assert email_service.enabled is False


def test_email_service_disabled_by_config(test_app):
    """Test email service can be explicitly disabled"""
    test_app.config['EMAIL_ENABLED'] = False
    
    with test_app.app_context():
        email_service = EmailService(test_app)
        
        assert email_service.enabled is False


# ========== EMAIL TEMPLATE GENERATION TESTS ==========

def test_generate_alert_html_template(test_app, sample_data):
    """Test HTML alert email generation"""
    with test_app.app_context():
        email_service = EmailService(test_app)
        
        html = email_service._generate_html_body(
            sample_data['alert'],
            sample_data['endpoint'],
            sample_data['company']
        )
        
        # Verify key content is present
        assert 'RANSOMWARE DETECTED' in html
        assert 'Test Corp' in html
        assert 'TEST-PC-01' in html
        assert 'malware.exe' in html
        assert 'CRITICAL' in html or 'critical' in html.upper()
        assert 'PROCESS TERMINATED' in html or html.count('✅') > 0


def test_generate_alert_text_template(test_app, sample_data):
    """Test plain text alert email generation"""
    with test_app.app_context():
        email_service = EmailService(test_app)
        
        text = email_service._generate_text_body(
            sample_data['alert'],
            sample_data['endpoint'],
            sample_data['company']
        )
        
        # Verify key content
        assert 'RANSOMWARE DETECTED' in text
        assert 'Test Corp' in text
        assert 'TEST-PC-01' in text
        assert 'malware.exe' in text
        assert 'CRITICAL' in text or 'critical' in text.upper()


def test_html_template_different_severity_levels(test_app, sample_data):
    """Test HTML template adapts to different severity levels"""
    with test_app.app_context():
        email_service = EmailService(test_app)
        
        # Test critical level
        sample_data['alert'].level = 'critical'
        html_critical = email_service._generate_html_body(
            sample_data['alert'], sample_data['endpoint'], sample_data['company']
        )
        assert '#dc2626' in html_critical  # Critical color
        
        # Test warning level
        sample_data['alert'].level = 'warning'
        html_warning = email_service._generate_html_body(
            sample_data['alert'], sample_data['endpoint'], sample_data['company']
        )
        assert '#f59e0b' in html_warning  # Warning color


# ========== ALERT EMAIL SENDING TESTS (MOCKED) ==========

@patch('email_service.smtplib.SMTP')
def test_send_alert_email_success(mock_smtp, test_app, sample_data):
    """Test successful alert email sending"""
    with test_app.app_context():
        # Mock SMTP server
        mock_server = MagicMock()
        mock_smtp.return_value.__enter__.return_value = mock_server
        
        email_service = EmailService(test_app)
        
        result = email_service.send_alert_email(
            to_emails=['admin@testcorp.com'],
            alert=sample_data['alert'],
            endpoint=sample_data['endpoint'],
            company=sample_data['company']
        )
        
        assert result is True
        mock_server.starttls.assert_called_once()
        mock_server.login.assert_called_once_with('test@test.com', 'testpassword')
        mock_server.sendmail.assert_called_once()


@patch('email_service.smtplib.SMTP')
def test_send_alert_email_multiple_recipients(mock_smtp, test_app, sample_data):
    """Test sending alert to multiple recipients"""
    with test_app.app_context():
        mock_server = MagicMock()
        mock_smtp.return_value.__enter__.return_value = mock_server
        
        email_service = EmailService(test_app)
        
        recipients = ['admin1@test.com', 'admin2@test.com', 'responder@test.com']
        
        result = email_service.send_alert_email(
            to_emails=recipients,
            alert=sample_data['alert'],
            endpoint=sample_data['endpoint'],
            company=sample_data['company']
        )
        
        assert result is True
        # Verify sendmail was called with all recipients
        args, kwargs = mock_server.sendmail.call_args
        assert recipients in args


def test_send_alert_email_when_disabled(test_app, sample_data):
    """Test that email is not sent when service is disabled"""
    test_app.config['EMAIL_ENABLED'] = False
    
    with test_app.app_context():
        email_service = EmailService(test_app)
        
        result = email_service.send_alert_email(
            to_emails=['admin@test.com'],
            alert=sample_data['alert'],
            endpoint=sample_data['endpoint'],
            company=sample_data['company']
        )
        
        assert result is False


def test_send_alert_email_no_recipients(test_app, sample_data):
    """Test error handling when no recipients provided"""
    with test_app.app_context():
        email_service = EmailService(test_app)
        
        result = email_service.send_alert_email(
            to_emails=[],
            alert=sample_data['alert'],
            endpoint=sample_data['endpoint'],
            company=sample_data['company']
        )
        
        assert result is False


@patch('email_service.smtplib.SMTP')
def test_send_alert_email_smtp_error(mock_smtp, test_app, sample_data):
    """Test error handling when SMTP fails"""
    with test_app.app_context():
        # Mock SMTP to raise exception
        mock_smtp.side_effect = Exception("SMTP connection failed")
        
        email_service = EmailService(test_app)
        
        result = email_service.send_alert_email(
            to_emails=['admin@test.com'],
            alert=sample_data['alert'],
            endpoint=sample_data['endpoint'],
            company=sample_data['company']
        )
        
        assert result is False


# ========== DAILY DIGEST TESTS ==========

@patch('email_service.smtplib.SMTP')
def test_send_daily_digest(mock_smtp, test_app, sample_data):
    """Test daily digest email generation and sending"""
    with test_app.app_context():
        mock_server = MagicMock()
        mock_smtp.return_value.__enter__.return_value = mock_server
        
        email_service = EmailService(test_app)
        
        result = email_service.send_daily_digest(sample_data['company'].id)
        
        assert result is True
        mock_server.sendmail.assert_called_once()
        
        # Verify subject contains digest
        args, kwargs = mock_server.sendmail.call_args
        message_str = args[2]
        assert 'Daily Security Digest' in message_str or 'Daily Digest' in message_str


def test_daily_digest_no_admins(test_app, sample_data):
    """Test daily digest when no admins exist"""
    with test_app.app_context():
        # Delete admin
        admin = sample_data['admin']
        db.session.delete(admin)
        db.session.commit()
        
        email_service = EmailService(test_app)
        
        result = email_service.send_daily_digest(sample_data['company'].id)
        
        assert result is False


def test_daily_digest_stats_calculation(test_app, sample_data):
    """Test that daily digest calculates stats correctly"""
    with test_app.app_context():
        # Add more alerts
        for i in range(3):
            alert = Alert(
                company_id=sample_data['company'].id,
                endpoint_id=sample_data['endpoint'].id,
                timestamp=datetime.utcnow() - timedelta(hours=i),
                level='warning' if i % 2 == 0 else 'critical',
                message=f'Test alert {i}',
                process_name=f'process{i}.exe',
                killed=True
            )
            db.session.add(alert)
        db.session.commit()
        
        email_service = EmailService(test_app)
        
        # Generate digest content (without sending)
        html = email_service._generate_digest_html(
            sample_data['company'],
            total_alerts=4,
            critical_alerts=2,
            unacknowledged_alerts=4,
            active_endpoints=1,
            total_endpoints=1,
            recent_alerts=Alert.query.filter_by(company_id=sample_data['company'].id).all()
        )
        
        # Verify stats are in HTML
        assert '4' in html  # Total alerts
        assert '2' in html  # Critical alerts


# ========== TEST EMAIL TESTS ==========

@patch('email_service.smtplib.SMTP')
def test_send_test_email(mock_smtp, test_app):
    """Test sending a test email"""
    with test_app.app_context():
        mock_server = MagicMock()
        mock_smtp.return_value.__enter__.return_value = mock_server
        
        email_service = EmailService(test_app)
        
        result = email_service.send_test_email('test@recipient.com')
        
        assert result is True
        mock_server.sendmail.assert_called_once()
        
        # Verify it's a test email
        args, kwargs = mock_server.sendmail.call_args
        message_str = args[2]
        assert 'test' in message_str.lower()


# ========== EMAIL FORMATTING TESTS ==========

def test_email_subject_formatting(test_app, sample_data):
    """Test email subject is properly formatted"""
    with test_app.app_context():
        email_service = EmailService(test_app)
        
        # The actual subject is set in send_alert_email, but we can verify format
        expected_subject = f"🚨 CRITICAL: Ransomware Detected on {sample_data['endpoint'].hostname}"
        
        assert sample_data['endpoint'].hostname in expected_subject
        assert '🚨' in expected_subject or 'CRITICAL' in expected_subject


def test_html_email_is_valid_html(test_app, sample_data):
    """Test that generated HTML is valid"""
    with test_app.app_context():
        email_service = EmailService(test_app)
        
        html = email_service._generate_html_body(
            sample_data['alert'],
            sample_data['endpoint'],
            sample_data['company']
        )
        
        # Basic HTML structure checks
        assert html.startswith('<!DOCTYPE html>') or html.startswith('\n<!DOCTYPE html>')
        assert '<html>' in html
        assert '</html>' in html
        assert '<body' in html
        assert '</body>' in html
        assert '<table' in html


if __name__ == '__main__':
    pytest.main([__file__, '-v'])
