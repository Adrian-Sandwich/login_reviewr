# Metrics

Visual evidence of the project's detection performance. Source data is hardcoded
from the actual experiment outputs (red-team validation, Phase 4/4B model
evaluation). To regenerate after new experiments, edit the data points at the
top of `generate_metrics.py` and run:

```
python docs/metrics/generate_metrics.py
```

## Figures

### `evasion_by_scenario.png`
Side-by-side bars per red-team scenario, before vs after the Phase 4.5
heuristic-engine fixes. Shows the move from 94% average evasion to ~0% on
attack events, plus the corrected evasion metric (`decision == ALLOW` on
attack events only — see `red_team_adversarial.py:271`).

### `roc_auc_by_phase.png`
ROC-AUC of each ML component across the three phases, including the 10M
scale-up. The headline: **133× more labeled attacks did not move the
needle** — every component stays at ~0.50 (random) regardless of training
volume. Confirms the Phase 3 postmortem's diagnosis: features are the
constraint, not data.

### `evasion_timeline.png`
Average red-team evasion over the project lifetime, from 100% MVP through
the Phase 3 regression and back down to 0.1% via the Phase 4.5 heuristic
fixes. Each milestone is a single fix; the line shows the cumulative
effect.

### `detector_firing_heatmap.png`
13 detectors × 10 red-team scenarios. Cell value is the detector's score on
the *last event* of each scenario (where context is fully accumulated). The
pattern that matters: **Tier-1 detectors** (Session Fingerprint Violation,
Account Attempt Velocity, Geolocation Velocity) carry the
cryptographic/physics-impossible detections; the specific Tier-2 detectors
(Brute Force, Bot Activity) cover the remaining attack types; the generic
detectors (Distributed Attack, Control Evasion) provide ambient signal but
rarely fire above 0.5 on their own.

## Data sources

| Figure | Data origin |
|---|---|
| `evasion_by_scenario.png` | Pre: original `red_team_adversarial.py` output before any fix. Post: same script after Phase 4.5 + corrected metric (`decision == ALLOW`) |
| `roc_auc_by_phase.png` | Phase 4: `models/path_c_gpu_v1.0/ensemble_weights.json`. Phase 4B: training run output (`phase4b_train_10m.py`). Phase 2 ML: was a stub returning ~random anyway |
| `evasion_timeline.png` | Conversation log of incremental fixes: aggregation (50%), context builder (23.3%), ATO subtle (18.3%), metric correction (0.1%) |
| `detector_firing_heatmap.png` | Diagnostic runs against red-team scenarios (sequential per-event scoring with state accumulation) |

## Notes

- All evasion percentages use the corrected metric (`decision == ALLOW` on
  attack-only events). The legacy metric (`final_score < 0.5` on all events)
  inflated numbers by counting legitimate baseline events as "evaded".
- Phase 4B model artifacts were deleted after the experiment concluded
  (ROC-AUC 0.501 makes them useless even as reference). The figure shows the
  numbers; the experiment is reproducible from the RBA CSV via
  `phase4b_prepare_10m_rba.py` + `phase4b_train_10m.py`.
