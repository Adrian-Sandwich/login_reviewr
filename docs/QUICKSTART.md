# Quick Start Guide - Authentication Anomaly Detection

## 5-Minute Setup

### Step 1: Install Dependencies (2 min)

```bash
cd /Users/adrianmedina/Desktop/MP
pip install -r requirements.txt
```

### Step 2: Run Example (1 min)

```bash
python example_usage.py
```

This will:
- Generate synthetic authentication logs with known anomalies
- Engineer 14 authentication-specific features
- Train the three-model ensemble (5 seconds)
- Detect anomalies with hybrid ML + rules decision layer
- Show detection results with explanations

**Expected Output**:
```
PHASE 1: FEATURE ENGINEERING
Generated 120 authentication events
✓ Engineered 14 features

PHASE 2: MODEL TRAINING
Training ensemble...
✓ Training completed

PHASE 3: ANOMALY DETECTION
✓ Detected 12 anomalies

PHASE 4: SCORE DISTRIBUTION ANALYSIS
...
```

### Step 3: Try the API (2 min)

#### Terminal 1: Start API Server

```bash
python -m uvicorn api:app --host 0.0.0.0 --port 8000 --reload
```

#### Terminal 2: Send Test Event

```bash
# Brute-force attack pattern
curl -X POST http://localhost:8000/detect \
  -H "Content-Type: application/json" \
  -d '{
    "timestamp": "2024-03-15T10:30:45Z",
    "source_ip": "203.0.113.100",
    "username": "admin@example.com",
    "status": "failure",
    "user_agent": "curl/7.68.0",
    "geolocation": "RU"
  }' | python -m json.tool
```

**Expected Response**:
```json
{
  "event_id": "admin@example.com_1710499845",
  "timestamp": "2024-03-15T10:30:45Z",
  "prediction": 1,
  "anomaly_score": 0.78,
  "ml_score": 0.72,
  "rules_score": 0.85,
  "explanation": "🚨 ANOMALY DETECTED (score: 0.78)\n...",
  "fired_rules": ["brute_force"],
  "component_scores": {...}
}
```

---

## Production Setup

### Step 1: Prepare Your Data

Create CSV with authentication logs:

```csv
timestamp,source_ip,username,status,user_agent,geolocation
2024-03-15T10:30:45Z,192.168.1.100,user@example.com,success,Mozilla/5.0,US
2024-03-15T10:31:12Z,192.168.1.100,user@example.com,success,Mozilla/5.0,US
...
```

Required columns:
- `timestamp` - ISO format (e.g., "2024-03-15T10:30:45Z")
- `source_ip` - IP address
- `username` - Username or email
- `status` - "success" or "failure"
- `user_agent` - User-Agent string
- `geolocation` - Country/region (optional)

### Step 2: Train on Your Data

```bash
python train.py \
    --data-path /path/to/your_logs.csv \
    --model-output-path ./models/ensemble_prod \
    --epochs 50 \
    --batch-size 32
```

**Output**:
```
AUTHENTICATION ANOMALY DETECTION - TRAINING
Phase 1: Data Loading & Feature Engineering
Loaded 10000 events
Created 14 features

Phase 2: Data Splitting
Training split: 9000 normal samples
Test split: 1000 mixed samples

Phase 3: Model Training
Training Isolation Forest...
Training LSTM Autoencoder...
Training One-Class SVM...

Training Complete
✓ Model saved to ./models/ensemble_prod
```

### Step 3: Deploy API

```bash
# Start API server (production)
python -m uvicorn api:app --host 0.0.0.0 --port 8000
```

API is now available at `http://localhost:8000`

### Step 4: Configure for Your Environment

Edit `config.yaml`:

```yaml
ensemble:
  threshold: 0.5          # Adjust sensitivity (default)

hybrid_layer:
  ml_weight: 0.70         # 70% ML, 30% Rules
  rules_weight: 0.30

rules:
  failed_then_success:
    weight: 0.40          # Credential compromise (highest priority)
```

### Step 5: Monitor Events

```bash
# Single event detection
curl -X POST http://localhost:8000/detect \
  -H "Content-Type: application/json" \
  -d '{
    "timestamp": "2024-03-15T10:30:45Z",
    "source_ip": "192.168.1.100",
    "username": "user@example.com",
    "status": "success",
    "user_agent": "Mozilla/5.0",
    "geolocation": "US"
  }'

# Batch processing (10 events)
curl -X POST http://localhost:8000/batch-detect \
  -H "Content-Type: application/json" \
  -d '{
    "events": [
      {...},
      {...}
    ],
    "include_component_scores": true
  }'

# Health check
curl http://localhost:8000/health

# View configuration
curl http://localhost:8000/config
```

---

## Understanding Detection Results

### Single Event Response

```json
{
  "event_id": "user@example.com_1710499845",
  "timestamp": "2024-03-15T10:30:45Z",
  "prediction": 1,              // 0=normal, 1=anomaly
  "anomaly_score": 0.78,         // Final score [0, 1]
  "ml_score": 0.72,              // ML ensemble score
  "rules_score": 0.85,           // Explicit rules score
  "explanation": "...",          // Human-readable reasoning
  "fired_rules": [              // Which rules triggered
    "failed_then_success",
    "impossible_travel"
  ],
  "component_scores": {         // Individual model scores (optional)
    "isolation_forest": 0.65,
    "lstm_autoencoder": 0.71,
    "one_class_svm": 0.82
  }
}
```

### Score Interpretation

| Score | Decision | Meaning |
|-------|----------|---------|
| 0.0-0.2 | Normal | Very unlikely to be anomalous |
| 0.2-0.4 | Normal | Probably normal activity |
| 0.4-0.6 | Borderline | Review additional context |
| 0.6-0.8 | Anomaly | Likely anomalous |
| 0.8-1.0 | Anomaly | Very likely anomalous |

### Fired Rules Interpretation

| Rule | Meaning | Action |
|------|---------|--------|
| `brute_force` | ≥5 consecutive failures | Block IP, require MFA |
| `failed_then_success` | Credential compromise | Reset password, review account |
| `account_enumeration` | Username guessing attack | Block IP, rate limit |
| `impossible_travel` | Geographic impossibility | Verify login, require MFA |
| `device_takeover` | Unknown device | Verify identity, block if needed |

---

## Common Tasks

### Adjust Detection Sensitivity

```bash
# More sensitive (catch more attacks, more false positives)
curl -X PUT http://localhost:8000/set-threshold?threshold=0.4

# Less sensitive (fewer false positives, may miss some)
curl -X PUT http://localhost:8000/set-threshold?threshold=0.6

# Default (balanced)
curl -X PUT http://localhost:8000/set-threshold?threshold=0.5
```

### Retrain on New Data

```bash
# Add new logs to training data
python train.py \
    --data-path /path/to/updated_logs.csv \
    --model-output-path ./models/ensemble_v2 \
    --epochs 50
```

### Analyze Detection Performance

```bash
# Generate sample logs and test
python example_usage.py
```

### Check API Health

```bash
curl http://localhost:8000/health
```

---

## Troubleshooting

### "Module not found" Error

```bash
# Reinstall dependencies
pip install --upgrade -r requirements.txt
```

### Model training is slow

```bash
# Reduce batch size or epochs
python train.py \
    --data-path logs.csv \
    --batch-size 16 \
    --epochs 20
```

### Too many false positives

```bash
# Increase detection threshold (fewer alerts)
curl -X PUT http://localhost:8000/set-threshold?threshold=0.6
```

### Missing anomalies

```bash
# Decrease detection threshold (more sensitive)
curl -X PUT http://localhost:8000/set-threshold?threshold=0.4

# Check feature values in your data
# Are there actually brute-force attempts, credential compromise patterns?
```

### CUDA/GPU Errors

```bash
# Use CPU only
export CUDA_VISIBLE_DEVICES=""
python train.py --data-path logs.csv
```

---

## Architecture Summary

### Three Models + Soft Voting
- **Isolation Forest (35%)**: Outlier detection in feature space
- **LSTM Autoencoder (45%)**: Temporal sequence learning
- **One-Class SVM (20%)**: Local density estimation

### Hybrid Decision Layer
- **ML Component (70%)**: Learns from data
- **Rules Component (30%)**: Guarantees critical pattern detection

### 14 Authentication-Specific Features
- Brute-Force: 3 features
- Account Enumeration: 3 features
- Post-Compromise: 2 features
- Context Anomalies: 2 features
- Temporal: 2 features
- Correlation: 2 features

---

## Next Steps

1. **Train on your data**: `python train.py --data-path your_logs.csv`
2. **Deploy API**: `python -m uvicorn api:app --port 8000`
3. **Integrate with SIEM**: Send logs to `/detect` endpoint
4. **Monitor alerts**: Set up dashboard for detected anomalies
5. **Tune sensitivity**: Adjust threshold based on false positive rate

For detailed documentation, see **README.md**.
For gap analysis and requirements mapping, see **gap_analysis_refined.html**.
