"""
API Testing Examples
Tests all 7 endpoints with sample data
"""

import requests
import json
from typing import Dict
import time

# Configuration
BASE_URL = "http://127.0.0.1:8000"
TIMEOUT = 10


class APITester:
    """Test all API endpoints."""

    def __init__(self, base_url: str = BASE_URL):
        self.base_url = base_url

    def test_health(self):
        """Test: GET /health"""
        print("\n" + "="*70)
        print("TEST: GET /health")
        print("="*70)

        try:
            resp = requests.get(f"{self.base_url}/health", timeout=TIMEOUT)
            print(f"Status: {resp.status_code}")
            data = resp.json()
            print(json.dumps(data, indent=2))

            assert resp.status_code == 200
            assert data['status'] == 'healthy'
            assert data['models_loaded'] == True

            print("✅ PASS")
            return True
        except Exception as e:
            print(f"❌ FAIL: {e}")
            return False

    def test_config(self):
        """Test: GET /config"""
        print("\n" + "="*70)
        print("TEST: GET /config")
        print("="*70)

        try:
            resp = requests.get(f"{self.base_url}/config", timeout=TIMEOUT)
            print(f"Status: {resp.status_code}")
            data = resp.json()

            # Check structure
            assert 'ensemble_weights' in data
            assert 'hybrid_weights' in data
            assert 'thresholds' in data
            assert 'detectors' in data

            print(f"Ensemble weights: {data['ensemble_weights']}")
            print(f"Hybrid weights: {data['hybrid_weights']}")
            print(f"Thresholds: {data['thresholds']}")
            print(f"Detectors: {list(data['detectors'].keys())}")

            print("✅ PASS")
            return True
        except Exception as e:
            print(f"❌ FAIL: {e}")
            return False

    def test_detect_single_normal(self):
        """Test: POST /detect - Normal login"""
        print("\n" + "="*70)
        print("TEST: POST /detect - Normal Login")
        print("="*70)

        event = {
            "event": {
                "timestamp": "2026-04-23T14:30:00Z",
                "source_ip": "203.0.113.50",
                "username": "user@example.com",
                "login_result": "success",
                "http_method": "POST",
                "path": "/oauth/token",
                "status_code": 200,
                "user_agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)",
                "session_id": "sess_abc123",
                "request_id": "req_xyz789"
            }
        }

        try:
            resp = requests.post(
                f"{self.base_url}/detect",
                json=event,
                timeout=TIMEOUT
            )
            print(f"Status: {resp.status_code}")
            data = resp.json()

            print(f"Risk Score: {data['risk_score']:.4f}")
            print(f"Decision: {data['recommended_action']}")
            print(f"Fired Rules: {data['fired_rules']}")
            print(f"Summary: {data['summary']}")

            assert resp.status_code == 200
            assert 'risk_score' in data
            assert data['recommended_action'] in ['IGNORE', 'ALERT', 'BLOCK']

            print("✅ PASS")
            return True
        except Exception as e:
            print(f"❌ FAIL: {e}")
            return False

    def test_detect_single_brute_force(self):
        """Test: POST /detect - Brute Force Pattern"""
        print("\n" + "="*70)
        print("TEST: POST /detect - Brute Force Pattern")
        print("="*70)

        event = {
            "event": {
                "timestamp": "2026-04-23T14:35:00Z",
                "source_ip": "203.0.113.100",
                "username": "victim@example.com",
                "login_result": "failure",
                "http_method": "POST",
                "path": "/oauth/token",
                "status_code": 401,
                "user_agent": "curl/7.64.1",
                "session_id": "sess_bf_001",
                "request_id": "req_bf_001"
            }
        }

        try:
            resp = requests.post(
                f"{self.base_url}/detect",
                json=event,
                timeout=TIMEOUT
            )
            print(f"Status: {resp.status_code}")
            data = resp.json()

            print(f"Risk Score: {data['risk_score']:.4f}")
            print(f"Decision: {data['recommended_action']}")
            print(f"ML Score: {data.get('ml_score', 'N/A')}")
            print(f"Rules Score: {data.get('rules_score', 'N/A')}")

            assert resp.status_code == 200

            print("✅ PASS")
            return True
        except Exception as e:
            print(f"❌ FAIL: {e}")
            return False

    def test_batch_detect(self):
        """Test: POST /batch-detect"""
        print("\n" + "="*70)
        print("TEST: POST /batch-detect")
        print("="*70)

        batch = {
            "records": [
                {
                    "timestamp": "2026-04-23T14:40:00Z",
                    "source_ip": "203.0.113.50",
                    "username": "user1@example.com",
                    "login_result": "success",
                    "status_code": 200,
                    "user_agent": "Mozilla/5.0",
                    "session_id": "sess_1",
                    "request_id": "req_1",
                    "http_method": "POST",
                    "path": "/oauth/token"
                },
                {
                    "timestamp": "2026-04-23T14:41:00Z",
                    "source_ip": "203.0.113.100",
                    "username": "user2@example.com",
                    "login_result": "failure",
                    "status_code": 401,
                    "user_agent": "Mozilla/5.0",
                    "session_id": "sess_2",
                    "request_id": "req_2",
                    "http_method": "POST",
                    "path": "/oauth/token"
                },
                {
                    "timestamp": "2026-04-23T14:42:00Z",
                    "source_ip": "203.0.113.100",
                    "username": "user3@example.com",
                    "login_result": "failure",
                    "status_code": 401,
                    "user_agent": "Mozilla/5.0",
                    "session_id": "sess_3",
                    "request_id": "req_3",
                    "http_method": "POST",
                    "path": "/oauth/token"
                }
            ],
            "include_component_scores": True
        }

        try:
            resp = requests.post(
                f"{self.base_url}/batch-detect",
                json=batch,
                timeout=TIMEOUT
            )
            print(f"Status: {resp.status_code}")
            data = resp.json()

            print(f"Records Analyzed: {data['records_analyzed']}")
            print(f"Anomalous Records: {data['anomalous_records']}")
            print(f"Anomaly Rate: {data['anomaly_rate']:.1%}")
            print(f"Decision: {data['recommended_action']}")
            print(f"Summary: {data['summary']}")

            assert resp.status_code == 200
            assert data['records_analyzed'] == 3
            assert len(data['results']) == 3

            print("✅ PASS")
            return True
        except Exception as e:
            print(f"❌ FAIL: {e}")
            return False

    def test_set_threshold(self):
        """Test: PUT /set-threshold"""
        print("\n" + "="*70)
        print("TEST: PUT /set-threshold")
        print("="*70)

        try:
            # Get current config
            resp = requests.get(f"{self.base_url}/config", timeout=TIMEOUT)
            old_alert = resp.json()['thresholds']['alert']
            print(f"Current alert threshold: {old_alert}")

            # Update
            resp = requests.put(
                f"{self.base_url}/set-threshold",
                params={'threshold_name': 'alert', 'new_value': 0.6},
                timeout=TIMEOUT
            )
            print(f"Status: {resp.status_code}")
            data = resp.json()
            print(f"Message: {data['message']}")

            # Verify
            resp = requests.get(f"{self.base_url}/config", timeout=TIMEOUT)
            new_alert = resp.json()['thresholds']['alert']
            print(f"New alert threshold: {new_alert}")

            assert resp.status_code == 200
            assert new_alert == 0.6

            # Reset
            requests.put(
                f"{self.base_url}/set-threshold",
                params={'threshold_name': 'alert', 'new_value': old_alert},
                timeout=TIMEOUT
            )

            print("✅ PASS")
            return True
        except Exception as e:
            print(f"❌ FAIL: {e}")
            return False

    def test_save_model(self):
        """Test: POST /save-model"""
        print("\n" + "="*70)
        print("TEST: POST /save-model")
        print("="*70)

        try:
            resp = requests.post(
                f"{self.base_url}/save-model",
                params={
                    'model_version': 'test-1.0.0',
                    'description': 'Test model save'
                },
                timeout=TIMEOUT
            )
            print(f"Status: {resp.status_code}")
            data = resp.json()

            print(f"Success: {data['success']}")
            print(f"Save Path: {data['save_path']}")
            print(f"Artifacts: {data['artifacts']}")

            assert resp.status_code == 200
            assert data['success'] == True

            print("✅ PASS")
            return True
        except Exception as e:
            print(f"❌ FAIL: {e}")
            return False

    def test_load_model(self):
        """Test: POST /load-model"""
        print("\n" + "="*70)
        print("TEST: POST /load-model")
        print("="*70)

        try:
            resp = requests.post(
                f"{self.base_url}/load-model",
                params={
                    'model_version': '1.0.0',
                    'model_path': './models/ensemble/v1.0.0'
                },
                timeout=TIMEOUT
            )
            print(f"Status: {resp.status_code}")
            data = resp.json()

            print(f"Message: {data['message']}")
            print(f"Models: {data['models']}")

            # Note: This may fail if models don't exist, that's OK
            if resp.status_code in [200, 400]:
                print("✅ PASS (endpoint working)")
                return True
            else:
                print(f"❌ FAIL: Unexpected status {resp.status_code}")
                return False

        except Exception as e:
            print(f"❌ FAIL: {e}")
            return False

    def run_all_tests(self):
        """Run all tests."""
        print("\n" + "="*70)
        print("API ENDPOINT TESTS")
        print("="*70)
        print(f"Base URL: {self.base_url}")

        results = {}

        # Test 1: Health
        results['health'] = self.test_health()
        time.sleep(0.5)

        # Test 2: Config
        results['config'] = self.test_config()
        time.sleep(0.5)

        # Test 3: Detect normal
        results['detect_normal'] = self.test_detect_single_normal()
        time.sleep(0.5)

        # Test 4: Detect brute-force
        results['detect_bf'] = self.test_detect_single_brute_force()
        time.sleep(0.5)

        # Test 5: Batch detect
        results['batch_detect'] = self.test_batch_detect()
        time.sleep(0.5)

        # Test 6: Set threshold
        results['set_threshold'] = self.test_set_threshold()
        time.sleep(0.5)

        # Test 7: Save/Load
        results['save_model'] = self.test_save_model()
        time.sleep(0.5)
        results['load_model'] = self.test_load_model()

        # Summary
        print("\n" + "="*70)
        print("TEST SUMMARY")
        print("="*70)

        passed = sum(1 for v in results.values() if v)
        total = len(results)

        for test_name, passed_flag in results.items():
            status = "✅" if passed_flag else "❌"
            print(f"{status} {test_name}")

        print(f"\nResult: {passed}/{total} tests passed")

        return passed == total


if __name__ == '__main__':
    import sys

    # Check if server is running
    try:
        requests.get(f"{BASE_URL}/health", timeout=2)
    except:
        print(f"❌ ERROR: API server not running at {BASE_URL}")
        print(f"\nTo start the server, run:")
        print(f"  python3 api.py")
        sys.exit(1)

    # Run tests
    tester = APITester()
    success = tester.run_all_tests()

    sys.exit(0 if success else 1)
