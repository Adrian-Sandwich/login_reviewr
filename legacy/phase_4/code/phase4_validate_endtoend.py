#!/usr/bin/env python3
"""
End-to-end comparison: Phase 4.5 hybrid system with the production
ML ensemble (./models/path_c_v1.0) vs. the Phase 4 PyTorch ensemble
(./models/path_c_gpu_v1.0). Heuristic engine is identical for both.

Question this answers: do the new GPU-trained models improve detection
when integrated with the fixed heuristic engine, or is the ROC-AUC 0.516
(vs ~0.49) gain swallowed by the rules-dominated hybrid scoring?

Output: per-scenario evasion (decision==ALLOW on attack events) for both.
"""

import json
import logging
import sys
import io
import contextlib
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

import numpy as np
import pandas as pd
import torch
import torch.nn as nn
import joblib

logging.basicConfig(level=logging.WARNING)
logging.getLogger("preprocessing").setLevel(logging.ERROR)
logging.getLogger("hybrid_scoring").setLevel(logging.ERROR)
logging.getLogger("anomaly_detection_ensemble").setLevel(logging.ERROR)
logging.getLogger("heuristic_rules").setLevel(logging.ERROR)

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))  # repo root
from preprocessing import AuthenticationFeatureEngineer
from heuristic_rules import HybridRiskEngine, build_detection_context
from hybrid_scoring import HybridScoringSystem


# Architecture must match phase4_retrain_lstm_torch.py exactly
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


def load_phase4_scorer(path="./models/path_c_gpu_v1.0"):
    """Returns a function that maps feature DataFrame → ml_score array using
    the Phase 4 PyTorch ensemble."""
    p = Path(path)
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")

    ckpt = torch.load(p / "lstm_autoencoder.pt", map_location=device, weights_only=False)
    lstm = LSTMAutoencoder(ckpt.get("input_dim", 14), ckpt.get("seq_len", 1)).to(device)
    lstm.load_state_dict(ckpt["state_dict"])
    lstm.eval()

    with open(p / "lstm_config.json") as f:
        lstm_threshold = json.load(f)["threshold"]

    if_models = {n: joblib.load(p / f"if_{n}.joblib")
                 for n in ["conservative", "medium", "aggressive"]}
    gb = joblib.load(p / "gradient_boosting.joblib")
    with open(p / "ensemble_weights.json") as f:
        weights = json.load(f)["weights"]

    def score(features_df):
        X = features_df.fillna(0).values.astype(np.float32)
        # IF scores (each normalized within its batch)
        def norm(s):
            rng = s.max() - s.min()
            return (s - s.min()) / (rng + 1e-9) if rng > 1e-9 else np.zeros_like(s)
        ifc = norm(-if_models["conservative"].decision_function(X))
        ifm = norm(-if_models["medium"].decision_function(X))
        ifa = norm(-if_models["aggressive"].decision_function(X))
        gb_s = gb.predict_proba(X)[:, 1]
        # LSTM
        X_seq = X.reshape(-1, 1, X.shape[1])
        with torch.no_grad():
            rec = lstm(torch.from_numpy(X_seq).to(device)).cpu().numpy()
        mse = np.mean((X_seq - rec) ** 2, axis=(1, 2))
        lstm_s = np.clip(mse / max(lstm_threshold, 1e-9), 0, 1)
        return (weights.get("if_conservative", 0) * ifc +
                weights.get("if_medium", 0) * ifm +
                weights.get("if_aggressive", 0) * ifa +
                weights.get("lstm", 0) * lstm_s +
                weights.get("gb", 0) * gb_s)
    return score


def run_pipeline(events, ml_scorer, rules_engine, feature_engineer):
    """Replicates HybridScoringSystem.score_events() but with a pluggable
    ML scorer. Returns DataFrame of decisions."""
    features = feature_engineer.engineer_features(events, fit_scaler=False)
    ml_scores = ml_scorer(features)

    log_batch = pd.DataFrame(events)
    log_batch["timestamp"] = pd.to_datetime(log_batch["timestamp"])
    context = build_detection_context(log_batch)

    rows = []
    for idx, event in enumerate(log_batch.itertuples()):
        ev = event._asdict()
        rules_score, _ = rules_engine.compute_rules_score(ev, context)
        hybrid = rules_engine.compute_hybrid_score(ml_scores[idx], rules_score)
        rows.append({
            "ml_score": float(ml_scores[idx]),
            "rules_score": rules_score,
            "final_score": hybrid["final_score"],
            "decision": hybrid["decision"],
        })
    return pd.DataFrame(rows)


def main():
    print("=" * 70)
    print("  END-TO-END COMPARISON: Phase 2 ML vs Phase 4 ML (PyTorch)")
    print("  Heuristic engine is identical (Phase 4.5 fixed) for both")
    print("=" * 70)
    print()

    # Load red-team scenarios
    src = Path("./red_team_adversarial.py").read_text(encoding="utf-8")
    ns = {}
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        try:
            exec(src, ns)
        except SystemExit:
            pass
    scenarios = ns["adversarial_scenarios"]

    # --- Build the two systems ---
    # System A: Phase 2 ML via existing HybridScoringSystem (production path)
    print("[A] Loading Phase 2 (production)...")
    system_a = HybridScoringSystem(model_path="./models/path_c_v1.0", phase=3)

    # System B: Phase 4 PyTorch models, same heuristics
    print("[B] Loading Phase 4 (PyTorch GPU)...")
    fe_b = AuthenticationFeatureEngineer()
    fe_b.scaler = joblib.load("./models/path_c_gpu_v1.0/feature_scaler.joblib")
    fe_b.scaler_fitted = True
    rules_b = HybridRiskEngine(phase=3)
    ml_scorer_b = load_phase4_scorer("./models/path_c_gpu_v1.0")
    print()

    # --- Run both on every scenario ---
    rows = []
    for name, scen in scenarios.items():
        evs = scen["events"]
        attack_idx = scen.get("attack_indices", list(range(len(evs))))

        # System A
        with contextlib.redirect_stdout(io.StringIO()):
            df_a, _ = system_a.score_events(evs)
        attack_a = df_a.iloc[attack_idx]
        evas_a = (attack_a["decision"] == "ALLOW").sum() / len(attack_a) * 100
        ml_mean_a = float(attack_a["ml_score"].mean())
        final_mean_a = float(attack_a["final_score"].mean())

        # System B
        df_b = run_pipeline(evs, ml_scorer_b, rules_b, fe_b)
        attack_b = df_b.iloc[attack_idx]
        evas_b = (attack_b["decision"] == "ALLOW").sum() / len(attack_b) * 100
        ml_mean_b = float(attack_b["ml_score"].mean())
        final_mean_b = float(attack_b["final_score"].mean())

        rows.append({
            "scenario": name,
            "attacks": len(attack_idx),
            "evas_A_phase2": evas_a,
            "evas_B_phase4": evas_b,
            "delta": evas_b - evas_a,
            "ml_mean_A": ml_mean_a,
            "ml_mean_B": ml_mean_b,
            "final_mean_A": final_mean_a,
            "final_mean_B": final_mean_b,
        })

    # --- Report ---
    print(f"{'Scenario':<48} {'A evas%':>9} {'B evas%':>9} {'Δ':>6}  "
          f"{'A ml':>6} {'B ml':>6}  {'A final':>8} {'B final':>8}")
    print("-" * 110)
    for r in rows:
        print(f"{r['scenario']:<48} {r['evas_A_phase2']:>8.1f}% {r['evas_B_phase4']:>8.1f}% "
              f"{r['delta']:>+5.1f}  {r['ml_mean_A']:>6.3f} {r['ml_mean_B']:>6.3f}  "
              f"{r['final_mean_A']:>8.3f} {r['final_mean_B']:>8.3f}")
    print("-" * 110)

    avg_a = np.mean([r["evas_A_phase2"] for r in rows])
    avg_b = np.mean([r["evas_B_phase4"] for r in rows])
    print(f"{'AVERAGE':<48} {avg_a:>8.1f}% {avg_b:>8.1f}% {avg_b - avg_a:>+5.1f}")
    print()
    print("=" * 70)
    if abs(avg_b - avg_a) < 0.5:
        print(f"VERDICT: Identical detection (Δ < 0.5pp) — Phase 4 models add no value")
        print(f"         in the integrated system. Archive decision was correct.")
    elif avg_b < avg_a:
        print(f"VERDICT: Phase 4 BETTER by {avg_a - avg_b:.1f}pp — consider promoting")
    else:
        print(f"VERDICT: Phase 4 WORSE by {avg_b - avg_a:.1f}pp — keep Phase 2 production")
    print("=" * 70)


if __name__ == "__main__":
    main()
