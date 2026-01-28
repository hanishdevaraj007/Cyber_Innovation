"""
Load Testing Script
Simulates concurrent users and agents to test system performance
"""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import requests
import threading
import time
import json
from datetime import datetime
import statistics


class LoadTester:
    """Load testing suite for SafeMode dashboard"""
    
    def __init__(self, base_url='http://localhost:5000'):
        self.base_url = base_url
        self.results = {
            'alerts_sent': 0,
            'alerts_failed': 0,
            'logins_success': 0,
            'logins_failed': 0,
            'api_response_times': [],
            'dashboard_response_times': [],
            'errors': []
        }
        self.lock = threading.Lock()
    
    def record_result(self, metric, value=1):
        """Thread-safe result recording"""
        with self.lock:
            if metric in ['alerts_sent', 'alerts_failed', 'logins_success', 'logins_failed']:
                self.results[metric] += value
            elif metric in ['api_response_times', 'dashboard_response_times', 'errors']:
                self.results[metric].append(value)
    
    def simulate_agent_alerts(self, api_key, num_alerts=10, agent_id=1):
        """Simulate an agent sending multiple alerts"""
        for i in range(num_alerts):
            try:
                start_time = time.time()
                
                response = requests.post(
                    f'{self.base_url}/api/alert',
                    json={
                        'hostname': f'AGENT-{agent_id}-PC',
                        'message': f'Load test alert {i} from agent {agent_id}',
                        'level': 'critical' if i % 2 == 0 else 'warning',
                        'process_name': f'test_process_{i}.exe',
                        'honeypot_files': ['file1.txt', 'file2.docx'],
                        'killed': True,
                        'version': '1.0.0'
                    },
                    headers={'X-API-Key': api_key},
                    timeout=10
                )
                
                elapsed = time.time() - start_time
                self.record_result('api_response_times', elapsed)
                
                if response.status_code == 200:
                    self.record_result('alerts_sent')
                else:
                    self.record_result('alerts_failed')
                    self.record_result('errors', f'Alert API returned {response.status_code}')
                
                # Small delay between alerts
                time.sleep(0.1)
                
            except Exception as e:
                self.record_result('alerts_failed')
                self.record_result('errors', str(e))
    
    def simulate_user_session(self, email, password, user_id=1):
        """Simulate a user logging in and browsing"""
        session = requests.Session()
        
        try:
            # Login
            start_time = time.time()
            login_response = session.post(
                f'{self.base_url}/login',
                data={'email': email, 'password': password},
                allow_redirects=False,
                timeout=10
            )
            
            if login_response.status_code == 302:
                self.record_result('logins_success')
            else:
                self.record_result('logins_failed')
                return
            
            # Access dashboard
            start_time = time.time()
            dashboard_response = session.get(
                f'{self.base_url}/dashboard',
                timeout=10
            )
            elapsed = time.time() - start_time
            self.record_result('dashboard_response_times', elapsed)
            
            # Access endpoints page
            session.get(f'{self.base_url}/endpoints', timeout=10)
            
            # Simulate some activity
            time.sleep(0.5)
            
        except Exception as e:
            self.record_result('errors', str(e))
    
    def test_concurrent_agents(self, api_key, num_agents=5, alerts_per_agent=5):
        """Test multiple agents sending alerts concurrently"""
        print(f"\n🤖 Testing {num_agents} concurrent agents...")
        print(f"   Each agent will send {alerts_per_agent} alerts")
        
        threads = []
        start_time = time.time()
        
        for i in range(num_agents):
            thread = threading.Thread(
                target=self.simulate_agent_alerts,
                args=(api_key, alerts_per_agent, i+1)
            )
            thread.start()
            threads.append(thread)
        
        # Wait for all threads
        for thread in threads:
            thread.join()
        
        elapsed = time.time() - start_time
        
        print(f"   ✅ Completed in {elapsed:.2f} seconds")
        print(f"   Alerts sent: {self.results['alerts_sent']}")
        print(f"   Alerts failed: {self.results['alerts_failed']}")
        
        if self.results['api_response_times']:
            avg_time = statistics.mean(self.results['api_response_times'])
            max_time = max(self.results['api_response_times'])
            print(f"   Avg response time: {avg_time*1000:.0f}ms")
            print(f"   Max response time: {max_time*1000:.0f}ms")
    
    def test_concurrent_users(self, users, num_concurrent=5):
        """Test multiple users accessing dashboard concurrently"""
        print(f"\n👥 Testing {num_concurrent} concurrent users...")
        
        threads = []
        start_time = time.time()
        
        for i in range(num_concurrent):
            # Cycle through users if we have fewer users than concurrent count
            user = users[i % len(users)]
            thread = threading.Thread(
                target=self.simulate_user_session,
                args=(user['email'], user['password'], i+1)
            )
            thread.start()
            threads.append(thread)
        
        # Wait for all threads
        for thread in threads:
            thread.join()
        
        elapsed = time.time() - start_time
        
        print(f"   ✅ Completed in {elapsed:.2f} seconds")
        print(f"   Logins successful: {self.results['logins_success']}")
        print(f"   Logins failed: {self.results['logins_failed']}")
        
        if self.results['dashboard_response_times']:
            avg_time = statistics.mean(self.results['dashboard_response_times'])
            max_time = max(self.results['dashboard_response_times'])
            print(f"   Avg dashboard load time: {avg_time*1000:.0f}ms")
            print(f"   Max dashboard load time: {max_time*1000:.0f}ms")
    
    def test_sustained_load(self, api_key, duration_seconds=30):
        """Test sustained load over time"""
        print(f"\n⏱️  Testing sustained load for {duration_seconds} seconds...")
        
        start_time = time.time()
        alert_count = 0
        
        while time.time() - start_time < duration_seconds:
            try:
                response = requests.post(
                    f'{self.base_url}/api/alert',
                    json={
                        'hostname': 'SUSTAINED-LOAD-PC',
                        'message': f'Sustained load test alert {alert_count}',
                        'level': 'warning',
                        'process_name': 'load_test.exe',
                        'killed': True
                    },
                    headers={'X-API-Key': api_key},
                    timeout=5
                )
                
                if response.status_code == 200:
                    alert_count += 1
                
                time.sleep(0.5)  # 2 alerts per second
                
            except Exception as e:
                print(f"   Error: {e}")
                break
        
        elapsed = time.time() - start_time
        rate = alert_count / elapsed
        
        print(f"   ✅ Completed {alert_count} alerts in {elapsed:.1f} seconds")
        print(f"   Average rate: {rate:.1f} alerts/second")
    
    def print_summary(self):
        """Print load test summary"""
        print("\n" + "="*60)
        print("LOAD TEST SUMMARY")
        print("="*60)
        
        print(f"\n📊 Results:")
        print(f"   Alerts Sent: {self.results['alerts_sent']}")
        print(f"   Alerts Failed: {self.results['alerts_failed']}")
        print(f"   Logins Successful: {self.results['logins_success']}")
        print(f"   Logins Failed: {self.results['logins_failed']}")
        
        if self.results['api_response_times']:
            avg_api = statistics.mean(self.results['api_response_times']) * 1000
            median_api = statistics.median(self.results['api_response_times']) * 1000
            max_api = max(self.results['api_response_times']) * 1000
            
            print(f"\n⚡ API Performance:")
            print(f"   Average: {avg_api:.0f}ms")
            print(f"   Median: {median_api:.0f}ms")
            print(f"   Max: {max_api:.0f}ms")
        
        if self.results['dashboard_response_times']:
            avg_dash = statistics.mean(self.results['dashboard_response_times']) * 1000
            median_dash = statistics.median(self.results['dashboard_response_times']) * 1000
            max_dash = max(self.results['dashboard_response_times']) * 1000
            
            print(f"\n🏠 Dashboard Performance:")
            print(f"   Average: {avg_dash:.0f}ms")
            print(f"   Median: {median_dash:.0f}ms")
            print(f"   Max: {max_dash:.0f}ms")
        
        if self.results['errors']:
            print(f"\n❌ Errors Encountered: {len(self.results['errors'])}")
            # Show first 5 unique errors
            unique_errors = list(set(self.results['errors']))[:5]
            for error in unique_errors:
                print(f"   - {error}")
        
        # Performance assessment
        print("\n📈 Performance Assessment:")
        
        success_rate = (self.results['alerts_sent'] / 
                       (self.results['alerts_sent'] + self.results['alerts_failed']) * 100
                       if (self.results['alerts_sent'] + self.results['alerts_failed']) > 0 else 0)
        
        if success_rate > 95:
            print("   ✅ EXCELLENT - System handles concurrent load well")
        elif success_rate > 80:
            print("   ⚠️  GOOD - Minor issues under load")
        else:
            print("   ❌ POOR - System struggles with concurrent requests")
        
        if self.results['api_response_times']:
            avg_api = statistics.mean(self.results['api_response_times']) * 1000
            if avg_api < 200:
                print("   ✅ EXCELLENT - API response times are fast")
            elif avg_api < 500:
                print("   ✅ GOOD - API response times are acceptable")
            else:
                print("   ⚠️  SLOW - API response times may need optimization")


def main():
    """Run load tests"""
    print("="*60)
    print("SAFEMODE LOAD TESTING SUITE")
    print("="*60)
    
    # Check if server is running
    base_url = 'http://localhost:5000'
    try:
        response = requests.get(base_url, timeout=5)
        print(f"\n✅ Server is running at {base_url}")
    except:
        print(f"\n❌ ERROR: Cannot connect to server at {base_url}")
        print("   Please start the Flask app first: python app.py")
        return
    
    tester = LoadTester(base_url)
    
    # NOTE: These require database to be initialized with test data
    # For demonstration, using placeholder values
    
    print("\n⚠️  NOTE: For full load testing, you need:")
    print("   1. Database initialized with test companies")
    print("   2. Valid API keys for testing")
    print("   3. Test user accounts")
    
    print("\n📝 Running basic connectivity tests...")
    
    # Test API endpoint availability
    try:
        response = requests.get(f'{base_url}/login', timeout=5)
        print("   ✅ Login endpoint accessible")
    except:
        print("   ❌ Login endpoint not accessible")
    
    # If you have a test API key, uncomment these:
    # test_api_key = 'YOUR_TEST_API_KEY_HERE'
    # tester.test_concurrent_agents(test_api_key, num_agents=5, alerts_per_agent=10)
    # tester.test_sustained_load(test_api_key, duration_seconds=30)
    
    # If you have test users, uncomment:
    # test_users = [
    #     {'email': 'admin@test.com', 'password': 'password123'},
    #     {'email': 'responder@test.com', 'password': 'password123'},
    # ]
    # tester.test_concurrent_users(test_users, num_concurrent=10)
    
    tester.print_summary()
    
    print("\n💡 To run full load tests:")
    print("   1. Initialize database: python init_db.py")
    print("   2. Get API key from database")
    print("   3. Update this script with actual credentials")
    print("   4. Re-run: python load_test.py")


if __name__ == '__main__':
    main()
