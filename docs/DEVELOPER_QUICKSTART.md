# 🚀 SafeMode Developer Quickstart

Follow these steps to run the platform and simulate a full enterprise scenario.

---

## �️ 1. Start the Platform
Open three separate terminals and run these commands:

### Terminal A: The Dashboard (Server)
```powershell
cd D:\Ransomware\safemode-mvp\dashboard
.\venv\Scripts\activate
python app.py
```
*Keep this running. It is the "brain" of the platform.*

### Terminal B: The Agent (Endpoint)
```powershell
cd D:\Ransomware\safemode-mvp\agent
python agent.py
```
*This is the protector running on your device.*

### Terminal C: The Attack Simulator
```powershell
cd D:\Ransomware\safemode-mvp\agent\tests
python test_ransomware.py
```
*Run this only when you are ready to test.*

---

## 🏢 2. Solo Developer Simulation Guide

You will play three roles: **Super Admin** (Provider), **Company Admin** (Customer), and **Endpoint** (Protected Device).

### Phase 1: The Super Admin (Platform Owner)
1. **Login:** Go to [http://localhost:5000](http://localhost:5000)
2. **Credentials:** `admin@safemode.com` / `admin123`
3. **Task:** 
   - Go to **Companies**. Notice "ACME Corp" is already there.
   - Click **Copy API Key** for ACME Corp.
   - Go to **Users** -> Click **Create User**.
   - Create a user for ACME Corp (e.g., `boss@acme.com`) and set the role to `Company Admin`.

### Phase 2: The Agent (Connecting the Device)
1. **Task:** You need to tell your device (Agent) which company it belongs to.
2. **Action:** Open `agent/config.py` and paste the API Key:
   ```python
   # agent/config.py
   COMPANY_API_KEY = "paste_your_copied_api_key_here"
   ```
3. **Restart Agent:** Restart Terminal B (`python agent.py`).
4. **Result:** Your device is now "connected" and reporting to ACME Corp.

### Phase 3: The Company Admin (The Customer)
1. **Task:** Login as the customer to monitor your device.
2. **Action:** Logout of the Super Admin, and login as `boss@acme.com` (using the password you set).
3. **Result:** You will see the **Endpoints** page now shows 1 active device (your machine).

### Phase 4: The Simulation (The Attack)
1. **Action:** Run Terminal C (`python test_ransomware.py`).
2. **Result:** 
   - The Agent kills the process.
   - The **Company Admin** dashboard (boss@acme.com) receives a RED alert instantly!
   - You can now **Acknowledge** the alert as the boss.

---

## 🧪 Key Concepts & Criteria

### 1 Device = 1 Company
A device (Agent) belongs to exactly **one company**. This is determined by the `COMPANY_API_KEY` inside the Agent's `config.py`. 
- If you change the key to "Company B's" key, that device will disappear from ACME Corp and appear in Company B's dashboard.

### Isolation (Multi-Tenancy)
- **Company side:** A `Company Admin` (or Responder/Viewer) can ONLY see data for their own company. They cannot see alerts or devices from other companies.
- **Provider side:** A `Super Admin` has a "God View" and can see everything across the entire platform.

### Roles
- **Super Admin:** Manage the platform (Companies, Global users).
- **Company Admin:** Manage their company's users and endpoints.
- **Company Responder:** Investigates and acknowledges alerts.
- **Company Viewer:** Read-only access for compliance auditors.
