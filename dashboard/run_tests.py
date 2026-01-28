"""
Test Runner Script
Runs all tests and displays results
"""
import subprocess
import sys

def run_tests():
    print("=" * 60)
    print("SAFEMODE BACKEND TEST SUITE")
    print("=" * 60)
    
    print("\n🧪 Running Model Tests...")
    print("-" * 60)
    
    result = subprocess.run(
        [sys.executable, '-m', 'pytest', 'tests/test_models.py', '-v', '--tb=short'],
        capture_output=False
    )
    
    if result.returncode == 0:
        print("\n✅ Model tests PASSED!")
    else:
        print("\n❌ Model tests FAILED!")
    
    print("\n" + "=" * 60)
    print("\n🧪 Running Route/API Tests...")
    print("-" * 60)
    
    result2 = subprocess.run(
        [sys.executable, '-m', 'pytest', 'tests/test_routes.py', '-v', '--tb=short'],
        capture_output=False
    )
    
    if result2.returncode == 0:
        print("\n✅ Route tests PASSED!")
    else:
        print("\n❌ Route tests FAILED!")
    
    print("\n" + "=" * 60)
    print("TEST SUMMARY")
    print("=" * 60)
    
    if result.returncode == 0 and result2.returncode == 0:
        print("✅ ALL TESTS PASSED - Backend is production-ready!")
    else:
        print("❌ Some tests failed - review errors above")

if __name__ == '__main__':
    run_tests()
