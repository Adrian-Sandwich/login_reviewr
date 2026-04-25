# Deployment Guide - Authentication Anomaly Detection System

**Status**: ETAPA 3 COMPLETE (Mock ready, real models when RBA arrives)

---

## Quick Start

### 1. Start API Server (Mock Mode - NOW)

```bash
python3 api.py
```

Output:
```
INFO:     Uvicorn running on http://127.0.0.1:8000
INFO:     Application startup complete
```

### 2. Test Endpoints (in another terminal)

```bash
python3 examples/api_test_examples.py
```

Expected output:
```
======================================================================
API ENDPOINT TESTS
======================================================================
✅ health
✅ config
✅ detect_normal
✅ detect_bf
✅ batch_detect
✅ set_threshold
✅ save_model
✅ load_model

Result: 8/8 tests passed
```

---

## Complete Workflow: Data → Models → Deployment

### PHASE 1: When RBA Data Arrives

#### Step 1: Convert RBA CSV to JSON

```bash
python3 data_converter.py \
  ./data/dataverse_files/eclog_1day.csv \
  --output ./data/events.jsonl \
  --sample 500000 \
  --format jsonl
```

Output:
```
✅ Conversion complete!
   Input: ./data/dataverse_files/eclog_1day.csv
   Output: ./data/events.jsonl
   Events: 500000
```

#### Step 2: Train Real ML Models

```bash
python3 train.py \
  ./data/events.jsonl \
  --output ./models/ensemble/v1.0.0 \
  --mode real
```

Output:
```
======================================================================
TRAINING PIPELINE: RBA DATA → REAL ML MODELS
======================================================================

Loading data from ./data/events.jsonl
  Loaded: 500000 events

Engineering features...
  Generated: 14 features for 500000 events

Temporal splitting (chronological order)...
  Train: 350000 (70.0%)
  Val:   75000 (15.0%)
  Test:  75000 (15.0%)

Training ensemble...
  ✓ Ensemble training complete

Evaluating ensemble...
  Validation:
    Mean score: 0.2847
    High risk (>0.5): 3421/75000
  Test:
    Mean score: 0.2891
    High risk (>0.5): 3587/75000

Saving models to ./models/ensemble/v1.0.0...
  ✓ Models saved to ./models/ensemble/v1.0.0

======================================================================
✅ TRAINING PIPELINE COMPLETE
======================================================================

Models saved to: ./models/ensemble/v1.0.0
Ready for deployment!
```

#### Step 3: Load Real Models into API

```bash
# In running API, call:
curl -X POST "http://127.0.0.1:8000/load-model?model_version=1.0.0&model_path=./models/ensemble/v1.0.0"
```

Response:
```json
{
  "success": true,
  "message": "Model 1.0.0 loaded successfully",
  "models": ["isolation_forest", "lstm", "svm"]
}
```

#### Step 4: Verify Production Ready

```bash
# Check health
curl http://127.0.0.1:8000/health

# Check config
curl http://127.0.0.1:8000/config

# Test detection
python3 examples/api_test_examples.py
```

---

## API Usage

### Health Check

```bash
curl http://127.0.0.1:8000/health
```

Response:
```json
{
  "status": "healthy",
  "timestamp": "2026-04-23T15:30:45.123456Z",
  "models_loaded": true,
  "version": "1.0.0"
}
```

### Single Event Detection

```bash
curl -X POST "http://127.0.0.1:8000/detect" \
  -H "Content-Type: application/json" \
  -d '{
    "event": {
      "timestamp": "2026-04-23T15:30:45Z",
      "source_ip": "203.0.113.50",
      "username": "user@example.com",
      "login_result": "success",
      "http_method": "POST",
      "path": "/oauth/token",
      "status_code": 200,
      "user_agent": "Mozilla/5.0",
      "session_id": "sess_abc",
      "request_id": "req_xyz"
    }
  }'
```

Response:
```json
{
  "event_id": "user@example.com_1713881445",
  "timestamp": "2026-04-23T15:30:45Z",
  "threat_detected": false,
  "risk_score": 0.15,
  "recommended_action": "IGNORE",
  "confidence": 0.15,
  "summary": "IGNORE: ",
  "records_analyzed": 1,
  "anomalous_records": 0,
  "analysis_window_start": "2026-04-23T15:30:45Z",
  "analysis_window_end": "2026-04-23T15:30:45Z",
  "model_version": "1.0.0",
  "fired_rules": [],
  "ml_score": 0.12,
  "rules_score": 0.05,
  "component_scores": {
    "isolation_forest": 0.10,
    "lstm": 0.15,
    "svm": 0.09
  }
}
```

### Batch Detection

```bash
curl -X POST "http://127.0.0.1:8000/batch-detect" \
  -H "Content-Type: application/json" \
  -d '{
    "records": [
      {
        "timestamp": "2026-04-23T15:30:45Z",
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
        "timestamp": "2026-04-23T15:30:50Z",
        "source_ip": "203.0.113.100",
        "username": "victim@example.com",
        "login_result": "failure",
        "status_code": 401,
        "user_agent": "curl/7.64.1",
        "session_id": "sess_2",
        "request_id": "req_2",
        "http_method": "POST",
        "path": "/oauth/token"
      }
    ],
    "include_component_scores": true
  }'
```

Response:
```json
{
  "threat_detected": false,
  "risk_score": 0.08,
  "recommended_action": "IGNORE",
  "confidence": 0.08,
  "summary": "Batch: 0/2 flagged",
  "records_analyzed": 2,
  "anomalous_records": 0,
  "analysis_window_start": "2026-04-23T15:30:45Z",
  "analysis_window_end": "2026-04-23T15:30:50Z",
  "model_version": "1.0.0",
  "anomaly_rate": 0.0,
  "results": [
    {
      "event_id": "user1@example.com_0",
      "risk_score": 0.12,
      "recommended_action": "IGNORE",
      "fired_rules": []
    },
    {
      "event_id": "victim@example.com_1",
      "risk_score": 0.08,
      "recommended_action": "IGNORE",
      "fired_rules": []
    }
  ]
}
```

### Configuration

```bash
curl http://127.0.0.1:8000/config
```

### Update Threshold

```bash
curl -X PUT "http://127.0.0.1:8000/set-threshold?threshold_name=alert&new_value=0.6"
```

### Save Model

```bash
curl -X POST "http://127.0.0.1:8000/save-model?model_version=1.0.0&description=Production%20Model"
```

---

## Directory Structure

```
.
├── api.py                          # FastAPI server (7 endpoints)
├── train.py                        # Training pipeline
├── data_converter.py               # RBA CSV → JSON converter
├── anomaly_detection_ensemble.py   # Mock ML models
├── preprocessing.py                # Feature engineering
├── hybrid_rules.py                 # Rules engine
├── detection_context.py            # Context computation
│
├── models/
│   └── ensemble/
│       └── v1.0.0/                 # Trained models
│           ├── if_model.pkl
│           ├── lstm_model.pkl
│           ├── svm_model.pkl
│           ├── ensemble_weights.json
│           ├── config.json
│           └── metrics.json
│
├── data/
│   ├── archive/                    # Kaggle Dabbas (if available)
│   ├── dataverse_files/            # EClog (if available)
│   └── events.jsonl                # Converted RBA data
│
├── tests/
│   ├── test_etapa3_e2e.py         # E2E tests (4/4 passing)
│   ├── test_preprocessing.py
│   ├── test_integration_etapa2.py
│   └── fixtures.py
│
└── examples/
    └── api_test_examples.py        # API endpoint tests
```

---

## Performance

**Current (Mock)**:
- Inference: ~11ms per event
- Throughput: ~90 events/sec (single process)
- Memory: <500MB

**Expected (Real)**:
- Inference: ~20-30ms per event (LSTM slower)
- Throughput: ~30-50 events/sec (single process)
- Memory: ~1GB (models + batch buffer)

---

## Monitoring & Observability

### Health Check Endpoint

```bash
# Monitor every 30 seconds
watch -n 30 'curl -s http://127.0.0.1:8000/health | jq'
```

### Check Current Configuration

```bash
curl http://127.0.0.1:8000/config | jq '.thresholds'
```

### Monitor Decisions

Integrate with your logging system:

```python
# In API response, `fired_rules` shows which detectors triggered
# Use for alerting: if "brute_force" in fired_rules → page oncall
```

---

## Troubleshooting

### API won't start

```bash
# Check if port 8000 is already in use
lsof -i :8000

# Kill existing process
kill -9 <PID>

# Try different port
python3 api.py --port 8001
```

### Models fail to load

```bash
# Check models exist
ls -la ./models/ensemble/v1.0.0/

# Check format
file ./models/ensemble/v1.0.0/if_model.pkl  # Should be pickle
```

### High latency

```bash
# Profile inference
python3 -m cProfile -s cumtime api.py

# Check ensemble weights (LSTM is slowest)
curl http://127.0.0.1:8000/config | jq '.ensemble_weights'

# Reduce LSTM weight if needed
curl -X PUT "http://127.0.0.1:8000/set-threshold?..."
```

---

## Production Checklist

- [ ] RBA data downloaded and converted to events.jsonl
- [ ] Models trained and saved to ./models/ensemble/v1.0.0
- [ ] Health check returns healthy=true
- [ ] All 8 API tests passing
- [ ] Thresholds tuned for your environment
- [ ] Monitoring/alerting configured
- [ ] Rate limiting enabled (if needed)
- [ ] HTTPS configured (if exposed externally)
- [ ] Logging configured for compliance
- [ ] Runbooks created for on-call team

---

## Next Steps

1. **NOW** (mock ready):
   - Start API: `python3 api.py`
   - Run tests: `python3 examples/api_test_examples.py`

2. **When RBA data arrives**:
   - Convert: `python3 data_converter.py ...`
   - Train: `python3 train.py ...`
   - Load: `curl -X POST /load-model ...`
   - Verify: `python3 examples/api_test_examples.py`

3. **Production**:
   - Deploy with Docker
   - Add HTTPS/TLS
   - Set up monitoring
   - Configure alerting

---

**For questions or issues**: See ETAPA_3_COMPLETE.md or TECHNICAL_SPECIFICATION.md

