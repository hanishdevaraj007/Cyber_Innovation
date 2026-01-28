"""
SafeMode Email Service
Handles sending email alerts for ransomware detections
"""
import smtplib
import logging
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from datetime import datetime
from typing import List
from pathlib import Path

logger = logging.getLogger(__name__)


class EmailService:
    """Email service for sending ransomware alerts"""
    
    def __init__(self, app):
        """Initialize email service with Flask app config"""
        self.app = app
        self.enabled = app.config.get('EMAIL_ENABLED', True)
        self.smtp_server = app.config.get('SMTP_SERVER')
        self.smtp_port = app.config.get('SMTP_PORT')
        self.smtp_username = app.config.get('SMTP_USERNAME')
        self.smtp_password = app.config.get('SMTP_PASSWORD')
        self.from_email = app.config.get('EMAIL_FROM')
        self.from_name = app.config.get('EMAIL_FROM_NAME')
        
        # Validate configuration
        if self.enabled and not all([self.smtp_server, self.smtp_username, self.smtp_password]):
            logger.warning("Email service is enabled but SMTP credentials are not configured")
            self.enabled = False
    
    def send_alert_email(self, to_emails: List[str], alert, endpoint, company) -> bool:
        """
        Send ransomware detection alert email
        
        Args:
            to_emails: List of recipient email addresses
            alert: Alert object from database
            endpoint: Endpoint object where ransomware was detected
            company: Company object that owns the endpoint
            
        Returns:
            bool: True if email sent successfully, False otherwise
        """
        if not self.enabled:
            logger.info("Email service is disabled, skipping email notification")
            return False
        
        if not to_emails:
            logger.warning("No recipient emails provided")
            return False
        
        try:
            # Create multipart message
            msg = MIMEMultipart('alternative')
            msg['Subject'] = f"🚨 CRITICAL: Ransomware Detected on {endpoint.hostname}"
            msg['From'] = self.from_email
            msg['To'] = ', '.join(to_emails)
            
            # Generate email body
            html_body = self._generate_html_body(alert, endpoint, company)
            text_body = self._generate_text_body(alert, endpoint, company)
            
            # Attach both plain text and HTML versions
            part1 = MIMEText(text_body, 'plain')
            part2 = MIMEText(html_body, 'html')
            msg.attach(part1)
            msg.attach(part2)
            
            # Send email
            with smtplib.SMTP(self.smtp_server, self.smtp_port) as server:
                server.starttls()  # Enable TLS encryption
                server.login(self.smtp_username, self.smtp_password)
                server.sendmail(self.from_email, to_emails, msg.as_string())
            
            logger.info(f"Alert email sent successfully to {len(to_emails)} recipients for alert #{alert.id}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to send alert email: {e}")
            return False
    
    def _generate_text_body(self, alert, endpoint, company):
        """Generate plain text email body"""
        timestamp_str = alert.timestamp.strftime('%Y-%m-%d %H:%M:%S UTC') if alert.timestamp else 'Unknown'
        
        text = f"""
RANSOMWARE DETECTED - IMMEDIATE ATTENTION REQUIRED

{company.name} Security Alert

Time: {timestamp_str}
Severity: {alert.level.upper()}
Endpoint: {endpoint.hostname}
Process: {alert.process_name or 'Unknown'}
Status: {'PROCESS TERMINATED ✓' if alert.killed else 'DETECTION ONLY'}

MESSAGE:
{alert.message}

NEXT STEPS:
1. Review the affected endpoint immediately
2. Check for additional suspicious activity
3. Verify data backup integrity
4. Acknowledge this alert in your dashboard

View full details in your SafeMode dashboard.

--
SafeMode Ransomware Protection
This is an automated security alert. Do not reply to this email.
"""
        return text.strip()
    
    def _generate_html_body(self, alert, endpoint, company):
        """Generate HTML email body"""
        timestamp_str = alert.timestamp.strftime('%Y-%m-%d %H:%M:%S UTC') if alert.timestamp else 'Unknown'
        
        # Determine severity color
        if alert.level == 'critical':
            severity_color = '#dc2626'
            severity_icon = '🔴'
        elif alert.level == 'warning':
            severity_color = '#f59e0b'
            severity_icon = '🟡'
        else:
            severity_color = '#3b82f6'
            severity_icon = '🔵'
        
        html = f"""
<!DOCTYPE html>
<html>
<head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Ransomware Alert</title>
</head>
<body style="margin: 0; padding: 0; font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, 'Helvetica Neue', Arial, sans-serif; background-color: #f3f4f6;">
    <table width="100%" cellpadding="0" cellspacing="0" style="background-color: #f3f4f6; padding: 20px;">
        <tr>
            <td align="center">
                <table width="600" cellpadding="0" cellspacing="0" style="background-color: white; border-radius: 10px; overflow: hidden; box-shadow: 0 4px 6px rgba(0,0,0,0.1);">
                    <!-- Header -->
                    <tr>
                        <td style="background: linear-gradient(135deg, {severity_color} 0%, #7f1d1d 100%); padding: 30px; text-align: center;">
                            <h1 style="margin: 0; color: white; font-size: 24px; font-weight: 600;">
                                🚨 RANSOMWARE DETECTED
                            </h1>
                            <p style="margin: 10px 0 0 0; color: rgba(255,255,255,0.9); font-size: 14px;">
                                Immediate attention required
                            </p>
                        </td>
                    </tr>
                    
                    <!-- Company Name -->
                    <tr>
                        <td style="padding: 20px; background-color: #fef2f2; border-bottom: 2px solid #fee2e2;">
                            <p style="margin: 0; font-size: 16px; color: #7f1d1d; font-weight: 600; text-align: center;">
                                {company.name} Security Alert
                            </p>
                        </td>
                    </tr>
                    
                    <!-- Alert Details -->
                    <tr>
                        <td style="padding: 30px;">
                            <table width="100%" cellpadding="0" cellspacing="0">
                                <tr>
                                    <td style="padding: 10px 0;">
                                        <strong style="color: #374151;">Timestamp:</strong>
                                        <span style="color: #6b7280; float: right;">{timestamp_str}</span>
                                    </td>
                                </tr>
                                <tr>
                                    <td style="padding: 10px 0; border-top: 1px solid #e5e7eb;">
                                        <strong style="color: #374151;">Severity:</strong>
                                        <span style="float: right;">
                                            <span style="background-color: {severity_color}; color: white; padding: 4px 12px; border-radius: 12px; font-size: 12px; font-weight: 600;">
                                                {severity_icon} {alert.level.upper()}
                                            </span>
                                        </span>
                                    </td>
                                </tr>
                                <tr>
                                    <td style="padding: 10px 0; border-top: 1px solid #e5e7eb;">
                                        <strong style="color: #374151;">Endpoint:</strong>
                                        <span style="color: #6b7280; float: right; font-family: monospace;">{endpoint.hostname}</span>
                                    </td>
                                </tr>
                                <tr>
                                    <td style="padding: 10px 0; border-top: 1px solid #e5e7eb;">
                                        <strong style="color: #374151;">Process:</strong>
                                        <span style="color: #6b7280; float: right; font-family: monospace;">{alert.process_name or 'Unknown'}</span>
                                    </td>
                                </tr>
                                <tr>
                                    <td style="padding: 10px 0; border-top: 1px solid #e5e7eb;">
                                        <strong style="color: #374151;">Status:</strong>
                                        <span style="float: right;">
                                            {'<span style="background-color: #10b981; color: white; padding: 4px 12px; border-radius: 12px; font-size: 12px; font-weight: 600;">✅ PROCESS TERMINATED</span>' if alert.killed else '<span style="background-color: #f59e0b; color: white; padding: 4px 12px; border-radius: 12px; font-size: 12px; font-weight: 600;">⚠️ DETECTION ONLY</span>'}
                                        </span>
                                    </td>
                                </tr>
                            </table>
                            
                            <!-- Message Box -->
                            <div style="margin-top: 20px; padding: 15px; background-color: #f9fafb; border-left: 4px solid {severity_color}; border-radius: 4px;">
                                <p style="margin: 0; color: #374151; font-size: 14px; line-height: 1.6;">
                                    <strong>Alert Message:</strong><br>
                                    {alert.message}
                                </p>
                            </div>
                            
                            <!-- Next Steps -->
                            <div style="margin-top: 25px;">
                                <h3 style="margin: 0 0 15px 0; color: #111827; font-size: 16px;">Next Steps:</h3>
                                <ol style="margin: 0; padding-left: 20px; color: #4b5563; font-size: 14px; line-height: 1.8;">
                                    <li>Review the affected endpoint immediately</li>
                                    <li>Check for additional suspicious activity</li>
                                    <li>Verify data backup integrity</li>
                                    <li>Acknowledge this alert in your dashboard</li>
                                </ol>
                            </div>
                            
                            <!-- CTA Button -->
                            <div style="text-align: center; margin-top: 30px;">
                                <a href="http://localhost:5000/dashboard" style="display: inline-block; background-color: #2563eb; color: white; padding: 12px 30px; border-radius: 6px; text-decoration: none; font-weight: 600; font-size: 14px;">
                                    View in Dashboard →
                                </a>
                            </div>
                        </td>
                    </tr>
                    
                    <!-- Footer -->
                    <tr>
                        <td style="padding: 20px; background-color: #f9fafb; border-top: 1px solid #e5e7eb; text-align: center;">
                            <p style="margin: 0; color: #6b7280; font-size: 12px;">
                                <strong>SafeMode Ransomware Protection</strong><br>
                                This is an automated security alert. Do not reply to this email.
                            </p>
                        </td>
                    </tr>
                </table>
            </td>
        </tr>
    </table>
</body>
</html>
"""
        return html
    
    def send_test_email(self, to_email: str) -> bool:
        """Send a test email to verify configuration"""
        try:
            msg = MIMEMultipart()
            msg['Subject'] = "SafeMode Test Email"
            msg['From'] = self.from_email
            msg['To'] = to_email
            
            body = """
This is a test email from SafeMode Ransomware Protection.

If you received this email, your email configuration is working correctly!

--
SafeMode Security Team
"""
            msg.attach(MIMEText(body, 'plain'))
            
            with smtplib.SMTP(self.smtp_server, self.smtp_port) as server:
                server.starttls()
                server.login(self.smtp_username, self.smtp_password)
                server.sendmail(self.from_email, [to_email], msg.as_string())
            
            logger.info(f"Test email sent successfully to {to_email}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to send test email: {e}")
            return False
    
    def send_daily_digest(self, company_id: int) -> bool:
        """
        Send daily digest email with alert summary
        
        Args:
            company_id: Company ID to generate digest for
            
        Returns:
            bool: True if email sent successfully, False otherwise
        """
        if not self.enabled:
            logger.info("Email service is disabled, skipping daily digest")
            return False
        
        try:
            from models import Company, User, Alert, Endpoint
            from datetime import datetime, timedelta
            from sqlalchemy import func
            
            # Get company
            company = Company.query.get(company_id)
            if not company:
                logger.error(f"Company {company_id} not found")
                return False
            
            # Get company admins
            admins = User.query.filter(
                User.company_id == company_id,
                User.role == 'company_admin',
                User.is_active == True
            ).all()
            
            if not admins:
                logger.warning(f"No admins found for company {company_id}")
                return False
            
            # Get stats for last 24 hours
            yesterday = datetime.utcnow() - timedelta(days=1)
            
            total_alerts = Alert.query.filter(
                Alert.company_id == company_id,
                Alert.timestamp >= yesterday
            ).count()
            
            critical_alerts = Alert.query.filter(
                Alert.company_id == company_id,
                Alert.timestamp >= yesterday,
                Alert.level == 'critical'
            ).count()
            
            unacknowledged_alerts = Alert.query.filter(
                Alert.company_id == company_id,
                Alert.acknowledged == False
            ).count()
            
            active_endpoints = Endpoint.query.filter(
                Endpoint.company_id == company_id
            ).filter(
                Endpoint.last_seen >= datetime.utcnow() - timedelta(minutes=5)
            ).count()
            
            total_endpoints = Endpoint.query.filter_by(company_id=company_id).count()
            
            # Get recent alerts (last 5)
            recent_alerts = Alert.query.filter(
                Alert.company_id == company_id,
                Alert.timestamp >= yesterday
            ).order_by(Alert.timestamp.desc()).limit(5).all()
            
            # Prepare email content
            recipient_emails = [admin.email for admin in admins]
            
            # Create message
            msg = MIMEMultipart('alternative')
            msg['Subject'] = f"SafeMode Daily Security Digest - {company.name}"
            msg['From'] = self.from_email
            msg['To'] = ', '.join(recipient_emails)
            
            # Generate HTML body
            html_body = self._generate_digest_html(
                company, total_alerts, critical_alerts, 
                unacknowledged_alerts, active_endpoints, 
                total_endpoints, recent_alerts
            )
            
            # Generate text body
            text_body = self._generate_digest_text(
                company, total_alerts, critical_alerts,
                unacknowledged_alerts, active_endpoints,
                total_endpoints, recent_alerts
            )
            
            # Attach both versions
            msg.attach(MIMEText(text_body, 'plain'))
            msg.attach(MIMEText(html_body, 'html'))
            
            # Send email
            with smtplib.SMTP(self.smtp_server, self.smtp_port) as server:
                server.starttls()
                server.login(self.smtp_username, self.smtp_password)
                server.sendmail(self.from_email, recipient_emails, msg.as_string())
            
            logger.info(f"Daily digest sent to {len(recipient_emails)} admins for company {company_id}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to send daily digest: {e}")
            return False
    
    def _generate_digest_text(self, company, total_alerts, critical_alerts, 
                             unacknowledged_alerts, active_endpoints, 
                             total_endpoints, recent_alerts):
        """Generate plain text daily digest"""
        text = f"""
SafeMode Daily Security Digest
{company.name}

24-HOUR SUMMARY
---------------
Total Alerts: {total_alerts}
Critical Alerts: {critical_alerts}
Unacknowledged Alerts: {unacknowledged_alerts}
Active Endpoints: {active_endpoints}/{total_endpoints}

RECENT ALERTS
-------------
"""
        
        if recent_alerts:
            for alert in recent_alerts:
                timestamp = alert.timestamp.strftime('%Y-%m-%d %H:%M')
                text += f"\n[{alert.level.upper()}] {timestamp} - {alert.message[:100]}"
        else:
            text += "\nNo alerts in the last 24 hours."
        
        text += """

--
SafeMode Ransomware Protection
Daily Security Digest
"""
        return text.strip()
    
    def _generate_digest_html(self, company, total_alerts, critical_alerts,
                             unacknowledged_alerts, active_endpoints,
                             total_endpoints, recent_alerts):
        """Generate HTML daily digest"""
        
        # Generate recent alerts HTML
        alerts_html = ""
        if recent_alerts:
            for alert in recent_alerts:
                timestamp = alert.timestamp.strftime('%Y-%m-%d %H:%M')
                level_color = '#dc2626' if alert.level == 'critical' else '#f59e0b'
                
                alerts_html += f"""
                <tr>
                    <td style="padding: 12px; border-bottom: 1px solid #e5e7eb;">
                        <span style="background-color: {level_color}; color: white; padding: 3px 8px; border-radius: 4px; font-size: 11px; font-weight: 600;">
                            {alert.level.upper()}
                        </span>
                    </td>
                    <td style="padding: 12px; border-bottom: 1px solid #e5e7eb; color: #6b7280; font-size: 13px;">
                        {timestamp}
                    </td>
                    <td style="padding: 12px; border-bottom: 1px solid #e5e7eb; color: #374151; font-size: 13px;">
                        {alert.message[:80]}...
                    </td>
                </tr>
                """
        else:
            alerts_html = """
            <tr>
                <td colspan="3" style="padding: 20px; text-align: center; color: #10b981; font-size: 14px;">
                    ✅ No alerts in the last 24 hours - All systems secure!
                </td>
            </tr>
            """
        
        html = f"""
<!DOCTYPE html>
<html>
<head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Daily Security Digest</title>
</head>
<body style="margin: 0; padding: 0; font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif; background-color: #f3f4f6;">
    <table width="100%" cellpadding="0" cellspacing="0" style="background-color: #f3f4f6; padding: 20px;">
        <tr>
            <td align="center">
                <table width="600" cellpadding="0" cellspacing="0" style="background-color: white; border-radius: 10px; overflow: hidden; box-shadow: 0 4px 6px rgba(0,0,0,0.1);">
                    <!-- Header -->
                    <tr>
                        <td style="background: linear-gradient(135deg, #2563eb 0%, #1e40af 100%); padding: 30px; text-align: center;">
                            <h1 style="margin: 0; color: white; font-size: 24px; font-weight: 600;">
                                📊 Daily Security Digest
                            </h1>
                            <p style="margin: 10px 0 0 0; color: rgba(255,255,255,0.9); font-size: 14px;">
                                {company.name}
                            </p>
                        </td>
                    </tr>
                    
                    <!-- Stats Grid -->
                    <tr>
                        <td style="padding: 30px;">
                            <h2 style="margin: 0 0 20px 0; color: #111827; font-size: 18px;">24-Hour Summary</h2>
                            
                            <table width="100%" cellpadding="0" cellspacing="10">
                                <tr>
                                    <td width="50%" style="background-color: #eff6ff; padding: 20px; border-radius: 8px; text-align: center;">
                                        <div style="font-size: 32px; font-weight: 700; color: #2563eb;">{total_alerts}</div>
                                        <div style="font-size: 13px; color: #6b7280; margin-top: 5px;">Total Alerts</div>
                                    </td>
                                    <td width="50%" style="background-color: #fef2f2; padding: 20px; border-radius: 8px; text-align: center;">
                                        <div style="font-size: 32px; font-weight: 700; color: #dc2626;">{critical_alerts}</div>
                                        <div style="font-size: 13px; color: #6b7280; margin-top: 5px;">Critical Alerts</div>
                                    </td>
                                </tr>
                                <tr>
                                    <td width="50%" style="background-color: #fef3c7; padding: 20px; border-radius: 8px; text-align: center;">
                                        <div style="font-size: 32px; font-weight: 700; color: #f59e0b;">{unacknowledged_alerts}</div>
                                        <div style="font-size: 13px; color: #6b7280; margin-top: 5px;">Unacknowledged</div>
                                    </td>
                                    <td width="50%" style="background-color: #ecfdf5; padding: 20px; border-radius: 8px; text-align: center;">
                                        <div style="font-size: 32px; font-weight: 700; color: #10b981;">{active_endpoints}/{total_endpoints}</div>
                                        <div style="font-size: 13px; color: #6b7280; margin-top: 5px;">Active Endpoints</div>
                                    </td>
                                </tr>
                            </table>
                            
                            <!-- Recent Alerts -->
                            <h2 style="margin: 30px 0 15px 0; color: #111827; font-size: 18px;">Recent Alerts</h2>
                            <table width="100%" cellpadding="0" cellspacing="0" style="border: 1px solid #e5e7eb; border-radius: 8px; overflow: hidden;">
                                {alerts_html}
                            </table>
                            
                            <!-- CTA -->
                            <div style="text-align: center; margin-top: 30px;">
                                <a href="http://localhost:5000/dashboard" style="display: inline-block; background-color: #2563eb; color: white; padding: 12px 30px; border-radius: 6px; text-decoration: none; font-weight: 600; font-size: 14px;">
                                    View Full Dashboard →
                                </a>
                            </div>
                        </td>
                    </tr>
                    
                    <!-- Footer -->
                    <tr>
                        <td style="padding: 20px; background-color: #f9fafb; border-top: 1px solid #e5e7eb; text-align: center;">
                            <p style="margin: 0; color: #6b7280; font-size: 12px;">
                                <strong>SafeMode Ransomware Protection</strong><br>
                                Daily Security Digest • {datetime.now().strftime('%B %d, %Y')}
                            </p>
                        </td>
                    </tr>
                </table>
            </td>
        </tr>
    </table>
</body>
</html>
"""
        return html


# Helper function for async email sending
def send_alert_email_async(email_service, to_emails, alert, endpoint, company):
    """Send email in background (called from threading.Thread)"""
    try:
        email_service.send_alert_email(to_emails, alert, endpoint, company)
    except Exception as e:
        logger.error(f"Error in async email sending: {e}")
