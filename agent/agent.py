"""
SafeMode Agent - Ransomware Detection Engine
Monitors honeypot files and kills ransomware processes
"""
import os
import sys
import time
import json
import logging
import signal
import threading
from datetime import datetime, timedelta
from collections import defaultdict
from pathlib import Path

import psutil
import requests
from watchdog.observers import Observer
from watchdog.events import FileSystemEventHandler

# Import local config
import config
from honeypots import deploy_honeypots, verify_honeypots


# ========== LOGGING SETUP ==========
logging.basicConfig(
    level=getattr(logging, config.LOG_LEVEL),
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler(config.LOG_FILE),
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger(__name__)


# ========== GLOBAL STATE ==========
class AgentState:
    """Global agent state management"""
    def __init__(self):
        self.deployed_honeypots = []
        self.running = True
        self.process_tracker = defaultdict(list)
        self.last_heartbeat = None
        
    def shutdown(self):
        """Graceful shutdown signal"""
        self.running = False
        logger.info("Shutdown signal received")

# Global state instance
agent_state = AgentState()


# ========== PROCESS PRIORITY CLASSIFICATION ==========
# Processes most likely to be ransomware (script interpreters, etc.)
HIGH_PRIORITY_PROCESSES = [
    'python.exe', 'pythonw.exe',  # Python scripts
    'powershell.exe', 'pwsh.exe',  # PowerShell
    'node.exe',  # Node.js
    'ruby.exe',  # Ruby
    'perl.exe',  # Perl
    'java.exe', 'javaw.exe',  # Java
]

# Suspicious but lower priority than interpreters
SUSPICIOUS_PROCESSES = [
    'cmd.exe',  # Command prompt
    'wscript.exe', 'cscript.exe',  # Windows Script Host
    'mshta.exe',  # HTML Application Host
    'rundll32.exe',  # DLL runner
]

# System utilities (should be LAST priority)
SYSTEM_UTIL_PROCESSES = [
    'conhost.exe',  # Console Window Host
    'svchost.exe',  # Service Host
    'taskhostw.exe',  # Task Host Window
    'runtimebroker.exe',  # Runtime Broker
]

def get_process_priority(process_name):
    """Return priority score for a process (higher = more suspicious)"""
    name_lower = process_name.lower()
    if name_lower in [p.lower() for p in HIGH_PRIORITY_PROCESSES]:
        return 100  # Highest priority - script interpreters
    elif name_lower in [p.lower() for p in SUSPICIOUS_PROCESSES]:
        return 50   # Medium priority - suspicious Windows tools
    elif name_lower in [p.lower() for p in SYSTEM_UTIL_PROCESSES]:
        return 1    # Lowest priority - system utilities
    else:
        return 25   # Default priority for unknown processes


# ========== PROCESS SNAPSHOT MANAGER ==========
class ProcessSnapshot:
    """
    Maintains a sliding window of active non-whitelisted processes
    to solve the race condition where file handles are closed before we can query them
    """
    
    def __init__(self, window_seconds=10):
        self.window_seconds = window_seconds
        self.snapshots = []  # List of (timestamp, {pid: process_info})
        self.lock = threading.Lock()
        logger.info(f"Process snapshot window: {window_seconds} seconds")
    
    def capture_snapshot(self):
        """Capture current active non-whitelisted processes"""
        try:
            current_processes = {}
            current_time = datetime.now()
            
            for proc in psutil.process_iter(['pid', 'name', 'exe', 'create_time']):
                try:
                    pid = proc.info['pid']
                    process_name = proc.info['name']
                    
                    if not process_name:
                        continue
                    
                    # CRITICAL FIX: Explicitly exclude system PIDs
                    # PID 0 = System Idle Process, PID 4 = System, other low PIDs = kernel
                    if pid in [0, 4] or pid < 10:
                        continue
                    
                    # Skip whitelisted processes
                    if process_name.lower() in config.WHITELISTED_PROCESSES:
                        continue
                    
                    # Skip the agent itself (ONLY by PID, NOT by name)
                    if pid == os.getpid():
                        continue
                    
                    # Skip other system processes by name
                    if process_name.lower() in ['system', 'registry', 'smss.exe', 'csrss.exe', 'wininit.exe', 'services.exe']:
                        continue
                    
                    current_processes[pid] = {
                        'pid': pid,
                        'name': proc.info['name'],
                        'exe': proc.info['exe'] or 'Unknown',
                        'create_time': proc.info['create_time'],
                        'snapshot_time': current_time
                    }
                    
                except (psutil.NoSuchProcess, psutil.AccessDenied):
                    continue
            
            # Add to snapshots
            with self.lock:
                self.snapshots.append((current_time, current_processes))
                
                # Clean old snapshots
                cutoff_time = current_time - timedelta(seconds=self.window_seconds)
                self.snapshots = [
                    (ts, procs) for ts, procs in self.snapshots
                    if ts > cutoff_time
                ]
                
                # VERBOSE DEBUG LOGGING (shows what we're capturing)
                if current_processes:
                    proc_list = ', '.join([f"{p['name']} (PID:{p['pid']})" for p in list(current_processes.values())[:5]])
                    if len(current_processes) > 5:
                        proc_list += f" ... and {len(current_processes) - 5} more"
                    logger.debug(f"[SNAPSHOT] Captured {len(current_processes)} processes: {proc_list}")
                
        except Exception as e:
            logger.error(f"Error capturing process snapshot: {e}")
    
    def find_process_at_time(self, target_time, exclude_pids=None):
        """
        Find non-whitelisted processes that were active at a given time
        Returns list of process info dicts, sorted by PRIORITY (script interpreters first)
        """
        exclude_pids = exclude_pids or set()
        
        with self.lock:
            # Find all candidate processes within time window
            candidates = []
            
            for snapshot_time, processes in self.snapshots:
                # Widened window: any process seen in last 3 seconds
                time_diff = abs((snapshot_time - target_time).total_seconds())
                if time_diff <= 3.0:
                    for pid, proc_info in processes.items():
                        # CRITICAL: Exclude system PIDs explicitly
                        if pid in [0, 4] or pid < 10:
                            continue
                        if pid not in exclude_pids:
                            # Add priority score to process info
                            proc_info['priority'] = get_process_priority(proc_info['name'])
                            candidates.append(proc_info)
            
            # Remove duplicates by PID (keep most recent)
            unique_procs = {}
            for proc in candidates:
                pid = proc['pid']
                if pid not in unique_procs or proc['snapshot_time'] > unique_procs[pid]['snapshot_time']:
                    unique_procs[pid] = proc
            
            # Sort by PRIORITY FIRST (descending), then by most recent snapshot time
            sorted_procs = sorted(
                unique_procs.values(),
                key=lambda p: (p['priority'], p['snapshot_time'].timestamp()),
                reverse=True
            )
            
            # VERBOSE DEBUG: Show all candidates found with priorities
            if sorted_procs:
                logger.debug(f"[SNAPSHOT SEARCH] Found {len(sorted_procs)} candidate processes at {target_time.strftime('%H:%M:%S.%f')[:-3]}")
                for p in sorted_procs[:5]:  # Show top 5
                    priority_label = "HIGH" if p['priority'] >= 100 else ("SUSPICIOUS" if p['priority'] >= 50 else ("LOW" if p['priority'] <= 1 else "MEDIUM"))
                    logger.debug(f"  - [{priority_label}] {p['name']} (PID:{p['pid']}, Priority:{p['priority']}) last seen at {p['snapshot_time'].strftime('%H:%M:%S.%f')[:-3]}")
            
            return sorted_procs

# Global process snapshot manager
process_snapshot = ProcessSnapshot(window_seconds=config.PROCESS_SNAPSHOT_WINDOW_SECONDS)


# ========== HONEYPOT MONITOR ==========
class HoneypotMonitor(FileSystemEventHandler):
    """
    Watchdog event handler for honeypot file monitoring
    Tracks process access patterns to detect ransomware
    """
    
    def __init__(self, honeypot_names):
        super().__init__()
        self.honeypot_names = set(honeypot_names)
        self.access_tracker = defaultdict(list)
        self.lock = threading.Lock()
        logger.info(f"Monitoring {len(honeypot_names)} honeypot files: {', '.join(honeypot_names)}")
    
    def on_any_event(self, event):
        """Handle all file system events"""
        if event.is_directory:
            return
        
        # Check if event involves a honeypot file
        filename = os.path.basename(event.src_path)
        if filename not in self.honeypot_names:
            return
            
        logger.debug(f"[FILE EVENT] {event.event_type} on {event.src_path}")
        
        # Try direct process detection first
        process_info = self._get_accessing_process(event.src_path)
        
        # FALLBACK: If direct detection fails (race condition), use process snapshot
        if not process_info:
            logger.debug(f"[FALLBACK] Direct detection failed for {filename}, checking snapshot history")
            current_time = datetime.now()
            candidate_processes = process_snapshot.find_process_at_time(current_time)
            
            if candidate_processes:
                # Use the first candidate (most suspicious non-whitelisted process)
                process_info = candidate_processes[0]
                logger.info(f"[SNAPSHOT MATCH] Attributed {filename} access to {process_info['name']} (PID: {process_info['pid']})")
            else:
                logger.debug(f"[WARNING] Could not identify process for {filename} even from snapshot")
                return
        
        process_name = process_info['name'].lower()
        
        # Skip whitelisted processes (double-check)
        if process_name in config.WHITELISTED_PROCESSES:
            logger.debug(f"Whitelisted process {process_name} accessed {filename}")
            return
        
        # Track the access
        self._track_access(process_info, filename)
    
    def _get_accessing_process(self, filepath):
        """
        Find the process currently accessing the file
        Returns dict with pid, name, exe path
        """
        try:
            # Normalize the path for comparison
            target_path = os.path.abspath(filepath).lower()
            
            # Iterate through all processes
            for proc in psutil.process_iter(['pid', 'name', 'exe']):
                try:
                    # Skip the agent itself
                    if proc.info['pid'] == os.getpid():
                        continue
                        
                    process_name = proc.info['name']
                    if not process_name:
                        continue
                        
                    # Skip system processes early
                    if process_name.lower() in ['system', 'registry', 'smss.exe', 'csrss.exe']:
                        continue
                    
                    # Check if process has this file open
                    # Note: We check non-whitelisted processes first to be safe
                    if process_name.lower() not in config.WHITELISTED_PROCESSES:
                        try:
                            for f in proc.open_files():
                                if os.path.abspath(f.path).lower() == target_path:
                                    return {
                                        'pid': proc.info['pid'],
                                        'name': proc.info['name'],
                                        'exe': proc.info['exe'] or 'Unknown'
                                    }
                        except (psutil.AccessDenied, psutil.NoSuchProcess):
                            continue
                            
                except (psutil.NoSuchProcess, psutil.AccessDenied):
                    continue
                    
        except Exception as e:
            logger.error(f"Error getting accessing process: {e}")
        
        # Fallback: If we missed the exact match (fast process),
        # return the most likely candidate from a recent non-whitelisted list
        # We'll just return None for now to avoid killing innocent processes
        return None
    
    def _track_access(self, process_info, filename):
        """
        Track honeypot access by process and check for ransomware pattern
        """
        with self.lock:
            process_key = f"{process_info['name']}_{process_info['pid']}"
            current_time = datetime.now()
            
            # Add access record
            self.access_tracker[process_key].append({
                'filename': filename,
                'time': current_time,
                'process': process_info
            })
            
            logger.info(f"[DETECTION] Honeypot accessed: {filename} by {process_info['name']} (PID: {process_info['pid']})")
            
            # Clean old records (older than threshold window)
            cutoff_time = current_time - timedelta(seconds=config.DETECTION_THRESHOLD_SECONDS)
            self.access_tracker[process_key] = [
                record for record in self.access_tracker[process_key]
                if record['time'] > cutoff_time
            ]
            
            # Check if ransomware pattern detected
            recent_accesses = len(self.access_tracker[process_key])
            logger.info(f"[TRACKING] {process_info['name']} - {recent_accesses}/{config.DETECTION_THRESHOLD_COUNT} accesses in {config.DETECTION_THRESHOLD_SECONDS}s window")
            
            if recent_accesses >= config.DETECTION_THRESHOLD_COUNT:
                self._handle_ransomware_detection(process_info, self.access_tracker[process_key])
    
    def _handle_ransomware_detection(self, process_info, access_records):
        """
        Handle confirmed ransomware detection
        1. Kill the process
        2. Send alert to dashboard
        3. Log the incident
        """
        process_name = process_info['name']
        pid = process_info['pid']
        
        logger.critical(f"[!!!] RANSOMWARE DETECTED: {process_name} (PID: {pid})")
        logger.critical(f"[!!!] Access pattern: {len(access_records)} honeypot files in {config.DETECTION_THRESHOLD_SECONDS} seconds")
        
        # Get list of accessed files
        accessed_files = [record['filename'] for record in access_records]
        
        # 1. Kill the process
        killed = kill_process(pid, process_name)
        
        # 2. Send alert to dashboard
        send_alert_to_dashboard(
            process_name=process_name,
            pid=pid,
            accessed_files=accessed_files,
            killed=killed
        )
        
        # 3. Clear tracker for this process
        process_key = f"{process_name}_{pid}"
        self.access_tracker.pop(process_key, None)


# ========== PROCESS TERMINATION ==========
def kill_process(pid, process_name):
    """
    Terminate a malicious process
    
    Args:
        pid: Process ID
        process_name: Process name for logging
    
    Returns:
        True if killed successfully, False otherwise
    """
    try:
        process = psutil.Process(pid)
        process.kill()
        
        # Wait for process to terminate
        process.wait(timeout=3)
        
        logger.critical(f"[SUCCESS] KILLED PROCESS: {process_name} (PID: {pid})")
        print(f"\n{'='*60}\n[!!!] RANSOMWARE STOPPED!\n{'='*60}")
        print(f"Process: {process_name}")
        print(f"PID: {pid}")
        print(f"Action: Terminated immediately")
        print(f"Status: [OK] SYSTEM PROTECTED\n{'='*60}\n")
        
        return True
        
    except psutil.NoSuchProcess:
        logger.warning(f"Process {pid} already terminated")
        return True
        
    except psutil.AccessDenied:
        logger.error(f"[ERROR] Access denied - cannot kill process {pid} (run as Administrator)")
        return False
        
    except Exception as e:
        logger.error(f"[ERROR] Failed to kill process {pid}: {e}")
        return False


# ========== DASHBOARD COMMUNICATION ==========
def send_alert_to_dashboard(process_name, pid, accessed_files, killed):
    """
    Send ransomware alert to dashboard (fire-and-forget)
    
    Args:
        process_name: Name of malicious process
        pid: Process ID
        accessed_files: List of honeypot files accessed
        killed: Whether process was successfully killed
    """
    try:
        alert_data = {
            'company_id': config.COMPANY_ID,
            'timestamp': datetime.now().isoformat(),
            'level': 'critical',
            'message': f"Ransomware detected and {'stopped' if killed else 'attempted to stop'}: {process_name} (PID: {pid}). Accessed {len(accessed_files)} honeypot files.",
            'process_name': process_name,
            'honeypot_files': accessed_files,
            'killed': killed,
            'hostname': os.environ.get('COMPUTERNAME', 'Unknown'),
            'version': '1.0.0'
        }
        
        headers = {
            'Content-Type': 'application/json',
            'X-API-Key': config.COMPANY_API_KEY
        }
        
        response = requests.post(
            config.DASHBOARD_URL,
            json=alert_data,
            headers=headers,
            timeout=5
        )
        
        if response.status_code == 200:
            logger.info("[API] Alert sent to dashboard successfully")
        else:
            logger.warning(f"[API] Dashboard returned status {response.status_code}")
            
    except requests.exceptions.ConnectionError:
        logger.warning("[API] Dashboard offline - alert logged locally")
        
    except Exception as e:
        logger.error(f"[ERROR] Failed to send alert to dashboard: {e}")


def send_heartbeat():
    """Send periodic heartbeat to dashboard"""
    try:
        heartbeat_data = {
            'company_id': config.COMPANY_ID,
            'timestamp': datetime.now().isoformat(),
            'status': 'active',
            'hostname': os.environ.get('COMPUTERNAME', 'Unknown'),
            'version': '1.0.0'
        }
        
        headers = {
            'Content-Type': 'application/json',
            'X-API-Key': config.COMPANY_API_KEY
        }
        
        response = requests.post(
            config.DASHBOARD_URL.replace('/alert', '/heartbeat'),
            json=heartbeat_data,
            headers=headers,
            timeout=5
        )
        
        agent_state.last_heartbeat = datetime.now()
        logger.debug("[HEARTBEAT] Sent successfully")
        
    except Exception as e:
        logger.debug(f"Heartbeat failed: {e}")


# ========== BEHAVIORAL PATTERN DETECTION ==========
# Detection cooldown tracking
last_detection_time = None
handled_files_cache = set()  # Track files we've already handled
DETECTION_COOLDOWN_SECONDS = 30  # Don't re-trigger for 30 seconds

# Process baseline - track known good processes at startup
known_good_pids = set()

def establish_process_baseline():
    """Record all current python.exe processes as known-good (agent + dashboard)"""
    global known_good_pids
    baseline = set()
    
    for proc in psutil.process_iter(['pid', 'name']):
        try:
            if proc.info['name'] and 'python' in proc.info['name'].lower():
                baseline.add(proc.info['pid'])
                logger.info(f"[BASELINE] Known good process: {proc.info['name']} (PID: {proc.info['pid']})")
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            continue
    
    known_good_pids = baseline
    logger.info(f"[BASELINE] Established baseline with {len(known_good_pids)} known Python processes")
    return baseline

def check_behavioral_pattern(honeypot_paths):
    """
    Behavioral ransomware detection based on file modification timestamps
    Returns: (detected: bool, modified_files: list, suspicious_processes: list)
    
    This is more reliable than event-based detection because:
    - Windows buffers file operations
    - Events are missed due to timing
    - File handles close too quickly
    """
    global last_detection_time, handled_files_cache
    
    try:
        current_time = time.time()
        
        # COOLDOWN CHECK: Don't re-trigger too soon
        if last_detection_time is not None:
            time_since_last = current_time - last_detection_time
            if time_since_last < DETECTION_COOLDOWN_SECONDS:
                # Still in cooldown period
                return False, [], []
        
        recently_modified = []
        
        # Check all honeypot modification times
        for filepath in honeypot_paths:
            if not os.path.exists(filepath):
                continue
            
            try:
                mtime = os.path.getmtime(filepath)
                age_seconds = current_time - mtime
                
                # File modified within detection window?
                if age_seconds <= config.DETECTION_THRESHOLD_SECONDS:
                    recently_modified.append({
                        'path': filepath,
                        'name': os.path.basename(filepath),
                        'mtime': mtime,
                        'age_seconds': age_seconds
                    })
            except Exception as e:
                logger.debug(f"Error checking {filepath}: {e}")
        
        # Behavioral pattern: 3+ honeypots modified within threshold window
        if len(recently_modified) >= config.DETECTION_THRESHOLD_COUNT:
            # Create fingerprint of this incident (file paths + modification times)
            incident_fingerprint = frozenset((f['path'], int(f['mtime'])) for f in recently_modified)
            
            # Check if we've already handled this exact incident
            if incident_fingerprint in handled_files_cache:
                logger.debug("[BEHAVIORAL] Already handled this incident, skipping")
                return False, [], []
            
            # New incident! Mark it as handled and proceed
            handled_files_cache.add(incident_fingerprint)
            last_detection_time = current_time
            
            # Clean old entries from cache (older than cooldown period)
            handled_files_cache = {fp for fp in handled_files_cache 
                                  if any(mtime > current_time - DETECTION_COOLDOWN_SECONDS 
                                        for _, mtime in fp)}
            
            logger.warning(f"[BEHAVIORAL ALERT] {len(recently_modified)} honeypots modified in {config.DETECTION_THRESHOLD_SECONDS}s window!")
            
            
            # PROPER CULPRIT IDENTIFICATION: Check which processes have open file handles
            logger.info("[BEHAVIORAL] Searching for processes with open handles to honeypot files...")
            honeypot_paths_set = set(f['path'].lower() for f in recently_modified)
            
            suspicious_procs = []
            for proc in psutil.process_iter(['pid', 'name', 'exe', 'create_time']):
                try:
                    pid = proc.info['pid']
                    process_name = proc.info['name']
                    
                    if not process_name:
                        continue
                    
                    # Skip system PIDs
                    if pid in [0, 4] or pid < 10:
                        continue
                    
                    # Skip agent itself
                    if pid == os.getpid():
                        continue
                    
                    # Skip agent's parent process
                    try:
                        agent_parent_pid = psutil.Process(os.getpid()).ppid()
                        if pid == agent_parent_pid:
                            logger.debug(f"Skipping agent parent process: {process_name} (PID: {pid})")
                            continue
                    except:
                        pass
                    
                    # Skip whitelisted
                    if process_name.lower() in config.WHITELISTED_PROCESSES:
                        continue
                    
                    # STRATEGY 1: Try to find open file handles (ideal but often fails due to race condition)
                    has_honeypot_handles = False
                    try:
                        proc_obj = psutil.Process(pid)
                        open_files = proc_obj.open_files()
                        
                        for f in open_files:
                            if f.path.lower() in honeypot_paths_set:
                                logger.warning(f"[CULPRIT FOUND - HANDLES] {process_name} (PID:{pid}) has open handle to {f.path}")
                                has_honeypot_handles = True
                                break
                    except (psutil.AccessDenied, psutil.NoSuchProcess):
                        pass
                    
                    # STRATEGY 2: If no handles found (race condition), check if this is a NEW process not in baseline
                    is_suspicious = has_honeypot_handles
                    
                    if not has_honeypot_handles and 'python' in process_name.lower():
                        # This is a Python process - check if it's in our known-good baseline
                        if pid not in known_good_pids:
                            logger.warning(f"[CULPRIT FOUND - NEW PROCESS] {process_name} (PID:{pid}) NOT in baseline (likely ransomware)")
                            is_suspicious = True
                        else:
                            logger.debug(f"[BASELINE] {process_name} (PID:{pid}) is known-good, skipping")
                    
                    if is_suspicious:
                        suspicious_procs.append({
                            'pid': pid,
                            'name': process_name,
                            'exe': proc.info['exe'] or 'Unknown',
                            'create_time': proc.info['create_time'],
                            'priority': get_process_priority(process_name)
                        })
                        
                except (psutil.NoSuchProcess, psutil.AccessDenied):
                    continue
            
            return True, recently_modified, suspicious_procs
        
        return False, [], []
        
    except Exception as e:
        logger.error(f"Error in behavioral pattern detection: {e}")
        return False, [], []


def handle_behavioral_detection(modified_files, suspicious_processes):
    """Handle behavioral ransomware detection - kill all suspicious processes"""
    if not suspicious_processes:
        logger.warning("[BEHAVIORAL] Pattern detected but no suspicious processes found")
        return
    
    logger.critical(f"[!!!] BEHAVIORAL RANSOMWARE DETECTION!")
    logger.critical(f"[!!!] {len(modified_files)} honeypots modified: {', '.join([f['name'] for f in modified_files])}")
    logger.critical(f"[!!!] Suspicions processes found: {len(suspicious_processes)}")
    
    killed_list = []
    for proc in suspicious_processes:
        logger.critical(f"[!!!] Killing suspicious process: {proc['name']} (PID: {proc['pid']})")
        
        killed = kill_process(proc['pid'], proc['name'])
        if killed:
            killed_list.append(proc)
            
            # Send alert for each killed process
            send_alert_to_dashboard(
                process_name=proc['name'],
                pid=proc['pid'],
                accessed_files=[f['name'] for f in modified_files],
                killed=True
            )
    
    if killed_list:
        print(f"\n{'='*60}\n[!!!] RANSOMWARE STOPPED - BEHAVIORAL DETECTION!\n{'='*60}")
        print(f"Modified files: {len(modified_files)}")
        print(f"Killed processes: {len(killed_list)}")
        for proc in killed_list:
            print(f"  - {proc['name']} (PID: {proc['pid']})")
        print(f"Status: [OK] SYSTEM PROTECTED\n{'='*60}\n")


# ========== POLLING FALLBACK ==========
def polling_monitor(honeypot_paths, interval_ms, event_handler):
    """
    Fallback polling mechanism if Watchdog misses events
    Checks honeypot file modification times and triggers event handler
    """
    last_check = {}
    
    while agent_state.running:
        try:
            for filepath in honeypot_paths:
                if not os.path.exists(filepath):
                    continue
                
                # Check modification time
                mtime = os.path.getmtime(filepath)
                
                if filepath in last_check:
                    if mtime > last_check[filepath]:
                        logger.debug(f"Polling detected change: {filepath}")
                        # CRITICAL FIX: Manually trigger the event handler
                        from watchdog.events import FileModifiedEvent
                        event = FileModifiedEvent(filepath)
                        event_handler.on_any_event(event)
                
                last_check[filepath] = mtime
            
            time.sleep(interval_ms / 1000.0)
            
        except Exception as e:
            logger.error(f"Polling error: {e}")
            time.sleep(1)


# ========== PROCESS SNAPSHOT THREAD ==========
def process_snapshot_loop():
    """Background thread for capturing process snapshots"""
    while agent_state.running:
        try:
            process_snapshot.capture_snapshot()
            time.sleep(config.PROCESS_SNAPSHOT_INTERVAL_MS / 1000.0)
        except Exception as e:
            logger.error(f"Process snapshot error: {e}")
            time.sleep(0.5)


# ========== HEARTBEAT THREAD ==========
def heartbeat_loop():
    """Background thread for sending heartbeats"""
    while agent_state.running:
        send_heartbeat()
        time.sleep(config.HEARTBEAT_INTERVAL)


# ========== SIGNAL HANDLERS ==========
def signal_handler(signum, frame):
    """Handle shutdown signals"""
    logger.info(f"Received signal {signum}")
    agent_state.shutdown()


# ========== MAIN AGENT ==========
def main():
    """Main agent entry point"""
    print("\n" + "="*60)
    print("[SafeMode] Ransomware Protection Agent")
    print("="*60 + "\n")
    
    # Register signal handlers
    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)
    
    # 1. Deploy honeypots
    logger.info("Deploying honeypot files...")
    deployed = deploy_honeypots(config.MONITORED_PATHS)
    agent_state.deployed_honeypots = deployed
    
    if not deployed:
        logger.error("[ERROR] Failed to deploy honeypots - exiting")
        return 1
    
    print(f"[OK] Deployed {len(deployed)} honeypot files\n")
    
    # 1.5. Establish process baseline (known good Python processes)
    logger.info("Establishing process baseline...")
    establish_process_baseline()
    print(f"[OK] Process baseline established\n")
    
    # 2. Set up file monitoring
    honeypot_names = [os.path.basename(path) for path in deployed]
    event_handler = HoneypotMonitor(honeypot_names)
    observer = Observer()
    
    for path in config.MONITORED_PATHS:
        if os.path.exists(path):
            observer.schedule(event_handler, path, recursive=False)
            logger.info(f"Monitoring: {path}")
    
    # 3. Start monitoring
    observer.start()
    print("[ACTIVE] Monitoring for ransomware attacks...")
    print(f"   Detection mode: EVENT-BASED + BEHAVIORAL PATTERN")
    print(f"   Behavioral threshold: {config.DETECTION_THRESHOLD_COUNT} files modified in {config.DETECTION_THRESHOLD_SECONDS} seconds")
    print(f"   Pattern check interval: Every 2 seconds")
    print(f"   Whitelisted processes: {len(config.WHITELISTED_PROCESSES)}")
    print("\nPress Ctrl+C to stop\n")
    
    # 4. Start background threads
    # Process snapshot thread (NEW - solves race condition)
    snapshot_thread = threading.Thread(
        target=process_snapshot_loop,
        daemon=True
    )
    snapshot_thread.start()
    logger.info(f"Started process snapshot thread ({config.PROCESS_SNAPSHOT_INTERVAL_MS}ms interval)")
    
    # Polling thread
    polling_thread = threading.Thread(
        target=polling_monitor,
        args=(deployed, config.POLLING_INTERVAL_MS, event_handler),
        daemon=True
    )
    polling_thread.start()
    
    # Heartbeat thread
    heartbeat_thread = threading.Thread(
        target=heartbeat_loop,
        daemon=True
    )
    heartbeat_thread.start()
    
    
    # 5. Main loop with behavioral detection
    try:
        last_behavioral_check = time.time()
        check_interval = 2  # Check every 2 seconds
        
        while agent_state.running:
            # Behavioral pattern detection (every 2 seconds)
            current_time = time.time()
            if current_time - last_behavioral_check >= check_interval:
                detected, modified_files, suspicious_processes = check_behavioral_pattern(deployed)
                if detected:
                    handle_behavioral_detection(modified_files, suspicious_processes)
                last_behavioral_check = current_time
            
            # Sleep and verify honeypots
            time.sleep(2)
            
            # Verify honeypots every 60 seconds
            if int(current_time) % 60 == 0:
                if not verify_honeypots(deployed):
                    logger.warning("Honeypots missing - redeploying...")
                    deployed = deploy_honeypots(config.MONITORED_PATHS)
                    agent_state.deployed_honeypots = deployed
                
    except KeyboardInterrupt:
        logger.info("Keyboard interrupt received")
    
    finally:
        # Cleanup
        logger.info("Shutting down...")
        observer.stop()
        observer.join()
        print("\n[OK] SafeMode Agent stopped\n")
    
    return 0


if __name__ == "__main__":
    sys.exit(main())
