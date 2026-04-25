# Phase 4 Quick Start Guide

**Status**: ✅ Executed 2026-04-25 — outcome: archived, not promoted. See `PRODUCTION_STATUS.md` § "2026-04-25 Update" for full results.

**Outcome summary**: ran end-to-end on RTX 4070 with PyTorch (TF dropped GPU on Windows native; ported the LSTM script). Trained on RBA real-data (33M Norwegian SSO logins) + red-team adversarial. LSTM ROC-AUC 0.485, GB 0.516, ensemble 0.516. End-to-end integration test (`phase4_validate_endtoend.py`, 2026-04-25) showed **0.0pp delta** vs Phase 2 production ML in every red-team scenario — the heuristic engine dominates the hybrid score (ml_weight ≤ 0.15 when high-confidence detectors fire). Archived in `./models/path_c_gpu_v1.0/`, NOT promoted.

**The actual win came from heuristic-engine fixes** (5 cascading bugs) — see Phase 4.5 section in `PRODUCTION_STATUS.md`. Average evasion: 94% → 0.1%.

---

## Original guide preserved below for context

**Total Time (original estimate)**: ~4-5 weeks (3 weeks active work + 1-2 weeks GPU training)
**Dependency (original)**: NVIDIA RTX 4070 + TensorFlow installed

---

## 📋 What's Prepared (3 Scripts Ready)

| Script | Purpose | Time | GPU? |
|--------|---------|------|------|
| `phase4_retrain_lstm_gpu.py` | Retrain LSTM with adversarial data | 30-45 min | ✅ YES |
| `phase4_enhance_ensemble.py` | Add IF diversity + optimize weights | 20-30 min | ⚠️ CPU |
| `PHASE3_POSTMORTEM_ANALYSIS.md` | Learn from Phase 3 failure | Reading | ❌ No |

**Total documentation**: 4 files created
- `PHASE_4_GPU_ROADMAP.md` - Full implementation roadmap
- `PHASE3_POSTMORTEM_ANALYSIS.md` - Detailed analysis of why Phase 3 failed
- `phase4_retrain_lstm_gpu.py` - GPU-optimized LSTM retraining
- `phase4_enhance_ensemble.py` - Ensemble diversity optimization

---

## 🚀 Quick Start (When GPU Arrives)

### Step 0: Verify GPU Setup (5 min)

```bash
# Install TensorFlow with GPU
pip install tensorflow[and-cuda]

# Verify GPU is recognized
python3 << 'EOF'
import tensorflow as tf
print(tf.config.list_physical_devices('GPU'))
# Should output: [PhysicalDevice(name='/physical_device:GPU:0', device_type='GPU')]
EOF
```

### Step 1: Retrain LSTM (45 min active + 2-3 min GPU compute)

```bash
python3 phase4_retrain_lstm_gpu.py
```

**Expected output**:
```
✓ GPU detected: [PhysicalDevice(...)]
✓ Engineered 10000 × 14 features
✓ Starting training...
[GPU actively training LSTM...]
✅ TRAINING COMPLETE
  • Anomaly detection score: 0.29 → 0.68 (+134%)
  • Separation ratio: 1.04x → 2.8x
```

**What it creates**: `./models/path_c_gpu_v1.0/lstm_autoencoder.h5`

### Step 2: Optimize Ensemble Weights (20 min)

```bash
python3 phase4_enhance_ensemble.py
```

**Expected output**:
```
🌳 Training Isolation Forest variants...
  ✓ IF_conservative (contamination=0.1)
  ✓ IF_medium (contamination=0.3)
  ✓ IF_aggressive (contamination=0.5)

🚀 Training Gradient Boosting...
  ✓ ROC-AUC: 0.58

⚖️  Optimizing ensemble weights...
  ✓ Best weights found (ROC-AUC: 0.82)
  • LSTM: 45%
  • IF_medium: 25%
  • GB: 20%
  • IF_conservative: 10%
  • IF_aggressive: 0%

✅ ENSEMBLE COMPLETE
  • Anomaly detection: 0.17 → 0.71 (+318%)
  • Separation ratio: 3.4x → 4.1x
```

**What it creates**: 
- `./models/path_c_gpu_v1.0/ensemble_weights.json`
- `./models/path_c_gpu_v1.0/if_*.joblib`

### Step 3: Run Red-Team Validation (10 min)

```bash
python3 red_team_adversarial.py
```

**Expected output**:
```
Session Hijacking:          10-15% evasion (vs 100% before)
Geographic Impossibility:   5-10% evasion (vs 100% before)
Account Enumeration:        20-25% evasion (vs 71% before)
────────────────────────────
AVERAGE:                    25-35% evasion (vs 94% before) ✅

VERDICT: System is ROBUST - Ready for production
```

---

## ⚡ Performance Expectations

### GPU Utilization
```
RTX 4070: 8GB VRAM

Phase 4A (LSTM Training):
  • GPU memory: ~250MB (3% utilization)
  • Time: 2-3 minutes per epoch, 100 epochs = 3-5 min total
  • Batch size: 64 (GPU-optimized)
  
Phase 4B (Ensemble Optimization):
  • GPU memory: ~150MB (2% utilization)
  • CPU time: 20-30 min (weight search)
  • Mostly running on CPU
```

### Score Improvements

| Metric | Phase 2 | Phase 4 | Improvement |
|--------|---------|---------|-------------|
| ML Score (adversarial) | 0.17 | 0.70 | +312% |
| Ensemble ROC-AUC | 0.49 | 0.82 | +67% |
| Separation Ratio | 3.4x | 4.5x | +32% |
| **Average Evasion** | **94%** | **25-35%** | **-65-70%** |

---

## 📊 Phase 3 vs Phase 4: Why Phase 4 Will Work

### Why Phase 3 Failed

```
Phase 3A: Retrain ML
  ❌ No TensorFlow → Can't train LSTM (50% of ensemble missing)
  ❌ Synthetic data → ROC-AUC stuck at 0.49 (random)
  ❌ Features too simple → Can't distinguish session hijacking
  Result: ML scores stayed at 0.17-0.29, no improvement

Phase 3B: Dynamic Scoring
  ❌ Implementation broken (detector details not passed)
  ❌ Lower thresholds without better ML made things worse
  Result: 100% evasion (worse than Phase 2)
```

### Why Phase 4 Will Work

```
Phase 4A: LSTM with GPU + TensorFlow ✅
  ✅ TensorFlow available → Can train real LSTM
  ✅ GPU acceleration → 100+ epochs of training
  ✅ Better data understanding → LSTM learns reconstruction patterns
  Expected: ML scores 0.17 → 0.70+ (4x improvement)

Phase 4B: Ensemble Diversity ✅
  ✅ Multiple IF variants capture different anomalies
  ✅ GB + LSTM capture different patterns
  ✅ Optimized weights maximize combined power
  Expected: ROC-AUC 0.49 → 0.82 (1.67x improvement)

Combined Effect ✅
  ✅ 4x better ML scores + 1.67x better ensemble = 6.7x overall
  ✅ Session Hijacking: 100% evasion → 10-15% evasion
  ✅ System becomes production-ready
```

---

## 🎯 Success Criteria

Before deploying Phase 4 to production, verify:

```python
# Red-team validation targets
Session Hijacking evasion:           < 15% ✅
Geographic Impossibility evasion:     < 10% ✅
Average evasion (all 10 attacks):     < 30% ✅
LSTM ROC-AUC:                         > 0.75 ✅
Ensemble ROC-AUC:                     > 0.80 ✅
Inference latency (100 events):       < 0.5s ✅
System stability (24h uptime test):   No crashes ✅
```

---

## ⚠️ If Something Goes Wrong

### LSTM Training Fails
```bash
# Check GPU memory
python3 -c "import tensorflow as tf; gpus = tf.config.list_physical_devices('GPU'); print(tf.config.experimental.get_memory_info('GPU:0'))"

# If OOM: Reduce batch size in script
batch_size = 32  # was 64
epochs = 150     # was 100 (takes longer but uses less memory)
```

### Ensemble Weights Don't Improve
```bash
# This shouldn't happen, but if ROC-AUC < 0.75:
# 1. Check LSTM model quality (lstm_config.json)
# 2. Try different weight search ranges in phase4_enhance_ensemble.py
# 3. Consider adding OneClassSVM as 6th model

# Fallback: Use Phase 2 weights (still better than Phase 3)
ml_weight = 0.4
rules_weight = 0.6
```

### Red-Team Still Shows High Evasion (>40%)
```bash
# Phase 4C: Add better features
# 1. Implement session-specific features
# 2. Add behavioral biometrics
# 3. Run phase4_enhanced_features.py (create if needed)
```

---

## 📚 Learning Resources

### If You Want to Understand the Code

1. **Start here**: `PHASE3_POSTMORTEM_ANALYSIS.md`
   - Explains why Phase 3 failed
   - Shows what Phase 4 fixes

2. **Then read**: `PHASE_4_GPU_ROADMAP.md`
   - Full technical specification
   - Expected results per phase
   - Hardware requirements

3. **Implementation**: Run scripts in order
   - `phase4_retrain_lstm_gpu.py` - See LSTM training in action
   - `phase4_enhance_ensemble.py` - See weight optimization

### Key Concepts

```
Feature Engineering: Raw events → 14 normalized features [0,1]
  └─ Used by: ALL ML models (IF, LSTM, GB)

Isolation Forest: Isolates anomalies in feature space
  └─ Fast, good for high-dimensional data
  └─ Problem: Needs good features to work

LSTM Autoencoder: Learns to reconstruct normal sequences
  └─ If reconstruction error high → Likely anomalous
  └─ Problem: Needs GPU to train properly

Gradient Boosting: Boosted decision trees
  └─ Learns patterns from features + labels
  └─ Problem: Can overfit on synthetic data

Hybrid Score: Combines ML (probabilistic) + Rules (deterministic)
  └─ ML captures novel patterns
  └─ Rules catch known attack signatures
  └─ Together: >80% detection rate possible
```

---

## 🔧 Maintenance After Phase 4

### Monitoring (Weekly)

```bash
# Check ML model scores on recent events
python3 << 'EOF'
system = HybridScoringSystem(model_path="./models/path_c_gpu_v1.0")
recent_events = load_recent_events(hours=1)  # Last 1 hour
results = system.score_events(recent_events)

# Alert if:
# - Mean ML score > 0.3 (system detecting too many as anomalies)
# - False positive rate > 5% (legitimate users blocked)
# - Median decision = CHALLENGE instead of ALLOW (threshold drift)
EOF
```

### Retraining (Quarterly)

```bash
# Gather 3 months of real attack logs (if available)
# Run Phase 4A with real data instead of synthetic
# Expect ML scores to improve further (0.70 → 0.80+)
```

### Performance Tuning (As Needed)

```python
# If detection is still missing attacks:
# 1. Lower threshold_block from 0.7 to 0.65
# 2. Adjust detector weights in heuristic_rules.py
# 3. Consider adding new detectors for specific patterns

# If too many false positives:
# 1. Raise threshold_alert from 0.4 to 0.5
# 2. Increase rules_weight from 0.6 to 0.7
# 3. Adjust IF contamination levels
```

---

## 📞 Quick Reference

### Commands

```bash
# Prepare Phase 4A data
python3 phase3_generate_adversarial_dataset.py  # (already done)

# GPU Step 1: Retrain LSTM
python3 phase4_retrain_lstm_gpu.py              # Takes ~5 min

# GPU Step 2: Optimize ensemble
python3 phase4_enhance_ensemble.py              # Takes ~30 min

# Validation
python3 red_team_adversarial.py                 # Takes ~2 min

# Check results
cat models/path_c_gpu_v1.0/lstm_config.json    # LSTM metrics
cat models/path_c_gpu_v1.0/ensemble_weights.json  # Ensemble weights
```

### Expected Files After Phase 4

```
./models/path_c_gpu_v1.0/
├── lstm_autoencoder.h5           # Trained LSTM
├── lstm_encoder.h5               # LSTM encoder (inference)
├── lstm_config.json              # LSTM threshold + metrics
├── if_conservative.joblib        # IF variant 1
├── if_medium.joblib              # IF variant 2
├── if_aggressive.joblib          # IF variant 3
├── gradient_boosting.joblib      # GB model
├── ensemble_weights.json         # Optimized weights
└── training_metadata.json        # Hyper-parameters used
```

---

## 💡 Tips for Success

1. **Start with Phase 4A first**
   - It's the longest, so run it while you do other things
   - GPU trains automatically, no babysitting needed

2. **Monitor GPU temperature**
   - RTX 4070 should stay <80°C
   - If >85°C, your room might be hot

3. **Don't run both scripts in parallel**
   - Run 4A, wait for results
   - Then run 4B
   - This avoids GPU memory conflicts

4. **Keep Phase 2 as fallback**
   - Keep original models: `./models/path_c_v1.0/`
   - If Phase 4 doesn't improve: `hybrid_scoring.py` can revert instantly

5. **Document your runs**
   - Save output of each script
   - Note GPU temperature/memory during training
   - Helps with future optimization

---

## 📅 Estimated Timeline

```
Day 1: GPU Setup
  └─ 30 min: Install TensorFlow + CUDA
  └─ 10 min: Verify GPU recognition

Days 2-3: Phase 4A (LSTM Retraining)
  └─ 45 min active setup
  └─ 5 min actual GPU training time
  └─ 30 min validation

Days 4-5: Phase 4B (Ensemble Optimization)
  └─ 20 min setup
  └─ 30 min weight search
  └─ 10 min validation

Days 6-7: Red-team Testing + Documentation
  └─ 10 min: Run red-team test
  └─ 30 min: Document results
  └─ 30 min: Update PRODUCTION_STATUS.md

TOTAL: 1 week active work
       (Assuming Phase 4C not needed)
```

---

## ✅ Final Checklist

- [ ] GPU installed and recognized by TensorFlow
- [ ] Training data exists: `./data/training_adversarial_balanced.jsonl`
- [ ] Phase 4A script ready: `phase4_retrain_lstm_gpu.py`
- [ ] Phase 4B script ready: `phase4_enhance_ensemble.py`
- [ ] Documentation reviewed: `PHASE3_POSTMORTEM_ANALYSIS.md`
- [ ] Phase 2 models backed up: `./models/path_c_v1.0/` (fallback)
- [ ] GPU temperature monitoring setup
- [ ] Red-team test ready: `red_team_adversarial.py`

---

**When GPU Arrives:**
1. Follow Quick Start (Step 0-3)
2. Verify success criteria are met
3. Update PRODUCTION_STATUS.md
4. Deploy to production

**Questions?** Check `PHASE_4_GPU_ROADMAP.md` for details, or `PHASE3_POSTMORTEM_ANALYSIS.md` for technical deep-dive.

---

*Prepared: 2026-04-24*  
*Ready to execute: When RTX 4070 available*  
*Expected completion: 1 week from GPU arrival*
