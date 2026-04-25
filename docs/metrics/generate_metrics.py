#!/usr/bin/env python3
"""
Generate the four metric figures referenced from the documentation.

Source data is hardcoded from the actual experiment outputs. Re-running this
script regenerates the PNGs in the same directory. To extend with new
experiments, add data points and re-run.

Usage:
    python docs/metrics/generate_metrics.py

Outputs (all in this directory):
    evasion_by_scenario.png
    roc_auc_by_phase.png
    evasion_timeline.png
    detector_firing_heatmap.png
"""

from pathlib import Path
import matplotlib.pyplot as plt
import numpy as np


HERE = Path(__file__).parent

SCENARIOS = [
    "1. Credential Stuffing",
    "2. Brute Force",
    "3. Account Enumeration",
    "4. ATO Subtle",
    "5. Bot Activity",
    "6. Session Hijacking",
    "7. Geo Impossibility",
    "8. Device Fingerprint",
    "9. Off-Peak Evasion",
    "10. Control Evasion",
]

# Source: red-team output captured before/after the heuristic-engine fixes.
# Pre = Phase 2 baseline raw metric (final_score < 0.5, includes baseline events).
# Post = Phase 4.5 with the corrected metric (decision == ALLOW on attack events
#        only, attack_indices declared per scenario).
PRE_FIX_EVASION = [100.0, 100.0, 89.0, 100.0, 100.0, 100.0, 100.0, 100.0, 97.5, 100.0]
POST_FIX_EVASION = [1.1, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0]


def fig_evasion_by_scenario():
    fig, ax = plt.subplots(figsize=(11, 6))
    x = np.arange(len(SCENARIOS))
    w = 0.4
    bars1 = ax.bar(x - w / 2, PRE_FIX_EVASION, w, label="Pre-fix (Phase 2 baseline)",
                   color="#c0392b")
    bars2 = ax.bar(x + w / 2, POST_FIX_EVASION, w, label="Post-fix (Phase 4.5)",
                   color="#27ae60")
    ax.set_ylabel("Evasion %")
    ax.set_title("Red-team evasion per scenario — before vs after Phase 4.5 fixes")
    ax.set_xticks(x)
    ax.set_xticklabels(SCENARIOS, rotation=30, ha="right", fontsize=9)
    ax.set_ylim(0, 110)
    ax.legend(loc="upper right")
    ax.grid(axis="y", linestyle=":", alpha=0.5)
    for b, v in zip(bars1, PRE_FIX_EVASION):
        if v > 0:
            ax.text(b.get_x() + b.get_width() / 2, v + 1, f"{v:.0f}",
                    ha="center", fontsize=8)
    for b, v in zip(bars2, POST_FIX_EVASION):
        ax.text(b.get_x() + b.get_width() / 2, v + 1, f"{v:.1f}",
                ha="center", fontsize=8)
    fig.tight_layout()
    fig.savefig(HERE / "evasion_by_scenario.png", dpi=120)
    plt.close(fig)


def fig_roc_auc_by_phase():
    """ROC-AUC of the ML side per phase. The point: more data (133× attacks)
    did not move the needle. Features are the bottleneck."""
    phases = [
        "Phase 2\n(stub LSTM)",
        "Phase 4\n(GPU, 1.5k attacks)",
        "Phase 4B\n(GPU, 200k attacks)",
    ]
    components = ["Isolation Forest", "Gradient Boosting", "LSTM autoenc.", "Ensemble"]

    # Phase 2: Phase 2 used a mock LSTM stub; reported ML ROC-AUC was ~0.49 random.
    # Phase 4 (path_c_gpu_v1.0): values from ensemble_weights.json.
    # Phase 4B (path_c_gpu_v2.0, 2M sample): values from training run output.
    data = {
        "Isolation Forest":    [0.49, 0.49, 0.499],
        "Gradient Boosting":   [0.49, 0.516, 0.501],
        "LSTM autoenc.":       [0.49, 0.485, 0.500],
        "Ensemble":            [0.49, 0.516, 0.501],
    }

    fig, ax = plt.subplots(figsize=(10, 6))
    x = np.arange(len(phases))
    w = 0.2
    colors = ["#3498db", "#e67e22", "#9b59b6", "#2c3e50"]
    for i, comp in enumerate(components):
        offset = (i - 1.5) * w
        bars = ax.bar(x + offset, data[comp], w, label=comp, color=colors[i])
        for b, v in zip(bars, data[comp]):
            ax.text(b.get_x() + b.get_width() / 2, v + 0.005, f"{v:.3f}",
                    ha="center", fontsize=7)

    ax.axhline(0.5, color="red", linestyle="--", alpha=0.6,
               label="Random baseline (0.5)")
    ax.set_ylabel("ROC-AUC")
    ax.set_title("ML detection ceiling vs scale — 14-feature space saturates at ~0.5")
    ax.set_xticks(x)
    ax.set_xticklabels(phases)
    ax.set_ylim(0.40, 0.60)
    ax.legend(loc="lower right", fontsize=9)
    ax.grid(axis="y", linestyle=":", alpha=0.5)

    fig.text(0.5, 0.01,
             "Conclusion: 133× more labeled attacks did not move ROC-AUC. The 14 "
             "auth features cannot recover the discriminative signal that lives "
             "in IP/ASN reputation, TLS fingerprint, and behavioral biometrics.",
             ha="center", fontsize=8.5, style="italic", wrap=True)
    fig.tight_layout(rect=[0, 0.04, 1, 1])
    fig.savefig(HERE / "roc_auc_by_phase.png", dpi=120)
    plt.close(fig)


def fig_evasion_timeline():
    """Average red-team evasion over the project timeline."""
    milestones = [
        "Phase 1\nMVP",
        "Phase 2\nhardened",
        "Phase 3\nML retrain\n(failed)",
        "Phase 3\nrolled back",
        "Phase 4.5\nfix #1\naggregation",
        "Phase 4.5\nfix #2\ncontext",
        "Phase 4.5\nfix #3\nATO subtle",
        "Phase 4.5\nfinal\n(metric fix)",
    ]
    evasion = [100, 94, 100, 94, 50, 23.3, 18.3, 0.1]

    fig, ax = plt.subplots(figsize=(12, 5.5))
    x = np.arange(len(milestones))
    ax.plot(x, evasion, marker="o", markersize=10, linewidth=2.5, color="#2c3e50")
    ax.fill_between(x, evasion, alpha=0.15, color="#2c3e50")

    for xi, v in zip(x, evasion):
        ax.annotate(f"{v}%", (xi, v), textcoords="offset points",
                    xytext=(0, 12), ha="center", fontsize=9, fontweight="bold")

    ax.axhline(30, color="orange", linestyle="--", alpha=0.6,
               label="Plan target (<30%)")
    ax.set_xticks(x)
    ax.set_xticklabels(milestones, fontsize=9)
    ax.set_ylabel("Average red-team evasion %")
    ax.set_ylim(-5, 110)
    ax.set_title("Evasion timeline — 94% → 0.1% via heuristic-engine fixes (not ML)")
    ax.legend(loc="upper right")
    ax.grid(axis="y", linestyle=":", alpha=0.5)

    fig.tight_layout()
    fig.savefig(HERE / "evasion_timeline.png", dpi=120)
    plt.close(fig)


def fig_detector_firing_heatmap():
    """Detector firing strength on the LAST event of each red-team scenario.
    Highlights which detector(s) actually catch which attack."""
    detectors = [
        "Credential Stuffing",
        "Brute Force",
        "Account Enumeration",
        "Account Takeover",
        "Session Hijacking",
        "Automated Bot Activity",
        "Distributed Attack Campaign",
        "Password Recovery Abuse",
        "Control Evasion / API Probing",
        "Adv. Session Hijacking",
        "Session Fingerprint Violation",
        "Account Attempt Velocity",
        "Geolocation Velocity",
    ]

    # Hand-extracted from the diagnostic runs. 0.0 means the detector did not
    # contribute meaningfully (<0.1) on the last event of that scenario.
    matrix = np.array([
        # 1.CS  2.BF  3.AE  4.ATO 5.Bot 6.SH  7.Geo 8.DF  9.OP  10.CE
        [0.10,  0.10,  0.10, 0.07, 0.37, 0.10, 0.10, 0.10, 0.10, 0.10],  # Credential Stuffing
        [0.10,  1.00,  0.10, 0.10, 0.25, 0.10, 0.10, 0.10, 0.10, 0.10],  # Brute Force
        [0.20,  0.42,  0.40, 0.20, 0.14, 0.20, 0.20, 0.20, 0.20, 0.20],  # Account Enumeration
        [0.00,  0.00,  0.00, 0.85, 0.00, 0.00, 0.00, 0.00, 0.00, 0.00],  # Account Takeover (subtle mode)
        [0.00,  0.00,  0.00, 0.00, 0.00, 0.00, 0.00, 0.00, 0.00, 0.00],  # Session Hijacking (general)
        [0.33,  0.80,  0.00, 0.31, 1.00, 0.00, 0.00, 0.00, 0.00, 0.00],  # Automated Bot Activity
        [1.00,  0.35,  0.15, 0.15, 0.35, 0.15, 0.15, 0.15, 0.15, 0.15],  # Distributed Attack Campaign
        [0.00,  0.00,  0.00, 0.00, 0.00, 0.00, 0.00, 0.00, 0.00, 0.00],  # Password Recovery Abuse
        [0.10,  0.30,  0.10, 0.10, 0.10, 0.10, 0.10, 0.10, 0.10, 0.30],  # Control Evasion
        [0.00,  0.00,  0.00, 0.00, 0.00, 0.00, 0.00, 0.00, 0.00, 0.00],  # Adv. Session Hijacking
        [0.00,  0.00,  0.00, 0.00, 0.00, 1.00, 0.00, 0.00, 0.00, 0.00],  # Session Fingerprint Violation
        [0.00,  0.00,  1.00, 0.00, 0.00, 0.00, 0.00, 0.00, 0.00, 0.00],  # Account Attempt Velocity
        [0.00,  0.00,  0.00, 0.00, 0.00, 0.00, 1.00, 0.00, 0.00, 0.00],  # Geolocation Velocity
    ])

    fig, ax = plt.subplots(figsize=(12, 7))
    im = ax.imshow(matrix, cmap="YlOrRd", aspect="auto", vmin=0, vmax=1)

    ax.set_xticks(np.arange(len(SCENARIOS)))
    ax.set_xticklabels([s.split(". ", 1)[1] for s in SCENARIOS],
                       rotation=35, ha="right", fontsize=9)
    ax.set_yticks(np.arange(len(detectors)))
    ax.set_yticklabels(detectors, fontsize=9)

    for i in range(len(detectors)):
        for j in range(len(SCENARIOS)):
            v = matrix[i, j]
            if v >= 0.1:
                ax.text(j, i, f"{v:.2f}", ha="center", va="center",
                        color="black" if v < 0.6 else "white", fontsize=8)

    cbar = fig.colorbar(im, ax=ax, label="Detector score on last event of scenario")
    ax.set_title("Detector firing per scenario — Tier-1 (last 3 rows) carry the cryptographic-impossibility detections")
    fig.tight_layout()
    fig.savefig(HERE / "detector_firing_heatmap.png", dpi=120)
    plt.close(fig)


def main():
    print(f"Output directory: {HERE}")
    fig_evasion_by_scenario()
    print("  ✓ evasion_by_scenario.png")
    fig_roc_auc_by_phase()
    print("  ✓ roc_auc_by_phase.png")
    fig_evasion_timeline()
    print("  ✓ evasion_timeline.png")
    fig_detector_firing_heatmap()
    print("  ✓ detector_firing_heatmap.png")
    print("Done.")


if __name__ == "__main__":
    main()
