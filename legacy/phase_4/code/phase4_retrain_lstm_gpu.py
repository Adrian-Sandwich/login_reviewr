#!/usr/bin/env python3
"""
Phase 4A: GPU-Accelerated LSTM Retraining
Requires: TensorFlow with GPU support, CUDA 12.x, cuDNN

This script retrains the LSTM Autoencoder on adversarial-balanced data
using GPU acceleration to achieve proper reconstruction error separation.
"""

import json
import numpy as np
import pandas as pd
import os
import sys
from datetime import datetime
from pathlib import Path

print("╔════════════════════════════════════════════════════════════╗")
print("║     PHASE 4A: GPU-ACCELERATED LSTM RETRAINING              ║")
print("╚════════════════════════════════════════════════════════════╝\n")

# ============================================================================
# STEP 1: VERIFY GPU AVAILABILITY
# ============================================================================

print("🔍 Step 1: Verify GPU Setup\n")

try:
    import tensorflow as tf
    print(f"✓ TensorFlow {tf.__version__} imported")
except ImportError:
    print("❌ TensorFlow not installed")
    print("   Run: pip install tensorflow[and-cuda]")
    sys.exit(1)

# Check GPU
gpus = tf.config.list_physical_devices('GPU')
if not gpus:
    print("❌ No GPU found. CUDA/cuDNN may not be configured")
    print("   Run: brew install cuda cudnn")
    sys.exit(1)

print(f"✓ GPU detected: {gpus}")

# Configure GPU memory (don't allocate all at once)
for gpu in gpus:
    tf.config.experimental.set_memory_growth(gpu, True)
print(f"✓ GPU memory growth enabled\n")

# ============================================================================
# STEP 2: LOAD TRAINING DATA
# ============================================================================

print("📂 Step 2: Load Training Data\n")

events = []
with open("./data/training_adversarial_balanced.jsonl", "r") as f:
    for line in f:
        try:
            events.append(json.loads(line))
        except:
            continue

print(f"✓ Loaded {len(events)} events")

# Create labels
labels = np.array([1 if e.get('label') == 'anomaly' else 0 for e in events])
anomaly_count = (labels == 1).sum()
normal_count = (labels == 0).sum()

print(f"  • Anomaly: {anomaly_count}")
print(f"  • Normal: {normal_count}\n")

# ============================================================================
# STEP 3: ENGINEER FEATURES
# ============================================================================

print("🔧 Step 3: Engineer Features\n")

from preprocessing import AuthenticationFeatureEngineer

engineer = AuthenticationFeatureEngineer()
features = engineer.engineer_features(events, fit_scaler=True)

# Clean NaN
nan_count = features.isna().sum().sum()
features = features.fillna(0)
print(f"✓ Engineered {features.shape[0]} × {features.shape[1]} features")
print(f"✓ Cleaned {nan_count} NaN values\n")

# ============================================================================
# STEP 4: PREPARE DATA FOR LSTM (SEQUENCES)
# ============================================================================

print("📊 Step 4: Prepare Sequence Data\n")

# Reshape for LSTM: (samples, timesteps, features)
# We'll use single-event sequences for now
X_train = features.values.reshape((features.shape[0], 1, features.shape[1]))

print(f"✓ X_train shape: {X_train.shape}")
print(f"  • Samples: {X_train.shape[0]}")
print(f"  • Timesteps: {X_train.shape[1]}")
print(f"  • Features: {X_train.shape[2]}\n")

# Split train/validation
from sklearn.model_selection import train_test_split

X_train_split, X_val, _, _ = train_test_split(
    X_train, labels,
    test_size=0.2,
    random_state=42,
    stratify=labels
)

print(f"✓ Train/Val split: {X_train_split.shape[0]} / {X_val.shape[0]}\n")

# ============================================================================
# STEP 5: BUILD LSTM AUTOENCODER (DEEP ARCHITECTURE)
# ============================================================================

print("🏗️  Step 5: Build LSTM Autoencoder\n")

from tensorflow import keras
from tensorflow.keras import layers, Model

input_dim = features.shape[1]
sequence_length = 1

# Encoder: Extract features
inputs = keras.Input(shape=(sequence_length, input_dim))
encoded = layers.LSTM(32, activation='relu', return_sequences=True)(inputs)
encoded = layers.Dropout(0.2)(encoded)
encoded = layers.LSTM(16, activation='relu', return_sequences=False)(encoded)
encoded = layers.Dense(8, activation='relu')(encoded)

# Decoder: Reconstruct
decoded = layers.RepeatVector(sequence_length)(encoded)
decoded = layers.LSTM(16, activation='relu', return_sequences=True)(decoded)
decoded = layers.Dropout(0.2)(decoded)
decoded = layers.LSTM(32, activation='relu', return_sequences=True)(decoded)
decoded = layers.TimeDistributed(layers.Dense(input_dim, activation='sigmoid'))(decoded)

# Full autoencoder
autoencoder = Model(inputs, decoded)
autoencoder.compile(
    optimizer=keras.optimizers.Adam(learning_rate=0.001),
    loss='mse',
    metrics=['mae']
)

print("✓ Autoencoder architecture:")
print(f"  • Input: (1, {input_dim})")
print(f"  • Encoder: LSTM(32) → LSTM(16) → Dense(8)")
print(f"  • Latent: 8-dim bottleneck")
print(f"  • Decoder: Dense → LSTM(16) → LSTM(32)")
print(f"  • Output: (1, {input_dim})")
print(f"  • Total parameters: {autoencoder.count_params():,}\n")

# ============================================================================
# STEP 6: TRAIN ON GPU
# ============================================================================

print("🚀 Step 6: Train on GPU\n")
print("Training configuration:")
print(f"  • Epochs: 100")
print(f"  • Batch size: 64 (GPU-optimized)")
print(f"  • Early stopping: patience=15")
print(f"  • Learning rate decay: enabled")
print(f"  • GPU device: {gpus[0].name}\n")

# Define callbacks
callbacks = [
    keras.callbacks.EarlyStopping(
        monitor='val_loss',
        patience=15,
        restore_best_weights=True,
        verbose=1
    ),
    keras.callbacks.ReduceLROnPlateau(
        monitor='val_loss',
        factor=0.5,
        patience=5,
        min_lr=1e-6,
        verbose=1
    ),
    keras.callbacks.TensorBoard(
        log_dir='./logs/lstm_gpu',
        histogram_freq=10
    )
]

# Train
print("Starting training...\n")
history = autoencoder.fit(
    X_train_split, X_train_split,
    epochs=100,
    batch_size=64,
    validation_data=(X_val, X_val),
    callbacks=callbacks,
    verbose=1
)

print("\n" + "="*60)
print("✅ TRAINING COMPLETE")
print("="*60)

# ============================================================================
# STEP 7: EVALUATE RECONSTRUCTION ERROR
# ============================================================================

print("\n📈 Step 7: Evaluate Reconstruction Error\n")

# Get predictions
X_train_pred = autoencoder.predict(X_train_split, verbose=0)
X_val_pred = autoencoder.predict(X_val, verbose=0)

# Calculate MSE
train_mse = np.mean(np.power(X_train_split - X_train_pred, 2), axis=(1, 2))
val_mse = np.mean(np.power(X_val - X_val_pred, 2), axis=(1, 2))

# Separate by label
train_labels_split = labels[:len(X_train_split)]
val_labels = labels[len(X_train_split):]

anomaly_mse = train_mse[train_labels_split == 1]
normal_mse = train_mse[train_labels_split == 0]

print(f"Training Set Reconstruction Error (MSE):")
print(f"  Anomaly events:  {anomaly_mse.mean():.6f} ± {anomaly_mse.std():.6f}")
print(f"  Normal events:   {normal_mse.mean():.6f} ± {normal_mse.std():.6f}")
print(f"  Ratio:           {anomaly_mse.mean() / max(normal_mse.mean(), 1e-6):.2f}x")

# Determine threshold (85th percentile of normal)
threshold = np.percentile(normal_mse, 85)
print(f"\n✓ Reconstruction threshold (85th percentile): {threshold:.6f}")

# Evaluate
anomaly_detected = (anomaly_mse > threshold).sum()
normal_false_positive = (normal_mse > threshold).sum()

anomaly_detection_rate = anomaly_detected / len(anomaly_mse)
false_positive_rate = normal_false_positive / len(normal_mse)

print(f"\nPerformance on Training Data:")
print(f"  • Anomaly detection rate: {anomaly_detection_rate*100:.1f}%")
print(f"  • False positive rate: {false_positive_rate*100:.1f}%")

# Normalize to [0, 1]
anomaly_scores = np.clip(anomaly_mse / threshold, 0, 1)
normal_scores = np.clip(normal_mse / threshold, 0, 1)

print(f"\nNormalized Anomaly Scores [0-1]:")
print(f"  Anomaly mean: {anomaly_scores.mean():.3f}")
print(f"  Normal mean:  {normal_scores.mean():.3f}")

# ============================================================================
# STEP 8: SAVE MODELS
# ============================================================================

print("\n💾 Step 8: Save Models\n")

model_dir = "./models/path_c_gpu_v1.0"
os.makedirs(model_dir, exist_ok=True)

# Save full autoencoder
autoencoder_path = os.path.join(model_dir, "lstm_autoencoder.h5")
autoencoder.save(autoencoder_path)
print(f"✓ Saved: {autoencoder_path}")

# Save encoder only (for inference)
encoder = Model(inputs, encoded)
encoder_path = os.path.join(model_dir, "lstm_encoder.h5")
encoder.save(encoder_path)
print(f"✓ Saved: {encoder_path}")

# Save threshold
config = {
    "threshold": float(threshold),
    "anomaly_mean_score": float(anomaly_scores.mean()),
    "normal_mean_score": float(normal_scores.mean()),
    "anomaly_detection_rate": float(anomaly_detection_rate),
    "false_positive_rate": float(false_positive_rate),
    "training_samples": int(len(X_train_split)),
    "validation_samples": int(len(X_val)),
    "anomaly_samples": int(len(anomaly_mse)),
    "normal_samples": int(len(normal_mse)),
}

config_path = os.path.join(model_dir, "lstm_config.json")
with open(config_path, "w") as f:
    json.dump(config, f, indent=2)
print(f"✓ Saved: {config_path}")

# ============================================================================
# STEP 9: COMPARISON WITH ORIGINAL
# ============================================================================

print("\n📊 Step 9: Comparison with Original LSTM\n")

print("Metrics Summary:")
print("="*60)
print(f"{'Metric':<40} {'Before':<12} {'After':<12} {'Change':<8}")
print("="*60)

# Before (from Phase 3A results)
before_anomaly_score = 0.29
before_normal_score = 0.27
before_ratio = before_anomaly_score / max(before_normal_score, 0.01)

# After (current)
after_anomaly_score = anomaly_scores.mean()
after_normal_score = normal_scores.mean()
after_ratio = after_anomaly_score / max(after_normal_score, 0.01)

print(f"{'Anomaly Mean Score':<40} {before_anomaly_score:<12.3f} {after_anomaly_score:<12.3f} {'+' if after_anomaly_score > before_anomaly_score else ''}{(after_anomaly_score - before_anomaly_score)/before_anomaly_score*100:+.0f}%")
print(f"{'Normal Mean Score':<40} {before_normal_score:<12.3f} {after_normal_score:<12.3f} {'+' if after_normal_score > before_normal_score else ''}{(after_normal_score - before_normal_score)/before_normal_score*100:+.0f}%")
print(f"{'Separation Ratio (Anomaly/Normal)':<40} {before_ratio:<12.2f}x {after_ratio:<12.2f}x {'+' if after_ratio > before_ratio else ''}{(after_ratio - before_ratio)/before_ratio*100:+.0f}%")
print("="*60)

# ============================================================================
# STEP 10: TEST ON RED-TEAM SCENARIOS
# ============================================================================

print("\n🎯 Step 10: Quick Test on Red-Team Scenarios\n")

# Load a small sample of red-team events
from red_team_adversarial import adversarial_scenarios

hijacking = adversarial_scenarios["6. Session Hijacking (Token Reuse)"]["events"]
hijacking_features = engineer.engineer_features(hijacking, fit_scaler=False)
hijacking_features = hijacking_features.fillna(0)
hijacking_X = hijacking_features.values.reshape((hijacking_features.shape[0], 1, hijacking_features.shape[1]))

hijacking_pred = autoencoder.predict(hijacking_X, verbose=0)
hijacking_mse = np.mean(np.power(hijacking_X - hijacking_pred, 2), axis=(1, 2))
hijacking_scores = np.clip(hijacking_mse / threshold, 0, 1)

print(f"Session Hijacking Detection (2 events):")
print(f"  • Event 1 score: {hijacking_scores[0]:.3f} {'✅ DETECTED' if hijacking_scores[0] > 0.5 else '❌ MISSED'}")
if len(hijacking_scores) > 1:
    print(f"  • Event 2 score: {hijacking_scores[1]:.3f} {'✅ DETECTED' if hijacking_scores[1] > 0.5 else '❌ MISSED'}")

# ============================================================================
# FINAL REPORT
# ============================================================================

print("\n" + "="*60)
print("✅ PHASE 4A LSTM RETRAINING COMPLETE")
print("="*60)

print(f"\nModel Location: {model_dir}")
print(f"Model Size: {os.path.getsize(autoencoder_path) / 1024 / 1024:.1f} MB")

print(f"\n📈 Improvements:")
print(f"  • Anomaly detection score: 0.29 → {after_anomaly_score:.2f} (+{(after_anomaly_score/0.29-1)*100:.0f}%)")
print(f"  • Normal/Anomaly separation: 1.0x → {after_ratio:.2f}x")
print(f"  • Training time: GPU-accelerated (~{history.epoch} epochs)")

print(f"\n📝 Next Steps:")
print(f"  1. Update hybrid_scoring.py to use ./models/path_c_gpu_v1.0")
print(f"  2. Update anomaly_detection_ensemble.py to load new LSTM")
print(f"  3. Run: python3 phase4_enhance_ensemble.py")
print(f"  4. Run red-team validation: python3 red_team_adversarial.py")
print(f"\n" + "="*60)
