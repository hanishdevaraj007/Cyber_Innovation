"""
Email Service Test Script
Tests SMTP configuration and sends test emails
"""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from app import app, db
from models import User, Company, Alert, Endpoint
from email_service import EmailService
from datetime import datetime
import json


def test_smtp_connection():
    """Test basic SMTP connection"""
    print("\n" + "="*60)
    print("TESTING SMTP CONNECTION")
    print("="*60)
    
    with app.app_context():
        email_service = EmailService(app)
        
        if not email_service.enabled:
            print("❌ Email service is DISABLED")
            print("\nReasons:")
            print("  - Check if EMAIL_ENABLED=true in .env")
            print("  - Verify SMTP credentials are set:")
            print("    * SMTP_SERVER")
            print("    * SMTP_USERNAME")
            print("    * SMTP_PASSWORD")
            print("\nSee .env.example for configuration guide")
            return False
        
        print(f"✅ Email service is ENABLED")
        print(f"\nConfiguration:")
        print(f"  SMTP Server: {email_service.smtp_server}")
        print(f"  SMTP Port: {email_service.smtp_port}")
        print(f"  Username: {email_service.smtp_username}")
        print(f"  From: {email_service.from_email}")
        
        return True


def test_send_simple_email():
    """Test sending a simple test email"""
    print("\n" + "="*60)
    print("SENDING TEST EMAIL")
    print("="*60)
    
    recipient = input("\nEnter recipient email address: ").strip()
    
    if not recipient:
        print("❌ No email address provided")
        return False
    
    with app.app_context():
        email_service = EmailService(app)
        
        if not email_service.enabled:
            print("❌ Email service is disabled. Configure SMTP settings first.")
            return False
        
        print(f"\n📧 Sending test email to {recipient}...")
        
        success = email_service.send_test_email(recipient)
        
        if success:
            print("✅ Test email sent successfully!")
            print(f"   Check inbox for: {recipient}")
            return True
        else:
            print("❌ Failed to send test email")
            print("\nCommon issues:")
            print("  - Invalid Gmail app password (must be 16 chars)")
            print("  - 2-Step Verification not enabled on Gmail")
            print("  - SMTP port blocked by firewall")
            print("  - Incorrect username/password")
            return False


def test_send_alert_email():
    """Test sending a full ransomware alert email"""
    print("\n" + "="*60)
    print("SENDING RANSOMWARE ALERT EMAIL (TEST)")
    print("="*60)
    
    recipient = input("\nEnter recipient email address: ").strip()
    
    if not recipient:
        print("❌ No email address provided")
        return False
    
    with app.app_context():
        email_service = EmailService(app)
        
        if not email_service.enabled:
            print("❌ Email service is disabled")
            return False
        
        # Create mock alert data
        print("\n🎭 Creating mock alert data...")
        
        # Get or create test company
        company = Company.query.filter_by(name='Test Company').first()
        if not company:
            from models import generate_api_key
            company = Company(
                name='Test Company',
                api_key=generate_api_key(),
                is_active=True
            )
            db.session.add(company)
            db.session.commit()
        
        # Create mock endpoint
        endpoint = Endpoint(
            company_id=company.id,
            hostname='TEST-WORKSTATION-01',
            status='active',
            version='1.0.0'
        )
        db.session.add(endpoint)
        db.session.flush()
        
        # Create mock alert
        alert = Alert(
            company_id=company.id,
            endpoint_id=endpoint.id,
            timestamp=datetime.utcnow(),
            level='critical',
            message='TEST ALERT: Ransomware detected attempting to encrypt files. This is a test email only.',
            process_name='test_malware.exe',
            honeypot_files=json.dumps(['honeypot_document.docx', 'honeypot_spreadsheet.xlsx', 'honeypot_image.jpg']),
            killed=True,
            acknowledged=False
        )
        db.session.add(alert)
        db.session.commit()
        
        print("✅ Mock data created")
        
        # Send email
        print(f"\n📧 Sending ransomware alert email to {recipient}...")
        
        success = email_service.send_alert_email(
            to_emails=[recipient],
            alert=alert,
            endpoint=endpoint,
            company=company
        )
        
        if success:
            print("✅ Ransomware alert email sent successfully!")
            print(f"\n📬 Email details:")
            print(f"   Subject: 🚨 CRITICAL: Ransomware Detected on {endpoint.hostname}")
            print(f"   To: {recipient}")
            print(f"   Alert ID: {alert.id}")
            print(f"\n💡 The email includes:")
            print(f"   - Beautiful HTML formatting")
            print(f"   - Alert severity badge")
            print(f"   - Endpoint details")
            print(f"   - Process information")
            print(f"   - Next steps checklist")
            print(f"   - Link to dashboard")
            return True
        else:
            print("❌ Failed to send alert email")
            return False


def test_email_integration_workflow():
    """Test the complete email integration workflow"""
    print("\n" + "="*60)
    print("TESTING COMPLETE EMAIL WORKFLOW")
    print("="*60)
    
    print("\nThis test simulates the full alert creation → email notification flow")
    
    recipient = input("\nEnter recipient email address: ").strip()
    
    if not recipient:
        print("❌ No email address provided")
        return False
    
    with app.app_context():
        # Get or create test company
        company = Company.query.filter_by(name='Workflow Test Corp').first()
        if not company:
            from models import generate_api_key
            company = Company(
                name='Workflow Test Corp',
                api_key=generate_api_key()
            )
            db.session.add(company)
            db.session.commit()
        
        # Create test user (company admin)
        test_user = User.query.filter_by(email=recipient).first()
        if not test_user:
            test_user = User(
                email=recipient,
                role='company_admin',
                company_id=company.id,
                is_active=True
            )
            test_user.set_password('test123')
            db.session.add(test_user)
            db.session.commit()
            print(f"✅ Created test user: {recipient}")
        
        # Simulate agent API call
        print("\n🤖 Simulating agent API call...")
        print(f"   Company: {company.name}")
        print(f"   API Key: {company.api_key}")
        
        # Create endpoint
        endpoint = Endpoint.query.filter_by(
            company_id=company.id,
            hostname='WORKFLOW-TEST-PC'
        ).first()
        
        if not endpoint:
            endpoint = Endpoint(
                company_id=company.id,
                hostname='WORKFLOW-TEST-PC',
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
            message='WORKFLOW TEST: Ransomware behavior detected - multiple honeypot files accessed!',
            process_name='cryptolocker_test.exe',
            honeypot_files=json.dumps(['honeypot_data.xlsx', 'honeypot_report.pdf']),
            killed=True
        )
        db.session.add(alert)
        db.session.commit()
        
        print(f"✅ Alert created (ID: {alert.id})")
        
        # Send email (simulating the background thread in app.py)
        print(f"\n📧 Sending email notification to company admin...")
        
        email_service = EmailService(app)
        success = email_service.send_alert_email(
            to_emails=[recipient],
            alert=alert,
            endpoint=endpoint,
            company=company
        )
        
        if success:
            print("✅ WORKFLOW TEST PASSED!")
            print("\n Summary:")
            print(f"   ✓ Company created: {company.name}")
            print(f"   ✓ User created: {recipient}")
            print(f"   ✓ Endpoint registered: {endpoint.hostname}")
            print(f"   ✓ Alert created: #{alert.id}")
            print(f"   ✓ Email sent to company admin")
            print("\n🎉 The complete workflow is working correctly!")
            return True
        else:
            print("❌ WORKFLOW TEST FAILED - Email not sent")
            return False


def main():
    """Main test menu"""
    print("="*60)
    print("SAFEMODE EMAIL SERVICE TEST SUITE")
    print("="*60)
    
    print("\nAvailable Tests:")
    print("  1. Test SMTP Connection")
    print("  2. Send Simple Test Email")
    print("  3. Send Ransomware Alert Email (Full Template)")
    print("  4. Test Complete Workflow (Alert → Email)")
    print("  5. Run All Tests")
    print("  0. Exit")
    
    while True:
        choice = input("\nSelect test (0-5): ").strip()
        
        if choice == '0':
            print("\n👋 Exiting...")
            break
        elif choice == '1':
            test_smtp_connection()
        elif choice == '2':
            test_send_simple_email()
        elif choice == '3':
            test_send_alert_email()
        elif choice == '4':
            test_email_integration_workflow()
        elif choice == '5':
            print("\n🧪 Running all tests...\n")
            if test_smtp_connection():
                test_send_simple_email()
                test_send_alert_email()
                test_email_integration_workflow()
        else:
            print("❌ Invalid choice. Please select 0-5.")
        
        input("\nPress Enter to continue...")


if __name__ == '__main__':
    main()
