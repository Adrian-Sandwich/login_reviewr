"""
Test client for Hybrid Risk Scoring API
"""

import requests
import json
import sys

BASE_URL = "http://localhost:5000"


def test_health():
    """Test health endpoint."""
    print("Testing /health...")
    resp = requests.get(f"{BASE_URL}/health")
    print(f"  Status: {resp.status_code}")
    print(f"  Response: {json.dumps(resp.json(), indent=2)}")
    return resp.status_code == 200


def test_info():
    """Test info endpoint."""
    print("\nTesting /info...")
    resp = requests.get(f"{BASE_URL}/info")
    print(f"  Status: {resp.status_code}")
    data = resp.json()
    print(f"  Detectors: {data.get('detectors')}")
    print(f"  Phase: {data.get('phase')}")
    return resp.status_code == 200


def test_single_event():
    """Test scoring a single event."""
    print("\nTesting /score/event...")
    
    event = {
        "timestamp": "2026-04-23T12:34:56Z",
        "source_ip": "192.168.1.100",
        "username": "attacker@example.com",
        "login_result": "failure",
        "http_method": "POST",
        "path": "/oauth/token",
        "status_code": 401,
        "user_agent": "Mozilla/5.0",
        "session_id": "sess_abc123",
        "request_id": "req_xyz789",
    }

    resp = requests.post(f"{BASE_URL}/score/event", json=event)
    print(f"  Status: {resp.status_code}")
    
    if resp.status_code == 200:
        data = resp.json()
        print(f"  Final Score: {data['final_score']:.3f}")
        print(f"  Decision: {data['decision']}")
        print(f"  ML Score: {data['ml_score']:.3f}")
        print(f"  Rules Score: {data['rules_score']:.3f}")
        print(f"  Detectors Fired: {len(data['detectors_fired'])}")
        for d in data['detectors_fired']:
            print(f"    - {d['name']}: {d['score']:.3f}")
    else:
        print(f"  Error: {resp.json()}")
    
    return resp.status_code == 200


def test_batch_events():
    """Test scoring a batch of events."""
    print("\nTesting /score/batch...")
    
    events = [
        {
            "timestamp": "2026-04-23T12:34:56Z",
            "source_ip": f"192.168.1.{i}",
            "username": f"user{i}@example.com",
            "login_result": "success" if i % 2 == 0 else "failure",
            "http_method": "POST",
            "path": "/oauth/token",
            "status_code": 200 if i % 2 == 0 else 401,
            "user_agent": "Mozilla/5.0",
            "session_id": f"sess_{i}",
            "request_id": f"req_{i}",
        }
        for i in range(10)
    ]

    resp = requests.post(f"{BASE_URL}/score/batch", json={"events": events})
    print(f"  Status: {resp.status_code}")
    
    if resp.status_code == 200:
        data = resp.json()
        summary = data['summary']
        print(f"  Total Events: {summary['total_events']}")
        print(f"  Decisions: {summary['decisions']}")
        print(f"  High Risk: {summary['high_risk']}")
        print(f"  Hybrid Mean Score: {summary['hybrid_mean']:.3f}")
    else:
        print(f"  Error: {resp.json()}")
    
    return resp.status_code == 200


if __name__ == "__main__":
    print("="*70)
    print("HYBRID RISK SCORING API - CLIENT TEST")
    print("="*70)
    
    try:
        results = {
            "/health": test_health(),
            "/info": test_info(),
            "/score/event": test_single_event(),
            "/score/batch": test_batch_events(),
        }
        
        print("\n" + "="*70)
        print("TEST RESULTS")
        print("="*70)
        for endpoint, passed in results.items():
            status = "✓ PASS" if passed else "✗ FAIL"
            print(f"  {endpoint:20s} {status}")
        
        all_passed = all(results.values())
        if all_passed:
            print("\n✅ All tests passed!")
            sys.exit(0)
        else:
            print("\n❌ Some tests failed")
            sys.exit(1)
    
    except Exception as e:
        print(f"\n❌ Error: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
