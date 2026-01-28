"""
SafeMode Email Test Script
Tests SMTP email configuration independently from the dashboard
"""
import os
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from datetime import datetime
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

def test_email():
    """Test email sending directly"""
    
    print("=" * 60)
    print("SafeMode Email Configuration Test")
    print("=" * 60)
    print()
    
    # Get configuration from .env
    smtp_server = os.getenv('SMTP_SERVER', 'smtp.gmail.com')
    smtp_port = int(os.getenv('SMTP_PORT', 587))
    username = os.getenv('EMAIL_USERNAME')
    password = os.getenv('EMAIL_PASSWORD')
    email_from = os.getenv('EMAIL_FROM', username)
    
    print(f"📧 SMTP Configuration:")
    print(f"   Server: {smtp_server}")
    print(f"   Port: {smtp_port}")
    print(f"   Username: {username}")
    print(f"   From Address: {email_from}")
    print(f"   Password: {('*' * len(password)) if password else 'NOT SET'}")
    print(f"   Password Length: {len(password) if password else 0} characters")
    print()
    
    # Validate configuration
    if not username or not password:
        print("❌ ERROR: EMAIL_USERNAME or EMAIL_PASSWORD not set in .env file")
        print()
        print("Please check:")
        print("1. .env file exists in dashboard/ directory")
        print("2. EMAIL_USERNAME is set")
        print("3. EMAIL_PASSWORD is set (16 characters, NO SPACES)")
        return False
    
    if len(password) != 16:
        print(f"⚠️  WARNING: Gmail app passwords are typically 16 characters")
        print(f"   Your password has {len(password)} characters")
        print()
    
    # Check for spaces in password (common mistake)
    if ' ' in password:
        print("❌ ERROR: Password contains spaces!")
        print("   Gmail app passwords should have NO SPACES")
        print("   Example: 'abcd efgh ijkl mnop' → 'abcdefghijklmnop'")
        print()
        return False
    
    # Create test message
    msg = MIMEMultipart('alternative')
    msg['Subject'] = 'SafeMode Email Test - SUCCESS!'
    msg['From'] = email_from
    msg['To'] = username  # Send to yourself for testing
    
    # Plain text version
    text_body = f"""
SafeMode Email Test

✅ If you're reading this, your email configuration is working correctly!

Test Details:
- Timestamp: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}
- SMTP Server: {smtp_server}:{smtp_port}
- From: {email_from}
- To: {username}

Next step: Restart the Flask app to load the updated .env file.

--
SafeMode Security Team
"""
    
    # HTML version
    html_body = f"""
<!DOCTYPE html>
<html>
<head>
    <meta charset="utf-8">
</head>
<body style="font-family: Arial, sans-serif; padding: 20px; background-color: #f3f4f6;">
    <div style="max-width: 600px; margin: 0 auto; background: white; border-radius: 10px; padding: 30px; box-shadow: 0 2px 10px rgba(0,0,0,0.1);">
        <h2 style="color: #10b981; margin-top: 0;">✅ SafeMode Email Test - SUCCESS!</h2>
        <p style="color: #374151; line-height: 1.6;">
            If you're reading this, your email configuration is working correctly!
        </p>
        
        <div style="background: #f9fafb; padding: 15px; border-radius: 8px; margin: 20px 0;">
            <h3 style="margin-top: 0; color: #111827;">Test Details:</h3>
            <ul style="color: #4b5563;">
                <li><strong>Timestamp:</strong> {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}</li>
                <li><strong>SMTP Server:</strong> {smtp_server}:{smtp_port}</li>
                <li><strong>From:</strong> {email_from}</li>
                <li><strong>To:</strong> {username}</li>
            </ul>
        </div>
        
        <p style="color: #374151;">
            <strong>Next step:</strong> Restart the Flask app to load the updated .env file.
        </p>
        
        <hr style="border: none; border-top: 1px solid #e5e7eb; margin: 20px 0;">
        <p style="color: #6b7280; font-size: 12px; text-align: center;">
            SafeMode Security Team
        </p>
    </div>
</body>
</html>
"""
    
    msg.attach(MIMEText(text_body, 'plain'))
    msg.attach(MIMEText(html_body, 'html'))
    
    # Send email
    print("📤 Attempting to send test email...")
    print()
    
    try:
        print(f"   → Connecting to {smtp_server}:{smtp_port}...")
        with smtplib.SMTP(smtp_server, smtp_port, timeout=10) as server:
            # Enable debug output to see SMTP conversation
            #server.set_debuglevel(1)
            
            print(f"   → Starting TLS encryption...")
            server.starttls()
            
            print(f"   → Authenticating as {username}...")
            server.login(username, password)
            
            print(f"   → Sending message...")
            server.send_message(msg)
            
        print()
        print("=" * 60)
        print("✅ SUCCESS: Test email sent!")
        print("=" * 60)
        print()
        print(f"📬 Check your inbox: {username}")
        print("   (Email may take 1-2 minutes to arrive)")
        print()
        print("🔄 Next Steps:")
        print("   1. Check your email inbox")
        print("   2. Restart Flask app: Ctrl+C → python app.py")
        print("   3. Trigger a ransomware alert to test full integration")
        print()
        return True
        
    except smtplib.SMTPAuthenticationError as e:
        print()
        print("=" * 60)
        print("❌ AUTHENTICATION FAILED")
        print("=" * 60)
        print()
        print(f"Error: {e}")
        print()
        print("Possible causes:")
        print("1. ❌ App password is incorrect")
        print("2. ❌ Password has spaces (should be removed)")
        print("3. ❌ 2-Step Verification not enabled on Gmail")
        print("4. ❌ App password was deleted/revoked")
        print()
        print("To fix:")
        print("1. Go to: https://myaccount.google.com/apppasswords")
        print("2. Generate NEW app password for 'SafeMode'")
        print("3. Copy the 16-character password (remove spaces!)")
        print("4. Update EMAIL_PASSWORD in .env file")
        print()
        return False
        
    except smtplib.SMTPException as e:
        print()
        print("=" * 60)
        print("❌ SMTP ERROR")
        print("=" * 60)
        print()
        print(f"Error: {e}")
        print(f"Type: {type(e).__name__}")
        print()
        return False
        
    except ConnectionRefusedError:
        print()
        print("=" * 60)
        print("❌ CONNECTION REFUSED")
        print("=" * 60)
        print()
        print(f"Could not connect to {smtp_server}:{smtp_port}")
        print()
        print("Possible causes:")
        print("1. ❌ No internet connection")
        print("2. ❌ Firewall blocking port 587")
        print("3. ❌ SMTP server is down")
        print()
        return False
        
    except Exception as e:
        print()
        print("=" * 60)
        print("❌ UNEXPECTED ERROR")
        print("=" * 60)
        print()
        print(f"Error: {e}")
        print(f"Type: {type(e).__name__}")
        print()
        import traceback
        traceback.print_exc()
        return False

if __name__ == '__main__':
    success = test_email()
    exit(0 if success else 1)
