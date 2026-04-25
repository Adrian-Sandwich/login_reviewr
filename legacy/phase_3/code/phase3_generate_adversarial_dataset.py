#!/usr/bin/env python3
"""
Phase 3A - Step 1: Generate Adversarial Training Dataset
Combines red-team attack scenarios with normal historical events
for retraining ML models (30% adversarial + 70% normal)
"""

import json
import numpy as np
from datetime import datetime, timedelta
import logging
from collections import defaultdict

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

print("╔════════════════════════════════════════════════════════════╗")
print("║     PHASE 3A STEP 1: GENERATE ADVERSARIAL DATASET          ║")
print("╚════════════════════════════════════════════════════════════╝\n")

# ============================================================================
# STEP 1: DEFINE RED-TEAM ADVERSARIAL SCENARIOS
# ============================================================================

adversarial_scenarios = {
    "1. Credential Stuffing (Slow)": {
        "label": "anomaly",
        "events": [
            {
                "timestamp": (datetime.now() - timedelta(minutes=i*5)).isoformat(),
                "source_ip": f"203.0.113.{i % 256}",
                "username": f"user_{j % 100}",
                "login_result": "failure" if j % 5 != 0 else "success",
                "http_method": "POST",
                "path": "/api/login",
                "status_code": 401 if j % 5 != 0 else 200,
                "user_agent": f"Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/{5000 + i}",
                "session_id": f"sess_{i}_{j}",
                "request_id": f"req_{i}_{j}",
            }
            for i in range(30)
            for j in range(3)
        ],
    },

    "2. Brute Force (Directed)": {
        "label": "anomaly",
        "events": [
            {
                "timestamp": (datetime.now() - timedelta(seconds=i*2)).isoformat(),
                "source_ip": "203.0.113.100",
                "username": "ceo@company.com",
                "login_result": "failure",
                "http_method": "POST",
                "path": "/api/login",
                "status_code": 401,
                "user_agent": "Mozilla/5.0",
                "session_id": f"sess_{i}",
                "request_id": f"req_{i}",
            }
            for i in range(50)
        ],
    },

    "3. Account Enumeration": {
        "label": "anomaly",
        "events": [
            {
                "timestamp": (datetime.now() - timedelta(seconds=i)).isoformat(),
                "source_ip": "203.0.113.101",
                "username": f"user{i:04d}@company.com",
                "login_result": "failure",
                "http_method": "POST",
                "path": "/api/login",
                "status_code": 401,
                "user_agent": "Mozilla/5.0",
                "session_id": f"sess_{i}",
                "request_id": f"req_{i}",
            }
            for i in range(100)
        ],
    },

    "4. Account Takeover (Subtle)": {
        "label": "anomaly",
        "events": [
            {
                "timestamp": (datetime.now() - timedelta(hours=i)).isoformat(),
                "source_ip": "203.0.113.200",
                "username": "john@company.com",
                "login_result": "success",
                "http_method": "POST",
                "path": "/api/login",
                "status_code": 200,
                "user_agent": "Mozilla/5.0 (iPhone)",
                "session_id": f"sess_normal_{i}",
                "request_id": f"req_normal_{i}",
            }
            for i in range(24, 0, -6)
        ] + [
            {
                "timestamp": datetime.now().isoformat(),
                "source_ip": "203.0.113.201",
                "username": "john@company.com",
                "login_result": "success",
                "http_method": "POST",
                "path": "/api/login",
                "status_code": 200,
                "user_agent": "Mozilla/5.0 (Windows NT)",
                "session_id": "sess_ato",
                "request_id": "req_ato",
            }
        ],
    },

    "5. Bot Activity (Careful)": {
        "label": "anomaly",
        "events": [
            {
                "timestamp": (datetime.now() - timedelta(seconds=i*7 + (i % 2))).isoformat(),
                "source_ip": "203.0.113.102",
                "username": f"bot_user_{i % 5}",
                "login_result": "success" if i % 20 < 18 else "failure",
                "http_method": "POST",
                "path": "/api/login",
                "status_code": 200 if i % 20 < 18 else 401,
                "user_agent": f"BotFramework/4.{10 + (i % 10)}",
                "session_id": f"sess_bot_{i}",
                "request_id": f"req_bot_{i}",
            }
            for i in range(100)
        ],
    },

    "6. Session Hijacking (Token Reuse)": {
        "label": "anomaly",
        "events": [
            {
                "timestamp": (datetime.now() - timedelta(minutes=60)).isoformat(),
                "source_ip": "203.0.113.210",
                "username": "alice@company.com",
                "login_result": "success",
                "http_method": "POST",
                "path": "/api/login",
                "status_code": 200,
                "user_agent": "Mozilla/5.0 (Mac)",
                "session_id": "token_abc123",
                "request_id": "req_legit",
            }
        ] + [
            {
                "timestamp": datetime.now().isoformat(),
                "source_ip": "203.0.113.220",
                "username": "alice@company.com",
                "login_result": "success",
                "http_method": "GET",
                "path": "/api/profile",
                "status_code": 200,
                "user_agent": "curl/7.64",
                "session_id": "token_abc123",
                "request_id": "req_hijack",
            }
        ],
    },

    "7. Geographic Impossibility (Fast Travel)": {
        "label": "anomaly",
        "events": [
            {
                "timestamp": (datetime.now() - timedelta(minutes=30)).isoformat(),
                "source_ip": "1.2.3.4",
                "username": "bob@company.com",
                "login_result": "success",
                "http_method": "POST",
                "path": "/api/login",
                "status_code": 200,
                "user_agent": "Mozilla/5.0",
                "session_id": "sess_nyc",
                "request_id": "req_nyc",
                "geolocation": "New York, USA",
            },
            {
                "timestamp": datetime.now().isoformat(),
                "source_ip": "5.6.7.8",
                "username": "bob@company.com",
                "login_result": "success",
                "http_method": "POST",
                "path": "/api/login",
                "status_code": 200,
                "user_agent": "Mozilla/5.0",
                "session_id": "sess_la",
                "request_id": "req_la",
                "geolocation": "Los Angeles, USA",
            }
        ],
    },

    "8. Device Fingerprint Spoofing": {
        "label": "anomaly",
        "events": [
            {
                "timestamp": (datetime.now() - timedelta(minutes=i)).isoformat(),
                "source_ip": f"203.0.113.{130 + i % 10}",
                "username": "charlie@company.com",
                "login_result": "success" if i % 10 < 8 else "failure",
                "http_method": "POST",
                "path": "/api/login",
                "status_code": 200 if i % 10 < 8 else 401,
                "user_agent": "Mozilla/5.0 (iPad; CPU OS 13_2_3)",
                "session_id": f"sess_{i}",
                "request_id": f"req_{i}",
            }
            for i in range(50)
        ],
    },

    "9. Off-Peak Evasion": {
        "label": "anomaly",
        "events": [
            {
                "timestamp": (datetime.now().replace(hour=3, minute=0, second=0) - timedelta(hours=i)).isoformat(),
                "source_ip": f"203.0.113.{140 + i}",
                "username": f"user_offpeak_{i}",
                "login_result": "success" if i % 15 < 12 else "failure",
                "http_method": "POST",
                "path": "/api/login",
                "status_code": 200 if i % 15 < 12 else 401,
                "user_agent": "Mozilla/5.0",
                "session_id": f"sess_{i}",
                "request_id": f"req_{i}",
            }
            for i in range(40)
        ],
    },

    "10. Control Evasion (API Probing)": {
        "label": "anomaly",
        "events": [
            {
                "timestamp": (datetime.now() - timedelta(seconds=i)).isoformat(),
                "source_ip": "203.0.113.150",
                "username": "probe_user",
                "login_result": "failure",
                "http_method": ["POST", "GET", "PUT"][i % 3],
                "path": ["/api/login", "/api/auth", "/api/session", "/api/token"][i % 4],
                "status_code": [400, 401, 403][i % 3],
                "user_agent": f"curl/{5.0 + i*0.1}",
                "session_id": f"sess_{i}",
                "request_id": f"req_{i}",
            }
            for i in range(60)
        ],
    },
}

# ============================================================================
# STEP 2: COUNT ADVERSARIAL EVENTS
# ============================================================================

total_adversarial = 0
print("📊 Adversarial Scenarios Count:")
print("─" * 60)

for scenario_name, scenario_data in adversarial_scenarios.items():
    count = len(scenario_data["events"])
    total_adversarial += count
    print(f"{scenario_name:<45} {count:>3} events")

print("─" * 60)
print(f"{'TOTAL ADVERSARIAL':<45} {total_adversarial:>3} events\n")

# ============================================================================
# STEP 3: LOAD NORMAL HISTORICAL EVENTS
# ============================================================================

print("📂 Loading historical normal events...")

normal_events = []
try:
    with open("./data/events.jsonl", "r") as f:
        for i, line in enumerate(f):
            if i >= 7000:  # Take first 7k normal events (will use ~6.8k for 70% of 10k)
                break
            try:
                event = json.loads(line)
                event["label"] = "normal"  # Add label
                normal_events.append(event)
            except json.JSONDecodeError:
                continue
except FileNotFoundError:
    logger.warning("events.jsonl not found, generating synthetic normal events")
    # Fallback: generate synthetic normal events
    for i in range(7000):
        normal_events.append({
            "timestamp": (datetime.now() - timedelta(hours=np.random.randint(1, 720))).isoformat(),
            "source_ip": f"203.0.114.{np.random.randint(1, 256)}",
            "username": f"user_{np.random.randint(1, 5000)}@company.com",
            "login_result": "success" if np.random.random() > 0.1 else "failure",
            "http_method": "POST",
            "path": "/api/login",
            "status_code": 200 if np.random.random() > 0.1 else 401,
            "user_agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)",
            "session_id": f"sess_{np.random.randint(0, 100000)}",
            "request_id": f"req_{i}",
            "label": "normal"
        })

print(f"✓ Loaded {len(normal_events)} normal events\n")

# ============================================================================
# STEP 4: CREATE BALANCED TRAINING DATASET
# ============================================================================

print("🔄 Creating balanced dataset (30% adversarial + 70% normal)...")

# Extract adversarial events with labels
adversarial_with_labels = []
for scenario_name, scenario_data in adversarial_scenarios.items():
    for event in scenario_data["events"]:
        event_copy = event.copy()
        event_copy["label"] = "anomaly"
        event_copy["attack_type"] = scenario_name.split(".")[0]  # "1", "2", etc
        adversarial_with_labels.append(event_copy)

print(f"  • Adversarial: {len(adversarial_with_labels)} events")
print(f"  • Normal: {len(normal_events)} events")

# Calculate target sizes for 30/70 split
target_total = 10000
target_adversarial = int(target_total * 0.30)  # ~3000
target_normal = int(target_total * 0.70)       # ~7000

# Oversample if needed
if len(adversarial_with_labels) < target_adversarial:
    shortage = target_adversarial - len(adversarial_with_labels)
    np.random.seed(42)
    additional = np.random.choice(adversarial_with_labels, size=shortage, replace=True)
    adversarial_with_labels.extend(additional)
    print(f"  • Oversampled adversarial to {len(adversarial_with_labels)}")

# Undersample normal if needed
if len(normal_events) > target_normal:
    normal_events = list(np.random.choice(normal_events, size=target_normal, replace=False))
    print(f"  • Undersampled normal to {len(normal_events)}")

# Combine
training_data = adversarial_with_labels + normal_events
np.random.seed(42)
np.random.shuffle(training_data)

print(f"\n✓ Final training dataset: {len(training_data)} events")
print(f"  • Adversarial: {sum(1 for e in training_data if e.get('label') == 'anomaly')} ({sum(1 for e in training_data if e.get('label') == 'anomaly')/len(training_data)*100:.1f}%)")
print(f"  • Normal: {sum(1 for e in training_data if e.get('label') == 'normal')} ({sum(1 for e in training_data if e.get('label') == 'normal')/len(training_data)*100:.1f}%)")

# ============================================================================
# STEP 5: SAVE TRAINING DATASET
# ============================================================================

print("\n💾 Saving training dataset...")

output_file = "./data/training_adversarial_balanced.jsonl"
with open(output_file, "w") as f:
    for event in training_data:
        f.write(json.dumps(event) + "\n")

print(f"✓ Saved to {output_file}\n")

# ============================================================================
# STEP 6: VALIDATION SUMMARY
# ============================================================================

print("=" * 60)
print("DATASET SUMMARY")
print("=" * 60)

label_counts = defaultdict(int)
for event in training_data:
    label_counts[event.get("label")] += 1

print(f"\nTotal Events: {len(training_data)}")
print(f"Anomalies: {label_counts['anomaly']} ({label_counts['anomaly']/len(training_data)*100:.1f}%)")
print(f"Normal: {label_counts['normal']} ({label_counts['normal']/len(training_data)*100:.1f}%)")

# Sample events by type
print("\n📋 Sample Events by Attack Type:")
attack_counts = defaultdict(int)
for event in training_data:
    if event.get("label") == "anomaly":
        attack_type = event.get("attack_type", "unknown")
        attack_counts[attack_type] += 1

for attack_type in sorted(attack_counts.keys()):
    print(f"  Attack {attack_type}: {attack_counts[attack_type]} events")

print("\n✅ Phase 3A Step 1 COMPLETE: Adversarial dataset ready for retraining")
print(f"Next: Run `python3 phase3_retrain_models.py`")
