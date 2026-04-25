# Pipelines

Three flows live in this repo:

1. **Data pipeline** — how raw login logs become trained-model artifacts
2. **Scoring pipeline** — how a single live event becomes a decision
3. **Training pipeline** — what each phase did and what it produced

---

## 1. Data pipeline

```
┌─────────────────────────────────────────┐
│ RBA dataset CSV                         │
│ 33M rows · ~1GB                         │
│ Norwegian SSO 2020-2021                 │
│ ./data/rba-dataset/rba-dataset.csv      │
└──────────────────────┬──────────────────┘
                       │
                       ▼
┌─────────────────────────────────────────┐
│ phase4b_prepare_10m_rba.py              │
│   or phase4_prepare_rba_dataset.py      │
│ (stratified streaming sampler)          │
└──────────────────────┬──────────────────┘
                       │
                       ▼
┌─────────────────────────────────────────┐
│ events_*.jsonl                          │
│ stratified, ~10% attacks                │
└──────────────────────┬──────────────────┘
                       │
                       ▼
┌─────────────────────────────────────────┐
│ preprocessing.py                        │
│ AuthenticationFeatureEngineer           │
│ (14 features, RobustScaler)             │
└─────────┬─────────────────┬─────────────┘
          │                 │
          ▼                 ▼
   ┌──────────────┐   ┌──────────────────┐
   │ X · features │   │ y · labels       │
   │ (N, 14) f32  │   │ {0=normal,1=anom}│
   └───────┬──────┘   └────────┬─────────┘
           │                   │
           └───────┬───────────┘
                   ▼
   ┌────────────────────────────────────┐
   │ phase4b_train_10m.py  or  train.py │
   └────────────────────┬───────────────┘
                        │
                        ▼
   ┌────────────────────────────────────┐
   │ ./models/path_c_*                  │
   │ IF + GB + LSTM + ensemble_weights  │
   └────────────────────────────────────┘
```

**Key constraint:** the feature engineer fits its `RobustScaler` on the
training batch and then transforms at inference. If you re-train on a
different distribution, save the scaler alongside the models — it lives
in `feature_scaler.joblib` for the Phase 4 PyTorch artifacts.

---

## 2. Scoring pipeline (live)

This is the path every event takes through the production system. It's
also the path that the red-team script exercises.

```
                          ┌─────────────────────────────────────────┐
                          │ Auth event                              │
                          │ {timestamp, source_ip, username,         │
                          │  login_result, user_agent,              │
                          │  session_id, …}                         │
                          └────────────────┬────────────────────────┘
                                           │
                                           ▼
                          ┌─────────────────────────────────────────┐
                          │ api.py · POST /score/event              │
                          └────────────────┬────────────────────────┘
                                           │
                                           ▼
                          ┌─────────────────────────────────────────┐
                          │ HybridScoringSystem (hybrid_scoring.py) │
                          └────────────────┬────────────────────────┘
                                           │
   ┌───────────────── LAYER 1 · Feature Engineering ──────────────────┐
   │                                                                  │
   │       ┌───────────────────────┐                                  │
   │       │ InputValidator.       │                                  │
   │       │   validate            │                                  │
   │       └──────────┬────────────┘                                  │
   │                  ▼                                               │
   │       ┌───────────────────────┐                                  │
   │       │ engineer_features     │                                  │
   │       │ 14 features [0,1]     │                                  │
   │       └──────────┬────────────┘                                  │
   └──────────────────┼───────────────────────────────────────────────┘
                      │
            ┌─────────┴──────────┐
            │                    │
            ▼                    ▼
   ┌─── LAYER 2 · ML Path ───┐  ┌─── LAYER 3 · Rules Path ──────────────┐
   │                          │  │                                       │
   │ ┌──────────────────────┐ │  │ ┌──────────────────────────────────┐ │
   │ │ AnomalyDetection     │ │  │ │ build_detection_context          │ │
   │ │   Ensemble           │ │  │ │ (~25 aggregated keys)            │ │
   │ │ IF + LSTM + GB       │ │  │ └────────────┬─────────────────────┘ │
   │ └──────────┬───────────┘ │  │              ▼                        │
   │            ▼             │  │ ┌──────────────────────────────────┐ │
   │ ┌──────────────────────┐ │  │ │ 13 detectors fire                │ │
   │ │ ml_score [0,1]       │ │  │ │ (per-detector score)             │ │
   │ └──────────┬───────────┘ │  │ └────────────┬─────────────────────┘ │
   │            │             │  │              ▼                        │
   └────────────┼─────────────┘  │ ┌──────────────────────────────────┐ │
                │                │ │ aggregate:                       │ │
                │                │ │   weighted_avg                   │ │
                │                │ │   + tier-based floor             │ │
                │                │ └────────────┬─────────────────────┘ │
                │                │              ▼                        │
                │                │ ┌──────────────────────────────────┐ │
                │                │ │ rules_score [0,1]                │ │
                │                │ └────────────┬─────────────────────┘ │
                │                └──────────────┼────────────────────────┘
                │                               │
                └───────────────┬───────────────┘
                                ▼
   ┌──────────────── LAYER 4 · Hybrid Decision ─────────────────────┐
   │                                                                │
   │   ┌──────────────────────────────┐                             │
   │   │ get_dynamic_weights          │                             │
   │   │ (based on fired detectors)   │                             │
   │   └────────────┬─────────────────┘                             │
   │                ▼                                                │
   │   ┌──────────────────────────────┐                             │
   │   │ final_score =                │                             │
   │   │   ml_w × ml + rules_w × rules│                             │
   │   └────────────┬─────────────────┘                             │
   │                ▼                                                │
   │   ┌──────────────────────────────┐                             │
   │   │ decision thresholds          │                             │
   │   │ ALLOW / CHALLENGE /          │                             │
   │   │   ALERT / BLOCK              │                             │
   │   └────────────┬─────────────────┘                             │
   └────────────────┼────────────────────────────────────────────────┘
                    │
                    ▼
   ┌─────────────────────────────────────────────────────────┐
   │ { final_score, decision, detectors_fired,               │
   │   ml_score, rules_score }                               │
   └─────────────────────────────────────────────────────────┘
```

### What the dynamic weights actually do

`get_dynamic_weights()` reads the detector results from the most recent
`compute_rules_score` call and returns three scalars:

| Condition | ml_weight | rules_weight | threshold_alert | threshold_block (= alert+0.3, capped 0.85) |
|---|---|---|---|---|
| Tier-1 detector fired (score ≥ 0.7): Session FP, Geo Velocity, Account Attempt Velocity | 0.15 | 0.85 | 0.25 | 0.55 |
| `rules_score > 0.7` (any combination) | 0.25 | 0.75 | 0.35 | 0.65 |
| Default (no strong signal) | 0.40 | 0.60 | 0.40 | 0.70 |

This is what makes the heuristic engine effectively dominate the hybrid
score when there's signal, and gracefully fall back to a 40/60 split when
the event is ambiguous.

### Walk-through: a Session Hijacking attack

The red-team scenario "6. Session Hijacking" has 2 events:

1. **Legitimate baseline** — `session_id="token_X"`, IP `203.0.113.10`,
   user agent `Mozilla/5.0 (Mac)`. T-60min.
2. **Hijack** — same `session_id="token_X"`, but IP `203.0.113.99`, UA
   `curl/7.64`. T=now.

When the hijack event arrives:

1. `build_detection_context` builds `session_ip_map["token_X"]` = `{
   "203.0.113.10", "203.0.113.99" }` → set has 2 IPs for one session token.
2. `SessionFingerprintViolationDetector.detect` sees that the session has
   IPs from different sources → returns score = **1.0**.
3. `compute_rules_score` aggregates: weighted-avg ≈ 0.21 (because the
   detector's weight is only 0.25/1.28). Tier-1 floor kicks in:
   `rules_score = max(0.21, 1.0 × 0.85) = 0.85`.
4. `compute_hybrid_score` reads `last_detector_details`, sees Session FP
   Violation in fired list → enters Tier-1 weight regime. Thresholds:
   alert=0.25, block=0.55.
5. ML score for this event ≈ 0.10 (the ML side has no signal — that's
   fine). `final_score = 0.15 × 0.10 + 0.85 × 0.85 = 0.74` → **BLOCK**.
6. The legitimate baseline event (the first one) doesn't have a session
   conflict yet (only one IP in the session), so it scores `final ≈ 0.10
   → ALLOW`. Correct: it's a real legitimate login.

Net: 1 of 2 events flagged. With the corrected metric
(`attack_indices=[1]` and `decision == ALLOW` as the evasion criterion),
the scenario reports **0% evasion**.

---

## 3. Training pipeline (historical view)

Three training runs were attempted; one is in production, two are
archived. Each run produced one model directory in `models/`.

```
   ┌─────────────────────────────┐         ┌──────────────────────────┐
   │ Phase 2 (production)        │   ───►  │ ./models/path_c_v1.0/    │ ◄── loaded by
   │ train.py                    │         │ (6 files, *.pkl + JSON)  │     hybrid_
   │ ~10k synthetic events       │         │                          │     scoring.py
   └─────────────────────────────┘         └──────────────────────────┘     default

   ┌─────────────────────────────┐         ┌──────────────────────────┐
   │ Phase 3 retraining          │   ───►  │ ./models/                │ ◄── rolled back
   │ phase3_retrain_models.py    │         │   path_c_retrained_v2.0/ │     (deleted in
   │ (adversarial synthetic)     │         │                          │      4.5 cleanup)
   └─────────────────────────────┘         └──────────────────────────┘

   ┌─────────────────────────────┐         ┌──────────────────────────┐
   │ Phase 4 PyTorch retrain     │   ───►  │ ./models/                │ ◄── reference only
   │ phase4_retrain_lstm_torch + │         │   path_c_gpu_v1.0/       │     (archived)
   │ phase4_enhance_ensemble_    │         │ (8 files, .pt + .joblib  │
   │   torch                     │         │  + JSON)                 │
   └─────────────────────────────┘         └──────────────────────────┘

   ┌─────────────────────────────┐         ┌──────────────────────────┐
   │ Phase 4B 10M scale-up       │   ───►  │ ./models/                │ ◄── deleted
   │ phase4b_train_10m.py        │         │   path_c_gpu_v2.0/       │     (cleanup —
   │ (2M sample, 200k attacks)   │         │                          │      ROC-AUC
   └─────────────────────────────┘         └──────────────────────────┘      0.501 useless)
```

### Outcomes summary

| Phase | Train data | Attacks labeled | LSTM | GB | Ensemble ROC-AUC | Final state |
|---|---|---|---|---|---|---|
| Phase 2 | ~10k synthetic | low | stub (mocked) | stub | ~0.49 | **production** |
| Phase 3 | 10k adversarial-balanced | 3,000 | not trained (no TF) | retrained CPU | 0.49 | **rolled back** |
| Phase 4 | 10k mixed (RBA + red-team) | 1,500 | trained PyTorch GPU | trained | 0.516 | archived |
| Phase 4B | 2M sample of RBA | 200,000 | trained PyTorch GPU | HistGB | 0.501 | deleted |

### Why none of these moved production

Whatever ROC-AUC the ML side achieves, the Phase 4.5 dynamic-weight regime
drops `ml_weight` to 0.15 when a high-confidence detector fires. So a
0.516 → 0.501 ML "regression" multiplied by 0.15 is invisible in the
hybrid score (≈ 0.002 difference in `final_score`). The hybrid score is
dominated by the 13 detectors, not by the ML.

The Phase 4B experiment is the empirical confirmation that **more data
does not help** with the current 14-feature space — the ROC-AUC stays at
~0.5 from 1,500 attacks to 200,000 attacks. The next ML improvement
requires new features (IP/ASN reputation, TLS fingerprint, behavioral
biometrics — Phase 4C scope), not more data or different models.

---

## See also

- `ARCHITECTURE.md` — component-level diagrams
- `CHANGELOG.md` — what each phase decided and why
- `metrics/` — visual evidence of the pipeline outcomes
- `tests/test_heuristic_engine.py` — executable specification of the
  scoring pipeline's invariants
