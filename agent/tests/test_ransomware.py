"""
Ransomware Behavior Simulator (Safe Testing Only)
Simulates rapid file scanning pattern to trigger SafeMode detection
"""
import os
import time
import random
import sys
from pathlib import Path


def simulate_ransomware_scan():
    """
    Simulate ransomware scanning behavior by rapidly accessing honeypot files
    This should trigger SafeMode detection (10+ accesses in 10 seconds)
    """
    print("\n" + "="*60)
    print("🦠 RANSOMWARE SIMULATION - SAFE TESTING")
    print("="*60)
    print("\nThis script simulates ransomware behavior by rapidly")
    print("scanning honeypot files to test SafeMode detection.\n")
    print("⚠️  ENSURE SafeMode agent is running before starting!")
    print("="*60 + "\n")
    
    # Wait for user confirmation
    input("Press ENTER to start simulation... ")
    
    # Define honeypot files to scan
    honeypot_files = [
        "Passwords.txt",
        "Financial_Report.xlsx",
        "Customers.db",
        "Project_Backup.zip"
    ]
    
    # Target directories
    desktop = os.path.join(os.path.expanduser("~"), "Desktop")
    documents = os.path.join(os.path.expanduser("~"), "Documents")
    
    # Build list of target files
    target_files = []
    for directory in [desktop, documents]:
        if os.path.exists(directory):
            for filename in honeypot_files:
                filepath = os.path.join(directory, filename)
                if os.path.exists(filepath):
                    target_files.append(filepath)
    
    if not target_files:
        print("\n❌ ERROR: No honeypot files found!")
        print("   Make sure SafeMode agent has deployed honeypots")
        print("   Run: python agent.py\n")
        return 1
    
    print(f"Found {len(target_files)} honeypot files to scan:\n")
    for filepath in target_files:
        print(f"   - {filepath}")
    
    print("\n" + "="*60)
    print("🚨 STARTING RANSOMWARE SIMULATION")
    print("="*60 + "\n")
    
    # Simulate rapid scanning (should trigger detection)
    scan_count = 0
    start_time = time.time()
    
    try:
        # Access files rapidly (15 times in ~5 seconds)
        for i in range(15):
            filepath = random.choice(target_files)
            
            try:
                # Simulate ransomware behavior: read and then "encrypt" (write back)
                # We stay in the 'with' block during the sleep to keep the handle open for the agent
                with open(filepath, 'r+b') as f:
                    data = f.read(1024)
                    
                    # XOR "encryption" simulation
                    encrypted = bytes([b ^ 0xFF for b in data])
                    f.seek(0)
                    f.write(encrypted)
                    f.flush()
                    
                    # Dwell time: keep the file handle open so psutil can catch it
                    time.sleep(0.2)
                
                scan_count += 1
                elapsed = time.time() - start_time
                
                print(f"[{elapsed:.1f}s] Scan #{scan_count}: {os.path.basename(filepath)}")
                
                # Delay between different file accesses
                time.sleep(random.uniform(0.1, 0.3))
                
            except Exception as e:
                print(f"   ⚠️  Error accessing file: {e}")
        
        elapsed_total = time.time() - start_time
        
        print("\n" + "="*60)
        print("✅ SIMULATION COMPLETE")
        print("="*60)
        print(f"\nScans performed: {scan_count}")
        print(f"Time elapsed: {elapsed_total:.2f} seconds")
        print(f"Scan rate: {scan_count/elapsed_total:.1f} files/second\n")
        
        print("EXPECTED BEHAVIOR:")
        print("  1. SafeMode agent detects rapid honeypot access")
        print("  2. Agent identifies this process as ransomware")
        print("  3. Agent kills this Python process")
        print("  4. Alert sent to dashboard")
        print("\n💀 If you see this message, detection may have failed")
        print("   (Process should have been killed by SafeMode)\n")
        
    except KeyboardInterrupt:
        print("\n\n⚠️  Simulation interrupted by user")
        return 1
    
    return 0


def simulate_legitimate_access():
    """
    Simulate legitimate slow file access (should NOT trigger detection)
    """
    print("\n" + "="*60)
    print("✅ LEGITIMATE USER SIMULATION")
    print("="*60)
    print("\nSimulating normal user accessing honeypot file slowly...")
    print("This should NOT trigger detection.\n")
    
    desktop = os.path.join(os.path.expanduser("~"), "Desktop")
    passwords_file = os.path.join(desktop, "Passwords.txt")
    
    if not os.path.exists(passwords_file):
        print(f"❌ File not found: {passwords_file}")
        return 1
    
    try:
        # Single slow access
        print(f"Opening: {passwords_file}")
        with open(passwords_file, 'r') as f:
            content = f.read()
        
        print(f"Read {len(content)} bytes")
        print("\n✅ No detection expected (legitimate single access)\n")
        
    except Exception as e:
        print(f"❌ Error: {e}")
        return 1
    
    return 0


if __name__ == "__main__":
    print("\n╔════════════════════════════════════════════════════════════╗")
    print("║     SafeMode Ransomware Test Suite                        ║")
    print("╚════════════════════════════════════════════════════════════╝\n")
    
    print("Select test mode:")
    print("  1. Ransomware simulation (rapid scanning - triggers detection)")
    print("  2. Legitimate access (slow single file - no detection)")
    print("  3. Exit\n")
    
    choice = input("Enter choice [1-3]: ").strip()
    
    if choice == "1":
        exit_code = simulate_ransomware_scan()
    elif choice == "2":
        exit_code = simulate_legitimate_access()
    elif choice == "3":
        print("\nExiting...\n")
        exit_code = 0
    else:
        print("\n❌ Invalid choice\n")
        exit_code = 1
    
    sys.exit(exit_code)
