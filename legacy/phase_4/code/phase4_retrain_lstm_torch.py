#!/usr/bin/env python3
"""
Phase 4A (PyTorch port): GPU-Accelerated LSTM Autoencoder Retraining

Replaces phase4_retrain_lstm_gpu.py (TF/Keras) with a PyTorch implementation
because TF GPU on Windows native is unsupported since TF 2.11. Architecture
mirrors the original autoencoder spec.

Inputs:
  ./data/training_adversarial_balanced.jsonl  (10k events: 70% normal, 30% adversarial)

Outputs:
  ./models/path_c_gpu_v1.0/lstm_autoencoder.pt
  ./models/path_c_gpu_v1.0/lstm_config.json
  ./models/path_c_gpu_v1.0/feature_scaler.joblib
"""

import json
import os
import sys
import io
from pathlib import Path

# Force UTF-8 stdout on Windows
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

import numpy as np
import pandas as pd
import torch
import torch.nn as nn
from torch.utils.data import DataLoader, TensorDataset
from sklearn.model_selection import train_test_split
import joblib

print("=" * 64)
print("  PHASE 4A (PyTorch): GPU-ACCELERATED LSTM RETRAINING")
print("=" * 64)
print()

# ---------------------------------------------------------------------------
# 1. GPU verification
# ---------------------------------------------------------------------------
if not torch.cuda.is_available():
    print("ERROR: CUDA not available. Check torch install.")
    sys.exit(1)

device = torch.device("cuda:0")
gpu_name = torch.cuda.get_device_name(0)
print(f"[1/8] GPU OK: {gpu_name} (torch {torch.__version__})")
print(f"      VRAM total: {torch.cuda.get_device_properties(0).total_memory / 1024**3:.1f} GB")
print()

# ---------------------------------------------------------------------------
# 2. Load training data
# ---------------------------------------------------------------------------
DATA_PATH = "./data/training_adversarial_balanced.jsonl"
events = []
with open(DATA_PATH, "r", encoding="utf-8") as f:
    for line in f:
        try:
            events.append(json.loads(line))
        except json.JSONDecodeError:
            continue

labels = np.array([1 if e.get("label") == "anomaly" else 0 for e in events])
print(f"[2/8] Loaded {len(events)} events  | anomaly={int((labels==1).sum())} normal={int((labels==0).sum())}")
print()

# ---------------------------------------------------------------------------
# 3. Engineer features
# ---------------------------------------------------------------------------
print("[3/8] Engineering features (preprocessing.AuthenticationFeatureEngineer)...")
sys.path.insert(0, str(Path(__file__).resolve().parents[3]))  # repo root
from preprocessing import AuthenticationFeatureEngineer

# Suppress engineer's INFO logs
import logging
logging.getLogger("preprocessing").setLevel(logging.WARNING)

engineer = AuthenticationFeatureEngineer()
features = engineer.engineer_features(events, fit_scaler=True)
nan_count = int(features.isna().sum().sum())
features = features.fillna(0)
X_all = features.values.astype(np.float32)  # (N, 14)
input_dim = X_all.shape[1]
print(f"      shape={X_all.shape} | NaN cleaned={nan_count}")
print()

# ---------------------------------------------------------------------------
# 4. Train/val split — anomaly-detection autoencoder protocol:
#    - Train AE on NORMAL events only (so reconstruction learns "normal manifold")
#    - Reserve a normal-holdout for FPR estimation
#    - Anomaly events all go to evaluation (never seen in training)
# ---------------------------------------------------------------------------
X_normal = X_all[labels == 0]
X_anomaly = X_all[labels == 1]

# 90/10 normal split: 90% train, 10% normal-holdout for FPR
X_normal_train, X_normal_holdout = train_test_split(
    X_normal, test_size=0.10, random_state=42
)

# Reshape for LSTM: (N, T=1, F)
X_train_seq = X_normal_train.reshape((-1, 1, input_dim))
X_normal_holdout_seq = X_normal_holdout.reshape((-1, 1, input_dim))
X_anomaly_seq = X_anomaly.reshape((-1, 1, input_dim))

# A small slice of train normals for in-training val_loss tracking (early stopping signal)
X_train_seq, X_val_seq = train_test_split(X_train_seq, test_size=0.10, random_state=43)

print(f"[4/8] AE training on NORMAL only:")
print(f"        train (normal)         = {X_train_seq.shape}")
print(f"        val   (normal, ES)     = {X_val_seq.shape}")
print(f"        holdout (normal, FPR)  = {X_normal_holdout_seq.shape}")
print(f"        anomaly (held out)     = {X_anomaly_seq.shape}")
print()

# ---------------------------------------------------------------------------
# 5. Build LSTM Autoencoder (mirrors original Keras architecture)
#    Encoder: LSTM(32) -> Dropout(0.2) -> LSTM(16, last) -> Dense(8)
#    Decoder: RepeatVector(1) -> LSTM(16, seq) -> Dropout(0.2) -> LSTM(32, seq) -> TimeDistributed(Dense(14, sigmoid))
# ---------------------------------------------------------------------------
class LSTMAutoencoder(nn.Module):
    def __init__(self, input_dim: int, seq_len: int = 1):
        super().__init__()
        self.seq_len = seq_len

        # Encoder
        self.enc_lstm1 = nn.LSTM(input_dim, 32, batch_first=True)
        self.dropout_enc = nn.Dropout(0.2)
        self.enc_lstm2 = nn.LSTM(32, 16, batch_first=True)
        self.bottleneck = nn.Linear(16, 8)

        # Decoder
        self.dec_lstm1 = nn.LSTM(8, 16, batch_first=True)
        self.dropout_dec = nn.Dropout(0.2)
        self.dec_lstm2 = nn.LSTM(16, 32, batch_first=True)
        self.out_proj = nn.Linear(32, input_dim)

    def encode(self, x: torch.Tensor) -> torch.Tensor:
        h, _ = self.enc_lstm1(x)
        h = torch.relu(h)
        h = self.dropout_enc(h)
        _, (hn, _) = self.enc_lstm2(h)  # hn: (1, B, 16)
        last = torch.relu(hn[-1])       # (B, 16)
        latent = torch.relu(self.bottleneck(last))  # (B, 8)
        return latent

    def decode(self, latent: torch.Tensor) -> torch.Tensor:
        # RepeatVector: (B, 8) -> (B, T, 8)
        repeated = latent.unsqueeze(1).expand(-1, self.seq_len, -1)
        d, _ = self.dec_lstm1(repeated)
        d = torch.relu(d)
        d = self.dropout_dec(d)
        d, _ = self.dec_lstm2(d)
        d = torch.relu(d)
        return torch.sigmoid(self.out_proj(d))  # (B, T, F)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return self.decode(self.encode(x))


model = LSTMAutoencoder(input_dim=input_dim, seq_len=1).to(device)
n_params = sum(p.numel() for p in model.parameters())
print(f"[5/8] Model built  params={n_params:,}")
print(f"      Encoder: LSTM({input_dim}->32) -> Dropout -> LSTM(32->16) -> Dense(16->8)")
print(f"      Decoder: LSTM(8->16) -> Dropout -> LSTM(16->32) -> Linear(32->{input_dim}) sigmoid")
print()

# ---------------------------------------------------------------------------
# 6. Training (Adam, MSE, EarlyStopping, ReduceLROnPlateau)
# ---------------------------------------------------------------------------
EPOCHS = 100
BATCH = 64
LR = 1e-3
PATIENCE = 15
LR_PATIENCE = 5
LR_FACTOR = 0.5
MIN_LR = 1e-6

train_t = torch.from_numpy(X_train_seq).to(device)
val_t = torch.from_numpy(X_val_seq).to(device)

train_loader = DataLoader(
    TensorDataset(train_t, train_t), batch_size=BATCH, shuffle=True
)

optimizer = torch.optim.Adam(model.parameters(), lr=LR)
scheduler = torch.optim.lr_scheduler.ReduceLROnPlateau(
    optimizer, mode="min", factor=LR_FACTOR, patience=LR_PATIENCE, min_lr=MIN_LR
)
loss_fn = nn.MSELoss()

best_val = float("inf")
best_state = None
patience_left = PATIENCE
print(f"[6/8] Training: epochs={EPOCHS}, batch={BATCH}, lr={LR}, early-stop patience={PATIENCE}")
print()

for epoch in range(1, EPOCHS + 1):
    model.train()
    train_losses = []
    for xb, _ in train_loader:
        optimizer.zero_grad()
        recon = model(xb)
        loss = loss_fn(recon, xb)
        loss.backward()
        optimizer.step()
        train_losses.append(loss.item())

    model.eval()
    with torch.no_grad():
        val_recon = model(val_t)
        val_loss = loss_fn(val_recon, val_t).item()

    train_loss = float(np.mean(train_losses))
    scheduler.step(val_loss)
    cur_lr = optimizer.param_groups[0]["lr"]

    if val_loss < best_val - 1e-7:
        best_val = val_loss
        best_state = {k: v.detach().cpu().clone() for k, v in model.state_dict().items()}
        patience_left = PATIENCE
        flag = "*"
    else:
        patience_left -= 1
        flag = " "

    if epoch <= 3 or epoch % 5 == 0 or patience_left <= 0:
        print(f"      ep {epoch:3d}/{EPOCHS}  train={train_loss:.6f}  val={val_loss:.6f}  lr={cur_lr:.1e}  {flag}")

    if patience_left <= 0:
        print(f"      early stop at epoch {epoch} (best val={best_val:.6f})")
        break

# Restore best
if best_state is not None:
    model.load_state_dict(best_state)
print(f"      Done. Best val_loss = {best_val:.6f}")
print()

# ---------------------------------------------------------------------------
# 7. Evaluate reconstruction error on the held-out anomaly set vs normal-holdout
# ---------------------------------------------------------------------------
model.eval()
with torch.no_grad():
    holdout_t = torch.from_numpy(X_normal_holdout_seq).to(device)
    anomaly_t = torch.from_numpy(X_anomaly_seq).to(device)
    holdout_recon = model(holdout_t).cpu().numpy()
    anomaly_recon = model(anomaly_t).cpu().numpy()
    train_recon_for_thr = model(train_t).cpu().numpy()

normal_holdout_mse = np.mean((X_normal_holdout_seq - holdout_recon) ** 2, axis=(1, 2))
anomaly_mse = np.mean((X_anomaly_seq - anomaly_recon) ** 2, axis=(1, 2))
train_mse = np.mean((X_train_seq - train_recon_for_thr) ** 2, axis=(1, 2))

# Threshold = 85th percentile of TRAIN normal MSE (calibration)
threshold = float(np.percentile(train_mse, 85))

# Normalize
anomaly_scores = np.clip(anomaly_mse / max(threshold, 1e-9), 0, 1)
normal_scores = np.clip(normal_holdout_mse / max(threshold, 1e-9), 0, 1)

# Rates
det_rate = float((anomaly_mse > threshold).mean())
fp_rate = float((normal_holdout_mse > threshold).mean())

# ROC-AUC over holdout (normals + anomalies, never seen in training)
try:
    from sklearn.metrics import roc_auc_score
    eval_y = np.concatenate([np.zeros(len(normal_holdout_mse)), np.ones(len(anomaly_mse))])
    eval_mse = np.concatenate([normal_holdout_mse, anomaly_mse])
    val_auc = float(roc_auc_score(eval_y, eval_mse))
except Exception:
    val_auc = float("nan")

print(f"[7/8] Held-out evaluation (anomalies never seen in training)")
print(f"      threshold (P85 of TRAIN normal MSE) : {threshold:.6f}")
print(f"      anomaly MSE mean                    : {anomaly_mse.mean():.6f}")
print(f"      normal-holdout MSE mean             : {normal_holdout_mse.mean():.6f}")
print(f"      anomaly_score mean                  : {anomaly_scores.mean():.3f}")
print(f"      normal_score  mean                  : {normal_scores.mean():.3f}")
print(f"      separation ratio                    : {anomaly_mse.mean() / max(normal_holdout_mse.mean(), 1e-9):.2f}x")
print(f"      anomaly detection rate              : {det_rate*100:.1f}%")
print(f"      false positive rate (normals)       : {fp_rate*100:.1f}%")
print(f"      ROC-AUC (holdout)                   : {val_auc:.3f}")
print()

# ---------------------------------------------------------------------------
# 8. Save model + config
# ---------------------------------------------------------------------------
out_dir = "./models/path_c_gpu_v1.0"
os.makedirs(out_dir, exist_ok=True)

model_path = os.path.join(out_dir, "lstm_autoencoder.pt")
torch.save({
    "state_dict": model.state_dict(),
    "input_dim": input_dim,
    "seq_len": 1,
    "arch": "LSTMAutoencoder(input_dim, 32, 16, latent=8)",
}, model_path)

scaler_path = os.path.join(out_dir, "feature_scaler.joblib")
joblib.dump(engineer.scaler, scaler_path)

config = {
    "framework": "pytorch",
    "torch_version": torch.__version__,
    "device": str(device),
    "input_dim": input_dim,
    "seq_len": 1,
    "threshold": threshold,
    "best_val_loss": best_val,
    "holdout_metrics": {
        "anomaly_mean_score": float(anomaly_scores.mean()),
        "normal_mean_score": float(normal_scores.mean()),
        "anomaly_mse_mean": float(anomaly_mse.mean()),
        "normal_mse_mean": float(normal_holdout_mse.mean()),
        "separation_ratio": float(anomaly_mse.mean() / max(normal_holdout_mse.mean(), 1e-9)),
        "detection_rate": det_rate,
        "false_positive_rate": fp_rate,
        "roc_auc": val_auc,
    },
    "training": {
        "epochs": EPOCHS,
        "batch_size": BATCH,
        "lr": LR,
        "early_stop_patience": PATIENCE,
        "train_samples_normal_only": int(len(X_train_seq)),
        "val_samples_normal_only": int(len(X_val_seq)),
        "holdout_normals": int(len(X_normal_holdout_seq)),
        "holdout_anomalies": int(len(X_anomaly_seq)),
        "anomaly_samples_total": int((labels == 1).sum()),
        "normal_samples_total": int((labels == 0).sum()),
    },
}

config_path = os.path.join(out_dir, "lstm_config.json")
with open(config_path, "w", encoding="utf-8") as f:
    json.dump(config, f, indent=2)

size_mb = os.path.getsize(model_path) / 1024 / 1024
print(f"[8/8] Saved")
print(f"      model  : {model_path}  ({size_mb:.2f} MB)")
print(f"      scaler : {scaler_path}")
print(f"      config : {config_path}")
print()

# ---------------------------------------------------------------------------
# Quick sanity check on red-team session hijacking
# ---------------------------------------------------------------------------
try:
    from red_team_adversarial import adversarial_scenarios
    hijack_events = adversarial_scenarios["6. Session Hijacking (Token Reuse)"]["events"]
    hf = engineer.engineer_features(hijack_events, fit_scaler=False).fillna(0).values.astype(np.float32)
    hf = hf.reshape((-1, 1, input_dim))
    with torch.no_grad():
        rec = model(torch.from_numpy(hf).to(device)).cpu().numpy()
    h_mse = np.mean((hf - rec) ** 2, axis=(1, 2))
    h_scores = np.clip(h_mse / max(threshold, 1e-9), 0, 1)
    print("Red-team sanity (Session Hijacking):")
    for i, s in enumerate(h_scores):
        verdict = "DETECTED" if s > 0.5 else "MISSED"
        print(f"  event {i}: score={s:.3f}  [{verdict}]")
except Exception as e:
    print(f"(red-team sanity skipped: {e})")

print()
print("=" * 64)
print("PHASE 4A (PyTorch) COMPLETE")
print("=" * 64)
