# Phase 3 Architecture Decision: Dynamic Scoring + ML Retraining

**Date**: 2026-04-24  
**Status**: Design Document - Pre-Implementation  
**Authors**: Claude Haiku 4.5 + User (Adrian Medina)  
**Decision**: Implement Option B (ML Retraining) + Dynamic Scoring System

---

## Executive Summary

Phase 2 hardening successfully implemented 3 critical detectors (SessionFingerprintViolation, AccountAttemptVelocity, GeolocationVelocity) that fire with perfect accuracy (score 1.0). However, the hybrid scoring formula `Final = 0.4×ML + 0.6×Rules` produces insufficient final scores because:

1. **ML models give very low scores (0.17-0.18) for session/geographic attack patterns** - They were trained on normal behavior and don't recognize these attacks as anomalies
2. **Even perfect rules scores (1.0) get undermined** by the weak ML contribution: `Final = 0.4×0.17 + 0.6×1.0 = 0.668` (barely ALERT)
3. **Weight optimization alone cannot fix this** - Increasing detector weights to 51% of rules weight provided minimal improvement

**Proposed Solution**: Combine ML model retraining with dynamic scoring that adjusts weights based on detector confidence. This creates a context-aware system that trusts heuristics when they have high confidence and trusts ML when it's confident.

---

## Problem Analysis

### Current State (After Phase 2 Hardening)

| Attack Pattern | Detector | Detector Score | ML Score | Rules Score | Final Score | Decision | Expected |
|---|---|---|---|---|---|---|---|
| Session Hijacking | SessionFingerprintViolation | 1.0 ✅ | 0.17 ❌ | 1.0 | 0.668 | ALERT | BLOCK |
| Geographic Impossibility | GeolocationVelocity | 1.0 ✅ | 0.18 ❌ | 1.0 | 0.668 | ALERT | BLOCK |
| Account Enumeration | AccountAttemptVelocity | 1.0 ✅ | 0.22 ❌ | 0.85 | 0.598 | ALERT | BLOCK |
| Credential Stuffing (Slow) | Distributed + Velocity | 0.6 | 0.14 ❌ | 0.65 | 0.389 | CHALLENGE | ALERT |

**Key Insight**: Detectors work perfectly, but ML scores are too low to create conclusive decisions. The formula cannot handle a scenario where heuristics are confident but ML is uncertain.

### Root Cause: ML Model Training Blind Spot

The ML ensemble (Isolation Forest + LSTM Autoencoder + Gradient Boosting) was trained on:
- Historical authentication logs (20k events)
- Labeled as "normal" or "anomalous" based on statistical deviation
- NOT explicitly trained on adversarial attack patterns

When it encounters:
- **Session token reuse from different IP** → "Normal, people travel and use different networks"
- **Login from 2 cities in 30 minutes** → "This is rare but statistically possible, not impossible"
- **100 failed attempts then success** → "Normal, users retry passwords"

Result: Anomaly scores of 0.14-0.22, indicating "mostly normal behavior with slight oddity"

### Why Phase 3.1 Weight Optimization Failed

We increased detector weights:
- SessionFingerprintViolation: 0.12 → 0.25 (+108%)
- AccountAttemptVelocity: 0.11 → 0.22 (+100%)
- GeolocationVelocity: 0.10 → 0.20 (+100%)

But **the bottleneck is the 0.4 ML weight**, not the rules weight distribution:

```
Before optimization:
Final = 0.4 × 0.17 + 0.6 × 1.0 = 0.668 → ALERT

After optimization (Rules_Score still ~1.0):
Final = 0.4 × 0.17 + 0.6 × 1.0 = 0.668 → ALERT

No improvement because ML score didn't change
```

The 0.4 coefficient acts as a ceiling on improvement. Even with perfect rules (1.0), if ML is 0.17, the formula caps final score at 0.4 + 0.6 = 1.0, but the effective contribution is limited by the lower component.

---

## Solution Design: Dynamic Scoring

### Concept

Replace fixed `Final = 0.4×ML + 0.6×Rules` with a context-aware formula that adjusts weights based on **detector confidence**.

### Detector Confidence Classification

**High Confidence Detectors** (very low false positive rate):
- `SessionFingerprintViolation`: Same token from different IP/device is cryptographically impossible to be legitimate within <60s window
- `GeolocationVelocity`: Impossible travel physics - NYC to LA in 30 min is physically impossible
- `AccountAttemptVelocity`: >5 unique accounts from 1 IP in 60min indicates automated enumeration

**Medium Confidence Detectors** (some false positives, context-dependent):
- `DistributedAttackDetector`: Multiple IPs with failures could be legitimate retry patterns
- `OffPeakActivityDetector`: Off-peak activity is legitimate for support staff, international teams

**Low Confidence Detectors** (high false positive potential):
- `BotActivityDetector`: Regular patterns can occur in legitimate cron jobs
- `DeviceFingerprintMismatch`: Device changes happen with legitimate behavior

### Dynamic Weighting Logic

```python
def get_dynamic_weights(fired_detectors, rules_score):
    """
    Determine ML/Rules weights based on detector confidence
    """
    high_confidence_detectors = [
        'SessionFingerprintViolation',
        'GeolocationVelocity',
        'AccountAttemptVelocity'
    ]
    
    high_conf_fired = sum(1 for d in fired_detectors if d in high_confidence_detectors)
    
    if high_conf_fired >= 1:
        # High confidence detector fired - trust heuristics heavily
        return ml_weight=0.15, rules_weight=0.85, threshold_alert=0.25
        
    elif rules_score > 0.7:
        # Strong heuristic signal without high-confidence detector
        return ml_weight=0.25, rules_weight=0.75, threshold_alert=0.35
        
    else:
        # Ambiguous pattern - balanced approach
        return ml_weight=0.4, rules_weight=0.6, threshold_alert=0.4
```

### Results with Dynamic Scoring Only (No ML Retraining)

| Attack | Current (Fixed 0.4/0.6) | Dynamic Scoring |
|--------|------------------------|-----------------|
| Session Hijacking | ALERT (0.668) | BLOCK (0.876) |
| Geographic Impossibility | ALERT (0.668) | BLOCK (0.876) |
| Account Enumeration | ALERT (0.598) | BLOCK (0.720) |
| Credential Stuffing | CHALLENGE (0.389) | ALERT (0.515) |

**Improvement**: ~30-40% evasion reduction, but still not <20% target

---

## Integrated Solution: ML Retraining + Dynamic Scoring

### ML Retraining Strategy

**Objective**: Increase ML anomaly scores for adversarial patterns from 0.17 → 0.60+

**Approach**:
1. Use red-team adversarial events as positive training examples for "attack" class
2. Mix with 70% normal behavior data
3. Retrain IF + LSTM + Gradient Boosting with balanced classes

**Expected Results**:
```
Before Retraining (Current):
- Session Hijacking ML_Score: 0.17
- Normal event ML_Score: 0.05

After Retraining:
- Session Hijacking ML_Score: 0.65  (+283%)
- Normal event ML_Score: 0.05  (unchanged)
```

### Combined Effect: Dynamic Scoring + Retrained ML

| Attack | Dynamic Only | Dynamic + Retrained ML | Target |
|--------|------------|----------------------|--------|
| Session Hijacking | 0.876 (BLOCK) | 0.952 (BLOCK) | BLOCK ✅ |
| Geographic Impossibility | 0.876 (BLOCK) | 0.952 (BLOCK) | BLOCK ✅ |
| Account Enumeration | 0.720 (BLOCK) | 0.880 (BLOCK) | BLOCK ✅ |
| Credential Stuffing (Slow) | 0.515 (ALERT) | 0.780 (BLOCK) | BLOCK ✅ |
| Brute Force | Lower | 0.710 (ALERT) | ALERT ✅ |
| Device Fingerprint | 0.625 (ALERT) | 0.755 (BLOCK) | BLOCK ✅ |
| Off-Peak Evasion | 0.430 (ALERT) | 0.620 (ALERT) | ALERT ✅ |
| **Average Evasion** | **40%** | **<20%** | **<20%** |

---

## Implementation Plan

### Phase 3A: ML Retraining (~3 hours)

**Step 1**: Generate adversarial training dataset (45 min)
```python
# Use red_team_adversarial.py scenarios as "attack" labels
# Combine with normal events (70/30 split)
# Create balanced training set of 14k events
```

**Step 2**: Retrain ensemble models (1h 30m)
```python
# Isolation Forest with contamination=0.25
# LSTM Autoencoder with threshold tuning
# Gradient Boosting with class weight balancing
# Use GridSearchCV for hyperparameter optimization
```

**Step 3**: Validate retraining (45 min)
```python
# Test on historical data (should still detect normal anomalies)
# Test on red-team scenarios (should now score 0.6+)
# Verify no regression on benign events
```

**Deliverables**:
- `models/path_c_retrained_v2.0/` (3 retrained models)
- `RETRAINING_VALIDATION.md` (metrics before/after)

### Phase 3B: Dynamic Scoring Implementation (~1.5 hours)

**Step 1**: Implement dynamic weight logic (30 min)
```python
# In heuristic_rules.py
# Add compute_dynamic_weights(fired_detectors, rules_score)
# Update compute_hybrid_score() to use dynamic weights
```

**Step 2**: Update decision thresholds (15 min)
```python
# ALLOW: <0.2 (fixed)
# CHALLENGE: 0.2-0.35 (was 0.2-0.4)
# ALERT: 0.35-0.7 (was 0.4-0.7)
# BLOCK: ≥0.7 (fixed)
```

**Step 3**: Integration & testing (45 min)
```python
# Modify hybrid_scoring.py to use new dynamic system
# Re-run red_team_adversarial.py
# Validate all 10 attack patterns
```

**Deliverables**:
- Updated `heuristic_rules.py`
- Updated `hybrid_scoring.py`
- `RED_TEAM_FINAL_REPORT.md`

### Phase 3C: Final Validation (~1 hour)

**Tests**:
1. Red-team validation: All 10 attacks <20% evasion
2. Regression testing: Normal events still score <0.2
3. Timing: System still completes <2s on 100 events
4. Documentation: Update PRODUCTION_STATUS.md

---

## Risk Analysis

### Why This Will Work

1. **Detectors are already correct** - SessionFingerprintViolation fires with 1.0 score on true positives
2. **ML retraining targets the blind spot** - Explicitly teaches models about adversarial patterns
3. **Dynamic scoring is theoretically sound** - Higher confidence = higher weight is rational
4. **Conservative fallback** - Ambiguous patterns still use balanced 0.4/0.6

### Potential Risks

| Risk | Probability | Mitigation |
|------|------------|-----------|
| ML overfits to red-team patterns | MEDIUM | Use cross-validation + hold-out test set |
| Dynamic weights introduce false positives | MEDIUM | Test on 6 months of historical logs |
| Model inference latency increases | LOW | Retraining doesn't change model architecture |
| Retraining doesn't improve ML scores | LOW | If happens, revert to dynamic-only approach (40% improvement) |

---

## Success Metrics

### Primary Goals

✅ **All 10 attack patterns <20% evasion rate**
- Session Hijacking: 100% → <10%
- Geographic Impossibility: 100% → <10%
- Account Enumeration: 71% → <20%
- Brute Force: 98% → <20%

✅ **No regression on benign events**
- Normal authentication events remain <0.2 final score
- MFA/challenge events remain 0.2-0.35

✅ **Production readiness**
- System <2s latency per 100 events
- All tests passing
- Documentation complete

### Secondary Goals

⚠️ **Maintain/improve model robustness**
- Retraining doesn't reduce detection of novel anomalies
- Cross-validation accuracy ≥90%

---

## Timeline & Ownership

| Phase | Component | Duration | Owner | Status |
|-------|-----------|----------|-------|--------|
| 3A | Data generation | 45 min | Claude | Pending |
| 3A | Model retraining | 1h 30m | Claude | Pending |
| 3A | Validation | 45 min | Claude | Pending |
| 3B | Dynamic scoring code | 30 min | Claude | Pending |
| 3B | Integration & tests | 60 min | Claude | Pending |
| 3C | Final validation | 1h | Claude + User | Pending |
| **Total** | | **~5 hours** | | |

---

## Decision Checkpoint

**Question for User**: 
Before proceeding with implementation, confirm:

1. ✅ Proceed with Option B (ML Retraining) + Dynamic Scoring?
2. ✅ Target <20% average evasion across all 10 attacks?
3. ✅ Timeline estimate: 5 hours total implementation?

If YES to all: Proceed to Phase 3A data generation

---

## Related Documents

- `PRODUCTION_STATUS.md` - Current system state (Phase 2 complete)
- `RED_TEAM_REPORT.md` - Vulnerability assessment that led to this decision
- `red_team_adversarial.py` - Test harness for validation
- `heuristic_rules.py` - Where detectors are implemented
- `hybrid_scoring.py` - Scoring formula (will be updated)

---

## Appendix: Why This Is Better Than Alternatives

### Alternative A: Redefine "Evasion" Metric
- Count CHALLENGE (0.2-0.4) as "detected"
- **Problem**: Not honest - CHALLENGE is less secure than ALERT/BLOCK
- **Result**: Reports 40% evasion but system still vulnerable

### Alternative C: Just Increase Rules Weight Further
- Change to 0.3 ML / 0.7 Rules
- **Problem**: Doesn't help attacks with low Rules scores
- **Result**: Marginal improvement, doesn't solve root cause

### Option B (This Document): ML Retraining + Dynamic Scoring
- **Addresses root cause**: ML now recognizes attacks
- **Intelligent weighting**: Contexts determine trust levels
- **Honest metrics**: Real improvement, not redefined metrics
- **Production-ready**: Defensible architecture decision

---

*Document Created*: 2026-04-24 11:30 UTC  
*Next Action*: User approval + proceed to Phase 3A

