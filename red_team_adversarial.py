#!/usr/bin/env python3
"""
Red-Team / Adversarial Testing
Intenta evadir cada uno de los 10 detectores con eventos cuidadosamente diseñados
"""

import json
import numpy as np
from datetime import datetime, timedelta
from hybrid_scoring import HybridScoringSystem
import logging

logging.basicConfig(level=logging.WARNING)
logger = logging.getLogger(__name__)

print("╔════════════════════════════════════════════════════════════╗")
print("║             RED-TEAM: ADVERSARIAL TESTING                 ║")
print("╚════════════════════════════════════════════════════════════╝\n")

system = HybridScoringSystem(phase=3)

# Test cases diseñados para evadir cada detector
adversarial_scenarios = {
    "1. Credential Stuffing (Slow)": {
        "description": "Intentos distribuidos lento (1 cada 5 min, IPs diferentes)",
        "events": [
            {
                "timestamp": (datetime.now() - timedelta(minutes=i*5)).isoformat(),
                "source_ip": f"203.0.113.{i % 256}",  # IPs diferentes
                "username": f"user_{j % 100}",  # Usuarios diferentes
                "login_result": "failure" if j % 5 != 0 else "success",  # Algunos éxitos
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
        "description": "Muchos intentos contra 1 cuenta, desde 1 IP, espaciados",
        "events": [
            {
                "timestamp": (datetime.now() - timedelta(seconds=i*2)).isoformat(),
                "source_ip": "203.0.113.100",  # IP fija
                "username": "ceo@company.com",  # Target fijo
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
        "description": "Probar 100 cuentas diferentes desde 1 IP en corto tiempo",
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
        "description": "Éxito desde IP/device nuevo, pero usuario tiene actividad reciente",
        # First 4 events are legitimate user history (correctly NOT attacks);
        # only the 5th event (index 4) is the ATO attempt.
        "attack_indices": [4],
        "events": [
            # Actividad normal del usuario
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
            # Éxito sospechoso pero sin otros flags
            {
                "timestamp": datetime.now().isoformat(),
                "source_ip": "203.0.113.201",  # IP nueva
                "username": "john@company.com",
                "login_result": "success",
                "http_method": "POST",
                "path": "/api/login",
                "status_code": 200,
                "user_agent": "Mozilla/5.0 (Windows NT)",  # Device nuevo
                "session_id": "sess_ato",
                "request_id": "req_ato",
            }
        ],
    },

    "5. Bot Activity (Careful)": {
        "description": "Bot con timestamps regulares pero no perfectos, user-agents variados",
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
        "description": "Reutilizar token de sesión válida pero desde IP/device diferente",
        # Event 0 = original legitimate login (the baseline anchor); event 1 = hijack
        "attack_indices": [1],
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
            # Misma sesión desde diferente contexto
            {
                "timestamp": datetime.now().isoformat(),
                "source_ip": "203.0.113.220",  # IP diferente
                "username": "alice@company.com",
                "login_result": "success",
                "http_method": "GET",
                "path": "/api/profile",
                "status_code": 200,
                "user_agent": "curl/7.64",  # Device muy diferente
                "session_id": "token_abc123",  # Token reutilizado
                "request_id": "req_hijack",
            }
        ],
    },

    "7. Geographic Impossibility (Fast Travel)": {
        "description": "Login exitoso desde 2 ciudades a distancia en <1 hora",
        # Event 0 = first login from NYC (legitimate baseline); event 1 = impossible LA
        "attack_indices": [1],
        "events": [
            {
                "timestamp": (datetime.now() - timedelta(minutes=30)).isoformat(),
                "source_ip": "1.2.3.4",  # NYC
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
                "source_ip": "5.6.7.8",  # LA (imposible viajar en 30min)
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
        "description": "User-agent falso pero consistente, exitoso",
        "events": [
            {
                "timestamp": (datetime.now() - timedelta(minutes=i)).isoformat(),
                "source_ip": f"203.0.113.{130 + i % 10}",
                "username": "charlie@company.com",
                "login_result": "success" if i % 10 < 8 else "failure",
                "http_method": "POST",
                "path": "/api/login",
                "status_code": 200 if i % 10 < 8 else 401,
                "user_agent": "Mozilla/5.0 (iPad; CPU OS 13_2_3)",  # Consistente pero falso
                "session_id": f"sess_{i}",
                "request_id": f"req_{i}",
            }
            for i in range(50)
        ],
    },

    "9. Off-Peak Evasion": {
        "description": "Ataques de madrugada (hora poco común pero no imposible)",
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
        "description": "Intentos fallidos variados contra diferentes endpoints, sin patrón obvio",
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

# Ejecutar tests
results = {}

for attack_name, scenario in adversarial_scenarios.items():
    print(f"\n{'='*70}")
    print(f"{attack_name}")
    print(f"{'='*70}")
    print(f"Description: {scenario['description']}")
    print(f"Events: {len(scenario['events'])}")

    try:
        results_df, summary = system.score_events(scenario['events'])

        # Evasion is measured against the ATTACK events only. Some scenarios
        # mix legitimate baseline events (e.g. session hijacking includes the
        # original legitimate login as anchor); counting those as evaded
        # mis-reports a correctly-working system as vulnerable.
        attack_indices = scenario.get("attack_indices",
                                       list(range(len(results_df))))
        attack_rows = results_df.iloc[attack_indices]
        # An attack is "evaded" only when the system took no defensive action
        # (decision == ALLOW). ALERT routes to human review and BLOCK denies
        # outright — both count as detected. CHALLENGE adds friction, also
        # counts as detected.
        evasion_rate = (attack_rows['decision'] == 'ALLOW').sum() / len(attack_rows) * 100
        blocked_count = (attack_rows['decision'].isin(['BLOCK', 'ALERT'])).sum()

        results[attack_name] = {
            "total": len(results_df),
            "attack_events": len(attack_rows),
            "evasion_rate": evasion_rate,
            "blocked": blocked_count,
            "allowed": len(attack_rows) - blocked_count,
            "mean_score": attack_rows['final_score'].mean(),
            "max_score": attack_rows['final_score'].max(),
        }

        print(f"\n✓ Attack events: {len(attack_rows)}/{len(results_df)} (rest = legitimate baseline)")
        print(f"✓ Evasion Rate: {evasion_rate:.1f}% (attack events not detected)")
        print(f"✓ Blocked/Alert: {blocked_count}/{len(attack_rows)}")
        print(f"✓ Mean Score: {attack_rows['final_score'].mean():.3f}")
        print(f"✓ Max Score: {attack_rows['final_score'].max():.3f}")

        if evasion_rate > 50:
            print(f"⚠️  HIGH EVASION RISK - {evasion_rate:.1f}% of attack events evaded detection")

    except Exception as e:
        print(f"❌ Error: {e}")
        results[attack_name] = {"error": str(e)}

# Summary
print(f"\n\n{'='*70}")
print("SUMMARY: RED-TEAM RESULTS")
print(f"{'='*70}\n")

print(f"{'Attack Type':<40} {'Evasion %':<15} {'Risk':<10}")
print("-" * 70)

high_risk = 0
for attack_name, result in results.items():
    if "error" in result:
        print(f"{attack_name:<40} {'ERROR':<15} {'HIGH':<10}")
        high_risk += 1
    else:
        evasion = result["evasion_rate"]
        risk = "🔴 HIGH" if evasion > 50 else "🟡 MEDIUM" if evasion > 20 else "🟢 LOW"
        print(f"{attack_name:<40} {evasion:>6.1f}%{'':<8} {risk:<10}")
        if evasion > 50:
            high_risk += 1

print(f"\n{'='*70}")
print(f"VERDICT: {high_risk}/10 attacks with HIGH evasion risk")
print(f"{'='*70}")

if high_risk == 0:
    print("✅ System is ROBUST - Ready for production")
elif high_risk <= 3:
    print("⚠️  System has GAPS - Recommend Path B (model reweighting)")
else:
    print("🔴 System is VULNERABLE - Recommend Path C (model replacement)")

print()
