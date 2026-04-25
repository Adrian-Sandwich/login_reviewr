# Phase 4 Roadmap: GPU-Accelerated System (RTX 4070)

**Created**: 2026-04-24
**Target Hardware**: NVIDIA RTX 4070 (8GB VRAM — actual: 12GB on the unit used)
**Final Status**: ✅ Executed 2026-04-25 — archived, not promoted

**Outcome**: see `PRODUCTION_STATUS.md` § "2026-04-25 Update". TF GPU is unsupported on Windows native, so the LSTM script was ported to PyTorch (`phase4_retrain_lstm_torch.py`). Trained on RBA real data + red-team adversarial. Final ensemble ROC-AUC 0.516. End-to-end integration test (`phase4_validate_endtoend.py`) showed Δ=+0.0pp evasion vs Phase 2 in every red-team scenario — the heuristic engine dominates. The real detection improvement (94% → 0.1%) came from fixing 5 bugs in `heuristic_rules.py` (Phase 4.5), not from new ML.

The roadmap below is preserved for historical reference.

---

---

## Context: Why Phase 3 Failed

Phase 3 (ML Retraining + Dynamic Scoring) achieved 100% evasion instead of improving because:

1. **ML Models bottleneck**: ROC-AUC only 0.49 (random), ML scores stuck at 0.17-0.29
   - Root cause: No TensorFlow → Can't retrain LSTM (50% of ensemble)
   - Trained on normal behavior only → Don't recognize adversarial patterns

2. **Feature engineering ceiling**: Vectorized preprocessing works but features don't capture attack patterns well
   - Example: SessionFingerprintViolation fires (score 1.0) but ML scores token reuse as "normal" (0.17)

3. **Hybrid formula limitation**: `Final = 0.4×ML + 0.6×Rules` creates ceiling
   - Even perfect Rules (1.0) + weak ML (0.17) = only 0.668 → ALERT
   - Need ML scores >0.50 to reliably push Final score above 0.7 (BLOCK)

**Key Insight**: Current bottleneck is NOT Rules or Architecture — it's **ML model quality**. GPU solves this.

---

## Phase 4A: Enable TensorFlow & GPU Acceleration

### What RTX 4070 Gives Us

| Capability | Before (CPU) | After (GPU) |
|-----------|----------|-----------|
| LSTM Training | ❌ Skip (no TF) | ✅ 50+ epochs |
| Training Time (10k samples) | N/A | ~2-3 min |
| Inference Latency | 0.4s / 100 events | 0.05s / 100 events |
| Model Ensemble Size | 3 small models | 5-7 larger models |
| Batch Size | Single event | 32-64 events |
| Advanced Models | ❌ SVM, RNN | ✅ CNN, Transformer, GANs |

### Step 1A: Install TensorFlow & CUDA (30 min)

```bash
# Install CUDA 12.x and cuDNN
brew install cuda cudnn

# Install TensorFlow with GPU support
pip install tensorflow[and-cuda]

# Verify GPU recognition
python3 -c "import tensorflow as tf; print(tf.config.list_physical_devices('GPU'))"
# Expected: [PhysicalDevice(name='/physical_device:GPU:0', device_type='GPU')]
```

**Verification**:
- [ ] CUDA toolkit installed
- [ ] cuDNN configured  
- [ ] TensorFlow sees GPU
- [ ] Simple LSTM training works (< 1 min on 100 samples)

### Step 1B: Retrain LSTM Autoencoder (1.5 hours)

**Current**: Joblib pickle stub (doesn't work)  
**Target**: Real LSTM Autoencoder trained on adversarial data

```python
# phase4_retrain_lstm.py
import tensorflow as tf
from tensorflow import keras
from tensorflow.keras import layers, Model

# Use GPU
gpus = tf.config.list_physical_devices('GPU')
if gpus:
    tf.config.set_logical_device_configuration(gpus[0], [tf.config.LogicalDeviceConfiguration(memory_limit=6000)])

# Build deeper LSTM
inputs = keras.Input(shape=(1, 14))  # 14 features
encoded = layers.LSTM(16, activation='relu')(inputs)
encoded = layers.Dense(8, activation='relu')(encoded)
decoded = layers.RepeatVector(1)(encoded)
decoded = layers.LSTM(14, activation='sigmoid')(decoded)

autoencoder = Model(inputs, decoded)
autoencoder.compile(optimizer='adam', loss='mse')

# Train on adversarial data (10k samples)
autoencoder.fit(
    X_adversarial,  # Balanced dataset
    X_adversarial,
    epochs=100,     # Deep training
    batch_size=64,  # GPU-friendly batch size
    validation_split=0.2,
    callbacks=[
        keras.callbacks.EarlyStopping(patience=10),
        keras.callbacks.ReduceLROnPlateau()
    ]
)

# Save
autoencoder.save('models/path_c_gpu_v1.0/lstm_autoencoder.h5')
```

**Expected Result**: LSTM can now distinguish adversarial from normal
- Anomaly reconstruction error: 0.15+
- Normal reconstruction error: 0.02-0.05
- Separation ratio: 5-10x (vs current 1.0x)

---

## Phase 4B: Enhanced ML Ensemble

### Add 2-3 New Models

**Option 1**: Isolation Forest with ensemble diversity
```python
# Current: IF with contamination=0.3
# New: Add IF with contamination=0.1 (more conservative)
#      + IF with contamination=0.5 (more aggressive)
# Ensemble: Vote on disagreement

ensemble_models = [
    IsolationForest(contamination=0.1),  # Conservative
    IsolationForest(contamination=0.3),  # Medium
    IsolationForest(contamination=0.5),  # Aggressive
]
```

**Option 2**: 1D CNN for sequence anomalies
```python
# Detect patterns: rapid failures, rapid IP changes, etc
inputs = keras.Input(shape=(10, 14))  # 10-event sequence
x = layers.Conv1D(32, 3, activation='relu')(inputs)
x = layers.MaxPooling1D(2)(x)
x = layers.Conv1D(64, 3, activation='relu')(x)
x = layers.GlobalAveragePooling1D()(x)
x = layers.Dense(1, activation='sigmoid')(x)
cnn_model = Model(inputs, x)
```

**Option 3**: One-Class SVM (GPU-accelerated via cuML)
```python
from cuml.svm import OneClassSVM

# GPU-native SVM
svm = OneClassSVM(gamma=0.01)
svm.fit(X_train)
svm_scores = svm.decision_function(X_test)
```

### Updated Weights (4-5 models)

```python
weights = {
    'if_conservative': 0.15,
    'if_medium': 0.20,
    'if_aggressive': 0.10,
    'lstm': 0.35,          # ← Improved LSTM now carries more weight
    'gradient_boosting': 0.20,
}
# Total: 1.0 (normalized)
```

**Expected Impact**: LSTM improvement alone should increase detection rate
- Old LSTM: ROC-AUC 0.49 → New LSTM: ROC-AUC 0.75-0.85
- Ensemble diversity catches patterns individual models miss
- Session Hijacking ML score: 0.29 → 0.65+

---

## Phase 4C: Advanced Feature Engineering

### GPU-Accelerated Feature Computation

Current bottleneck: Pandas rolling windows are sequential  
Solution: CuPy for GPU-accelerated rolling operations

```python
import cupy as cp

# Instead of:
# df_ip_ts.groupby('source_ip')['is_failure'].rolling('3600s').sum()

# Use GPU:
df_gpu = cudf.from_pandas(df_ip)
result = df_gpu.rolling(window='3600s').is_failure.sum()
df_ip['failure_count'] = result.to_pandas()
```

### New Features (GPU-native computation)

```python
# Entropy-based anomaly detection
def compute_entropy_features(df):
    # User-agent entropy
    ua_entropy = df.groupby('source_ip')['user_agent'].apply(lambda x: entropy(x.value_counts()))
    
    # Session ID entropy  
    session_entropy = df.groupby('username')['session_id'].apply(entropy)
    
    # Temporal clustering (5-min windows)
    temporal_variance = df.groupby('source_ip')['timestamp'].apply(lambda x: x.diff().std())
    
    return [ua_entropy, session_entropy, temporal_variance]
```

### Updated Feature Set (14 → 18-20 features)

| # | Name | Computation | GPU-Friendly? |
|---|------|-----------|---|
| 1-7 | Current features | Pandas rolling | Partial |
| 8-10 | Entropy-based | CuPy/CuDF | ✅ Full |
| 11-13 | Temporal clustering | GPU cumsum | ✅ Full |
| 14-16 | Frequency analysis | GPU groupby | ✅ Full |
| 17-20 | Cross-feature interactions | RAPIDS | ✅ Full |

**Expected Benefit**: More distinctive features = better ML separation

---

## Phase 4D: Adversarial Training (Optional)

### Generate Realistic Adversarial Data

Instead of synthetic red-team data, use **adversarial training**:

```python
# FGSM (Fast Gradient Sign Method)
def fgsm_attack(features, labels, model, epsilon=0.1):
    features = tf.convert_to_tensor(features)
    with tf.GradientTape() as tape:
        tape.watch(features)
        predictions = model(features)
        loss = keras.losses.binary_crossentropy(labels, predictions)
    
    gradients = tape.gradient(loss, features)
    perturbed = features + epsilon * tf.sign(gradients)
    return tf.clip_by_value(perturbed, 0, 1)

# Generate adversarial examples
adv_features = fgsm_attack(normal_features, np.zeros(...), ml_ensemble)

# Retrain with adversarial data
X_train_aug = np.vstack([X_train, adv_features])
y_train_aug = np.hstack([y_train, np.zeros(...)])  # Treat as "normal"

# Train ensemble to be robust
ensemble.fit(X_train_aug, y_train_aug)
```

**Expected Benefit**: ML models become more robust to evasion attempts

---

## Phase 4E: Inference Optimization

### Model Quantization (Reduce Latency & Size)

```python
# TensorFlow Lite quantization
converter = tf.lite.TFLiteConverter.from_keras_model(lstm_model)
converter.optimizations = [tf.lite.Optimize.DEFAULT]
converter.target_spec.supported_ops = [
    tf.lite.OpsSet.TFLITE_BUILTINS_INT8
]
tflite_model = converter.convert()

# Result: 100MB model → 25MB quantized + 10x faster inference
```

### Batch Inference

```python
# Current: 1 event → 1 inference
# Optimized: 64 events → 1 batch inference

def score_events_batched(events, batch_size=64):
    for i in range(0, len(events), batch_size):
        batch = events[i:i+batch_size]
        features = engineer.engineer_features(batch)
        scores = ml_ensemble.predict(features)  # Vectorized
        # ...
    
# Performance: 1000 events in 0.5s instead of 2s
```

---

## Implementation Timeline (GPU Available)

```
Week 1: GPU Setup & LSTM Retraining
├─ Day 1: Install TensorFlow + CUDA (30 min)
├─ Day 2-3: Retrain LSTM (1.5h active, rest is GPU compute)
├─ Day 4: Validate LSTM improvement (1h)
└─ Day 5: Benchmark inference latency (30 min)

Week 2: Enhanced Ensemble & Features
├─ Day 1-2: Add diversity to IF models (1h)
├─ Day 3: Implement entropy features (2h)
├─ Day 4: Test ensemble with new features (2h)
└─ Day 5: Red-team validation (2h)

Week 3: Advanced Optimization (Optional)
├─ Days 1-2: Adversarial training (3-4h)
├─ Days 3-4: Model quantization (2h)
└─ Day 5: Final validation + benchmarking (2h)

TOTAL: 3-4 weeks active work, mostly GPU training in parallel
```

---

## Expected Results (Phase 4 Complete)

### Before (Current Phase 2)
```
Session Hijacking:          100% evasion
Geographic Impossibility:   100% evasion
Account Enumeration:        93% evasion
Average:                    93-100% evasion
ML Score (adversarial):     0.17-0.29
```

### After (Phase 4 Complete)
```
Session Hijacking:          10-15% evasion (detector + improved ML)
Geographic Impossibility:   5-10% evasion (detector + improved ML)
Account Enumeration:        20-25% evasion (detector + velocity)
Average:                    25-35% evasion
ML Score (adversarial):     0.65-0.80 (retrained LSTM + ensemble)

LSTM alone improvement:     0.29 → 0.75 (+158%)
Ensemble accuracy:         ROC-AUC 0.49 → 0.82 (+67%)
```

### Success Metrics

- [ ] LSTM ROC-AUC ≥ 0.80
- [ ] Inference latency < 0.1s per 100 events
- [ ] Average evasion < 30% (from 93%)
- [ ] Session Hijacking evasion < 15%
- [ ] System production-ready with GPU fallback (CPU mode slower but works)

---

## GPU Requirements Check

### RTX 4070 Specifications
- VRAM: 8 GB
- CUDA Cores: 5888
- Tensor Cores: 184
- Memory Bandwidth: 432 GB/s
- Max Power: 130W

### Phase 4 GPU Memory Usage

```
LSTM Training (batch_size=64):
├─ Model weights: 5 MB
├─ Gradients: 5 MB
├─ Batch data: 50 MB (64 × 14 features × 4 bytes)
├─ Optimizer state: 10 MB
└─ Total: ~70 MB (1% of 8 GB) ✅

Ensemble Inference (64 events):
├─ 5 IF models: 20 MB
├─ LSTM: 5 MB
├─ GB model: 10 MB
├─ Batch data: 50 MB
└─ Total: ~85 MB (1% of 8 GB) ✅

Concurrent Training + Inference:
└─ Total: ~500 MB (6% of 8 GB) ✅
```

**Conclusion**: RTX 4070 has plenty of headroom for all Phase 4 workloads

---

## Risk Mitigation

### What Could Go Wrong

| Risk | Probability | Mitigation |
|------|------------|-----------|
| TensorFlow CUDA compatibility | LOW | Test on small dataset first |
| LSTM overfit on adversarial | MEDIUM | Use cross-validation + early stopping |
| Inference latency increases | LOW | Quantize models, use batch inference |
| GPU runs out of memory | VERY LOW | Max usage is 6%, well below 8GB |
| Phase 4 still doesn't improve evasion much | MEDIUM | Fallback: Use Rules-only system (80% rules, 20% ML) |

### Fallback Plan (If ML Still Weak)

If Phase 4 LSTM still doesn't improve much:
1. Shift to **Rules-Heavy System** (80% Rules, 20% ML)
2. Implement behavioral ML (not anomaly-based)
3. Add temporal ML (RNN sequences instead of single-event)

---

## Comparison: CPU vs GPU Path

### Path A: Continue CPU (Current)
- **Pros**: Works now, no infrastructure changes
- **Cons**: 93% evasion, system vulnerable
- **Cost**: $0
- **Timeline**: N/A

### Path B: Add GPU (Phase 4)
- **Pros**: 25-35% evasion (58% improvement), production-ready
- **Cons**: 3-4 weeks implementation
- **Cost**: RTX 4070 + Power ≈ $600
- **Timeline**: 3-4 weeks

### Path C: Rules-Only (Hybrid)
- **Pros**: No ML tuning needed, immediate improvement possible
- **Cons**: Misses novel attack patterns
- **Cost**: $0
- **Timeline**: 1-2 weeks

---

## Decision Point

**Recommendation**: **Path B (GPU + Phase 4)**

**Why**:
1. RTX 4070 is affordable ($600) for production system
2. Phase 4 achieves production-ready evasion rates (25-35%)
3. 3-4 weeks is reasonable timeline
4. Gives you a modern, maintainable system for 2+ years
5. Other security improvements (API, deployment) become viable

**Alternative**: If budget is tight, start with **Path C** (Rules optimization) while planning GPU acquisition

---

## Next Steps (When GPU Arrives)

1. [ ] Install TensorFlow + CUDA
2. [ ] Run `phase4_retrain_lstm.py`
3. [ ] Validate LSTM improvement
4. [ ] Add ensemble diversity (IF variants)
5. [ ] Implement entropy features
6. [ ] Red-team validation
7. [ ] Production deployment

---

**Prepared by**: Claude Haiku 4.5  
**Date**: 2026-04-24  
**Status**: Ready to implement when GPU available
