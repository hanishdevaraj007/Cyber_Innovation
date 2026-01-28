"""
SafeMode Database Models
Multi-tenant architecture with users, companies, alerts, and endpoints
"""
from datetime import datetime
import secrets
import hashlib
from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()


# ========== HELPER FUNCTIONS ==========

def generate_api_key():
    """Generate a secure random API key"""
    return secrets.token_urlsafe(32)


def hash_password(password):
    """Hash password using SHA-256 (simple for MVP, use bcrypt in production)"""
    return hashlib.sha256(password.encode()).hexdigest()


def verify_password(password, password_hash):
    """Verify password against hash"""
    return hash_password(password) == password_hash


# ========== PHASE 5: ROLE PERMISSIONS ==========

ROLES = {
    'super_admin': {
        'name': 'Super Admin',
        'permissions': ['*']  # All permissions
    },
    'company_admin': {
        'name': 'Company Admin',
        'permissions': ['manage_users', 'manage_endpoints', 'acknowledge_alerts', 'view_alerts', 'manage_company']
    },
    'company_responder': {
        'name': 'Company Responder',
        'permissions': ['acknowledge_alerts', 'view_alerts', 'add_notes']
    },
    'company_viewer': {
        'name': 'Company Viewer',
        'permissions': ['view_alerts']  # Read-only
    }
}


def has_permission(user, permission):
    """Check if user has specific permission"""
    if not user:
        return False
    
    role_perms = ROLES.get(user.role, {}).get('permissions', [])
    
    # Super admin has all permissions
    if '*' in role_perms:
        return True
    
    return permission in role_perms


# ========== DATABASE MODELS ==========

class User(db.Model):
    """User model for authentication and authorization"""
    __tablename__ = 'users'
    
    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(120), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(128), nullable=False)
    role = db.Column(db.String(20), nullable=False, default='company_admin')  # 'super_admin', 'company_admin'
    company_id = db.Column(db.Integer, db.ForeignKey('companies.id'), nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    last_login = db.Column(db.DateTime)
    is_active = db.Column(db.Boolean, default=True)
    
    # Relationships
    company = db.relationship('Company', backref='users', lazy=True)
    
    def __repr__(self):
        return f'<User {self.email}>'
    
    def set_password(self, password):
        """Set hashed password"""
        self.password_hash = hash_password(password)
    
    def check_password(self, password):
        """Verify password"""
        return verify_password(password, self.password_hash)
    
    def is_super_admin(self):
        """Check if user is super admin"""
        return self.role == 'super_admin'
    
    def to_dict(self):
        """Convert to dictionary for API responses"""
        return {
            'id': self.id,
            'email': self.email,
            'role': self.role,
            'company_id': self.company_id,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'is_active': self.is_active
        }


class Company(db.Model):
    """Company model for multi-tenant architecture"""
    __tablename__ = 'companies'
    
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    api_key = db.Column(db.String(64), unique=True, nullable=False, index=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    is_active = db.Column(db.Boolean, default=True)
    
    # Relationships
    alerts = db.relationship('Alert', backref='company', lazy=True, cascade='all, delete-orphan')
    endpoints = db.relationship('Endpoint', backref='company', lazy=True, cascade='all, delete-orphan')
    
    def __repr__(self):
        return f'<Company {self.name}>'
    
    @property
    def endpoints_count(self):
        """Count active endpoints"""
        return len([e for e in self.endpoints if e.is_active()])
    
    @property
    def alerts_count(self):
        """Count alerts"""
        return len(self.alerts)
    
    def to_dict(self):
        """Convert to dictionary for API responses"""
        return {
            'id': self.id,
            'name': self.name,
            'api_key': self.api_key,
            'endpoints_count': self.endpoints_count,
            'alerts_count': self.alerts_count,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'is_active': self.is_active
        }


class Alert(db.Model):
    """Alert model for ransomware detection events"""
    __tablename__ = 'alerts'
    
    id = db.Column(db.Integer, primary_key=True)
    timestamp = db.Column(db.DateTime, default=datetime.utcnow, index=True)
    level = db.Column(db.String(20), nullable=False, default='critical')  # 'critical', 'warning', 'info'
    message = db.Column(db.Text, nullable=False)
    process_name = db.Column(db.String(100))
    honeypot_files = db.Column(db.Text)  # JSON string of accessed files
    killed = db.Column(db.Boolean, default=False)
    company_id = db.Column(db.Integer, db.ForeignKey('companies.id'), nullable=False)
    endpoint_id = db.Column(db.Integer, db.ForeignKey('endpoints.id'), nullable=True)
    
    # Phase 3: Alert Acknowledgment
    acknowledged = db.Column(db.Boolean, default=False)
    acknowledged_at = db.Column(db.DateTime, nullable=True)
    acknowledged_by = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=True)
    
    # Phase 6: Alert Assignment (Collaboration)
    assigned_to = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=True)
    
    # Relationships
    acknowledger = db.relationship('User', foreign_keys=[acknowledged_by], backref='acknowledged_alerts', lazy=True)
    assignee = db.relationship('User', foreign_keys=[assigned_to], backref='assigned_alerts', lazy=True)

    
    def __repr__(self):
        return f'<Alert {self.id}: {self.level} - {self.process_name}>'
    
    def to_dict(self):
        """Convert to dictionary for API responses"""
        return {
            'id': self.id,
            'timestamp': self.timestamp.isoformat() if self.timestamp else None,
            'level': self.level,
            'message': self.message,
            'process_name': self.process_name,
            'honeypot_files': self.honeypot_files,
            'killed': self.killed,
            'company_id': self.company_id,
            'endpoint_id': self.endpoint_id,
            'acknowledged': self.acknowledged
        }


class Endpoint(db.Model):
    """Endpoint model for tracking agent installations"""
    __tablename__ = 'endpoints'
    
    id = db.Column(db.Integer, primary_key=True)
    company_id = db.Column(db.Integer, db.ForeignKey('companies.id'), nullable=False)
    hostname = db.Column(db.String(100), nullable=False)
    status = db.Column(db.String(20), default='active')  # 'active', 'offline', 'error'
    last_seen = db.Column(db.DateTime, default=datetime.utcnow)
    version = db.Column(db.String(20), default='1.0.0')
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    # Relationships
    alerts = db.relationship('Alert', backref='endpoint', lazy=True)
    
    def __repr__(self):
        return f'<Endpoint {self.hostname}>'
    
    def is_active(self, threshold_seconds=300):
        """Check if endpoint is active based on last_seen"""
        if not self.last_seen:
            return False
        return (datetime.utcnow() - self.last_seen).total_seconds() < threshold_seconds
    
    def update_heartbeat(self):
        """Update last_seen timestamp"""
        self.last_seen = datetime.utcnow()
        self.status = 'active'
    
    def to_dict(self):
        """Convert to dictionary for API responses"""
        return {
            'id': self.id,
            'hostname': self.hostname,
            'status': self.status,
            'last_seen': self.last_seen.isoformat() if self.last_seen else None,
            'version': self.version,
            'company_id': self.company_id,
            'is_active': self.is_active()
        }


class UserSession(db.Model):
    """User session tracking for multi-admin awareness (Phase 3)"""
    __tablename__ = 'user_sessions'
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    login_time = db.Column(db.DateTime, default=datetime.utcnow)
    last_activity = db.Column(db.DateTime, default=datetime.utcnow, index=True)
    current_page = db.Column(db.String(100), default='dashboard')
    ip_address = db.Column(db.String(50))
    
    # Relationship
    user = db.relationship('User', backref='sessions', lazy=True)
    
    def __repr__(self):
        return f'<UserSession {self.user_id}: {self.current_page}>'
    
    def is_active(self, threshold_seconds=120):
        """Check if session is active (last activity within threshold)"""
        if not self.last_activity:
            return False
        return (datetime.utcnow() - self.last_activity).total_seconds() < threshold_seconds
    
    def update_activity(self, page=None):
        """Update last activity timestamp and current page"""
        self.last_activity = datetime.utcnow()
        if page:
            self.current_page = page
    
    def to_dict(self):
        """Convert to dictionary for API responses"""
        return {
            'id': self.id,
            'user_id': self.user_id,
            'user_email': self.user.email if self.user else None,
            'current_page': self.current_page,
            'last_activity': self.last_activity.isoformat() if self.last_activity else None,
            'is_active': self.is_active()
        }


class AuditLog(db.Model):
    """Audit trail for compliance and security monitoring (Phase 4)"""
    __tablename__ = 'audit_logs'
    
    id = db.Column(db.Integer, primary_key=True)
    timestamp = db.Column(db.DateTime, default=datetime.utcnow, index=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=True)
    company_id = db.Column(db.Integer, db.ForeignKey('companies.id'), nullable=True)
    action = db.Column(db.String(50), nullable=False, index=True)  # 'login', 'alert_acknowledged', etc.
    resource_type = db.Column(db.String(50), nullable=True)  # 'alert', 'user', 'company', 'endpoint'
    resource_id = db.Column(db.Integer, nullable=True)
    details = db.Column(db.Text, nullable=True)  # JSON string for additional context
    ip_address = db.Column(db.String(50), nullable=True)
    
    # Relationships
    user = db.relationship('User', backref='audit_logs', lazy=True)
    company = db.relationship('Company', backref='audit_logs', lazy=True)
    
    def __repr__(self):
        return f'<AuditLog {self.action} by user {self.user_id}>'
    
    def to_dict(self):
        """Convert to dictionary for API responses"""
        return {
            'id': self.id,
            'timestamp': self.timestamp.isoformat() if self.timestamp else None,
            'user_email': self.user.email if self.user else 'System',
            'company_name': self.company.name if self.company else None,
            'action': self.action,
            'resource_type': self.resource_type,
            'resource_id': self.resource_id,
            'details': self.details,
            'ip_address': self.ip_address
        }


class AlertNote(db.Model):
    """Collaboration notes on alerts (Phase 6)"""
    __tablename__ = 'alert_notes'
    
    id = db.Column(db.Integer, primary_key=True)
    alert_id = db.Column(db.Integer, db.ForeignKey('alerts.id'), nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    timestamp = db.Column(db.DateTime, default=datetime.utcnow, index=True)
    note = db.Column(db.Text, nullable=False)
    
    # Relationships
    alert = db.relationship('Alert', backref='notes', lazy=True)
    user = db.relationship('User', backref='alert_notes', lazy=True)
    
    def __repr__(self):
        return f'<AlertNote {self.id} on alert {self.alert_id}>'
    
    def to_dict(self):
        """Convert to dictionary for API responses"""
        return {
            'id': self.id,
            'alert_id': self.alert_id,
            'user_email': self.user.email if self.user else 'Unknown',
            'timestamp': self.timestamp.isoformat() if self.timestamp else None,
            'note': self.note
        }




# ========== INITIALIZATION FUNCTION ==========

def init_db(app):
    """Initialize database with app context"""
    db.init_app(app)
    
    with app.app_context():
        # Create all tables
        db.create_all()
        
        # Create default super admin if doesn't exist
        admin = User.query.filter_by(email='admin@safemode.com').first()
        if not admin:
            admin = User(
                email='admin@safemode.com',
                role='super_admin'
            )
            admin.set_password('admin123')
            db.session.add(admin)
            
            # Create default company
            default_company = Company(
                name='ACME Corp',
                api_key=generate_api_key()
            )
            db.session.add(default_company)
            
            db.session.commit()
            
            print(f"✅ Database initialized!")
            print(f"   Default admin: admin@safemode.com / admin123")
            print(f"   Default company: ACME Corp")
            print(f"   API Key: {default_company.api_key}")
