"""
SafeMode Database Initialization Script
Creates all tables and seeds with default data for testing
"""
import sys
import os

# Add parent directory to path for imports
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from app import app, db
from models import User, Company, Alert, Endpoint, generate_api_key
from datetime import datetime, timedelta
import json


def init_database(drop_existing=False):
    """
    Initialize database with tables and seed data
    
    Args:
        drop_existing: If True, drops all existing tables first (WARNING: Deletes all data!)
    """
    
    with app.app_context():
        if drop_existing:
            print("⚠️  WARNING: Dropping all existing tables...")
            response = input("Are you sure? This will delete ALL data. Type 'yes' to confirm: ")
            if response.lower() != 'yes':
                print("❌ Aborted.")
                return
            db.drop_all()
            print("✅ All tables dropped.")
        
        # Create all tables from models
        print("📊 Creating tables from models...")
        db.create_all()
        print("✅ Tables created successfully.")
        
        # Check if database already has data
        existing_admin = User.query.filter_by(email='admin@safemode.com').first()
        if existing_admin:
            print("\n⚠️  Database already initialized with default data.")
            print("   Use --drop to reinitialize (WARNING: Deletes all data)")
            return
        
        print("\n🌱 Seeding database with default data...")
        
        # ========== CREATE DEFAULT COMPANIES ==========
        
        print("📊 Creating default companies...")
        
        # Company 1: ACME Corp
        acme = Company(
            name='ACME Corp',
            api_key=generate_api_key(),
            is_active=True,
            created_at=datetime.utcnow()
        )
        db.session.add(acme)
        db.session.flush()  # Get acme.id before commit
        
        # Company 2: TechStart Inc
        techstart = Company(
            name='TechStart Inc',
            api_key=generate_api_key(),
            is_active=True,
            created_at=datetime.utcnow()
        )
        db.session.add(techstart)
        db.session.flush()
        
        print(f"   ✅ ACME Corp (ID: {acme.id})")
        print(f"   ✅ TechStart Inc (ID: {techstart.id})")
        
        # ========== CREATE DEFAULT USERS ==========
        
        print("\n👤 Creating default users...")
        
        # Super Admin (Platform Owner) - No company_id
        super_admin = User(
            email='admin@safemode.com',
            role='super_admin',
            company_id=None,  # Platform-level user
            is_active=True,
            created_at=datetime.utcnow()
        )
        super_admin.set_password('admin123')
        db.session.add(super_admin)
        print("   ✅ Super Admin: admin@safemode.com / admin123")
        
        # ACME Corp Company Admin
        acme_admin = User(
            email='admin@acme.com',
            role='company_admin',
            company_id=acme.id,
            is_active=True,
            created_at=datetime.utcnow()
        )
        acme_admin.set_password('password123')
        db.session.add(acme_admin)
        print("   ✅ ACME Admin: admin@acme.com / password123")
        
        # ACME Corp Responder
        acme_responder = User(
            email='responder@acme.com',
            role='company_responder',
            company_id=acme.id,
            is_active=True,
            created_at=datetime.utcnow()
        )
        acme_responder.set_password('password123')
        db.session.add(acme_responder)
        print("   ✅ ACME Responder: responder@acme.com / password123")
        
        # ACME Corp Viewer
        acme_viewer = User(
            email='viewer@acme.com',
            role='company_viewer',
            company_id=acme.id,
            is_active=True,
            created_at=datetime.utcnow()
        )
        acme_viewer.set_password('password123')
        db.session.add(acme_viewer)
        print("   ✅ ACME Viewer: viewer@acme.com / password123")
        
        # TechStart Company Admin
        techstart_admin = User(
            email='admin@techstart.com',
            role='company_admin',
            company_id=techstart.id,
            is_active=True,
            created_at=datetime.utcnow()
        )
        techstart_admin.set_password('password123')
        db.session.add(techstart_admin)
        print("   ✅ TechStart Admin: admin@techstart.com / password123")
        
        # ========== CREATE TEST ENDPOINTS ==========
        
        print("\n💻 Creating test endpoints...")
        
        # ACME Endpoints
        acme_endpoint1 = Endpoint(
            company_id=acme.id,
            hostname='ACME-DESKTOP-01',
            status='active',
            last_seen=datetime.utcnow(),
            version='1.0.0',
            created_at=datetime.utcnow() - timedelta(days=30)
        )
        db.session.add(acme_endpoint1)
        
        acme_endpoint2 = Endpoint(
            company_id=acme.id,
            hostname='ACME-SERVER-DB',
            status='active',
            last_seen=datetime.utcnow() - timedelta(minutes=10),
            version='1.0.0',
            created_at=datetime.utcnow() - timedelta(days=25)
        )
        db.session.add(acme_endpoint2)
        
        print(f"   ✅ ACME-DESKTOP-01")
        print(f"   ✅ ACME-SERVER-DB")
        
        # TechStart Endpoints
        techstart_endpoint = Endpoint(
            company_id=techstart.id,
            hostname='TS-WEB-SERVER',
            status='active',
            last_seen=datetime.utcnow(),
            version='1.0.0',
            created_at=datetime.utcnow() - timedelta(days=15)
        )
        db.session.add(techstart_endpoint)
        print(f"   ✅ TS-WEB-SERVER")
        
        db.session.flush()  # Get endpoint IDs
        
        # ========== CREATE TEST ALERTS ==========
        
        print("\n🚨 Creating test alerts...")
        
        # ACME Alerts
        acme_alert1 = Alert(
            company_id=acme.id,
            endpoint_id=acme_endpoint1.id,
            timestamp=datetime.utcnow() - timedelta(hours=2),
            level='critical',
            message='Ransomware detected! Process attempting to encrypt files.',
            process_name='malware.exe',
            honeypot_files=json.dumps(['honeypot_document.docx', 'honeypot_data.xlsx']),
            killed=True,
            acknowledged=False
        )
        db.session.add(acme_alert1)
        
        acme_alert2 = Alert(
            company_id=acme.id,
            endpoint_id=acme_endpoint2.id,
            timestamp=datetime.utcnow() - timedelta(days=1),
            level='warning',
            message='Suspicious file access pattern detected',
            process_name='suspicious.exe',
            honeypot_files=json.dumps(['honeypot_config.ini']),
            killed=False,
            acknowledged=True,
            acknowledged_by=acme_admin.id,
            acknowledged_at=datetime.utcnow() - timedelta(hours=23)
        )
        db.session.add(acme_alert2)
        
        print(f"   ✅ ACME: 2 test alerts created")
        
        # TechStart Alert
        techstart_alert = Alert(
            company_id=techstart.id,
            endpoint_id=techstart_endpoint.id,
            timestamp=datetime.utcnow() - timedelta(hours=1),
            level='critical',
            message='Multiple honeypot files accessed - Ransomware detected!',
            process_name='cryptolocker.exe',
            honeypot_files=json.dumps(['honeypot_file1.pdf', 'honeypot_file2.txt', 'honeypot_image.jpg']),
            killed=True,
            acknowledged=False
        )
        db.session.add(techstart_alert)
        print(f"   ✅ TechStart: 1 test alert created")
        
        # Commit all changes
        db.session.commit()
        
        print("\n" + "="*60)
        print("✅ DATABASE INITIALIZED SUCCESSFULLY!")
        print("="*60)
        
        print("\n🔑 LOGIN CREDENTIALS:")
        print("\n   PLATFORM MANAGEMENT (Super Admin):")
        print(f"   • Email: admin@safemode.com")
        print(f"   • Password: admin123")
        print(f"   • Dashboard: http://localhost:5000/admin/platform")
        
        print("\n   ACME CORP (Company Dashboard):")
        print(f"   • Admin: admin@acme.com / password123")
        print(f"   • Responder: responder@acme.com / password123")
        print(f"   • Viewer: viewer@acme.com / password123")
        print(f"   • Dashboard: http://localhost:5000/dashboard")
        
        print("\n   TECHSTART INC (Company Dashboard):")
        print(f"   • Admin: admin@techstart.com / password123")
        print(f"   • Dashboard: http://localhost:5000/dashboard")
        
        print("\n🔐 API KEYS (For Agent Configuration):")
        print(f"   • ACME Corp: {acme.api_key}")
        print(f"   • TechStart Inc: {techstart.api_key}")
        
        print("\n📊 DATABASE STATISTICS:")
        print(f"   • Companies: 2")
        print(f"   • Users: 5 (1 super admin, 4 company users)")
        print(f"   • Endpoints: 3 (2 ACME, 1 TechStart)")
        print(f"   • Alerts: 3 (2 ACME, 1 TechStart)")
        
        print("\n📍 NEXT STEPS:")
        print("   1. Start Flask app: python app.py")
        print("   2. Open browser: http://localhost:5000")
        print("   3. Login as super admin or company admin")
        print("   4. Test multi-tenant isolation")
        
        print("\n🧪 TESTING MULTI-TENANT ISOLATION:")
        print("   • Login as admin@acme.com - should see 2 ACME alerts only")
        print("   • Login as admin@techstart.com - should see 1 TechStart alert only")
        print("   • Login as admin@safemode.com - should see company stats (NO alerts)")
        
        print("\n" + "="*60)


if __name__ == '__main__':
    import argparse
    
    parser = argparse.ArgumentParser(description='Initialize SafeMode database')
    parser.add_argument('--drop', action='store_true', 
                       help='Drop all existing tables before initialization (DELETES ALL DATA!)')
    
    args = parser.parse_args()
    
    init_database(drop_existing=args.drop)
