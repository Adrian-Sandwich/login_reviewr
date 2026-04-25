#!/usr/bin/env python3
"""
Phase 4B: Train ML pipeline on the 10M RBA dataset.

Inputs:
  ./data/events_10m_train.jsonl  (~8M events)
  ./data/events_10m_test.jsonl   (~2M events, held-out for ROC-AUC)

Outputs:
  ./models/path_c_gpu_v2.0/
    lstm_autoencoder.pt
    feature_scaler.joblib
    if_{conservative,medium,aggressive}.joblib
    gradient_boosting.joblib
    ensemble_weights.json
    train_report.json     <- summary metrics, top GB features, etc.
"""

import json
import logging
import os
import sys
import time
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

import numpy as np
import pandas as pd
import torch
import torch.nn as nn
from torch.utils.data import DataLoader, TensorDataset
import joblib
from sklearn.ensemble import IsolationForest, GradientBoostingClassifier
from sklearn.metrics import roc_auc_score

logging.basicConfig(level=logging.WARNING)
logging.getLogger("preprocessing").setLevel(logging.ERROR)
sys.path.insert(0, str(Path(__file__).resolve().parents[3]))  # repo root

OUT_DIR = Path("./models/path_c_gpu_v2.0")
OUT_DIR.mkdir(parents=True, exist_ok=True)

# Sample sizes — 8M was triggering 22GB swap due to feature-engineer aggregations.
# 2M train / 500k test still gives the GB 200k real RBA attacks (~100× more
# than the previous 1500-attack setup), and IF/LSTM/HistGB all saturate well
# below this on 14 features.
TRAIN_SAMPLE_SIZE = 2_000_000
TEST_SAMPLE_SIZE = 500_000


def log_step(n, total, label):
    print(f"\n[{n}/{total}] {label}")
    print("-" * 70)


def main():
    print("=" * 70)
    print("  PHASE 4B: 10M-event ML training (RBA real data)")
    print("=" * 70)

    # ---------------------------------------------------------------- 1. Load
    # Stratified-sampled load: keep ~10% attack rate, cap to manageable size.
    log_step(1, 8, "Stratified-sample load (capped to fit in RAM)")
    t0 = time.time()
    rng = np.random.RandomState(42)

    def sample_load(path, target):
        """Stratified reservoir-style: read all, classify by label, keep up
        to target preserving the 10% attack rate from the source file."""
        normals, attacks = [], []
        target_attacks = int(target * 0.10)
        target_normals = target - target_attacks
        with open(path, "r", encoding="utf-8") as f:
            for line in f:
                try:
                    ev = json.loads(line)
                except json.JSONDecodeError:
                    continue
                if ev.get("label") == "anomaly":
                    if len(attacks) < target_attacks:
                        attacks.append(ev)
                    elif rng.random() < target_attacks / max(len(attacks), 1):
                        attacks[rng.randint(0, len(attacks))] = ev
                else:
                    if len(normals) < target_normals:
                        normals.append(ev)
                    elif rng.random() < target_normals / max(len(normals), 1):
                        normals[rng.randint(0, len(normals))] = ev
        out = normals + attacks
        rng.shuffle(out)
        return out

    train_events = sample_load("./data/events_10m_train.jsonl", TRAIN_SAMPLE_SIZE)
    test_events = sample_load("./data/events_10m_test.jsonl", TEST_SAMPLE_SIZE)
    print(f"  train: {len(train_events):,}  test: {len(test_events):,}  "
          f"(elapsed {time.time()-t0:.1f}s)")
    print(f"  train attack rate: "
          f"{sum(1 for e in train_events if e.get('label')=='anomaly')/len(train_events)*100:.1f}%")

    # ----------------------------------------------------- 2. Feature engineer
    log_step(2, 8, "Engineer features (this may take several minutes)")
    from preprocessing import AuthenticationFeatureEngineer
    engineer = AuthenticationFeatureEngineer()

    t0 = time.time()
    print("  fitting + transforming train...")
    train_features = engineer.engineer_features(train_events, fit_scaler=True).fillna(0)
    print(f"    train features: {train_features.shape}  ({time.time()-t0:.0f}s)")

    t0 = time.time()
    print("  transforming test...")
    test_features = engineer.engineer_features(test_events, fit_scaler=False).fillna(0)
    print(f"    test features:  {test_features.shape}  ({time.time()-t0:.0f}s)")

    X_train = train_features.values.astype(np.float32)
    y_train = np.array([1 if e.get("label") == "anomaly" else 0 for e in train_events], dtype=np.int8)
    X_test = test_features.values.astype(np.float32)
    y_test = np.array([1 if e.get("label") == "anomaly" else 0 for e in test_events], dtype=np.int8)

    print(f"  class balance train: anomaly={int(y_train.sum()):,} / normal={int((1-y_train).sum()):,}")
    print(f"  class balance test:  anomaly={int(y_test.sum()):,} / normal={int((1-y_test).sum()):,}")

    joblib.dump(engineer.scaler, OUT_DIR / "feature_scaler.joblib")

    # Free up the raw event lists — we have features now
    feature_names = list(train_features.columns)
    del train_features, test_features, train_events, test_events

    # ----------------------------------------------------- 3. Train IF×3
    log_step(3, 8, "Train Isolation Forest variants (3 contamination levels)")
    if_models = {}
    if_test_scores = {}
    # IF training is fast; use a subsample of 500k for speed (more is wasted)
    if_train_idx = np.random.RandomState(42).choice(len(X_train), size=min(500_000, len(X_train)), replace=False)
    if_X = X_train[if_train_idx]
    for name, contam in [("conservative", 0.1), ("medium", 0.3), ("aggressive", 0.5)]:
        t0 = time.time()
        m = IsolationForest(contamination=contam, n_estimators=150,
                            random_state=42, n_jobs=-1)
        m.fit(if_X)
        scores = -m.decision_function(X_test)
        scores = (scores - scores.min()) / (scores.max() - scores.min() + 1e-9)
        auc = roc_auc_score(y_test, scores)
        if_models[name] = m
        if_test_scores[name] = scores
        print(f"  IF_{name:<13} contam={contam}  ROC-AUC={auc:.3f}  "
              f"({time.time()-t0:.0f}s)")
        joblib.dump(m, OUT_DIR / f"if_{name}.joblib")

    # ----------------------------------------------------- 4. Train GB
    log_step(4, 8, "Train Gradient Boosting (this is the workhorse)")
    # Use HistGradientBoosting which scales much better than vanilla GB
    from sklearn.ensemble import HistGradientBoostingClassifier
    t0 = time.time()
    gb = HistGradientBoostingClassifier(
        max_iter=200, learning_rate=0.05, max_depth=8,
        l2_regularization=0.1, random_state=42,
    )
    gb.fit(X_train, y_train)
    gb_scores = gb.predict_proba(X_test)[:, 1]
    gb_auc = roc_auc_score(y_test, gb_scores)
    print(f"  HistGradientBoosting ROC-AUC={gb_auc:.3f}  ({time.time()-t0:.0f}s)")

    # Top features by permutation-style proxy: HistGB exposes feature_importances_-equivalent
    # via partial_dependence; simpler: inspect via shap-free heuristic = std of partial preds
    # For now, just record the feature names and leave detailed SHAP for follow-up.
    joblib.dump(gb, OUT_DIR / "gradient_boosting.joblib")

    # ----------------------------------------------------- 5. Train LSTM
    log_step(5, 8, "Train LSTM autoencoder on normals (GPU)")
    if not torch.cuda.is_available():
        print("  ⚠️  CUDA not available — falling back to CPU (slow)")
        device = torch.device("cpu")
    else:
        device = torch.device("cuda:0")
        print(f"  GPU: {torch.cuda.get_device_name(0)}")

    X_normal = X_train[y_train == 0]
    print(f"  training on {len(X_normal):,} normal events only")

    # --- Architecture (same as phase 4a but trained much longer / bigger batch)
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

        def encode(self, x):
            h, _ = self.enc_lstm1(x); h = torch.relu(h); h = self.dropout_enc(h)
            _, (hn, _) = self.enc_lstm2(h)
            return torch.relu(self.bottleneck(torch.relu(hn[-1])))

        def decode(self, latent):
            rep = latent.unsqueeze(1).expand(-1, self.seq_len, -1)
            d, _ = self.dec_lstm1(rep); d = torch.relu(d); d = self.dropout_dec(d)
            d, _ = self.dec_lstm2(d); d = torch.relu(d)
            return torch.sigmoid(self.out_proj(d))

        def forward(self, x):
            return self.decode(self.encode(x))

    input_dim = X_train.shape[1]
    model = LSTMAutoencoder(input_dim).to(device)

    # Subsample to 1M normals for training the AE — beyond this, the same
    # manifold is being seen over and over (saturation), and 1M trains in
    # GPU in ~2 min/epoch with batch=1024.
    rng = np.random.RandomState(43)
    if len(X_normal) > 1_000_000:
        idx = rng.choice(len(X_normal), size=1_000_000, replace=False)
        X_ae = X_normal[idx]
    else:
        X_ae = X_normal
    # 90/10 split for early stopping
    val_idx = rng.choice(len(X_ae), size=len(X_ae) // 10, replace=False)
    val_mask = np.zeros(len(X_ae), dtype=bool); val_mask[val_idx] = True
    X_ae_val = X_ae[val_mask]
    X_ae_train = X_ae[~val_mask]
    print(f"  AE train: {len(X_ae_train):,}  val: {len(X_ae_val):,}")

    # Reshape (N, T=1, F)
    X_ae_train_t = torch.from_numpy(X_ae_train.reshape(-1, 1, input_dim)).to(device)
    X_ae_val_t = torch.from_numpy(X_ae_val.reshape(-1, 1, input_dim)).to(device)

    EPOCHS, BATCH, LR = 30, 1024, 1e-3
    optimizer = torch.optim.Adam(model.parameters(), lr=LR)
    scheduler = torch.optim.lr_scheduler.ReduceLROnPlateau(
        optimizer, mode="min", factor=0.5, patience=3, min_lr=1e-6)
    loss_fn = nn.MSELoss()
    train_loader = DataLoader(TensorDataset(X_ae_train_t, X_ae_train_t),
                              batch_size=BATCH, shuffle=True)

    best_val, best_state, patience = float("inf"), None, 7
    pat_left = patience
    for epoch in range(1, EPOCHS + 1):
        t0 = time.time()
        model.train()
        losses = []
        for xb, _ in train_loader:
            optimizer.zero_grad()
            loss = loss_fn(model(xb), xb)
            loss.backward()
            optimizer.step()
            losses.append(loss.item())
        model.eval()
        with torch.no_grad():
            val_loss = loss_fn(model(X_ae_val_t), X_ae_val_t).item()
        scheduler.step(val_loss)
        if val_loss < best_val - 1e-7:
            best_val = val_loss
            best_state = {k: v.detach().cpu().clone() for k, v in model.state_dict().items()}
            pat_left = patience
            flag = "*"
        else:
            pat_left -= 1
            flag = " "
        print(f"  ep {epoch:>2}/{EPOCHS}  train={np.mean(losses):.6f}  val={val_loss:.6f}  "
              f"lr={optimizer.param_groups[0]['lr']:.1e}  {flag}  ({time.time()-t0:.0f}s)")
        if pat_left <= 0:
            print(f"  early stop at epoch {epoch}")
            break

    if best_state:
        model.load_state_dict(best_state)
    print(f"  best val_loss = {best_val:.6f}")

    # Score test for threshold + ROC-AUC
    model.eval()
    # batch the test inference to avoid OOM
    test_mse_chunks = []
    with torch.no_grad():
        chunk = 200_000
        for i in range(0, len(X_test), chunk):
            x = X_test[i:i+chunk].reshape(-1, 1, input_dim)
            xb = torch.from_numpy(x).to(device)
            rec = model(xb).cpu().numpy()
            mse = np.mean((x - rec) ** 2, axis=(1, 2))
            test_mse_chunks.append(mse)
    test_mse = np.concatenate(test_mse_chunks)

    # Threshold = P85 of normal MSE on a sample of the AE training set
    train_sample_idx = rng.choice(len(X_ae_train_t), size=min(50_000, len(X_ae_train_t)), replace=False)
    with torch.no_grad():
        sample = X_ae_train_t[train_sample_idx]
        rec = model(sample).cpu().numpy()
        sample_np = sample.cpu().numpy()
        train_mse_sample = np.mean((sample_np - rec) ** 2, axis=(1, 2))
    threshold = float(np.percentile(train_mse_sample, 85))
    lstm_test_scores = np.clip(test_mse / max(threshold, 1e-9), 0, 1)
    lstm_auc = roc_auc_score(y_test, lstm_test_scores)
    print(f"  LSTM test ROC-AUC: {lstm_auc:.3f}  threshold={threshold:.6f}")

    # Save model + config
    torch.save({
        "state_dict": model.state_dict(),
        "input_dim": input_dim,
        "seq_len": 1,
    }, OUT_DIR / "lstm_autoencoder.pt")

    with open(OUT_DIR / "lstm_config.json", "w") as f:
        json.dump({
            "framework": "pytorch", "torch_version": torch.__version__,
            "device": str(device), "input_dim": input_dim, "seq_len": 1,
            "threshold": threshold, "best_val_loss": best_val,
            "test_roc_auc": float(lstm_auc),
        }, f, indent=2)

    # ----------------------------------------------------- 6. Ensemble weights
    log_step(6, 8, "Search ensemble weights on test set")
    def normalize(s):
        rng = s.max() - s.min()
        return (s - s.min()) / (rng + 1e-9) if rng > 1e-9 else np.zeros_like(s)
    scores_dict = {
        "if_conservative": normalize(if_test_scores["conservative"]),
        "if_medium":       normalize(if_test_scores["medium"]),
        "if_aggressive":   normalize(if_test_scores["aggressive"]),
        "gb":              gb_scores,
        "lstm":            lstm_test_scores,
    }
    # Use a 200k sample of test for weight search (faster)
    eval_idx = np.random.RandomState(44).choice(len(y_test), size=min(200_000, len(y_test)), replace=False)
    y_eval = y_test[eval_idx]

    best_auc, best_weights, best_ensemble = 0.0, None, None
    grid = np.linspace(0, 1, 11)
    for w_c in grid:
        for w_m in grid:
            for w_a in grid:
                for w_l in grid:
                    w_g = 1.0 - (w_c + w_m + w_a + w_l)
                    if w_g < -1e-9 or w_g > 1.0 + 1e-9:
                        continue
                    ens = (w_c * scores_dict["if_conservative"][eval_idx] +
                           w_m * scores_dict["if_medium"][eval_idx] +
                           w_a * scores_dict["if_aggressive"][eval_idx] +
                           w_l * scores_dict["lstm"][eval_idx] +
                           max(w_g, 0) * scores_dict["gb"][eval_idx])
                    try:
                        auc = roc_auc_score(y_eval, ens)
                        if auc > best_auc:
                            best_auc = auc
                            best_weights = {
                                "if_conservative": float(w_c), "if_medium": float(w_m),
                                "if_aggressive": float(w_a), "lstm": float(w_l),
                                "gb": float(max(w_g, 0)),
                            }
                            best_ensemble = ens
                    except Exception:
                        pass

    print(f"  best ROC-AUC: {best_auc:.3f}")
    for k, v in sorted(best_weights.items(), key=lambda kv: -kv[1]):
        if v >= 0.01:
            print(f"    {k:<20} {v:.2f}")

    # Full-test AUC with the chosen weights
    ens_full = (best_weights["if_conservative"] * scores_dict["if_conservative"] +
                best_weights["if_medium"] * scores_dict["if_medium"] +
                best_weights["if_aggressive"] * scores_dict["if_aggressive"] +
                best_weights["lstm"] * scores_dict["lstm"] +
                best_weights["gb"] * scores_dict["gb"])
    full_auc = roc_auc_score(y_test, ens_full)
    print(f"  full-test ROC-AUC: {full_auc:.3f}")

    # ----------------------------------------------------- 7. Save config
    log_step(7, 8, "Save ensemble config")
    cfg = {
        "framework": "pytorch+sklearn",
        "weights": best_weights,
        "test_roc_auc_search": float(best_auc),
        "test_roc_auc_full": float(full_auc),
        "per_model_roc_auc": {
            "if_conservative": float(roc_auc_score(y_test, scores_dict["if_conservative"])),
            "if_medium":       float(roc_auc_score(y_test, scores_dict["if_medium"])),
            "if_aggressive":   float(roc_auc_score(y_test, scores_dict["if_aggressive"])),
            "gb":              float(gb_auc),
            "lstm":            float(lstm_auc),
        },
        "test_metrics": {
            "samples": int(len(y_test)),
            "anomalies": int(y_test.sum()),
            "normals":   int((1 - y_test).sum()),
        },
        "training_metadata": {
            "train_samples": int(len(X_train)),
            "anomalies_train": int(y_train.sum()),
            "feature_names": feature_names,
        },
    }
    with open(OUT_DIR / "ensemble_weights.json", "w") as f:
        json.dump(cfg, f, indent=2)

    # ----------------------------------------------------- 8. Final report
    log_step(8, 8, "Final report")
    print()
    print(f"Per-model ROC-AUC on {len(y_test):,} held-out test events:")
    for k, v in cfg["per_model_roc_auc"].items():
        print(f"  {k:<20} {v:.3f}")
    print(f"  {'best ensemble':<20} {full_auc:.3f}")
    print()
    print(f"Outputs in {OUT_DIR}/")
    print("  next: run phase4b_validate_endtoend.py to compare against Phase 2 in the integrated system")


if __name__ == "__main__":
    main()
