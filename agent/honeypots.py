"""
SafeMode Honeypot File Generator
Creates realistic bait files for ransomware detection
"""
import os
import sqlite3
import zipfile
import io
from datetime import datetime
from pathlib import Path

try:
    from openpyxl import Workbook
    OPENPYXL_AVAILABLE = True
except ImportError:
    OPENPYXL_AVAILABLE = False
    print("⚠️ openpyxl not installed - using text-based Excel files")


class HoneypotGenerator:
    """Generates realistic honeypot files"""
    
    @staticmethod
    def create_passwords_txt():
        """Create fake passwords file (1KB)"""
        content = """# IMPORTANT PASSWORDS - DO NOT SHARE
# Last updated: {}

[Email Accounts]
admin@company.com:SecurePass2024!
john.doe@company.com:MyP@ssw0rd123
sales@company.com:Sales#2024

[Banking]
Bank Login: user12345
Bank Password: B@nk!ng2024
Card PIN: 1234

[Social Media]
Facebook: JohnDoe123 / MyF@ceb00k!
LinkedIn: john.doe@company.com / Link3dIn!2024
Twitter: @johndoe / Tw1tt3r#Pass

[Company Resources]
VPN Username: jdoe
VPN Password: VPN!Secure2024
Admin Panel: admin / Admin!2024

[WiFi Networks]
Office WiFi: CompanyWiFi-5G
Password: OfficeW1F1!2024

# This is a honeypot file created by SafeMode
# Purpose: Detect ransomware attacks before encryption
# Do NOT delete this file
""".format(datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
        return content
    
    @staticmethod
    def create_financial_report_xlsx(filepath):
        """Create fake Excel financial report (50KB)"""
        if OPENPYXL_AVAILABLE:
            wb = Workbook()
            ws = wb.active
            ws.title = "Q4 2024 Report"
            
            # Header
            ws['A1'] = "Q4 2024 Financial Report - CONFIDENTIAL"
            ws['A2'] = "Generated: " + datetime.now().strftime("%Y-%m-%d")
            
            # Column headers
            headers = ["Date", "Category", "Revenue", "Expenses", "Profit", "Notes"]
            for col, header in enumerate(headers, start=1):
                ws.cell(row=4, column=col, value=header)
            
            # Sample data (100 rows for realistic size)
            categories = ["Sales", "Marketing", "Operations", "R&D", "HR"]
            for row in range(5, 105):
                ws.cell(row=row, column=1, value=f"2024-10-{(row-4):02d}")
                ws.cell(row=row, column=2, value=categories[(row-5) % len(categories)])
                ws.cell(row=row, column=3, value=(row*1000 + 5000))
                ws.cell(row=row, column=4, value=(row*700 + 2000))
                ws.cell(row=row, column=5, value=f"=C{row}-D{row}")
                ws.cell(row=row, column=6, value="Monthly data")
            
            # Summary
            ws['A106'] = "TOTAL"
            ws['C106'] = "=SUM(C5:C105)"
            ws['D106'] = "=SUM(D5:D105)"
            ws['E106'] = "=C106-D106"
            
            wb.save(filepath)
        else:
            # Fallback: Create text-based file
            with open(filepath, 'w', encoding='utf-8') as f:
                f.write("Q4 2024 Financial Report - CONFIDENTIAL\n")
                f.write("=" * 50 + "\n\n")
                f.write("Date,Category,Revenue,Expenses,Profit\n")
                for i in range(100):
                    f.write(f"2024-10-{i+1:02d},Sales,{i*1000+5000},{i*700+2000},{i*300+3000}\n")
                f.write("\nThis is a honeypot file created by SafeMode\n")
    
    @staticmethod
    def create_customers_db(filepath):
        """Create fake SQLite CRM database (2MB)"""
        # Create database
        conn = sqlite3.connect(filepath)
        cursor = conn.cursor()
        
        # Create tables
        cursor.execute('''
        CREATE TABLE customers (
            id INTEGER PRIMARY KEY,
            name TEXT NOT NULL,
            email TEXT UNIQUE NOT NULL,
            phone TEXT,
            company TEXT,
            address TEXT,
            created_date TEXT,
            total_purchases REAL,
            status TEXT
        )
        ''')
        
        cursor.execute('''
        CREATE TABLE orders (
            id INTEGER PRIMARY KEY,
            customer_id INTEGER,
            order_date TEXT,
            amount REAL,
            status TEXT,
            FOREIGN KEY (customer_id) REFERENCES customers(id)
        )
        ''')
        
        # Insert fake customer data (5000 records for ~2MB size)
        companies = ["Acme Corp", "TechStart Inc", "Global Solutions", "Innovation Labs", "Data Systems"]
        statuses = ["Active", "Inactive", "VIP", "Regular"]
        
        for i in range(1, 5001):
            cursor.execute('''
            INSERT INTO customers (name, email, phone, company, address, created_date, total_purchases, status)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ''', (
                f"Customer {i}",
                f"customer{i}@email.com",
                f"+1-555-{i:04d}",
                companies[i % len(companies)],
                f"{i} Main Street, City, State {i:05d}",
                f"2024-{(i%12)+1:02d}-{(i%28)+1:02d}",
                round(i * 99.99, 2),
                statuses[i % len(statuses)]
            ))
            
            # Add 2-5 orders per customer
            for j in range(2, 6):
                cursor.execute('''
                INSERT INTO orders (customer_id, order_date, amount, status)
                VALUES (?, ?, ?, ?)
                ''', (
                    i,
                    f"2024-{(j%12)+1:02d}-{((i+j)%28)+1:02d}",
                    round((i+j) * 49.99, 2),
                    "Completed" if j % 3 == 0 else "Pending"
                ))
        
        conn.commit()
        conn.close()
    
    @staticmethod
    def create_backup_zip(filepath):
        """Create fake backup ZIP file (1MB)"""
        # Create in-memory ZIP
        zip_buffer = io.BytesIO()
        
        with zipfile.ZipFile(zip_buffer, 'w', zipfile.ZIP_DEFLATED) as zipf:
            # Add fake project files
            zipf.writestr("README.txt", """
Project Backup Archive
Created: {}
Contains: Source code, documentation, configuration files

This is a honeypot file created by SafeMode
Purpose: Detect ransomware attacks before encryption
""".format(datetime.now().strftime("%Y-%m-%d %H:%M:%S")))
            
            zipf.writestr("src/main.py", "# Main application file\nprint('Hello World')\n" * 100)
            zipf.writestr("src/config.json", '{"version": "1.0", "debug": true}\n' * 50)
            zipf.writestr("docs/manual.txt", "User Manual\n" + "="*50 + "\n" + "Instructions...\n" * 200)
            
            # Add padding to reach ~1MB
            padding_data = "X" * 900000
            zipf.writestr("data/backup.dat", padding_data)
        
        # Write to file
        with open(filepath, 'wb') as f:
            f.write(zip_buffer.getvalue())


def deploy_honeypots(target_dirs):
    """
    Deploy honeypot files to target directories
    
    Args:
        target_dirs: List of directories to deploy honeypots
    
    Returns:
        List of deployed file paths
    """
    deployed_files = []
    generator = HoneypotGenerator()
    
    for target_dir in target_dirs:
        if not os.path.exists(target_dir):
            print(f"⚠️ Directory does not exist: {target_dir}")
            continue
        
        # 1. Passwords.txt
        passwords_path = os.path.join(target_dir, "Passwords.txt")
        try:
            with open(passwords_path, 'w', encoding='utf-8') as f:
                f.write(generator.create_passwords_txt())
            deployed_files.append(passwords_path)
            print(f"🐝 Deployed honeypot: {passwords_path}")
        except Exception as e:
            print(f"❌ Failed to deploy Passwords.txt: {e}")
        
        # 2. Financial_Report.xlsx
        excel_path = os.path.join(target_dir, "Financial_Report.xlsx")
        try:
            generator.create_financial_report_xlsx(excel_path)
            deployed_files.append(excel_path)
            print(f"🐝 Deployed honeypot: {excel_path}")
        except Exception as e:
            print(f"❌ Failed to deploy Financial_Report.xlsx: {e}")
    
    # 3. Customers.db (only in Documents to avoid duplication)
    documents_dir = os.path.join(os.path.expanduser("~"), "Documents")
    if documents_dir in target_dirs:
        db_path = os.path.join(documents_dir, "Customers.db")
        try:
            generator.create_customers_db(db_path)
            deployed_files.append(db_path)
            print(f"🐝 Deployed honeypot: {db_path}")
        except Exception as e:
            print(f"❌ Failed to deploy Customers.db: {e}")
    
    # 4. Project_Backup.zip (only in Desktop to avoid duplication)
    desktop_dir = os.path.join(os.path.expanduser("~"), "Desktop")
    if desktop_dir in target_dirs:
        zip_path = os.path.join(desktop_dir, "Project_Backup.zip")
        try:
            generator.create_backup_zip(zip_path)
            deployed_files.append(zip_path)
            print(f"🐝 Deployed honeypot: {zip_path}")
        except Exception as e:
            print(f"❌ Failed to deploy Project_Backup.zip: {e}")
    
    return deployed_files


def verify_honeypots(honeypot_paths):
    """
    Verify honeypot files exist and redeploy if missing
    
    Args:
        honeypot_paths: List of expected honeypot file paths
    
    Returns:
        True if all honeypots exist, False otherwise
    """
    missing = []
    for path in honeypot_paths:
        if not os.path.exists(path):
            missing.append(path)
    
    if missing:
        print(f"⚠️ Missing honeypots detected: {len(missing)} files")
        for path in missing:
            print(f"   - {path}")
        return False
    
    return True


if __name__ == "__main__":
    # Test deployment
    print("Testing honeypot deployment...")
    test_dirs = [
        os.path.join(os.path.expanduser("~"), "Desktop"),
        os.path.join(os.path.expanduser("~"), "Documents")
    ]
    
    deployed = deploy_honeypots(test_dirs)
    print(f"\n✅ Deployed {len(deployed)} honeypot files")
    print("\nVerifying...")
    if verify_honeypots(deployed):
        print("✅ All honeypots verified!")
    else:
        print("❌ Some honeypots missing!")
