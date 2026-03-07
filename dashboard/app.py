"""
SafeMode SaaS Dashboard
Flask application with authentication, real-time alerts, and multi-tenant support
"""
from flask import Flask, render_template, request, redirect, url_for, session, flash, jsonify, Response
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from datetime import datetime, timezone, timedelta
import json
import time
import os
from functools import wraps
from sqlalchemy import func

from config import get_config
from models import db, init_db, User, Company, Alert, Endpoint, generate_api_key
from email_service import EmailService, send_alert_email_async


# ========== APP INITIALIZATION ==========

app = Flask(__name__)
app.config.from_object(get_config())

# Initialize database
init_db(app)

# Initialize rate limiter
limiter = Limiter(
    app=app,
    key_func=get_remote_address,
    default_limits=["100 per minute"],
    storage_uri="memory://"
)

# Initialize email service
email_service = EmailService(app)


# ========== AUTHENTICATION DECORATORS ==========

def login_required(f):
    """Require user to be logged in"""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            flash('Please log in to access this page.', 'warning')
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated_function


def admin_required(f):
    """Require user to be super admin"""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            flash('Please log in to access this page.', 'warning')
            return redirect(url_for('login'))
        
        user = User.query.get(session['user_id'])
        if not user or not user.is_super_admin():
            flash('Access denied. Super admin privileges required.', 'danger')
            return redirect(url_for('dashboard'))
        
        return f(*args, **kwargs)
    return decorated_function


def permission_required(permission):
    """Require specific permission (Phase 5)"""
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            from models import has_permission
            
            if 'user_id' not in session:
                flash('Please log in to access this page.', 'warning')
                return redirect(url_for('login'))
            
            user = get_current_user()
            if not has_permission(user, permission):
                flash(f'Access denied. Required permission: {permission}', 'danger')
                return redirect(url_for('dashboard'))
            
            return f(*args, **kwargs)
        return decorated_function
    return decorator



def api_key_required(f):
    """Require valid API key for API endpoints"""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        api_key = request.headers.get('X-API-Key')
        
        if not api_key:
            app.logger.warning("API key missing from request")
            return jsonify({'error': 'API key required'}), 401
        
        app.logger.info(f"Received API key: [{api_key}] (len={len(api_key)})")
        company = Company.query.filter_by(api_key=api_key).first()
        if not company:
            # Debug: list all companies
            all_keys = [(c.id, c.name, c.api_key[:20]) for c in Company.query.all()]
            app.logger.warning(f"Invalid API key. Available companies: {all_keys}")
            return jsonify({'error': 'Invalid API key'}), 401
        
        app.logger.info(f"API key validated for company: {company.name}")
        # Add company to request context
        request.company = company
        return f(*args, **kwargs)
    return decorated_function


# ========== HELPER FUNCTIONS ==========

def get_current_user():
    """Get current logged-in user"""
    if 'user_id' in session:
        return User.query.get(session['user_id'])
    return None


# Context processor to make current_user available in all templates
@app.context_processor
def inject_current_user():
    """Inject current_user into all templates"""
    return dict(current_user=get_current_user())


def log_audit_action(action, resource_type=None, resource_id=None, details=None):
    """Log audit action for compliance (Phase 4)"""
    try:
        from models import AuditLog
        import json
        
        user = get_current_user()
        
        audit = AuditLog(
            user_id=user.id if user else None,
            company_id=user.company_id if user and user.company_id else None,
            action=action,
            resource_type=resource_type,
            resource_id=resource_id,
            details=json.dumps(details) if details else None,
            ip_address=request.remote_addr
        )
        
        db.session.add(audit)
        db.session.commit()
        
        app.logger.info(f"Audit: {action} by user {user.id if user else 'system'}")
        
    except Exception as e:
        app.logger.error(f"Audit logging failed: {e}")
        # Don't fail the request if audit logging fails



# ========== AUTHENTICATION ROUTES ==========

@app.route('/', methods=['GET', 'POST'])
@app.route('/login', methods=['GET', 'POST'])
def login():
    """Login page"""
    if 'user_id' in session:
        return redirect(url_for('dashboard'))
    
    if request.method == 'POST':
        email = request.form.get('email', '').strip()
        password = request.form.get('password', '')
        
        if not email or not password:
            flash('Email and password are required.', 'danger')
            return render_template('login.html')
        
        user = User.query.filter_by(email=email).first()
        
        if user and user.check_password(password):
            # Successful login
            session['user_id'] = user.id
            session['email'] = user.email
            session['role'] = user.role
            session['company_id'] = user.company_id
            
            user.last_login = datetime.now(timezone.utc)
            db.session.commit()
            
            # Audit log (Phase 4)
            log_audit_action('user_login')
            
            flash(f'Welcome back, {user.email}!', 'success')
            return redirect(url_for('dashboard'))
        else:
            flash('Invalid email or password.', 'danger')
    
    return render_template('login.html')


@app.route('/logout')
def logout():
    """Logout current user"""
    session.clear()
    flash('You have been logged out.', 'info')
    return redirect(url_for('login'))


# ========== DASHBOARD ROUTES ==========

@app.route('/admin/platform')
@admin_required
def platform_dashboard():
    """Platform management dashboard - For super admin ONLY (NO customer alerts)"""
    user = get_current_user()
    
    # Get all companies
    all_companies = Company.query.order_by(Company.name).all()
    
    # Calculate platform statistics
    total_companies = len(all_companies)
    total_endpoints = db.session.query(db.func.count(Endpoint.id)).scalar() or 0
    total_users = db.session.query(db.func.count(User.id)).scalar() or 0
    
    # Calculate Monthly Recurring Revenue (₹299 per endpoint)
    monthly_revenue = total_endpoints * 299
    
    # Build company statistics
    company_stats = []
    for company in all_companies:
        endpoint_count = Endpoint.query.filter_by(company_id=company.id).count()
        
        # Find primary admin for this company
        admin_user = User.query.filter_by(
            company_id=company.id,
            role='company_admin'
        ).first()
        
        company_stats.append({
            'id': company.id,
            'name': company.name,
            'admin_email': admin_user.email if admin_user else 'Not assigned',
            'endpoint_count': endpoint_count,
            'mrr': endpoint_count * 299,
            'created_at': company.created_at,
            'status': 'Active' if company.is_active else 'Inactive'
        })
    
    return render_template('platform_dashboard.html',
                         user=user,
                         companies=company_stats,
                         total_companies=total_companies,
                         total_endpoints=total_endpoints,
                         total_users=total_users,
                         monthly_revenue=monthly_revenue)


@app.route('/dashboard')
@login_required
def dashboard():
    """Company dashboard - Shows ONLY company's alerts (customer view)"""
    user = get_current_user()
    
    # CRITICAL FIX: Super admins use platform dashboard instead
    if user.is_super_admin():
        return redirect(url_for('platform_dashboard'))
    
    # Company users see ONLY their company's alerts (proper data isolation)
    alerts = Alert.query.filter_by(
        company_id=user.company_id
    ).order_by(Alert.timestamp.desc()).limit(app.config['MAX_ALERTS_DISPLAY']).all()
    
    companies = [user.company] if user.company else []
    
    # Get statistics (company-scoped only)
    total_alerts = Alert.query.filter_by(company_id=user.company_id).count()
    critical_alerts = Alert.query.filter_by(
        company_id=user.company_id,
        level='critical'
    ).count()
    
    # Get active endpoints (company-scoped only)
    endpoints = Endpoint.query.filter_by(company_id=user.company_id).all()
    active_endpoints = len([e for e in endpoints if e.is_active()])
    total_endpoints = len(endpoints)
    
    return render_template('dashboard.html',
                         user=user,
                         alerts=alerts,
                         total_alerts=total_alerts,
                         critical_alerts=critical_alerts,
                         active_endpoints=active_endpoints,
                         total_endpoints=total_endpoints,
                         companies=companies)


@app.route('/companies')
@admin_required
def companies():
    """Company management page (super admin only)"""
    user = get_current_user()
    all_companies = Company.query.order_by(Company.name).all()
    
    return render_template('companies.html',
                         user=user,
                         companies=all_companies)


@app.route('/companies/add', methods=['POST'])
@admin_required
def add_company():
    """Add new company"""
    name = request.form.get('name', '').strip()
    admin_email = request.form.get('admin_email', '').strip()
    
    if not name:
        flash('Company name is required.', 'danger')
        return redirect(request.referrer or url_for('companies'))
    
    # Check if company already exists
    existing = Company.query.filter_by(name=name).first()
    if existing:
        flash(f'Company "{name}" already exists.', 'warning')
        return redirect(request.referrer or url_for('companies'))
    
    # Create new company
    company = Company(
        name=name,
        api_key=generate_api_key()
    )
    
    db.session.add(company)
    db.session.flush() # Get company ID without committing yet
    
    # Optionally create admin user if email provided
    if admin_email:
        existing_user = User.query.filter_by(email=admin_email).first()
        if not existing_user:
            import secrets
            import string
            # Generate a secure random password
            default_password = ''.join(secrets.choice(string.ascii_letters + string.digits) for _ in range(16))
            new_admin = User(
                email=admin_email,
                role='company_admin',
                company_id=company.id
            )
            new_admin.set_password(default_password)
            db.session.add(new_admin)
            flash(f'Company created and admin user "{admin_email}" assigned. Password: {default_password} (save this immediately!)', 'success')
        else:
            flash(f'Company created, but user "{admin_email}" already exists and was not modified.', 'info')
    
    db.session.commit()
    
    if not admin_email:
        flash(f'Company "{name}" created successfully! API Key: {company.api_key}', 'success')
        
    return redirect(request.referrer or url_for('platform_dashboard'))


@app.route('/companies/<int:company_id>/delete', methods=['POST'])
@admin_required
def delete_company(company_id):
    """Delete company"""
    company = Company.query.get_or_404(company_id)
    
    # Don't delete if it's the only company
    if Company.query.count() <= 1:
        flash('Cannot delete the last company.', 'danger')
        return redirect(url_for('companies'))
    
    db.session.delete(company)
    db.session.commit()
    
    flash(f'Company "{company.name}" deleted successfully.', 'success')
    return redirect(url_for('companies'))


@app.route('/admin/companies/<int:company_id>')
@admin_required
def company_details(company_id):
    """View detailed company metrics and Integration info"""
    company = Company.query.get_or_404(company_id)
    endpoints = Endpoint.query.filter_by(company_id=company_id).all()
    user = get_current_user()
    
    return render_template('company_details.html',
                          user=user,
                          company=company,
                          endpoints=endpoints)


@app.route('/endpoints')
@login_required
def endpoints():
    """Endpoint status page"""
    user = get_current_user()
    
    # Get endpoints based on user role
    if user.is_super_admin():
        all_endpoints = Endpoint.query.order_by(Endpoint.last_seen.desc()).all()
    else:
        all_endpoints = Endpoint.query.filter_by(company_id=user.company_id).order_by(Endpoint.last_seen.desc()).all()
    
    return render_template('endpoints.html',
                         user=user,
                         endpoints=all_endpoints)


@app.route('/endpoints/<int:endpoint_id>/delete', methods=['POST'])
@login_required
def admin_delete_endpoint(endpoint_id):
    """Decommission an endpoint"""
    user = get_current_user()
    endpoint = Endpoint.query.get_or_404(endpoint_id)
    
    # Permission check: super admin OR user matches company
    if not user.is_super_admin() and endpoint.company_id != user.company_id:
        flash('Access denied. You do not have permission to delete this endpoint.', 'danger')
        return redirect(url_for('endpoints'))
    
    hostname = endpoint.hostname
    db.session.delete(endpoint)
    db.session.commit()
    
    # Log audit
    log_audit_action(
        'endpoint_deleted',
        resource_type='endpoint',
        resource_id=endpoint_id,
        details={'hostname': hostname}
    )
    
    flash(f'Endpoint "{hostname}" decommissioned successfully.', 'success')
    return redirect(url_for('endpoints'))


# ========== AUDIT TRAIL (PHASE 4) ==========

@app.route('/audit')
@login_required
def audit():
    """Audit trail page - compliance and security monitoring"""
    from models import AuditLog
    
    user = get_current_user()
    
    # Get filter parameters
    action_filter = request.args.get('action', '')
    user_filter = request.args.get('user_id', '')
    
    # Build query based on role
    if user.is_super_admin():
        # Super admin sees all logs
        query = AuditLog.query
    else:
        # Company admin sees only their company's logs
        query = AuditLog.query.filter_by(company_id=user.company_id)
    
    # Apply filters
    if action_filter:
        query = query.filter_by(action=action_filter)
    if user_filter:
        query = query.filter_by(user_id=int(user_filter))
    
    # Get logs (limit to last 100 for performance)
    logs = query.order_by(AuditLog.timestamp.desc()).limit(100).all()
    
    # Get unique actions for filter dropdown
    if user.is_super_admin():
        all_actions = db.session.query(AuditLog.action.distinct()).all()
    else:
        all_actions = db.session.query(AuditLog.action.distinct()).filter_by(company_id=user.company_id).all()
    
    actions = [a[0] for a in all_actions]
    
    # Get users for filter dropdown
    if user.is_super_admin():
        all_users = User.query.all()
    else:
        all_users = User.query.filter_by(company_id=user.company_id).all()
    
    return render_template('audit.html',
                         user=user,
                         logs=logs,
                         actions=actions,
                         users=all_users)



# ========== USER MANAGEMENT ROUTES (PHASE 3) ==========

@app.route('/admin/users')
@login_required
def admin_users():
    """User management page (super admin AND company admin)"""
    user = get_current_user()
    
    # Check permissions: super_admin OR company_admin
    if user.role not in ['super_admin', 'company_admin']:
        flash('Access denied. Admin privileges required.', 'danger')
        return redirect(url_for('dashboard'))
    
    # Filter users based on role
    if user.is_super_admin():
        # Super admin sees all users
        all_users = User.query.order_by(User.created_at.desc()).all()
        companies = Company.query.order_by(Company.name).all()
    else:
        # Company admin sees ONLY their company's users
        all_users = User.query.filter_by(
            company_id=user.company_id
        ).order_by(User.created_at.desc()).all()
        companies = [user.company] if user.company else []
    
    return render_template('admin_users.html',
                         user=user,
                         users=all_users,
                         companies=companies)


@app.route('/admin/users/add', methods=['POST'])
@login_required
def admin_add_user():
    """Create new user (super admin AND company admin)"""
    user = get_current_user()
    
    # Check permissions
    if user.role not in ['super_admin', 'company_admin']:
        flash('Access denied. Admin privileges required.', 'danger')
        return redirect(url_for('admin_users'))
    
    email = request.form.get('email', '').strip()
    password = request.form.get('password', '')
    role = request.form.get('role', 'company_admin')
    company_id = request.form.get('company_id')
    
    # Validation
    if not email or not password:
        flash('Email and password are required.', 'danger')
        return redirect(url_for('admin_users'))
    
    if User.query.filter_by(email=email).first():
        flash(f'User with email "{email}" already exists.', 'warning')
        return redirect(url_for('admin_users'))
    
    # Company admin restrictions
    if user.role == 'company_admin':
        # CRITICAL: Company admins can ONLY create users in their own company
        company_id = user.company_id
        
        # CRITICAL: Company admins CANNOT create super admins
        if role == 'super_admin':
            flash('Cannot create super admin users. Access denied.', 'danger')
            return redirect(url_for('admin_users'))
    else:
        # Super admin can assign any company
        if role != 'super_admin':
            if not company_id:
                flash('Company is required for company roles.', 'danger')
                return redirect(url_for('admin_users'))
            company_id = int(company_id)
        else:
            company_id = None
    
    # Create user
    new_user = User(
        email=email,
        role=role,
        company_id=company_id
    )
    new_user.set_password(password)
    
    db.session.add(new_user)
    db.session.commit()
    
    log_audit_action(
        'user_created',
        resource_type='user',
        resource_id=new_user.id,
        details={'email': email, 'role': role}
    )
    
    flash(f'User "{email}" created successfully!', 'success')
    return redirect(url_for('admin_users'))


@app.route('/admin/users/<int:user_id>/edit', methods=['POST'])
@admin_required
def admin_edit_user(user_id):
    """Edit existing user"""
    user = User.query.get_or_404(user_id)
    
    password = request.form.get('password', '').strip()
    role = request.form.get('role')
    company_id = request.form.get('company_id')
    is_active = request.form.get('is_active') == '1'
    
    # Update password if provided
    if password:
        user.set_password(password)
    
    # Update role
    if role:
        user.role = role
        
        # Update company_id based on role
        if role == 'super_admin':
            user.company_id = None
        elif company_id:
            user.company_id = int(company_id)
    
    # Update active status
    user.is_active = is_active
    
    db.session.commit()
    
    flash(f'User "{user.email}" updated successfully!', 'success')
    return redirect(url_for('admin_users'))


@app.route('/admin/users/<int:user_id>/delete', methods=['POST'])
@admin_required
def admin_delete_user(user_id):
    """Deactivate user (soft delete)"""
    user = User.query.get_or_404(user_id)
    
    # Prevent deleting yourself
    if user.id == session.get('user_id'):
        flash('Cannot deactivate your own account.', 'danger')
        return redirect(url_for('admin_users'))
    
    # Soft delete (deactivate)
    user.is_active = False
    db.session.commit()
    
    flash(f'User "{user.email}" deactivated successfully.', 'success')
    return redirect(url_for('admin_users'))


# ========== SYSTEM ROUTES ==========

@app.route('/favicon.ico')
def favicon():
    """Favicon route to prevent 404s"""
    return Response(status=204)

@app.errorhandler(404)
def not_found(e):
    """404 error handler"""
    return render_template('404.html'), 404

@app.errorhandler(500)
def server_error(e):
    """500 error handler"""
    return render_template('base.html'), 500  # Fallback to base or custom 500 if needed

# ========== MULTI-ADMIN AWARENESS ROUTES (PHASE 2) ==========

@app.route('/api/user/heartbeat', methods=['POST'])
@login_required
def api_user_heartbeat():
    """Update user session activity (called every 30s by dashboard.js)"""
    try:
        from models import UserSession
        
        user = get_current_user()
        data = request.get_json() or {}
        current_page = data.get('page', 'dashboard')
        ip_addr = request.remote_addr
        
        # Find or create session for this user
        user_session = UserSession.query.filter_by(user_id=user.id).first()
        
        if not user_session:
            user_session = UserSession(
                user_id=user.id,
                current_page=current_page,
                ip_address=ip_addr
            )
            db.session.add(user_session)
        else:
            user_session.update_activity(current_page)
        
        db.session.commit()
        
        return jsonify({'status': 'ok'}), 200
        
    except Exception as e:
        app.logger.error(f"Heartbeat error: {e}")
        return jsonify({'error': str(e)}), 500


@app.route('/api/online_users')
@login_required
def api_online_users():
    """Get list of online teammates (same company, active in last 2 min)"""
    try:
        from models import UserSession
        from datetime import timedelta
        
        user = get_current_user()
        
        # Only show company teammates, not super admins across all companies
        if user.is_super_admin():
            # Super admin sees other super admins
            online_sessions = UserSession.query.join(User).filter(
                User.role == 'super_admin',
                UserSession.last_activity >= datetime.utcnow() - timedelta(seconds=120)
            ).all()
        else:
            # Company users see their company teammates
            online_sessions = UserSession.query.join(User).filter(
                User.company_id == user.company_id,
                UserSession.last_activity >= datetime.utcnow() - timedelta(seconds=120)
            ).all()
        
        # Convert to dict
        online_users = [{
            'email': s.user.email,
            'page': s.current_page,
            'last_activity': s.last_activity.isoformat()
        } for s in online_sessions if s.is_active()]
        
        return jsonify({'online_users': online_users}), 200
        
    except Exception as e:
        app.logger.error(f"Online users error: {e}")
        return jsonify({'error': str(e)}), 500


# ========== ALERT ACKNOWLEDGMENT (PHASE 3) ==========

@app.route('/api/alerts/<int:alert_id>/acknowledge', methods=['POST'])
@login_required
def acknowledge_alert(alert_id):
    """Acknowledge an alert (Phase 3 - Multi-admin collaboration)"""
    try:
        alert = Alert.query.get_or_404(alert_id)
        user = get_current_user()
        
        # Verify user has access to this alert
        if not user.is_super_admin() and alert.company_id != user.company_id:
            return jsonify({'error': 'Access denied'}), 403
        
        # Already acknowledged?
        if alert.acknowledged:
            acknowledger = User.query.get(alert.acknowledged_by)
            return jsonify({
                'success': False,
                'message': f'Already acknowledged by {acknowledger.email if acknowledger else "unknown"}'
            }), 400
        
        # Acknowledge the alert
        alert.acknowledged = True
        alert.acknowledged_at = datetime.utcnow()
        alert.acknowledged_by = user.id
        db.session.commit()
        
        # Audit log (Phase 4)
        log_audit_action(
            'alert_acknowledged',
            resource_type='alert',
            resource_id=alert_id,
            details={'process_name': alert.process_name, 'level': alert.level}
        )
        
        return jsonify({
            'success': True,
            'alert_id': alert_id,
            'acknowledged_by': user.email,
            'acknowledged_at': alert.acknowledged_at.isoformat()
        }), 200
        
    except Exception as e:
        db.session.rollback()
        app.logger.error(f"Acknowledge error: {e}")
        return jsonify({'error': str(e)}), 500





# ========== API ENDPOINTS ==========

@app.route('/api/alert', methods=['POST'])
@limiter.limit("10 per minute")
@api_key_required
def api_alert():
    """Receive alert from agent"""
    try:
        data = request.get_json()
        
        if not data:
            return jsonify({'error': 'Invalid JSON'}), 400
        
        # Validate required fields
        required_fields = ['message', 'level']
        for field in required_fields:
            if field not in data:
                return jsonify({'error': f'Missing required field: {field}'}), 400
        
        # Create alert
        alert = Alert(
            timestamp=datetime.utcnow(),
            level=data.get('level', 'critical'),
            message=data.get('message'),
            process_name=data.get('process_name'),
            honeypot_files=json.dumps(data.get('honeypot_files', [])),
            killed=data.get('killed', False),
            company_id=request.company.id
        )
        
        # Find or create endpoint
        hostname = data.get('hostname', 'Unknown')
        endpoint = Endpoint.query.filter_by(
            company_id=request.company.id,
            hostname=hostname
        ).first()
        
        if not endpoint:
            endpoint = Endpoint(
                company_id=request.company.id,
                hostname=hostname,
                version=data.get('version', '1.0.0')
            )
            db.session.add(endpoint)
            db.session.flush()
        else:
            endpoint.update_heartbeat()
        
        alert.endpoint_id = endpoint.id
        
        db.session.add(alert)
        db.session.commit()
        
        # Send email notification to company admins/responders (asynchronously)
        try:
            from threading import Thread
            
            # Get company admins and responders
            recipients = User.query.filter(
                User.company_id == request.company.id,
                User.role.in_(['company_admin', 'company_responder']),
                User.is_active == True
            ).all()
            
            recipient_emails = [u.email for u in recipients]
            
            if recipient_emails:
                # Send email in background thread (don't block API response)
                email_thread = Thread(
                    target=send_alert_email_async,
                    args=(email_service, recipient_emails, alert, endpoint, request.company)
                )
                email_thread.daemon = True
                email_thread.start()
                
                app.logger.info(f"Email notification queued for {len(recipient_emails)} recipients")
        except Exception as e:
            # Don't fail the API request if email fails
            app.logger.error(f"Error queueing email notification: {e}")
        
        return jsonify({
            'status': 'success',
            'alert_id': alert.id,
            'message': 'Alert received'
        }), 200
        
    except Exception as e:
        db.session.rollback()
        app.logger.error(f"Error processing alert: {e}")
        return jsonify({'error': 'Internal server error'}), 500


@app.route('/api/heartbeat', methods=['POST'])
@limiter.limit("60 per minute")
@api_key_required
def api_heartbeat():
    """Receive heartbeat from agent"""
    try:
        data = request.get_json()
        
        hostname = data.get('hostname', 'Unknown')
        version = data.get('version', '1.0.0')
        
        # Find or create endpoint
        endpoint = Endpoint.query.filter_by(
            company_id=request.company.id,
            hostname=hostname
        ).first()
        
        if not endpoint:
            endpoint = Endpoint(
                company_id=request.company.id,
                hostname=hostname,
                version=version
            )
            db.session.add(endpoint)
        else:
            endpoint.update_heartbeat()
            endpoint.version = version
        
        db.session.commit()
        
        return jsonify({
            'status': 'success',
            'message': 'Heartbeat received'
        }), 200
        
    except Exception as e:
        db.session.rollback()
        app.logger.error(f"Error processing heartbeat: {e}")
        return jsonify({'error': 'Internal server error'}), 500


@app.route('/api/sse/stream')
@login_required
def api_sse_stream():
    """Server-Sent Events stream for real-time alerts"""
    # Get user info before entering generator
    user = get_current_user()
    user_id = user.id
    is_super_admin = user.is_super_admin()
    company_id = user.company_id if not is_super_admin else None
    
    def generate():
        """Generate SSE events"""
        try:
            # Initialize with latest alert ID to avoid re-broadcasting existing alerts
            with app.app_context():
                if is_super_admin:
                    latest = db.session.query(db.func.max(Alert.id)).scalar()
                else:
                    latest = db.session.query(db.func.max(Alert.id)).filter(Alert.company_id == company_id).scalar()
                last_alert_id = latest if latest else 0
            
            # Send initial connection message
            yield f"event: connected\ndata: {{\"status\": \"connected\"}}\n\n"
            
            while True:
                # Use app context for database access
                with app.app_context():
                    # Get new alerts since last check
                    if is_super_admin:
                        new_alerts = Alert.query.filter(Alert.id > last_alert_id).order_by(Alert.timestamp.desc()).limit(10).all()
                    else:
                        new_alerts = Alert.query.filter(
                            Alert.company_id == company_id,
                            Alert.id > last_alert_id
                        ).order_by(Alert.timestamp.desc()).limit(10).all()
                    
                    if new_alerts:
                        for alert in new_alerts:
                            endpoint_hostname = alert.endpoint.hostname if alert.endpoint else 'Unknown'
                            data = {
                                'id': alert.id,
                                'timestamp': alert.timestamp.isoformat(),
                                'level': alert.level,
                                'message': alert.message,
                                'process_name': alert.process_name or 'N/A',
                                'endpoint': endpoint_hostname
                            }
                            # SSE format with event type
                            yield f"event: alert\ndata: {json.dumps(data)}\n\n"
                            last_alert_id = max(last_alert_id, alert.id)
                
                time.sleep(5)  # Check every 5 seconds
        except GeneratorExit:
            # Client disconnected
            pass
        except Exception as e:
            # Log error and send error event
            app.logger.error(f"SSE stream error: {str(e)}")
            yield f"event: error\ndata: {{\"error\": \"Stream error\"}}\n\n"
    
    response = Response(generate(), mimetype='text/event-stream')
    response.headers['Cache-Control'] = 'no-cache'
    response.headers['X-Accel-Buffering'] = 'no'
    return response


@app.route('/api/stats')
@login_required
def api_stats():
    """Get dashboard statistics"""
    user = get_current_user()
    
    if user.is_super_admin():
        total_alerts = Alert.query.count()
        critical_alerts = Alert.query.filter_by(level='critical').count()
        unacknowledged = Alert.query.filter_by(acknowledged=False).count()
        total_companies = Company.query.count()
        total_endpoints = Endpoint.query.count()
        active_endpoints = len([e for e in Endpoint.query.all() if e.is_active()])
    else:
        total_alerts = Alert.query.filter_by(company_id=user.company_id).count()
        critical_alerts = Alert.query.filter_by(company_id=user.company_id, level='critical').count()
        unacknowledged = Alert.query.filter_by(company_id=user.company_id, acknowledged=False).count()
        total_companies = 1
        endpoints = Endpoint.query.filter_by(company_id=user.company_id).all()
        total_endpoints = len(endpoints)
        active_endpoints = len([e for e in endpoints if e.is_active()])
    
    return jsonify({
        'total_alerts': total_alerts,
        'critical_alerts': critical_alerts,
        'unacknowledged': unacknowledged,
        'total_companies': total_companies,
        'total_endpoints': total_endpoints,
        'active_endpoints': active_endpoints
    })


# ========== ERROR HANDLERS ==========

@app.errorhandler(404)
def not_found(error):
    """Handle 404 errors"""
    return render_template('404.html'), 404


@app.errorhandler(500)
def server_error(error):
    """Handle 500 errors"""
    db.session.rollback()
    return render_template('500.html'), 500


# ========== TEMPLATE FILTERS ==========

@app.template_filter('timeago')
def timeago_filter(dt):
    """Convert datetime to human-readable time ago"""
    if not dt:
        return 'Never'
    
    now = datetime.utcnow()
    diff = now - dt
    
    if diff.seconds < 60:
        return 'Just now'
    elif diff.seconds < 3600:
        minutes = diff.seconds // 60
        return f'{minutes} minute{"s" if minutes != 1 else ""} ago'
    elif diff.seconds < 86400:
        hours = diff.seconds // 3600
        return f'{hours} hour{"s" if hours != 1 else ""} ago'
    else:
        days = diff.days
        return f'{days} day{"s" if days != 1 else ""} ago'


# ========== MAIN ==========

if __name__ == '__main__':
    app.run(
        host='0.0.0.0',
        port=5000,
        debug=True
    )
