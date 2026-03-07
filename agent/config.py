"""
SafeMode Agent Configuration
Centralized settings for ransomware detection
"""
import os
from pathlib import Path

# ========== PATHS ==========
# Monitored directories (Desktop + Documents only)
MONITORED_PATHS = [
    os.path.join(os.path.expanduser("~"), "Desktop"),
    os.path.join(os.path.expanduser("~"), "Documents")
]

# Agent installation directory
AGENT_DIR = Path(__file__).parent.absolute()
LOG_FILE = AGENT_DIR / "agent.log"

# ========== DETECTION THRESHOLDS ==========
# Ransomware detection: 3+ honeypot accesses in 5 seconds (tightened for real-world detection)
DETECTION_THRESHOLD_COUNT = 3
DETECTION_THRESHOLD_SECONDS = 5

# Polling fallback interval (milliseconds) if Watchdog misses events
POLLING_INTERVAL_MS = 500

# Process snapshot interval (milliseconds) for pre-event capture
# CRITICAL: Set to 50ms for high-resolution capture (fast enough to catch ransomware)
PROCESS_SNAPSHOT_INTERVAL_MS = 50

# Process snapshot history window (seconds)
PROCESS_SNAPSHOT_WINDOW_SECONDS = 10

# ========== HONEYPOT FILES ==========
# Visible honeypot files deployed to Desktop/Documents
HONEYPOT_FILES = [
    "Passwords.txt",
    "Financial_Report.xlsx",
    "Customers.db",
    "Project_Backup.zip"
]

# ========== PROCESS WHITELIST ==========
# Safe processes that won't trigger alerts (lowercase)
WHITELISTED_PROCESSES = [
    "explorer.exe",
    "notepad.exe",
    "notepad++.exe",
    "winword.exe",
    "excel.exe",
    "powerpnt.exe",
    "outlook.exe",
    "chrome.exe",
    "firefox.exe",
    "msedge.exe",
    "brave.exe",
    "opera.exe",
    "code.exe",
    "pycharm64.exe",
    "devenv.exe",
    "sublime_text.exe",
    "atom.exe",
    "pythonw.exe",  # Allow Python GUI apps
    "system",
    "searchindexer.exe",
    "searchprotocolhost.exe",
    "searchfilterhost.exe"
]

# ========== DASHBOARD CONNECTION ==========
# SaaS Dashboard URL
DASHBOARD_URL = os.environ.get("DASHBOARD_URL", "http://localhost:5000/api/alert")

# Company API key (set during agent registration)
COMPANY_API_KEY = os.environ.get("COMPANY_API_KEY", "odmVNxDM_uWoL4FXPV3i-zspwhzTuR5TPbDNxzRLjas")

# Company ID
COMPANY_ID = int(os.environ.get("COMPANY_ID", "1"))

# Agent heartbeat interval (seconds)
HEARTBEAT_INTERVAL = 60

# ========== PERFORMANCE ==========
# Maximum CPU usage target
MAX_CPU_PERCENT = 1.0

# Maximum RAM usage (MB)
MAX_RAM_MB = 10

# ========== LOGGING ==========
# Log level: DEBUG, INFO, WARNING, ERROR, CRITICAL
LOG_LEVEL = "DEBUG"

# Log rotation: Maximum log file size (MB)
MAX_LOG_SIZE_MB = 5

# ========== SERVICE SETTINGS ==========
# Windows Service name
SERVICE_NAME = "SafeMode"
SERVICE_DISPLAY_NAME = "SafeMode Ransomware Protection"
SERVICE_DESCRIPTION = "Detects and stops ransomware using honeypot files"
