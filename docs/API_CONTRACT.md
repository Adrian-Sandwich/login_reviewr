# API Contract — Hybrid Authentication Risk Scoring

Authoritative payload reference for the production REST API. All examples
below are validated against the running container (`mp-risk-scorer:latest`,
Phase 4.5).

- **Base URL (local Docker):** `http://localhost:5000`
- **Content-Type:** `application/json`
- **Auth:** none (open for demo)

---

## Endpoints

| Method | Path | Purpose |
|---|---|---|
| `GET`  | `/health`         | Liveness probe |
| `GET`  | `/info`           | System metadata + request schema (self-documenting) |
| `GET`  | `/config`         | Detector list + threshold values |
| `POST` | `/score/event`    | Score a single authentication event |
| `POST` | `/score/batch`    | Score up to 1000 events with shared temporal context |
| `PUT`  | `/set-threshold`  | Override decision thresholds at runtime |
| `POST` | `/save-model`     | Persist current ensemble to disk |
| `POST` | `/load-model`     | Reload ensemble from disk |

---

## Single vs batch — read this first

Most detectors that matter (Brute Force, Geolocation Velocity, Session
Fingerprint Violation, Account Attempt Velocity, Account Takeover) build
state from the **temporal context across events in the same request**.

- **`/score/event`**: scores one event in isolation. Temporal detectors
  see empty history → most return `ALLOW` even for clearly malicious
  inputs. Use only for individual lookups when no related events exist.
- **`/score/batch`**: builds a shared detection context from the events
  array. This is what reveals the system's actual detection behavior and
  what should be used to evaluate it.

If you only test `/score/event`, you will get the wrong impression of the
system's accuracy. Always include `/score/batch` in evaluation.

---

## Request schema

### Required fields (10)

| Field | Type | Validation rule | Example |
|---|---|---|---|
| `timestamp` | string | ISO 8601 (parseable by `pandas.to_datetime`) | `"2026-04-26T22:50:00Z"` |
| `source_ip` | string | Valid IPv4 or IPv6 (strict — rejects malformed addresses) | `"203.0.113.45"` |
| `username` | string | 1-256 chars; email format or alphanumeric | `"alice@example.com"` |
| `login_result` | string | `"success"` or `"failure"` (case-insensitive, normalized to lowercase) | `"success"` |
| `http_method` | string | One of: `GET`, `POST`, `PUT`, `DELETE`, `PATCH`, `OPTIONS`, `HEAD` | `"POST"` |
| `path` | string | Must start with `/` | `"/login"` |
| `status_code` | int | 100-599 | `200` |
| `user_agent` | string | Non-empty | `"Mozilla/5.0 ..."` |
| `session_id` | string | Non-empty | `"sess_abc123"` |
| `request_id` | string | Non-empty | `"req_001"` |

### Optional fields

| Field | Type | Used by |
|---|---|---|
| `geolocation` | string | `Geolocation Velocity` detector (impossible-travel). Format is free-form; suggested: ISO country/region codes like `"MX-CDMX"`, `"RU-MOW"`. Same value for two events from the same place. |
| `rtt_ms` | float | Validated (must be 0 ≤ `rtt_ms` ≤ 1×10⁷) but not currently consumed by any detector. Reserved for future latency-based features. |

Any additional fields are ignored.

---

## Response schema

### `/score/event`

```json
{
  "final_score": 0.0814,
  "decision": "ALLOW",
  "ml_score": 0.1564,
  "rules_score": 0.0315,
  "detectors_fired": [
    {"name": "Automated Bot Activity", "score": 0.31, "reason": "velocity=0.2/min, consistent=True, rapid=False"},
    {"name": "Distributed Attack Campaign", "score": 0.15, "reason": "0 IPs targeting alice@example.com, ..."}
  ],
  "timestamp": "2026-04-26T22:56:58.152551"
}
```

| Field | Meaning |
|---|---|
| `final_score` | Hybrid risk score in [0, 1]. Higher = more anomalous. |
| `decision` | One of `ALLOW` · `CHALLENGE` · `ALERT` · `BLOCK`. |
| `ml_score` | Output of the ML ensemble (IF + LSTM + GB). |
| `rules_score` | Output of the heuristic engine after tier-based aggregation. |
| `detectors_fired` | List of detectors with non-zero score. `reason` is human-readable. |

### `/score/batch`

```json
{
  "summary": {
    "total_events": 2,
    "decisions": {"ALLOW": 1, "BLOCK": 1},
    "high_risk": 1,
    "ml_mean": 0.1727,
    "rules_mean": 0.4583,
    "hybrid_mean": 0.4445
  },
  "results": [ /* same shape as /score/event, one per input event, in input order */ ]
}
```

### Decision thresholds

Final score → decision is decided by the dynamic weighting regime that
fired (Tier-1, Tier-2, or Default). Defaults:

| Regime | ML weight | Rules weight | Alert ≥ | Block ≥ |
|---|---|---|---|---|
| Tier-1 (Session FP / Geo Velocity / Account Attempt Velocity ≥ 0.7) | 0.15 | 0.85 | 0.25 | 0.55 |
| Tier-2 (any rules score > 0.7, no Tier-1) | 0.25 | 0.75 | 0.35 | 0.65 |
| Default (no strong signal) | 0.40 | 0.60 | 0.40 | 0.70 |

Hit `GET /info` for the live values.

---

## Error responses

| Status | Body | Cause |
|---|---|---|
| `400` | `{"error": "No JSON body"}` | Missing or non-JSON request body |
| `400` | `{"error": "Validation error: Missing required fields: {...}"}` | One or more of the 10 required fields absent |
| `400` | `{"error": "Validation error: Invalid IP address: ..."}` | `source_ip` failed strict IPv4/IPv6 parse |
| `400` | `{"error": "Validation error: login_result must be 'success' or 'failure', got: ..."}` | `login_result` not in allowed values |
| `400` | `{"error": "'events' must be non-empty"}` | `/score/batch` with empty array |
| `413` | `{"error": "Too many events (max 1000)"}` | Batch size > 1000 |
| `503` | `{"error": "System not initialized"}` | Models failed to load at startup (check container logs) |
| `500` | `{"error": "..."}` | Unhandled internal error (check container logs) |

All validation errors include the offending field name in the message
when available. Errors are surfaced verbatim from
`preprocessing.InputValidator`.

---

## Working examples

### 1. Health probe

```bash
curl http://localhost:5000/health
```

Expected:
```json
{"status":"healthy","system":"Hybrid Risk Scoring (Phase 3)","timestamp":"..."}
```

### 2. Self-discovery — schema & weight regimes

```bash
curl http://localhost:5000/info | jq
```

### 3. Score a single legitimate event → `ALLOW`

```bash
curl -X POST http://localhost:5000/score/event \
  -H "Content-Type: application/json" \
  -d '{
    "timestamp": "2026-04-26T22:50:00Z",
    "source_ip": "8.8.8.8",
    "username": "alice@example.com",
    "login_result": "success",
    "http_method": "POST",
    "path": "/login",
    "status_code": 200,
    "user_agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
    "session_id": "sess_abc123",
    "request_id": "req_001"
  }'
```

Expected: `decision: ALLOW`, `final_score` low (≈ 0.05-0.15;
fluctuates between calls because of ML-side non-determinism — see
[Notes for evaluators](#notes-for-evaluators)).

### 4. Session-hijack scenario (batch) → `BLOCK` on event 2

Same `session_id` reused from a different country with a different
user-agent 30 seconds later.

```bash
curl -X POST http://localhost:5000/score/batch \
  -H "Content-Type: application/json" \
  -d '{
    "events": [
      {
        "timestamp": "2026-04-26T22:50:00Z",
        "source_ip": "203.0.113.45",
        "username": "victim@example.com",
        "login_result": "success",
        "http_method": "POST",
        "path": "/login",
        "status_code": 200,
        "user_agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15) AppleWebKit/605.1.15",
        "session_id": "sess_legit",
        "request_id": "req_001",
        "geolocation": "MX-CDMX"
      },
      {
        "timestamp": "2026-04-26T22:50:30Z",
        "source_ip": "45.142.214.123",
        "username": "victim@example.com",
        "login_result": "success",
        "http_method": "POST",
        "path": "/login",
        "status_code": 200,
        "user_agent": "curl/7.81.0",
        "session_id": "sess_legit",
        "request_id": "req_002",
        "geolocation": "RU-MOW"
      }
    ]
  }'
```

Expected on event 2:
- `decision: BLOCK`, `final_score ≈ 0.75`
- Detectors fired: `Session Fingerprint Violation` 1.0, `Geolocation Velocity` 1.0,
  `Account Takeover` 0.85

This is the canonical end-to-end demonstration the system works.

### 5. Brute-force scenario (batch) → escalating risk

10 failed attempts from the same IP against different usernames in 60s.
Replace the loop in your shell:

```bash
EVENTS=$(python3 -c '
import json
events = []
for i in range(10):
    events.append({
        "timestamp": f"2026-04-26T22:50:{i:02d}Z",
        "source_ip": "198.51.100.99",
        "username": f"user{i}@example.com",
        "login_result": "failure",
        "http_method": "POST",
        "path": "/login",
        "status_code": 401,
        "user_agent": "python-requests/2.28.0",
        "session_id": f"sess_{i}",
        "request_id": f"req_{i}"
    })
print(json.dumps({"events": events}))
')

curl -X POST http://localhost:5000/score/batch \
  -H "Content-Type: application/json" \
  -d "$EVENTS"
```

Expected: later events trigger `Brute Force` and `Account Attempt Velocity`
detectors.

---

## Notes for evaluators

### Server-side state across requests

Most detection context (brute-force counts, off-peak ratios, etc.) is
rebuilt from the events array on every `/score/batch` call. **Three
Tier-1 detectors are exceptions** — they hold in-process state that
persists across API calls:

| Detector | State held | Cleared by |
|---|---|---|
| `SessionFingerprintViolationDetector` | `session_id → (ts, ip, user_agent)` | container restart |
| `AccountAttemptVelocityDetector`      | `ip → {username → [timestamps]}`    | container restart |
| `GeolocationVelocityDetector`         | `username → (ts, geolocation)`      | container restart |

**Practical implications:**
- Running the same scenario twice in a row with the same `username` /
  `session_id` / `source_ip` will produce different scores the second
  time (state from run 1 makes run 2 look like an anomaly).
- For clean A/B comparisons: either use unique identifiers per run, or
  restart the container between scenarios:
  ```bash
  docker compose restart   # clears all in-process detector state
  ```
- Across container lifetime, this state is bounded by the number of
  unique users / IPs seen and is not persisted to disk.

### Single vs batch — repeat

For meaningful evaluation use `/score/batch` with a recent window of
related events (e.g. all logins for a user in the last hour). Single-
event scoring exists but most temporal detectors won't fire.

### ML non-determinism

`ml_score` for an identical input fluctuates by ±0.1-0.2 between calls
(LSTM-side dropout / deserialization order). The hybrid system is
robust to this because attack detection is carried by the heuristic
engine (`rules_score` is deterministic for identical inputs given a
clean state); MP-relevant decisions hinge on the rules path.

### Reference detection behavior

The included `red_team_adversarial.py` runs 10 attack scenarios against
the same scoring path used by the API and is the reference for expected
detection behavior. Verdict: ROBUST, 0/10 HIGH evasion.
