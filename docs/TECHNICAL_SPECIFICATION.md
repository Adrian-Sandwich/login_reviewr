# Technical Specification

**Project:** Hybrid Authentication Anomaly Detection System
**Module 3 · MercadoPago Cybersecurity Challenge**

| Field | Value |
|---|---|
| Document version | 2.0 (post Phase 4.5 rewrite) |
| Date | 2026-04-25 |
| Status | PRODUCTION-READY — red-team verdict ROBUST, attack-event evasion 0.1% |
| Production model path | `./models/path_c_v1.0/` |
| Backward compatibility | Core input schema unchanged since Phase 1 |

> **Reading guide.** This is the technical contract. For visual flows see
> [`ARCHITECTURE.md`](ARCHITECTURE.md) and [`PIPELINE.md`](PIPELINE.md).
> For history of decisions see [`CHANGELOG.md`](CHANGELOG.md). For the
> repo file inventory see [`FILE_INDEX.md`](FILE_INDEX.md). For visual
> evidence of detection performance see [`metrics/`](metrics/).

---

## Table of Contents

1. [Status & current production state](#1-status--current-production-state)
2. [Technical requirements](#2-technical-requirements)
3. [Libraries & dependencies](#3-libraries--dependencies)
4. [Architecture overview](#4-architecture-overview)
5. [Component reference](#5-component-reference)
6. [Data pipeline](#6-data-pipeline)
7. [Training pipeline](#7-training-pipeline)
8. [API specification](#8-api-specification)
9. [Evaluation methodology](#9-evaluation-methodology)
10. [Quality checklist](#10-quality-checklist)

---

## 1. Status & current production state

The system is in production at the **Phase 4.5** state. Phase 4.5 was
not a feature addition — it was the diagnosis and fix of five cascading
bugs in the heuristic engine that prevented detectors from firing or
aggregating their signals. Average red-team attack-event evasion went
from 94% (Phase 2 baseline) to **0.1%** (Phase 4.5).

The Phase 4 PyTorch GPU experiment (originally planned to retrain ML
on RTX 4070) was executed in full and **archived not promoted**. The
Phase 4B 10M scale-up experiment was executed and confirmed: the 14
authentication features cap ML detection at ROC-AUC ~0.5 regardless of
training scale (1.5k → 200k labeled attacks made no difference). See
[`metrics/roc_auc_by_phase.png`](metrics/roc_auc_by_phase.png).

The hybrid system tolerates ML scoring at random because the heuristic
engine's tier-based aggregation and dynamic-weight regime carry
detection. See `Section 5.4` for the hybrid scoring formula.

**Live state:** see [`../PRODUCTION_STATUS.md`](../PRODUCTION_STATUS.md).

---

## 2. Technical requirements

### 2.1 System

| Requirement | Specification | Justification |
|---|---|---|
| Language | Python 3.11+ | Runtime parity with Docker image; PyTorch 2.6 supports up to Python 3.13 |
| OS | Linux/macOS (Docker for cross-platform); Windows native supported for development | Production standard |
| Memory | ≥ 4 GB (development), ≥ 8 GB (training) | Heuristic engine + 13 detectors fit in <1 GB; Phase 4B saw 22 GB peak when training on 8M unsampled — keep training to ≤2M batches |
| CPU | ≥ 4 cores | Parallel feature engineering and batch inference |
| GPU | Optional (CUDA 12.4+ for PyTorch experiments) | Only required for Phase 4 LSTM retrain reproduction |
| Storage | ≥ 5 GB | Models ~10 MB, RBA CSV ~1 GB, generated datasets variable |
| Response time | < 100 ms per event | Throughput >1300 events/sec measured on a CPU-only deployment |

### 2.2 Deployment

| Component | Specification |
|---|---|
| API framework | **Flask** (synchronous, single-process) |
| Server | Werkzeug dev server, or any WSGI runner (gunicorn) for production |
| Containerization | Docker + docker-compose |
| Database | None (stateless batch scoring; persistent state lives in the model artifacts on disk) |
| Monitoring | Structured logging (`logging` stdlib); Prometheus optional |

The system is single-process by design. There is no internal RPC, no
database, no message queue. Every event is scored synchronously inside
`HybridScoringSystem.score_events()`.

---

## 3. Libraries & dependencies

### 3.1 Production runtime (`requirements.txt`)

```
# Core ML & data processing
pandas==2.0.3
numpy==1.24.3
scikit-learn==1.3.0
torch==2.0.1                 # only used by anomaly_detection_ensemble stub
joblib==1.3.1

# API & web framework
flask==2.3.2
flask-cors==4.0.0
werkzeug==2.3.6

# Utilities
python-dateutil==2.8.2
pytz==2023.3
```

### 3.2 Experimental / archived stack (Phase 4 PyTorch port)

The Phase 4 retraining scripts (`phase4_*_torch.py`,
`phase4b_train_10m.py`) require PyTorch with CUDA. These are not
production dependencies; they're only used to reproduce the archived
experiments.

```
torch==2.6.0+cu124           # PyTorch with CUDA 12.4 (Windows native)
matplotlib                   # Optional — for docs/metrics/generate_metrics.py
pytest                       # tests/test_heuristic_engine.py
```

Install for reproduction:

```bash
pip install torch --index-url https://download.pytorch.org/whl/cu124
pip install matplotlib pytest
```

> **Note on TensorFlow.** The original Phase 4 plan used TensorFlow.
> TensorFlow has not supported native GPU on Windows since 2.10. The
> retraining scripts were ported to PyTorch (`*_torch.py` variants); the
> original TF versions (`phase4_retrain_lstm_gpu.py`,
> `phase4_enhance_ensemble.py`) are kept as historical artifacts but
> do not run on a current Windows machine.

---

## 4. Architecture overview

```
┌─────────────────────────────────────────────────────────────────────┐
│                       CLIENT APPLICATIONS                            │
│              (web, mobile, API consumers)                            │
└──────────────────────────┬──────────────────────────────────────────┘
                           │ HTTP/REST · port 5000
                           ▼
┌─────────────────────────────────────────────────────────────────────┐
│                     FLASK API · api.py                               │
│  /health      /info      /score/event      /score/batch (≤1000)     │
└──────────────────────────┬──────────────────────────────────────────┘
                           │
                           ▼
┌─────────────────────────────────────────────────────────────────────┐
│             HYBRID SCORING SYSTEM · hybrid_scoring.py                │
│                                                                      │
│   ┌──────────────────────────────────────────────────────────┐      │
│   │ Feature engineering · preprocessing.py                   │      │
│   │ 14 authentication features, RobustScaler                 │      │
│   └────────────────────────┬─────────────────────────────────┘      │
│                            │                                         │
│              ┌─────────────┴────────────┐                            │
│              ▼                          ▼                            │
│   ┌──────────────────────┐   ┌─────────────────────────────┐        │
│   │ ML ensemble          │   │ Heuristic engine             │       │
│   │ Path C: IF + LSTM +  │   │ 13 detectors · 3 tiers       │       │
│   │   Gradient Boosting  │   │ + dynamic weights            │       │
│   │ ROC-AUC ~0.5 on 14   │   │ Carries ~95% of signal       │       │
│   │ features (confirmed  │   │ in production                │       │
│   │ Phase 4B 10M scale)  │   │                              │       │
│   └──────────┬───────────┘   └────────────┬────────────────┘        │
│              │                            │                          │
│              ▼                            ▼                          │
│   ┌──────────────────────────────────────────────────────────┐      │
│   │ Hybrid decision layer (Phase 4.5)                        │      │
│   │ tier-based aggregation + dynamic ml/rules weights        │      │
│   └────────────────────────┬─────────────────────────────────┘      │
└────────────────────────────┼─────────────────────────────────────────┘
                             │
                             ▼
              ┌──────────────────────────────────┐
              │  Decision                         │
              │  ALLOW │ CHALLENGE │ ALERT │ BLOCK│
              └──────────────────────────────────┘

   Models loaded from ./models/path_c_v1.0/ at process start.
```

For the complete component breakdown with detector tiers and the why-it-works
walkthroughs, see [`ARCHITECTURE.md`](ARCHITECTURE.md). For data flow
through the system, see [`PIPELINE.md`](PIPELINE.md).

---

## 5. Component reference

### 5.1 Feature engineering — `preprocessing.py`

Class: `AuthenticationFeatureEngineer`.
Input: list of event dicts with the schema defined in §8.1.
Output: a `pandas.DataFrame` of shape `(N, 14)` with values in `[0, 1]`.

The 14 features are organized into 5 groups:

| Group | Features |
|---|---|
| Brute-force pressure | `failed_attempts_rate`, `consecutive_failures`, `failure_velocity` |
| Account enumeration | `username_diversity_ratio`, `rapid_account_changes`, `account_spray_score` |
| Post-compromise | `failed_then_success_pattern`, `anomalous_source_after_success` |
| Context anomalies | `geographic_impossibility`, `device_fingerprint_mismatch` |
| Temporal & correlation | `off_peak_activity_concentration`, `sudden_activity_spike`, `ip_username_entropy`, `session_persistence_violation` |

Multi-scale temporal windows: 5 minutes, 1 hour, 24 hours.
Normalization: `RobustScaler` (median / IQR — outlier-resistant).

The scaler is fit on the training batch and **persisted** alongside the
models. For the Phase 4 PyTorch artifacts, this is
`feature_scaler.joblib`. The Phase 2 production artifacts embed the
scaler inside `if_model.pkl` / `lstm_model.pkl` (legacy).

### 5.2 ML ensemble — `anomaly_detection_ensemble.py`

Three-model soft-voting ensemble loaded from a model directory:

| Model | File (production v1.0) | Role |
|---|---|---|
| Isolation Forest | `if_model.pkl` | Global distributional outliers |
| LSTM Autoencoder | `lstm_model.pkl` | Temporal sequence reconstruction error (currently a stub returning ~random) |
| Gradient Boosting | `gb_model.pkl` | Supervised classifier on labeled adversarial data |

Aggregation: soft-voting weights from `ensemble_weights.json` (production
defaults to roughly `IF=0.25, LSTM=0.50, GB=0.25`).

```
s_ML = α₁ · s_IF + α₂ · s_LSTM + α₃ · s_GB
```

**Empirical ROC-AUC ceiling on the 14-feature space: ~0.5.** This was
confirmed at scale (200,000 labeled attacks, Phase 4B): no model — IF,
LSTM, GB, or weighted ensemble — exceeds 0.516. The discriminative signal
that distinguishes adversarial from legitimate logins lives in metadata
the 14 features do not capture (IP/ASN reputation, TLS fingerprint,
behavioral biometrics). See [`metrics/roc_auc_by_phase.png`](metrics/roc_auc_by_phase.png).

The ensemble is preserved because **it is robust to being random**: when
detectors fire, the dynamic-weight regime drops `ml_weight` to 0.15 so
ML noise can't undermine heuristic decisions; when no detector fires,
`rules_score` is also low, so a noisy ML score around 0.5 produces
`final ≈ 0.04 + 0.5 × 0.40 = 0.24`, comfortably below the alert
threshold of 0.40.

### 5.3 Heuristic engine — `heuristic_rules.py`

Class: `HybridRiskEngine`.
13 detectors in 3 tiers:

**Tier 1 — cryptographic / physics-impossible**
- Session Fingerprint Violation (token reused from different IP/device)
- Geolocation Velocity (impossible travel)
- Account Attempt Velocity (>5 unique accounts per IP per hour)

**Tier 2 — strong specific patterns**
- Brute Force
- Automated Bot Activity
- Distributed Attack Campaign
- Account Takeover (post-compromise + subtle modes)

**Generic — weighted average**
- Credential Stuffing
- Account Enumeration
- Session Hijacking
- Password Recovery Abuse
- Control Evasion / API Probing
- Advanced Session Hijacking (Token Replay)

Each detector implements `detect(event, context) → score ∈ [0, 1]`. The
`context` is built once per batch by `build_detection_context()`, which
emits ~25 aggregated keys (per-IP failure counts, per-user-IP failure
counts, session-IP map, etc.). See `ARCHITECTURE.md` for the rationale
behind the tiering.

### 5.4 Hybrid decision layer — `compute_rules_score` + `compute_hybrid_score`

**Aggregation (`compute_rules_score`)** — emits a `rules_score ∈ [0, 1]`
that is the **maximum** of:

1. The democratic weighted average across all 13 detectors:
   `weighted_avg = Σ (score_i × weight_i) / Σ weight_i`
2. **Tier-1 floor**: `0.85 × max(score for Tier-1 detector) if ≥ 0.7, else 0`
3. **Tier-2 floor**: `0.75 × max(score for Tier-2 detector) if ≥ 0.7, else 0`

The `max` ensures that a single high-confidence detector cannot be
diluted by 13-way averaging — a Phase 2 bug that capped any single
detector's contribution at ~0.20.

**Dynamic weights (`get_dynamic_weights`)** — selects `ml_weight`,
`rules_weight`, `threshold_alert` based on which detectors fired:

| Condition | ml_weight | rules_weight | alert | block |
|---|---|---|---|---|
| Tier-1 detector fired (score ≥ 0.7) | 0.15 | 0.85 | 0.25 | 0.55 |
| `rules_score > 0.7` (no Tier-1) | 0.25 | 0.75 | 0.35 | 0.65 |
| Default (no strong signal) | 0.40 | 0.60 | 0.40 | 0.70 |

`threshold_block = min(threshold_alert + 0.30, 0.85)`.
`threshold_challenge = max(threshold_alert − 0.15, 0.10)`.

**Final score and decision (`compute_hybrid_score`)**:

```
final_score = ml_weight × s_ML + rules_weight × s_rules

if   final_score ≥ block       → BLOCK
elif final_score ≥ alert       → ALERT
elif final_score ≥ challenge   → CHALLENGE
else                            → ALLOW
```

The same module also emits the explanation envelope:
`{ ml_weight, rules_weight, weight_reason, threshold_alert, threshold_block }`
so the decision is fully traceable per Requirement #13.

---

## 6. Data pipeline

```
┌─────────────────────────────────────────┐
│ RBA dataset CSV                         │
│ 33M rows · ~1GB                         │
│ Norwegian SSO 2020-2021                 │
│ ./data/rba-dataset/rba-dataset.csv      │
└──────────────────────┬──────────────────┘
                       │
                       ▼ (streaming sampler)
┌─────────────────────────────────────────┐
│ events_*.jsonl                          │
│ stratified to N events,                 │
│ ~10% real attack rate                   │
└──────────────────────┬──────────────────┘
                       │
                       ▼
┌─────────────────────────────────────────┐
│ AuthenticationFeatureEngineer           │
│ 14 features, RobustScaler               │
└──────────────────────┬──────────────────┘
                       │
                       ▼
┌─────────────────────────────────────────┐
│ X = (N, 14) float32                     │
│ y = {0=normal, 1=anomaly}               │
└──────────────────────┬──────────────────┘
                       │
                       ▼
┌─────────────────────────────────────────┐
│ ./models/path_c_*                        │
└─────────────────────────────────────────┘
```

### 6.1 RBA dataset

The Risk-Based Authentication dataset (Norwegian SSO, 33M login attempts,
2020-2021) is the source of truth for both normal and labeled adversarial
events. Labels are exposed as `Is Attack IP` (IP found on a blocklist)
and `Is Account Takeover` (post-incident review).

> **Important:** these labels reflect external context, not patterns
> visible in the 14 features. A login flagged `Is Attack IP=True` looks
> indistinguishable from a normal login in feature space — same failure
> rate, same diversity, same window aggregates. Phase 4B confirmed this
> empirically (200k labeled attacks → ROC-AUC 0.501). The labels are
> useful for *training a supervised GB to learn whatever feature-space
> separation exists* but they do not transfer detection of red-team
> attacks (which use synthetic timestamps in 2026).

### 6.2 Sampling strategy

Phase 4B introduced a stratified streaming sampler
(`phase4b_prepare_10m_rba.py`):

1. Stream the CSV row by row (no full-load — 33M rows exceeds practical
   pandas DataFrame size on commodity hardware).
2. Classify each row by the `Is Attack IP / Is Account Takeover` labels.
3. Reservoir-sample to a target count, preserving the natural ~10%
   attack rate.
4. Random 80/20 train/test split.

The first attempt (Phase 4B with 8M unsampled) hit 22 GB RAM use because
the feature engineer's groupby aggregations construct large intermediate
dictionaries; the practical ceiling for in-RAM training on commodity
hardware is **2M events**. Above that, the script samples down before
the feature engineer is invoked.

---

## 7. Training pipeline

Three training runs were attempted across the project's history. **One
is in production**, two are archived.

| Phase | Date | Train size | Attack labels | LSTM | GB | Ensemble ROC-AUC | Final state |
|---|---|---|---|---|---|---|---|
| Phase 2 | 2026-04-23 | ~10k synthetic | low | stub (mocked) | stub | ~0.49 | **production** (`./models/path_c_v1.0/`) |
| Phase 3 | 2026-04-24 | 10k adversarial-balanced | 3,000 | not trained (no TF GPU) | retrained CPU | 0.49 | **rolled back** (deleted in 4.5 cleanup) |
| Phase 4 | 2026-04-25 | 10k mixed (RBA + red-team) | 1,500 | trained PyTorch GPU | trained | 0.516 | archived (`./models/path_c_gpu_v1.0/`) |
| Phase 4B | 2026-04-25 | 2M sampled RBA | 200,000 | trained PyTorch GPU | HistGB | 0.501 | deleted (cleanup — useless even as reference) |

### 7.1 Phase 2 — production

`train.py` runs the original three-model ensemble training. Output:
`./models/path_c_v1.0/`. The LSTM in this artifact is a stub returning
~random; the ensemble is "ML-shaped" but its detection contribution is
~0 (Phase 4B confirmed at 200k attacks). Production tolerates this
because the heuristic engine carries the signal (see §5.4).

### 7.2 Phase 4 — PyTorch GPU retrain (archived)

`phase4_prepare_rba_dataset.py` → `phase4_retrain_lstm_torch.py` →
`phase4_enhance_ensemble_torch.py`.
Output: `./models/path_c_gpu_v1.0/` — PyTorch LSTM (`.pt`), three
Isolation Forest variants (`.joblib`), Gradient Boosting (`.joblib`),
optimized ensemble weights (`ensemble_weights.json`).

End-to-end validation against the production system
(`phase4_validate_endtoend.py`): **Δ = +0.0 percentage points** evasion
in every red-team scenario versus Phase 2 ML. The dynamic-weight regime
absorbs any ML score difference.

### 7.3 Phase 4B — 10M scale-up (deleted)

`phase4b_prepare_10m_rba.py` streamed 10M events from the RBA CSV
(8M train + 2M test). Training sampled down to 2M events with 200k real
attacks (133× the Phase 4 attack count). Every component (IF×3, HistGB,
LSTM, ensemble) returned ROC-AUC ~0.5. Models and the 5.4 GB JSONL
files were deleted after the experiment; reproducible end-to-end via
the two scripts in ~30 minutes.

The result settles the question of whether more data helps the ML
side: it does not. The 14 features are the cap.

---

## 8. API specification

Flask app in `api.py`. Eight endpoints. Default bind: `0.0.0.0:5000`.
The four core endpoints (`/health`, `/info`, `/score/event`,
`/score/batch`) are the production scoring path. The remaining four
(`/config`, `/set-threshold`, `/save-model`, `/load-model`) are
operational utilities used during deployment and runtime tuning.

### 8.1 Input event schema

```json
{
  "timestamp":     "2026-04-25T10:30:45Z",
  "source_ip":     "203.0.113.42",
  "username":      "user@example.com",
  "login_result":  "success" | "failure",
  "http_method":   "POST",
  "path":          "/api/login",
  "status_code":   200,
  "user_agent":    "Mozilla/5.0 ...",
  "session_id":    "sess_abc",
  "request_id":    "req_xyz",
  "geolocation":   "Buenos Aires, AR",   // optional
  "country":       "AR",                 // optional
  "asn":           "12345",              // optional
  "device_type":   "desktop"             // optional
}
```

Required: `timestamp, source_ip, username, login_result`. Optional
fields are used by specific detectors (e.g. `geolocation` by Geolocation
Velocity).

### 8.2 Endpoints

#### GET /health
Liveness probe.

```json
{ "status": "ok", "model_path": "./models/path_c_v1.0", "phase": 3 }
```

#### GET /info
Returns the loaded ensemble configuration, detector list, and dynamic
weight regimes.

#### POST /score/event
Score a single event. Returns the full hybrid result.

Request:
```json
{ "event": { /* input schema */ } }
```

Response:
```json
{
  "decision":         "BLOCK",
  "final_score":      0.74,
  "ml_score":         0.10,
  "rules_score":      0.85,
  "ml_weight":        0.15,
  "rules_weight":     0.85,
  "threshold_alert":  0.25,
  "threshold_block":  0.55,
  "weight_reason":    "1 high-confidence detector(s) fired",
  "detectors_fired": [
    { "name": "Session Fingerprint Violation", "score": 1.0, "weight": 0.25, "reason": "Same session_id from 2 different source_ip values" }
  ]
}
```

#### POST /score/batch
Up to 1,000 events per request. Returns an array of per-event responses
plus an aggregated summary.

Request:
```json
{ "events": [ /* event */, /* event */, ... ] }
```

Response:
```json
{
  "results": [ /* per-event response */, ... ],
  "summary": {
    "total_events":  N,
    "decisions":     { "ALLOW": …, "CHALLENGE": …, "ALERT": …, "BLOCK": … },
    "high_risk":     int (count with final_score > 0.5),
    "ml_mean":       float,
    "rules_mean":    float,
    "hybrid_mean":   float
  }
}
```

### 8.3 Operational endpoints

#### GET /config
Returns the running detector roster, dynamic-weight table, and current
decision thresholds.

#### PUT /set-threshold
Adjust decision thresholds at runtime without restarting the API.
Request: `{ "threshold_alert": 0.30, "threshold_block": 0.65, ... }`.
Persists in-memory only — restart reverts to the configured defaults.

#### POST /save-model
Persist the in-memory ensemble to a target directory.
Request: `{ "path": "./models/api_saved" }` (default if omitted).

#### POST /load-model
Hot-swap the loaded ensemble. The default `model_path` for the API at
boot is `./models/path_c_v1.0/`; this endpoint allows pointing to a
different artifact (e.g. `./models/path_c_gpu_v1.0/` for testing the
archived Phase 4 ensemble).

### 8.4 Error responses

| HTTP | Cause |
|---|---|
| 400 | Schema validation failed (missing required field, malformed type) |
| 404 | `/load-model` requested with a path that doesn't exist |
| 413 | Batch larger than 1,000 events |
| 500 | Internal scoring error |
| 503 | System not initialized (called before models loaded) |

All error responses include `{ "error": "..." }`.

---

## 9. Evaluation methodology

### 9.1 Red-team validation (`red_team_adversarial.py`)

10 hand-built scenarios cover every attack class the heuristic engine
targets. Each scenario declares `attack_indices` to mark which events in
the batch are adversarial vs legitimate baseline.

Evasion metric (corrected in Phase 4.5):

```python
attack_rows = results.iloc[scenario["attack_indices"]]
evasion_rate = (attack_rows["decision"] == "ALLOW").sum() / len(attack_rows)
```

`ALERT`, `CHALLENGE`, and `BLOCK` all count as detected (defensive
action taken). `ALLOW` is the only "evaded" outcome.

### 9.2 Current results

Verdict: **ROBUST — 0/10 scenarios with HIGH evasion risk**.

Per-scenario results in [`metrics/evasion_by_scenario.png`](metrics/evasion_by_scenario.png).
Average attack-event evasion: 0.1%. The single non-zero entry is
Credential Stuffing at 1.1% (1 of 90 attack events lands in CHALLENGE
instead of ALERT/BLOCK).

### 9.3 ML side ROC-AUC across phases

[`metrics/roc_auc_by_phase.png`](metrics/roc_auc_by_phase.png).
At every scale tested, every ML component sits within ±0.02 of 0.50.
The 14-feature space caps detection at chance. The next improvement
requires new features (Phase 4C scope), not more data or different
models.

### 9.4 Regression coverage

`tests/test_heuristic_engine.py` — 12 tests pinning each of the 5
cascading bugs fixed in Phase 4.5. Run:

```bash
python -m pytest tests/test_heuristic_engine.py -v
```

Each test asserts a specific numerical threshold (e.g. `rules_score >=
0.7` for Account Enumeration after sequential scoring of 100 events).
Re-introducing any of the original bugs fails at least one test.

### 9.5 Reproducibility

| Artifact | Reproducible from | Time |
|---|---|---|
| Production scoring | `./models/path_c_v1.0/` (committed) | instant |
| Red-team result | `red_team_adversarial.py` | <1 min |
| Phase 4 retrain | `phase4_*_torch.py` (RBA CSV required) | ~30 min on RTX 4070 |
| Phase 4B 10M | `phase4b_prepare_10m_rba.py` + `phase4b_train_10m.py` | ~30 min |
| Metric figures | `docs/metrics/generate_metrics.py` | <10 sec |

---

## 10. Quality checklist

Verification status of the 14 decision-logic directives from
`Requerimentos.pdf`. Detailed mapping in
[`REQUIREMENTS_ALIGNMENT_AUDIT.md`](REQUIREMENTS_ALIGNMENT_AUDIT.md).

| # | Directive | Implementation | Status |
|---|---|---|---|
| 1 | Batch-level analysis | `/score/batch` accepts ≤1,000 events; aggregation per-IP/per-user inside `build_detection_context` | ✓ |
| 2 | Risk probability output | `final_score ∈ [0, 1]` | ✓ |
| 3 | Weak-signal correlation | 13-detector aggregation + ML ensemble | ✓ |
| 4 | Anomaly vs malice differentiation | Dynamic-weight regime: ALERT for ambiguous, BLOCK for cryptographically impossible | ✓ |
| 5 | Full explainability | Response includes `detectors_fired[]` with per-detector `score, weight, reason` and `weight_reason` for the ML/rules split | ✓ |
| 6 | Proportional recommendations | Four-tier decision: ALLOW / CHALLENGE / ALERT / BLOCK | ✓ |
| 7 | Sensitivity prioritization (>99% on critical patterns) | Tier-1 detectors at floor 0.85; verified by red-team scenarios 6 & 7 | ✓ |
| 8 | Escalation control | Decision thresholds dynamic per regime | ✓ |
| 9 | Temporal coherence | 5m / 1h / 24h windows in feature engineer + context builder | ✓ |
| 10 | Entity-centric correlation | Context emits per-IP, per-user, per-session, per-(user,IP) aggregates | ✓ |
| 11 | FAILED vs SUCCESS differentiation | Brute Force, Account Takeover (subtle and post-compromise modes) | ✓ |
| 12 | Hybrid ML + Rules | Phase 4.5 dynamic-weight regime | ✓ |
| 13 | Decision traceability | Full explanation envelope per response | ✓ |
| 14 | Automation-ready JSON output | All endpoints return structured JSON | ✓ |

Last full-suite verification: 2026-04-25 (red-team + regression tests
passed, 0/10 HIGH evasion risk).

---

## See also

- [`ARCHITECTURE.md`](ARCHITECTURE.md) — visual diagrams of components and scoring
- [`PIPELINE.md`](PIPELINE.md) — data, scoring, and training flows
- [`CHANGELOG.md`](CHANGELOG.md) — Phase 1 → 4.5 timeline
- [`FILE_INDEX.md`](FILE_INDEX.md) — every file in the repo
- [`metrics/`](metrics/) — visual evidence + reproducible script
- [`../PRODUCTION_STATUS.md`](../PRODUCTION_STATUS.md) — operational state
- [`../legacy/phase_3/docs/PHASE3_POSTMORTEM_ANALYSIS.md`](../legacy/phase_3/docs/PHASE3_POSTMORTEM_ANALYSIS.md) — why Phase 3 retraining failed
- [`HEURISTIC_MODULE_PROPOSAL.md`](../legacy/phase_2/docs/HEURISTIC_MODULE_PROPOSAL.md) — original 10-attack-pattern spec
- [`REQUIREMENTS_ALIGNMENT_AUDIT.md`](REQUIREMENTS_ALIGNMENT_AUDIT.md) — full 14-directives mapping
