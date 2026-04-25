# Hybrid Authentication Risk Scoring API

## Phase 3 Complete - All 10 Detectors Active

### System Architecture

```
Authentication Event
  ↓
Feature Engineering (14 ML features, vectorized)
  ↓
ML Ensemble (70%): IF + LSTM + SVM
  +
Heuristic Rules (30%): 10 Detectors
  - Phase 1 (GREEN): 5 basic detectors (48% weight)
  - Phase 2 (ORANGE): 3 campaign detectors (20% weight)
  - Phase 3 (PURPLE): 2 adversarial detectors (32% weight)
  ↓
Hybrid Score: 0.7×ML + 0.3×Rules
  ↓
Decision: ALLOW | CHALLENGE | ALERT | BLOCK
```

### Starting the API

```bash
# Install dependencies
pip install flask flask-cors pandas numpy scikit-learn torch

# Start API server
python3 api.py
```

Server will start on `http://0.0.0.0:5000`

### Endpoints

#### 1. Health Check
```bash
curl http://localhost:5000/health
```

Response:
```json
{
  "status": "healthy",
  "timestamp": "2026-04-23T12:34:56.123456",
  "system": "Hybrid Authentication Risk Scoring (Phase 3)"
}
```

#### 2. System Information
```bash
curl http://localhost:5000/info
```

Response:
```json
{
  "system": "Hybrid Authentication Risk Scoring",
  "phase": 3,
  "detectors": 10,
  "ml_weight": 0.7,
  "rules_weight": 0.3,
  "decisions": ["ALLOW", "CHALLENGE", "ALERT", "BLOCK"],
  "components": {
    "ml_models": ["Isolation Forest", "LSTM Autoencoder", "One-Class SVM"],
    "detectors": [
      "Credential Stuffing",
      "Brute Force",
      "Account Enumeration",
      "Account Takeover",
      "Session Hijacking",
      "Automated Bot Activity",
      "Distributed Attack Campaign",
      "Password Recovery Abuse",
      "Control Evasion / API Probing",
      "Advanced Session Hijacking / Token Replay"
    ]
  }
}
```

#### 3. Score Single Event
```bash
curl -X POST http://localhost:5000/score/event \
  -H "Content-Type: application/json" \
  -d '{
    "timestamp": "2026-04-23T12:34:56Z",
    "source_ip": "192.168.1.100",
    "username": "user@example.com",
    "login_result": "success",
    "http_method": "POST",
    "path": "/oauth/token",
    "status_code": 200,
    "user_agent": "Mozilla/5.0",
    "session_id": "sess_abc123",
    "request_id": "req_xyz789"
  }'
```

Response:
```json
{
  "final_score": 0.385,
  "decision": "CHALLENGE",
  "ml_score": 0.450,
  "rules_score": 0.180,
  "detectors_fired": [
    {
      "name": "Session Hijacking",
      "score": 1.0,
      "weight": 0.08,
      "reason": "..."
    },
    {
      "name": "Distributed Attack Campaign",
      "score": 0.8,
      "weight": 0.10,
      "reason": "..."
    }
  ],
  "event": {
    "username": "user@example.com",
    "source_ip": "192.168.1.100",
    "timestamp": "2026-04-23T12:34:56Z",
    "login_result": "success"
  },
  "timestamp": "2026-04-23T12:34:57.123456"
}
```

#### 4. Score Batch of Events
```bash
curl -X POST http://localhost:5000/score/batch \
  -H "Content-Type: application/json" \
  -d '{
    "events": [
      {
        "timestamp": "2026-04-23T12:34:56Z",
        "source_ip": "192.168.1.100",
        "username": "user1@example.com",
        "login_result": "success",
        "http_method": "POST",
        "path": "/oauth/token",
        "status_code": 200,
        "user_agent": "Mozilla/5.0",
        "session_id": "sess_1",
        "request_id": "req_1"
      },
      {
        "timestamp": "2026-04-23T12:34:57Z",
        "source_ip": "192.168.1.101",
        "username": "user2@example.com",
        "login_result": "failure",
        "http_method": "POST",
        "path": "/oauth/token",
        "status_code": 401,
        "user_agent": "Mozilla/5.0",
        "session_id": "sess_2",
        "request_id": "req_2"
      }
    ]
  }'
```

Response:
```json
{
  "summary": {
    "total_events": 2,
    "decisions": {
      "ALLOW": 0,
      "CHALLENGE": 1,
      "ALERT": 1,
      "BLOCK": 0
    },
    "high_risk": 1,
    "blocked_count": 0,
    "ml_mean_score": 0.512,
    "rules_mean_score": 0.107,
    "hybrid_mean_score": 0.403
  },
  "results": [
    {
      "final_score": 0.368,
      "decision": "CHALLENGE",
      "ml_score": 0.450,
      "rules_score": 0.180,
      "detectors_fired": [...]
    },
    {
      "final_score": 0.638,
      "decision": "ALERT",
      "ml_score": 0.750,
      "rules_score": 0.312,
      "detectors_fired": [...]
    }
  ],
  "timestamp": "2026-04-23T12:34:58.123456"
}
```

### Testing

```bash
# Run test client (API must be running in another terminal)
python3 test_api_client.py
```

Expected output:
```
======================================================================
HYBRID RISK SCORING API - CLIENT TEST
======================================================================
Testing /health...
  Status: 200
  Response: {...}

Testing /info...
  Status: 200
  ...

Testing /score/event...
  Status: 200
  ...

Testing /score/batch...
  Status: 200
  ...

======================================================================
TEST RESULTS
======================================================================
  /health              ✓ PASS
  /info                ✓ PASS
  /score/event         ✓ PASS
  /score/batch         ✓ PASS

✅ All tests passed!
```

### Detectors

#### Phase 1 (GREEN) - Single Events
1. **Credential Stuffing** - Distributed IPs, many users, some successes (10%)
2. **Brute Force** - Single IP, high failures on one account (10%)
3. **Account Enumeration** - High username diversity, mostly failures (8%)
4. **Account Takeover** - Failures → Success, new device/location (12%)
5. **Session Hijacking** - Same account from different IPs <1min (8%)

#### Phase 2 (ORANGE) - Campaign Patterns
6. **Automated Bot Activity** - High velocity, consistent patterns (9%)
7. **Distributed Attack Campaign** - Multiple IPs, synchronized, same target (10%)
8. **Password Recovery Abuse** - Rapid recovery requests, multi-IP (9%)

#### Phase 3 (PURPLE) - Adversarial Evasion
9. **Control Evasion / API Probing** - Unusual endpoints, suspicious methods (7%)
10. **Token Replay** - Session reuse across IPs, device confusion (8%)

### Decision Thresholds

| Score Range | Decision  | Action |
|-------------|-----------|--------|
| 0.0 - 0.3   | ALLOW     | Permit login |
| 0.3 - 0.6   | CHALLENGE | Require MFA/verification |
| 0.6 - 0.8   | ALERT     | Human review recommended |
| 0.8 - 1.0   | BLOCK     | Deny access |

### Performance

- Per-event latency: ~0.75ms
- Throughput: >1,300 events/second
- Memory: ~70MB (models + context)

### Monitoring

Check `/info` to verify:
- System is running
- All 10 detectors are loaded
- Phase level matches expectations

