# Phase 3: Rollback Plan

**Status**: Pre-Deployment  
**Last Updated**: 2026-04-24

---

## Rollback Decision Tree

```
                          ISSUE DETECTED
                               ↓
                    ┌─────────────────────┐
                    │  Severity Level?    │
                    └─────────────────────┘
                          ↙        ↘
                      CRITICAL    WARNING
                          ↓          ↓
                     ROLLBACK    INVESTIGATE
```

---

## Severity Levels

### 🔴 CRITICAL (Immediate Rollback Required)

Conditions that require immediate rollback:
- False positive rate > 10% on normal events (system blocks legitimate users)
- Inference latency > 5s per 100 events (system becomes unusable)
- ML models crash during inference
- Database/storage issues due to model size
- Security vulnerability discovered in new code

**Action**: Execute Quick Rollback (< 5 minutes)

---

### 🟠 WARNING (Investigate & Decide)

Conditions that warrant investigation:
- ML scores didn't improve as expected (0.17 stayed at 0.17)
- False positive rate 5-10% (concerning but manageable)
- Latency 2.5-3.5s per 100 events (acceptable but slower)
- Evasion rate 20-30% (better than Phase 2 but below target)
- Some edge cases in dynamic scoring

**Action**: Investigate (45 min), then decide Continue or Rollback

---

### 🟢 ACCEPTABLE (Monitor & Proceed)

Conditions that are acceptable:
- Expected metrics achieved (evasion <20%)
- False positive rate < 5%
- Latency < 2s per 100 events
- No critical bugs found
- All tests passing

**Action**: Deploy to production with monitoring

---

## Quick Rollback (< 5 minutes)

### Scenario 1: False Positives on Normal Events

**Detection**:
```bash
# During Phase 3C regression testing
python3 << 'EOF'
normal_events = load_historical_events(limit=100)
results = system.score_events(normal_events)
high_risk_count = (results['decision'].isin(['ALERT', 'BLOCK'])).sum()

if high_risk_count > 5:  # >5% false positive rate
    print("🔴 CRITICAL: Too many false positives, rollback!")
    EXECUTE_ROLLBACK()
EOF
```

**Rollback Steps**:

1. **Revert dynamic scoring logic** (30 seconds):
   ```bash
   # File: heuristic_rules.py
   # Find compute_hybrid_score() function
   # Comment out Phase 3 code, uncomment Phase 2 code:
   
   # REVERT from:
   # weights = self.get_dynamic_weights(fired_detectors, rules_score)
   # ml_w = weights['ml_weight']
   # rules_w = weights['rules_weight']
   
   # TO (Phase 2):
   # ml_w = 0.4
   # rules_w = 0.6
   ```

2. **Revert model path** (30 seconds):
   ```bash
   # File: hybrid_scoring.py
   # Find __init__() method
   # Change from:
   # model_path = "./models/path_c_retrained_v2.0"
   # TO:
   # model_path = "./models/path_c_v1.0"
   ```

3. **Restart service** (1-2 minutes):
   ```bash
   # If API is running
   # pkill -f flask_app.py
   # python3 flask_app.py
   
   # Or if Docker
   # docker restart hybrid-anomaly-api
   ```

4. **Verify** (1 minute):
   ```bash
   python3 << 'EOF'
   # Quick sanity check
   normal_events = load_historical_events(limit=10)
   results = system.score_events(normal_events)
   
   if all(results['decision'] == 'ALLOW'):
       print("✅ Rollback successful, system back to Phase 2")
   else:
       print("❌ Rollback incomplete, investigate further")
   EOF
   ```

**Result**: System reverts to Phase 2 behavior (fixed 0.4/0.6 weights)

---

### Scenario 2: ML Models Don't Improve

**Detection** (End of Phase 3A training):
```bash
python3 << 'EOF'
# Test ML scores on adversarial data
hijacking_events = red_team_scenarios["6. Session Hijacking"]
hijacking_features = engineer.engineer_features(hijacking_events)
ml_scores = ensemble.predict_proba(hijacking_features)

if ml_scores.mean() < 0.50:
    print(f"⚠️ ML scores only {ml_scores.mean():.2f}, below target 0.60")
    DECISION_POINT()
EOF
```

**Decision Tree**:

```
ML Scores Low (< 0.50)
        ↓
    ┌───┴───┐
    │       │
INVESTIGATE  SKIP_PHASE_3A
    ↓           ↓
   (45min)   PROCEED_3B
    │           ↓
    ├─ Check  Dynamic Scoring
    │  data   Only (40% evasion)
    │  quality
    ├─ Try
    │  different
    │  hyperparams
    │
    └─→ If still low:
        Accept 40% result
        OR continue investigating
```

**Rollback Actions**:

Option A - Skip Phase 3A, do Phase 3B only:
```bash
# Don't save retrained models, keep original v1.0
rm -rf models/path_c_retrained_v2.0/

# Proceed with dynamic scoring code (don't change model_path)
# Result: ~40% evasion (better than 94%, but not excellent)
```

Option B - Continue investigating:
```bash
# Try different hyperparameters in Phase 3A
# Check training data quality (are labels correct?)
# Try different feature engineering
# Time investment: 1-2 additional hours
```

---

### Scenario 3: Inference Latency Too High

**Detection** (Phase 3C benchmarking):
```bash
import time

start = time.time()
results = system.score_events(test_100_events)
elapsed = time.time() - start

if elapsed > 3.5:
    print(f"⚠️ Latency {elapsed:.1f}s too high, investigate")
```

**Rollback Steps**:

If latency > 3.5s and unacceptable:

1. **Profile the bottleneck**:
   ```python
   # Which component is slow?
   # Feature engineering, ML inference, or rules?
   
   import cProfile
   cProfile.run('system.score_events(test_events)', 'profile.txt')
   ```

2. **Potential fixes** (before rollback):
   ```bash
   # Option 1: Optimize LSTM inference (quantization, TensorFlow Lite)
   # Option 2: Cache feature engineering results
   # Option 3: Use batch inference for multiple events
   
   # If none of these work in 30 min:
   ```

3. **Rollback to Phase 2**:
   ```bash
   # Revert model path to v1.0 (original)
   # Revert dynamic scoring to fixed weights
   # System returns to Phase 2 performance
   ```

---

## Intermediate Rollback (Partial Fix)

### If Only Phase 3B Is Problematic

If dynamic scoring causes issues but ML retraining is good:

```bash
# Keep retrained models (path_c_retrained_v2.0)
# Revert dynamic scoring to fixed weights

# In hybrid_scoring.py:
model_path = "./models/path_c_retrained_v2.0"  # Keep retrained

# In heuristic_rules.py:
# Use fixed weights (not dynamic)
ml_weight = 0.4  # Fixed
rules_weight = 0.6  # Fixed

# Result: ~27% evasion (Phase 3A benefit without Phase 3B complexity)
```

---

## Full Rollback (System Reset)

If something goes fundamentally wrong:

```bash
# Option 1: Revert all code changes
git checkout HEAD~1  # Go back to Phase 2 commit

# Option 2: Revert just the critical files
git checkout HEAD -- heuristic_rules.py hybrid_scoring.py

# Option 3: Manual revert (if git unavailable)
# See "Quick Rollback" section above

# Restart service
pkill -f flask_app.py
python3 flask_app.py

# Verify Phase 2 working
python3 red_team_adversarial.py
# Should show ~94% evasion (Phase 2 baseline)
```

---

## Monitoring for Degradation

Post-deployment monitoring to catch issues early:

### Daily Checks (First Week)

```bash
#!/bin/bash
# daily_health_check.sh

echo "=== Phase 3 Health Check ==="

# 1. Sample 100 normal events, check FP rate
python3 << 'EOF'
results = system.score_events(normal_events)
fp_rate = (results['decision'].isin(['ALERT', 'BLOCK'])).sum() / len(results)
if fp_rate > 0.05:
    print(f"⚠️ WARNING: FP rate {fp_rate:.1%}")
    # Could trigger automatic alert
else:
    print(f"✓ FP rate {fp_rate:.1%} (acceptable)")
EOF

# 2. Check inference latency (p95)
python3 << 'EOF'
latencies = []
for batch in batches:
    t0 = time.time()
    results = system.score_events(batch)
    latencies.append(time.time() - t0)

p95_latency = np.percentile(latencies, 95)
if p95_latency > 2.0:
    print(f"⚠️ WARNING: p95 latency {p95_latency:.2f}s")
else:
    print(f"✓ p95 latency {p95_latency:.2f}s")
EOF

# 3. Check ML scores on random events
python3 << 'EOF'
ml_scores = ensemble.predict_proba(features)
if ml_scores.mean() > 0.3 on normal:
    print("⚠️ WARNING: ML scores too high on normal")
else:
    print(f"✓ ML scores normal: {ml_scores.mean():.3f}")
EOF
```

### Weekly Review

```python
# weekly_metrics_report.py

def weekly_health_check():
    # Aggregate metrics from the week
    # Check:
    # - FP rate trend (is it increasing?)
    # - Evasion rate (did we improve vs Phase 2?)
    # - ML score distributions
    # - Detector firing patterns
    
    # If any metric degrading:
    #   Generate alert for human review
    #   Consider rollback if trend continues
    
    pass
```

---

## Communication Plan

### If Rollback Needed

**Immediate (5 minutes)**:
- Notify development team that rollback is happening
- Inform user of issue and action taken

**Short-term (1 hour)**:
- Provide incident report: what went wrong
- Share rollback results (system back to Phase 2)
- Propose next steps (investigate root cause)

**Follow-up (24 hours)**:
- Post-mortem analysis
- Root cause identified
- Plan to prevent recurrence
- Decision: try Phase 3 again or accept Phase 2 results

### If Mitigation Successful

**Immediate**:
- Document what was done
- Update monitoring/alerting

**Short-term**:
- Continue monitoring closely
- Adjust thresholds if needed

---

## Version Control & Checkpoints

### Git Tags for Rollback Points

```bash
# Before starting Phase 3
git tag phase_2_stable  # Current working state

# After Phase 3A (ML retraining)
git tag phase_3a_complete

# After Phase 3B (dynamic scoring)
git tag phase_3_complete

# If rollback needed:
git checkout phase_2_stable  # Back to Phase 2
```

### Backup Original Models

```bash
# Before retraining
cp -r models/path_c_v1.0 models/path_c_v1.0_backup

# If retraining goes wrong, original is safe
```

---

## Decision Matrix: Rollback or Continue?

| Condition | FP Rate | Latency | ML Scores | Evasion | Action |
|-----------|---------|---------|-----------|---------|--------|
| All good | <5% | <2s | 0.60+ | <20% | ✅ DEPLOY |
| Minor latency | <5% | 2-2.5s | 0.60+ | <20% | ✅ DEPLOY + monitor |
| ML didn't improve | <5% | <2s | <0.50 | 25-30% | ⚠️ DECIDE (3B only or investigate) |
| High FP rate | >10% | <2s | 0.60+ | <20% | 🔴 ROLLBACK |
| Both latency & FP | >7% | >3s | 0.60+ | <20% | 🔴 ROLLBACK |

---

## Rollback Checklist

Before any rollback:

- [ ] Confirm severity level (CRITICAL vs WARNING)
- [ ] Notify team of issue
- [ ] Get user approval (if possible)
- [ ] Backup current state (git tag, model snapshots)
- [ ] Execute rollback steps
- [ ] Verify Phase 2 behavior restored
- [ ] Document what happened
- [ ] Plan investigation/remediation

---

## Contacts & Escalation

| Issue | Owner | Action | Escalate If |
|-------|-------|--------|-------------|
| False positives | Claude | Investigate detector logic | >10% FP rate |
| Latency | Claude | Profile bottleneck | >3.5s per 100 events |
| ML scores | Claude | Check training data | <0.50 mean score |
| Decision | User | Approve/Reject | N/A |

---

## Lessons Learned (Pre-Deployment)

If this is the first time deploying Phase 3, create a post-deployment review to capture:

- What worked well?
- What surprised you?
- What could be improved?
- Any edge cases discovered?

Document in: `PHASE_3_POSTMORTEM.md`

---

*Plan effective date: When Phase 3 enters testing*  
*Next review: After Phase 3C validation*  
*Owner: Claude (during implementation), User (deployment decision)*

