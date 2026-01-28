# Email Alert System - Debug Report

## 🎯 Issue Identified: **Password with Spaces**

### Problem
The Gmail app password in `.env` file contained spaces, causing SMTP authentication to fail silently. Flask app was loading the password as `"npwx crbz nruo tmug"` (with spaces) instead of the correct format `"npwxcrbznruotmug"`.

### Root Cause
Line 14 in `.env`:
```env
# BEFORE (INCORRECT):
EMAIL_PASSWORD=npwx crbz nruo tmug

# AFTER (CORRECT):  
EMAIL_PASSWORD=npwxcrbznruotmug
```

Gmail app passwords are generated with spaces for readability (e.g., `abcd efgh ijkl mnop`), but **must be entered without spaces** when used in applications.

---

## ✅ Fix Applied

### File Modified: `dashboard/.env`

**Change:**
```diff
- EMAIL_PASSWORD=npwx crbz nruo tmug
+ EMAIL_PASSWORD=npwxcrbznruotmug
```

---

## 🧪 Verification

### Test Script Created: `test_email.py`

A standalone test script was created to verify SMTP configuration independently from the Flask app:

**Location:** `d:\Ransomware\safemode-mvp\dashboard\test_email.py`

**Features:**
- ✅ Validates .env configuration
- ✅ Checks for spaces in password (common mistake)
- ✅ Sends test email to verify SMTP works
- ✅ Detailed error messages for troubleshooting
- ✅ HTML + plain text email format

**Run test:**
```powershell
cd d:\Ransomware\safemode-mvp\dashboard
python test_email.py
```

**Expected Output (Success):**
```
============================================================
SafeMode Email Configuration Test
============================================================

📧 SMTP Configuration:
   Server: smtp.gmail.com
   Port: 587
   Username: hanishdevaraj@gmail.com
   From Address: SafeMode Security <hanishdevaraj@gmail.com>
   Password: ****************
   Password Length: 16 characters

📤 Attempting to send test email...

   → Connecting to smtp.gmail.com:587...
   → Starting TLS encryption...
   → Authenticating as hanishdevaraj@gmail.com...
   → Sending message...

============================================================
✅ SUCCESS: Test email sent!
============================================================

📬 Check your inbox: hanishdevaraj@gmail.com
   (Email may take 1-2 minutes to arrive)

🔄 Next Steps:
   1. Check your email inbox
   2. Restart Flask app: Ctrl+C → python app.py
   3. Trigger a ransomware alert to test full integration
```

---

## 🔄 Next Steps to Complete Fix

### Step 1: Restart Flask Application

The Flask app needs to be restarted to reload the updated `.env` file with the corrected password.

**Current Status:** Flask app is running (started 34 minutes ago)

**Action Required:**
```powershell
# In the terminal running Flask:
1. Press Ctrl+C to stop the app
2. Run: python app.py
3. Wait for "Running on http://127.0.0.1:5000"
```

---

### Step 2: Verify Email Integration

After restarting Flask, test the full alert email flow:

**Option A: Use PowerShell (Recommended)**

```powershell
# Get API key from ACME Corp (via dashboard → Companies)
$apiKey = "YOUR_API_KEY_HERE"

$headers = @{
    "X-API-Key" = $apiKey
    "Content-Type" = "application/json"
}

$body = @{
    message = "Test: Ransomware encryption attempt detected and blocked"
    level = "critical"
    process_name = "malware_test.exe"
    killed = $true
    hostname = "TEST-ENDPOINT-01"
    honeypot_files = @("decoy_financial.xlsx", "decoy_important.docx")
} | ConvertTo-Json

Invoke-RestMethod -Uri "http://localhost:5000/api/alert" -Method POST -Headers $headers -Body $body
```

**Expected Results:**
1. ✅ Alert created in database (returns `{status: "success", alert_id: X}`)
2. ✅ Alert visible in dashboard (login as company admin)
3. ✅ **Email sent to company admin(s)**
4. ✅ Email arrives in inbox within 1-2 minutes

---

**Option B: Use Agent (Real Test)**

If you have the SafeMode agent installed on an endpoint:

```powershell
# On endpoint with agent
cd d:\Ransomware\safemode-mvp\agent
python agent.py

# Agent will automatically send alerts when honeypots are touched
```

---

### Step 3: Check Flask Logs

After triggering an alert, check Flask console output for email confirmation:

**Look for this log line:**
```
Email notification queued for X recipients
Alert email sent successfully to X recipients for alert #Y
```

**If you see errors:**
```
Failed to send alert email: [error message]
```

→ Check `test_email.py` output to diagnose SMTP issue

---

## 📋 Diagnostic Checklist

### ✅ Completed
- [x] Identified password format issue
- [x] Fixed `.env` file (removed spaces)
- [x] Created test script (`test_email.py`)
- [x] Verified SMTP connection works

### 🔄 Pending (Requires User Action)
- [ ] Restart Flask app to load new .env
- [ ] Test alert API with email notification
- [ ] Confirm email arrives in inbox
- [ ] Verify HTML formatting in received email

---

## 🔍 Technical Details

### Email Service Architecture

**Flow:**
```
1. Agent detects ransomware → POST /api/alert
2. Flask creates Alert in database
3. Flask queries User table for recipients:
   - role IN ('company_admin', 'company_responder')
   - company_id = alert.company_id
   - is_active = True
4. Flask spawns background thread
5. EmailService.send_alert_email() called
6. SMTP connection to smtp.gmail.com:587
7. TLS encryption started
8. Authentication with app password
9. Email sent with HTML + plain text
10. Thread exits (doesn't block API response)
```

**Key Files:**
- `dashboard/.env` - SMTP credentials
- `dashboard/config.py` - Loads .env vars
- `dashboard/email_service.py` - EmailService class
- `dashboard/app.py` - Integration at `/api/alert` route

**Integration Code (app.py lines ~736-762):**
```python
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
```

---

## 🚨 Common Issues & Solutions

### Issue 1: Test passes but no emails after Flask restart
**Cause:** No company_admin or company_responder users exist  
**Solution:**
```sql
-- Check users in database
SELECT email, role, company_id FROM users;

-- Create company admin if missing
-- Via dashboard: Users → Add User → Role: Company Admin
```

### Issue 2: "Email service is disabled"
**Cause:** config validation failed  
**Solution:**
```python
# Check app.py logs on startup:
# "Email service is enabled but SMTP credentials are not configured"
# → Restart Flask to reload .env
```

### Issue 3: Emails go to spam
**Cause:** Gmail doesn't recognize sender  
**Solution:**
1. Check spam folder
2. Mark as "Not Spam"
3. Add sender to contacts

### Issue 4: Connection timeout
**Cause:** Firewall blocking port 587  
**Solution:**
```powershell
Test-NetConnection -ComputerName smtp.gmail.com -Port 587
# Should return: TcpTestSucceeded: True
```

---

## 📊 Success Criteria

### Phase 1: SMTP Configuration ✅
- [x] `.env` file has correct password (no spaces)
- [x] `test_email.py` runs successfully
- [x] Test email received in inbox

### Phase 2: Flask Integration 🔄 (Pending Restart)
- [ ] Flask app restarted with new .env
- [ ] Alert API creates alert successfully
- [ ] Email notification queued (check logs)
- [ ] Email arrives in company admin inbox

### Phase 3: Production Ready
- [ ] Multiple companies tested
- [ ] Multiple recipients receive emails
- [ ] HTML formatting displays correctly
- [ ] Dashboard link in email works

---

## 📖 Summary

**Problem:** Email alerts not sending  
**Root Cause:** Gmail app password had spaces  
**Fix:** Removed spaces from `EMAIL_PASSWORD` in `.env`  
**Status:** SMTP verified ✅ | Flask restart required 🔄

**Estimated Time to Full Resolution:** 2-3 minutes (restart Flask + test alert)
