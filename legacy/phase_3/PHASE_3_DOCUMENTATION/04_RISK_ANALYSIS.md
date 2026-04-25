# Phase 3: Risk Analysis & Mitigation

---

## Risk Matrix

| Risk | Probability | Impact | Severity | Mitigation |
|------|------------|--------|----------|-----------|
| ML doesn't improve scores | LOW (5%) | HIGH | 🔴 HIGH | Fallback to Phase 3B only (dynamic scoring) |
| Dynamic scoring breaks normal events | MEDIUM (15%) | HIGH | 🟠 MEDIUM | Regression testing before deploy |
| Retraining causes model bloat | LOW (5%) | LOW | 🟢 LOW | Monitor model sizes |
| Inference latency increases | LOW (10%) | MEDIUM | 🟡 MEDIUM | Performance testing required |
| Red-team test framework has bugs | MEDIUM (20%) | MEDIUM | 🟠 MEDIUM | Manual spot-check scenarios |

---

## Detailed Risk Analysis

### Risk 1: ML Models Don't Improve After Retraining

**Scenario**: Retrain models with adversarial data, but ML scores stay at 0.17 instead of improving to 0.60+

**Probability**: LOW (5%)  
**Why**: Adversarial patterns are statistically very different from normal behavior. Models should detect this easily.

**Impact**: HIGH
- Phase 3A would not achieve expected benefit
- Would still have 27% evasion instead of 16%
- System not production-ready

**Mitigation**:

1. **Monitor during training** (Real-time check):
   ```python
   # After training, immediately test on red-team data
   hijacking_events = red_team_adversarial["6. Session Hijacking"]
   hijacking_features = engineer.engineer_features(hijacking_events)
   ml_scores = ensemble.predict_proba(hijacking_features)
   
   if ml_scores.mean() < 0.50:
       print("⚠️ WARNING: ML scores still low, retraining failed!")
       ACTIVATE FALLBACK
   ```

2. **Fallback plan**:
   - Skip Phase 3A, proceed directly to Phase 3B (dynamic scoring only)
   - Result: ~40% evasion (better than 94%, but not excellent)
   - Requires manual decision: accept or investigate further

3. **Investigation steps** (if needed):
   - Check training data quality (adversarial labels correct?)
   - Verify features are being engineered correctly
   - Check if models are actually being trained (not cached)
   - Try different hyperparameters (contamination, learning_rate)

**Owner**: Claude (during Phase 3A)  
**Detection Point**: End of training validation

---

### Risk 2: Dynamic Scoring Creates False Positives on Benign Events

**Scenario**: New dynamic weighting logic flags legitimate user events as ALERT/BLOCK

**Probability**: MEDIUM (15%)  
**Why**: Dynamic scoring changes decision boundaries, which could affect edge cases

**Impact**: HIGH
- Legitimate users blocked from authentication
- User frustration, support tickets
- System unusable in production

**Mitigation**:

1. **Regression testing is MANDATORY** (Phase 3C):
   ```python
   # Test on 1000 random historical normal events
   normal_events = load_historical_events(limit=1000)
   results_df, summary = system.score_events(normal_events)
   
   # Check: how many flagged as ALERT or BLOCK?
   high_risk = (results_df['decision'].isin(['ALERT', 'BLOCK'])).sum()
   
   if high_risk > 50:  # >5% false positive rate
       print("🔴 ABORT: Too many false positives")
       ROLLBACK_TO_PHASE2
   ```

2. **Validate thresholds** (Before deploying):
   - CHALLENGE (0.2-0.35) should allow 95%+ of normal events
   - ALERT (0.35-0.7) should allow 99%+ of normal events
   - Adjust thresholds if needed

3. **Manual review** (High-confidence):
   - Sample 50 normal events that score highest
   - Verify they're actually normal (not edge cases)
   - Confirm detector logic is sound

**Owner**: Claude (Phase 3C regression testing)  
**Detection Point**: Before production deployment

**Rollback**: Revert `compute_hybrid_score()` to fixed weights (5 min)

---

### Risk 3: Model Size Bloat

**Scenario**: Retrained models are larger than originals, consuming too much memory/disk

**Probability**: LOW (5%)  
**Why**: Retraining doesn't change model architecture, just weights

**Impact**: LOW
- Models might grow from 65MB → 70MB (acceptable)
- If somehow grows to 500MB+, could be issue

**Mitigation**:

1. **Monitor during training**:
   ```python
   import os
   
   # Check model file sizes
   if_size = os.path.getsize('models/path_c_retrained_v2.0/isolation_forest.joblib')
   lstm_size = os.path.getsize('models/path_c_retrained_v2.0/lstm_encoder.h5')
   gb_size = os.path.getsize('models/path_c_retrained_v2.0/gradient_boosting.joblib')
   
   total = (if_size + lstm_size + gb_size) / 1024 / 1024  # MB
   
   if total > 100:
       print(f"⚠️ WARNING: Models grew to {total:.1f}MB")
       # Investigate (maybe serialization issue?)
   ```

2. **Fallback**: Keep original models, don't deploy larger ones

**Owner**: Claude (after training)  
**Detection Point**: End of Phase 3A

---

### Risk 4: Inference Latency Increases

**Scenario**: New models are slower to inference, causing system latency to exceed 2s per 100 events

**Probability**: LOW (10%)  
**Why**: Retraining uses same architecture, shouldn't change speed significantly

**Impact**: MEDIUM
- If latency grows to 3-5s, still acceptable but slower
- If latency grows to 10s+, system becomes unusable

**Mitigation**:

1. **Benchmark before/after** (Phase 3C):
   ```bash
   # Time the full pipeline on 100 events
   time python3 << 'EOF'
   system = HybridScoringSystem(model_path="./models/path_c_retrained_v2.0")
   results = system.score_events(test_events)
   EOF
   
   # Expected: <1.5 seconds total
   ```

2. **If latency increases**:
   - Profile which component is slow (IF? LSTM? GB?)
   - Consider model compression (quantization, pruning)
   - Or revert to original models

**Owner**: Claude (Phase 3C)  
**Detection Point**: Before production deployment

---

### Risk 5: Red-Team Test Framework Has Bugs

**Scenario**: `red_team_adversarial.py` generates invalid test data or miscalculates evasion metrics

**Probability**: MEDIUM (20%)  
**Why**: Complex test generation, possible edge cases in event construction

**Impact**: MEDIUM
- Might report false "success" when system isn't actually better
- Or report false "failure" when system is actually good
- Metrics unreliable

**Mitigation**:

1. **Manual spot-check** (Phase 3C):
   ```python
   # Pick one attack scenario and manually inspect
   hijacking = red_team_scenarios["6. Session Hijacking"]
   
   # Print first few events
   for event in hijacking['events'][:3]:
       print(json.dumps(event, indent=2))
   
   # Verify manually:
   # - session_id same? ✓
   # - source_ip different? ✓
   # - timestamp makes sense? ✓
   ```

2. **Compare against historical data**:
   - Real session hijacking in prod logs should look similar
   - If doesn't match, question test validity

3. **Run tests multiple times**:
   - Randomness in ML might cause variance
   - If results vary wildly (e.g., 16% vs 45% evasion), investigate
   - Expect ±3-5% variance is normal

**Owner**: Claude + User judgment  
**Detection Point**: Phase 3C validation

---

### Risk 6: Detector Logic Has False Negatives

**Scenario**: SessionFingerprintViolation detector doesn't fire in some edge cases, giving false sense of security

**Probability**: LOW (10%)  
**Why**: Detector logic seems sound, but complex conditions might miss cases

**Impact**: HIGH
- System thinks it's detecting something when it's not
- False sense of security

**Mitigation**:

1. **Unit test detectors** (Phase 3C):
   ```python
   # Test SessionFingerprintViolation with known hijacking
   context = build_detection_context([hijacking_event_1, hijacking_event_2])
   
   rules_engine = HybridRiskEngine()
   score, details = rules_engine.compute_rules_score(hijacking_event_2, context)
   
   # Verify SessionFingerprintViolation fired
   assert any(d['name'] == 'SessionFingerprintViolation' for d in details)
   assert score > 0.9  # High confidence
   ```

2. **Edge case testing**:
   - Same IP but different device
   - Different IP but same device
   - 59 seconds apart (< 60s threshold)
   - 61 seconds apart (> 60s threshold)

**Owner**: Claude (Phase 3C)  
**Detection Point**: Unit test phase

---

## Risk Response Plan

### If ML Doesn't Improve (Risk 1)

```
DETECTION: ML scores on red-team still <0.50 after training
↓
DECISION POINT:
  Option A: Investigate further (45 min)
            - Check training data
            - Try different hyperparameters
            - If improves: Continue to Phase 3B
            - If doesn't: Go to Option B
  
  Option B: Skip Phase 3A, do Phase 3B only
            - Proceed with dynamic scoring
            - Result: ~40% evasion (acceptable but not ideal)
            - Document decision in PRODUCTION_STATUS.md
            - Deploy as "Phase 3 Partial"
```

### If False Positives on Normal Events (Risk 2)

```
DETECTION: >5% of normal events flagged as ALERT/BLOCK
↓
IMMEDIATE ACTION: ROLLBACK
- Revert compute_hybrid_score() to fixed 0.4/0.6 weights
- Back to Phase 2 behavior (94% evasion)
- Investigate root cause (which detector causing false positives?)
- Adjust thresholds and retry
```

### If Latency Increases (Risk 4)

```
DETECTION: Phase 3C benchmarking shows >2.5s per 100 events
↓
DECISION POINT:
  If 2.5-3.5s: Acceptable, document and proceed
  If >3.5s: Profile the bottleneck
    - LSTM inference? Consider quantization
    - Feature engineering? Already optimized
    - Rules engine? Cache recent computations
```

---

## Pre-Deployment Checklist

Before deploying Phase 3 to production:

- [ ] ML scores improved: 0.17 → 0.60+ on adversarial patterns
- [ ] Cross-validation AUC ≥ 0.85
- [ ] No regression on normal events: >95% ALLOW/CHALLENGE
- [ ] Latency <2s per 100 events
- [ ] All 10 attacks <20% evasion (average)
- [ ] Manual spot-check of test data quality
- [ ] Detector unit tests passing
- [ ] Documentation complete and reviewed
- [ ] Rollback plan tested (can revert in <5 min)
- [ ] All team members briefed
- [ ] Go/No-Go decision from user

---

## Post-Deployment Monitoring

After Phase 3 deploys to production:

**Daily Checks** (First week):
- False positive rate on real auth traffic
- Evasion rate on real attacks (if any)
- System latency percentiles (p50, p95, p99)
- ML score distributions

**Weekly Checks**:
- Detector firing patterns
- Threshold appropriateness
- Model drift (are adversarial patterns evolving?)

**Monthly Checks**:
- A/B test: Phase 2 vs Phase 3 effectiveness
- Cost-benefit of dynamic scoring complexity
- Consider retraining with newer data

---

## Rollback Procedures

### Quick Rollback (< 5 minutes)

Revert to Phase 2 fixed weights:

```bash
# In heuristic_rules.py, revert compute_hybrid_score():
# OLD (Phase 2):
final = 0.4 * ml_score + 0.6 * rules_score

# NEW (Phase 3):
weights = self.get_dynamic_weights(...)
final = weights['ml_weight'] * ml_score + weights['rules_weight'] * rules_score

# To rollback: Comment out Phase 3 code, uncomment Phase 2
```

### Model Rollback (< 2 minutes)

Revert to original ML models:

```bash
# In hybrid_scoring.py:
# OLD path:
model_path = "./models/path_c_v1.0"  # Original

# NEW path:
model_path = "./models/path_c_retrained_v2.0"  # Retrained

# To rollback: Change path back to v1.0
```

### Full Rollback (System restart, < 5 min)

If anything goes wrong:
1. Stop API/Flask service
2. Revert code changes (git checkout)
3. Restart service
4. Verify normal operations

---

## Owner Accountability

| Risk | Owner | Actions | Timeline |
|------|-------|---------|----------|
| ML scores | Claude | Monitor, investigate, fallback | During Phase 3A |
| False positives | Claude | Regression testing, adjust thresholds | Phase 3C |
| Latency | Claude | Benchmarking, profiling | Phase 3C |
| Bugs in test | Claude + User | Spot-check, manual validation | Phase 3C |
| Deployment decision | User | Approve/reject based on metrics | After Phase 3C |

---

*Last updated: 2026-04-24*  
*Next review: Phase 3C completion*

