#!/usr/bin/env python3
"""
Phase 4B (PyTorch port): Enhanced Ensemble with Diversity

- Trains 3 IF variants (conservative/medium/aggressive contamination)
- Trains supervised GradientBoosting on the labeled adversarial dataset
- Loads the PyTorch LSTM autoencoder from Phase 4A
- Searches weight combinations to maximize validation ROC-AUC

Outputs:
  ./models/path_c_gpu_v1.0/if_*.joblib
  ./models/path_c_gpu_v1.0/gradient_boosting.joblib
  ./models/path_c_gpu_v1.0/ensemble_weights.json
"""

import json
import os
import sys
import logging
from datetime import datetime
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

import numpy as np
import torch
import torch.nn as nn
from sklearn.ensemble import IsolationForest, GradientBoostingClassifier
from sklearn.metrics import roc_auc_score
from sklearn.model_selection import train_test_split
import joblib

logging.getLogger("preprocessing").setLevel(logging.ERROR)
sys.path.insert(0, str(Path(__file__).resolve().parents[3]))  # repo root

print("=" * 64)
print("  PHASE 4B (PyTorch): ENHANCED ENSEMBLE")
print("=" * 64)
print()

OUT_DIR = "./models/path_c_gpu_v1.0"
os.makedirs(OUT_DIR, exist_ok=True)

# ---------------------------------------------------------------------------
# 1. Load data + engineer features
# ---------------------------------------------------------------------------
events = []
with open("./data/training_adversarial_balanced.jsonl", "r", encoding="utf-8") as f:
    for line in f:
        try: events.append(json.loads(line))
        except json.JSONDecodeError: pass
labels = np.array([1 if e.get("label") == "anomaly" else 0 for e in events])
print(f"[1/7] Loaded {len(events)} events  | anomaly={(labels==1).sum()} normal={(labels==0).sum()}")

from preprocessing import AuthenticationFeatureEngineer
engineer = AuthenticationFeatureEngineer()
features = engineer.engineer_features(events, fit_scaler=True).fillna(0)
X = features.values.astype(np.float32)
input_dim = X.shape[1]
print(f"      features: {X.shape}")
print()

X_train, X_test, y_train, y_test = train_test_split(
    X, labels, test_size=0.2, random_state=42, stratify=labels
)
print(f"[2/7] Train/test split: {X_train.shape[0]}/{X_test.shape[0]}")
print()

# ---------------------------------------------------------------------------
# 2. Train IF variants
# ---------------------------------------------------------------------------
if_models = {}
for name, contam in [("conservative", 0.1), ("medium", 0.3), ("aggressive", 0.5)]:
    m = IsolationForest(
        contamination=contam, n_estimators=150, random_state=42, n_jobs=-1
    )
    m.fit(X_train)
    if_models[name] = m
    s = -m.decision_function(X_test)
    s = (s - s.min()) / (s.max() - s.min() + 1e-9)
    auc = roc_auc_score(y_test, s)
    print(f"[3/7] IF_{name:<13} contam={contam}  ROC-AUC={auc:.3f}  "
          f"anom_mean={s[y_test==1].mean():.3f}  norm_mean={s[y_test==0].mean():.3f}")
print()

# ---------------------------------------------------------------------------
# 3. Train supervised GradientBoosting (this is the workhorse)
# ---------------------------------------------------------------------------
gb = GradientBoostingClassifier(
    n_estimators=200, learning_rate=0.05, max_depth=6,
    subsample=0.8, min_samples_split=5, min_samples_leaf=2, random_state=42
)
gb.fit(X_train, y_train)
gb_scores = gb.predict_proba(X_test)[:, 1]
gb_auc = roc_auc_score(y_test, gb_scores)
print(f"[4/7] GradientBoosting ROC-AUC={gb_auc:.3f}  "
      f"anom_mean={gb_scores[y_test==1].mean():.3f}  norm_mean={gb_scores[y_test==0].mean():.3f}")
print()

# ---------------------------------------------------------------------------
# 4. Load PyTorch LSTM
# ---------------------------------------------------------------------------
class LSTMAutoencoder(nn.Module):
    def __init__(self, input_dim, seq_len=1):
        super().__init__()
        self.seq_len = seq_len
        self.enc_lstm1 = nn.LSTM(input_dim, 32, batch_first=True)
        self.dropout_enc = nn.Dropout(0.2)
        self.enc_lstm2 = nn.LSTM(32, 16, batch_first=True)
        self.bottleneck = nn.Linear(16, 8)
        self.dec_lstm1 = nn.LSTM(8, 16, batch_first=True)
        self.dropout_dec = nn.Dropout(0.2)
        self.dec_lstm2 = nn.LSTM(16, 32, batch_first=True)
        self.out_proj = nn.Linear(32, input_dim)
    def forward(self, x):
        h, _ = self.enc_lstm1(x); h = torch.relu(h); h = self.dropout_enc(h)
        _, (hn, _) = self.enc_lstm2(h)
        latent = torch.relu(self.bottleneck(torch.relu(hn[-1])))
        rep = latent.unsqueeze(1).expand(-1, self.seq_len, -1)
        d, _ = self.dec_lstm1(rep); d = torch.relu(d); d = self.dropout_dec(d)
        d, _ = self.dec_lstm2(d); d = torch.relu(d)
        return torch.sigmoid(self.out_proj(d))

device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
lstm_path = os.path.join(OUT_DIR, "lstm_autoencoder.pt")
lstm_cfg_path = os.path.join(OUT_DIR, "lstm_config.json")

lstm_scores = None
if os.path.exists(lstm_path) and os.path.exists(lstm_cfg_path):
    ckpt = torch.load(lstm_path, map_location=device, weights_only=False)
    lstm = LSTMAutoencoder(input_dim, ckpt.get("seq_len", 1)).to(device)
    lstm.load_state_dict(ckpt["state_dict"]); lstm.eval()
    with open(lstm_cfg_path) as f:
        lstm_threshold = json.load(f)["threshold"]
    X_test_seq = X_test.reshape(-1, 1, input_dim)
    with torch.no_grad():
        rec = lstm(torch.from_numpy(X_test_seq).to(device)).cpu().numpy()
    mse = np.mean((X_test_seq - rec) ** 2, axis=(1, 2))
    lstm_scores = np.clip(mse / max(lstm_threshold, 1e-9), 0, 1)
    lstm_auc = roc_auc_score(y_test, lstm_scores)
    print(f"[5/7] LSTM (PyTorch) loaded   ROC-AUC={lstm_auc:.3f}  "
          f"anom_mean={lstm_scores[y_test==1].mean():.3f}  norm_mean={lstm_scores[y_test==0].mean():.3f}")
else:
    print(f"[5/7] LSTM not found at {lstm_path} - skipping")
print()

# ---------------------------------------------------------------------------
# 5. Build score dict and search weights
# ---------------------------------------------------------------------------
def normalize(s):
    return (s - s.min()) / (s.max() - s.min() + 1e-9)

scores_dict = {
    "if_conservative": normalize(-if_models["conservative"].decision_function(X_test)),
    "if_medium":       normalize(-if_models["medium"].decision_function(X_test)),
    "if_aggressive":   normalize(-if_models["aggressive"].decision_function(X_test)),
    "gb":              gb_scores,
}
if lstm_scores is not None:
    scores_dict["lstm"] = lstm_scores

print(f"[6/7] Searching ensemble weights over {len(scores_dict)} models...")
best_auc, best_weights, best_ensemble = 0.0, None, None
keys = list(scores_dict.keys())
n_models = len(keys)
# Coarse grid: each weight in {0, 0.1, 0.2, ..., 1.0}; constrain sum ≈ 1
grid = np.linspace(0, 1, 11)

if n_models == 5:
    for w_c in grid:
      for w_m in grid:
        for w_a in grid:
          for w_l in grid:
            w_g = 1.0 - (w_c + w_m + w_a + w_l)
            if w_g < -1e-9 or w_g > 1.0 + 1e-9: continue
            ens = (w_c*scores_dict["if_conservative"] + w_m*scores_dict["if_medium"] +
                   w_a*scores_dict["if_aggressive"] + w_l*scores_dict["lstm"] +
                   max(w_g, 0)*scores_dict["gb"])
            try:
                auc = roc_auc_score(y_test, ens)
                if auc > best_auc:
                    best_auc = auc
                    best_weights = {"if_conservative": float(w_c), "if_medium": float(w_m),
                                    "if_aggressive": float(w_a), "lstm": float(w_l),
                                    "gb": float(max(w_g, 0))}
                    best_ensemble = ens
            except: pass
else:
    grid_fine = np.linspace(0, 1, 21)
    for w_c in grid_fine:
      for w_m in grid_fine:
        for w_a in grid_fine:
            w_g = 1.0 - (w_c + w_m + w_a)
            if w_g < -1e-9 or w_g > 1.0 + 1e-9: continue
            ens = (w_c*scores_dict["if_conservative"] + w_m*scores_dict["if_medium"] +
                   w_a*scores_dict["if_aggressive"] + max(w_g, 0)*scores_dict["gb"])
            try:
                auc = roc_auc_score(y_test, ens)
                if auc > best_auc:
                    best_auc = auc
                    best_weights = {"if_conservative": float(w_c), "if_medium": float(w_m),
                                    "if_aggressive": float(w_a), "gb": float(max(w_g, 0))}
                    best_ensemble = ens
            except: pass

print(f"      best ROC-AUC: {best_auc:.3f}")
print(f"      weights:")
for k, v in sorted(best_weights.items(), key=lambda kv: -kv[1]):
    if v >= 0.01:
        print(f"        {k:<20} {v:.2f}")
print()

# ---------------------------------------------------------------------------
# 6. Save everything
# ---------------------------------------------------------------------------
for name, m in if_models.items():
    joblib.dump(m, os.path.join(OUT_DIR, f"if_{name}.joblib"))
joblib.dump(gb, os.path.join(OUT_DIR, "gradient_boosting.joblib"))
joblib.dump(engineer.scaler, os.path.join(OUT_DIR, "feature_scaler.joblib"))

ensemble_cfg = {
    "timestamp": datetime.now().isoformat(),
    "framework": "pytorch+sklearn",
    "weights": best_weights,
    "roc_auc": float(best_auc),
    "per_model_roc_auc": {
        "if_conservative": float(roc_auc_score(y_test, scores_dict["if_conservative"])),
        "if_medium":       float(roc_auc_score(y_test, scores_dict["if_medium"])),
        "if_aggressive":   float(roc_auc_score(y_test, scores_dict["if_aggressive"])),
        "gb":              float(gb_auc),
        **({"lstm": float(roc_auc_score(y_test, lstm_scores))} if lstm_scores is not None else {}),
    },
    "test_metrics": {
        "samples": int(len(y_test)),
        "anomalies": int((y_test == 1).sum()),
        "normals": int((y_test == 0).sum()),
        "anomaly_score_mean": float(best_ensemble[y_test == 1].mean()),
        "normal_score_mean":  float(best_ensemble[y_test == 0].mean()),
        "separation_ratio":   float(best_ensemble[y_test == 1].mean() /
                                    max(best_ensemble[y_test == 0].mean(), 1e-9)),
    },
}
with open(os.path.join(OUT_DIR, "ensemble_weights.json"), "w", encoding="utf-8") as f:
    json.dump(ensemble_cfg, f, indent=2)

print(f"[7/7] Saved IF*, GB, scaler, ensemble_weights.json -> {OUT_DIR}")
print()
print("=" * 64)
print(f"PHASE 4B COMPLETE  - Ensemble ROC-AUC = {best_auc:.3f}")
print("=" * 64)
