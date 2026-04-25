# Phase 3: ML Retraining + Dynamic Scoring
**Documentation Index**

---

## Overview
Phase 3 addresses the fundamental bottleneck discovered in Phase 2: ML models give very low scores (0.17) for adversarial patterns because they weren't trained on attack data. Combined with a fixed hybrid formula `0.4×ML + 0.6×Rules`, this prevents conclusive detection even when heuristics are perfect (score 1.0).

**Solution**: Retrain ML models with adversarial patterns + implement dynamic scoring that adjusts weights based on detector confidence.

**Timeline**: ~5 hours total  
**Target**: Reduce average evasion from 94% to <20% across all 10 attack patterns

---

## Documents

### 1. **01_ARCHITECTURE_DESIGN.md** ⭐ START HERE
Complete technical specification:
- Problem analysis (why Phase 2 hardening hit a wall)
- Root cause explanation (ML model blind spot)
- Solution design (ML retraining + dynamic scoring)
- Implementation plan (Phase 3A + 3B breakdown)
- Risk analysis and mitigation
- Success metrics

**Read time**: 15 minutes  
**Contains**: All architectural decisions and rationale

---

### 2. **02_IMPLEMENTATION_CHECKLIST.md**
Step-by-step task breakdown:

**Phase 3A - ML Retraining (3 hours)**
- [ ] Generate adversarial training dataset from red_team_adversarial.py
- [ ] Split data: 70% normal + 30% adversarial
- [ ] Retrain Isolation Forest with contamination=0.25
- [ ] Retrain LSTM Autoencoder with new thresholds
- [ ] Retrain Gradient Boosting with class weights
- [ ] Cross-validate models (hold-out test set)
- [ ] Test models on historical logs (regression check)
- [ ] Save to `models/path_c_retrained_v2.0/`

**Phase 3B - Dynamic Scoring (1.5 hours)**
- [ ] Implement `compute_dynamic_weights()` in heuristic_rules.py
- [ ] Update `compute_hybrid_score()` to use dynamic formula
- [ ] Adjust decision thresholds for CHALLENGE (0.2-0.35)
- [ ] Modify hybrid_scoring.py to load retrained models
- [ ] Run full red-team validation
- [ ] Document results in RED_TEAM_FINAL_REPORT.md

**Phase 3C - Final Validation (1 hour)**
- [ ] All 10 attacks <20% evasion
- [ ] No regression on benign events
- [ ] System latency <2s per 100 events
- [ ] Update PRODUCTION_STATUS.md
- [ ] Tag release: `phase_3_complete`

---

### 3. **03_EXPECTED_METRICS.md**
Before/after comparison for all 10 attack patterns:
- Detailed scoring examples (with calculations)
- ML score improvements: 0.17 → 0.65+
- Final score improvements with dynamic weighting
- Expected evasion rates per attack
- Performance benchmarks (timing)

---

### 4. **04_RISK_ANALYSIS.md**
Potential issues and mitigations:
- ML overfitting to red-team patterns
- False positives on benign events
- Model inference latency
- Retraining not improving scores (fallback plan)

---

### 5. **05_ROLLBACK_PLAN.md**
If something goes wrong:
- How to revert to Phase 2 (fixed 0.4/0.6 weights)
- How to revert to original ML models
- Emergency procedures
- Communication plan

---

## Quick Start

```bash
# 1. Read the architecture design
cat 01_ARCHITECTURE_DESIGN.md

# 2. Review the checklist
cat 02_IMPLEMENTATION_CHECKLIST.md

# 3. Understand expected results
cat 03_EXPECTED_METRICS.md

# 4. Then: Run Phase 3A (ML Retraining)
# Then: Run Phase 3B (Dynamic Scoring)
# Then: Run Phase 3C (Final Validation)
```

---

## Key Decision Points

- **Confirm ML retraining is necessary?** → YES (0.17 is too low)
- **Confirm dynamic scoring approach?** → YES (high-confidence detectors deserve higher weight)
- **Target <20% evasion?** → YES (production readiness threshold)
- **Proceed with implementation?** → [AWAITING USER APPROVAL]

---

## Related Files in Project

- `heuristic_rules.py` - Will add dynamic weighting logic
- `hybrid_scoring.py` - Will load retrained models + use new formula
- `red_team_adversarial.py` - Source of training data + validation
- `anomaly_detection_ensemble.py` - ML models (will be retrained)
- `PRODUCTION_STATUS.md` - Will be updated with Phase 3 results

---

## Timeline

```
Start (Now)
    ↓
Phase 3A: ML Retraining (3 hours)
    ├─ Generate adversarial dataset (45 min)
    ├─ Retrain 3 models (1h 30m)
    └─ Validate retraining (45 min)
    ↓
Phase 3B: Dynamic Scoring (1.5 hours)
    ├─ Implement dynamic weights (30 min)
    ├─ Update thresholds (15 min)
    └─ Integration & testing (45 min)
    ↓
Phase 3C: Final Validation (1 hour)
    ├─ Red-team validation
    ├─ Regression testing
    └─ Documentation
    ↓
COMPLETE: System <20% evasion, Production Ready ✅
```

**Total**: ~5 hours from start to production-ready system

---

## Contact & Status

- **Lead**: Claude Haiku 4.5
- **Decision Maker**: Adrian Medina (User)
- **Status**: Design approved, awaiting implementation approval

Last updated: 2026-04-24

