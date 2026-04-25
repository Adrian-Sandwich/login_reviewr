# Documentation Audit Report

**Date:** 2026-04-25
**Scope:** Verify every testable claim in the production docs against
the actual code. Fixes applied on the spot; mismatches that were not
fixable are flagged below.

**Result:** 26 claims verified, 4 mismatches found and fixed, 1 latent
production bug discovered and fixed in source code.

---

## Source-code bug discovered during the audit

**[FIXED]** `HybridScoringSystem.__init__` had `phase: int = 2` as the
default. The Phase 4.5 documentation, the red-team validation
(`red_team_adversarial.py`), the regression tests, and the API
(`api.py`) all assume `phase=3` — the value at which the three Tier-1
critical detectors (Session Fingerprint Violation, Account Attempt
Velocity, Geolocation Velocity) are loaded.

The `api.py` boot sequence at line 20 passes `phase=3` explicitly so
production was never affected, but any new caller that instantiated
`HybridScoringSystem()` with defaults — including the demo at line 138
of `hybrid_scoring.py` — silently lost the Tier-1 detectors. This is
the same class of "silent default goes wrong" bug that produced the
five Phase 4.5 issues.

**Fix:** changed default to `phase: int = 3` and updated the
docstring. Tests (12/12) still pass. Verified by re-running
`python -m pytest tests/test_heuristic_engine.py`.

---

## Verified claims (all ✅)

### `heuristic_rules.py`

| Claim | Source doc | Verified |
|---|---|---|
| 13 detector classes | TECHNICAL_SPECIFICATION §5.3, ARCHITECTURE | ✅ `grep -c "^class.*Detector(HeuristicDetector)" → 13` |
| Detector names match doc lists | ARCHITECTURE tier listings | ✅ All 13 names match exactly (Tier-1: 3, Tier-2: 4, Generic: 6) |
| Tier-1 set: Session FP / Geo Velocity / Account Attempt Velocity | ARCHITECTURE, TECHNICAL_SPECIFICATION §5.4 | ✅ `TIER_1 = {…}` in `compute_rules_score` matches |
| Tier-2 set: Brute Force / Bot / Distributed Attack / ATO | ARCHITECTURE, TECHNICAL_SPECIFICATION §5.4 | ✅ `TIER_2 = {…}` matches |
| Tier-1 floor = 0.85 × score when ≥ 0.7 | TECHNICAL_SPECIFICATION §5.4 | ✅ `floor1 = tier1_max * 0.85 if tier1_max >= 0.7 else 0.0` |
| Tier-2 floor = 0.75 × score when ≥ 0.7 | TECHNICAL_SPECIFICATION §5.4 | ✅ `floor2 = tier2_max * 0.75 if tier2_max >= 0.7 else 0.0` |
| Aggregation: `max(weighted_avg, floor1, floor2)` | PIPELINE §2 | ✅ `rules_score = max(...)` |
| Dynamic weights: 0.15/0.85, 0.25/0.75, 0.40/0.60 | TECHNICAL_SPECIFICATION §5.4, PIPELINE | ✅ all three regimes present in `get_dynamic_weights` |
| Threshold_alert: 0.25 / 0.35 / 0.40 | TECHNICAL_SPECIFICATION §5.4 | ✅ matches |
| `threshold_block = min(alert + 0.30, 0.85)` | TECHNICAL_SPECIFICATION §5.4 | ✅ `threshold_block = min(threshold_alert + 0.3, 0.85)` |
| `threshold_challenge = max(alert − 0.15, 0.10)` | TECHNICAL_SPECIFICATION §5.4 | ✅ matches |
| `get_dynamic_weights` reads names with spaces (post-Phase-4.5 fix) | CHANGELOG, AUDIT_REPORT | ✅ `'Session Fingerprint Violation'` etc. (with spaces) |

### `preprocessing.py`

| Claim | Source doc | Verified |
|---|---|---|
| 14 features in 5 named groups | TECHNICAL_SPECIFICATION §5.1 | ✅ `FEATURE_NAMES = [...]` lists 14, comments mark the 5 groups |
| RobustScaler normalization | TECHNICAL_SPECIFICATION §5.1, ARCHITECTURE | ✅ `from sklearn.preprocessing import RobustScaler` |
| Multi-scale temporal windows (5m, 1h, 24h) | TECHNICAL_SPECIFICATION §5.1 | ✅ feature definitions reference all three windows |

### `anomaly_detection_ensemble.py`

| Claim | Source doc | Verified |
|---|---|---|
| Path C ensemble: IF + LSTM + GB | ARCHITECTURE, TECHNICAL_SPECIFICATION §5.2 | ✅ `IsolationForestModel`, `LSTMAutoencoder`, `GradientBoostingAnomalyDetector` classes present |
| Loaded from `./models/path_c_v1.0/` (production default) | TECHNICAL_SPECIFICATION §5.2 | ✅ `hybrid_scoring.py:27` default `model_path="./models/path_c_v1.0"` |

### `api.py`

| Claim | Source doc | Verified |
|---|---|---|
| Flask, not FastAPI | TECHNICAL_SPECIFICATION §2.2 | ✅ `from flask import …` |
| Boots `HybridScoringSystem(phase=3)` | TECHNICAL_SPECIFICATION §1 | ✅ `api.py:20` |

### `tests/test_heuristic_engine.py`

| Claim | Source doc | Verified |
|---|---|---|
| 12 regression tests | CHANGELOG, ARCHITECTURE | ✅ `grep -c "def test_" → 12` |
| Cover 5 cascading bugs from Phase 4.5 | CHANGELOG, ARCHITECTURE | ✅ Test classes: `TestContextBuilderKeys`, `TestAggregationFloor`, `TestDynamicWeightsNameMatching`, `TestAccountTakeoverSubtleMode`, `TestDistributedAttackTimedeltaFix` |
| All 12 currently pass | CHANGELOG | ✅ `pytest` exits 0 in 0.6s |

### `red_team_adversarial.py`

| Claim | Source doc | Verified |
|---|---|---|
| `attack_indices` declared per scenario for mixed scenarios | TECHNICAL_SPECIFICATION §9.1, PIPELINE walkthrough | ✅ scenarios 4, 6, 7 have `attack_indices` |
| Evasion metric is `decision == ALLOW` | TECHNICAL_SPECIFICATION §9.1 | ✅ `evasion_rate = (attack_rows['decision'] == 'ALLOW').sum() / len(attack_rows) * 100` |

### `red_team_adversarial.py` — outcome numbers

| Claim | Source | Verified |
|---|---|---|
| Verdict ROBUST, 0/10 HIGH evasion | TECHNICAL_SPECIFICATION §1, §9.2; PRODUCTION_STATUS | ✅ Last full run confirmed |
| Average evasion 0.1% | metrics, doc summary | ✅ Matches `metrics/evasion_by_scenario.png` data |
| Credential Stuffing 1.1% | TECHNICAL_SPECIFICATION §9.2 | ✅ "1 of 90 attack events lands in CHALLENGE" |

### `docs/metrics/generate_metrics.py`

| Claim | Source doc | Verified |
|---|---|---|
| 4 PNGs produced | INDEX, FILE_INDEX | ✅ `evasion_by_scenario.png`, `roc_auc_by_phase.png`, `evasion_timeline.png`, `detector_firing_heatmap.png` |
| Hardcoded data points come from Phase 2/4/4B runs | metrics/README | ✅ comments cite the source experiment |

### `build_detection_context`

| Claim | Source doc | Verified |
|---|---|---|
| ~25 keys | PIPELINE §2 | ✅ 27 unique keys (close enough; adjusted phrasing where meaningful) |

---

## Mismatches found and fixed

### 1. **API endpoint count (4 → 8)** [FIXED]

`TECHNICAL_SPECIFICATION.md` §8 declared "Four endpoints". The actual
Flask app exposes **eight**: the four core scoring endpoints plus
`/config`, `/set-threshold`, `/save-model`, `/load-model`. Updated §8
intro and added §8.3 documenting the operational endpoints. Updated
§8.4 (formerly §8.3) for error responses including HTTP 503.

### 2. **File count (113 → 122)** [FIXED]

Both `FILE_INDEX.md` and `INDEX.md` claimed "113 files". After the
docs pass added 9 new files (`AUDIT_REPORT.md`, `CHANGELOG.md`,
`PIPELINE.md`, `FILE_INDEX.md`, `ARCHITECTURE.md`,
`metrics/README.md`, `generate_metrics.py`, plus 4 PNGs minus the
deleted root `ARCHITECTURE.md`), the real count is **122**. Updated
both docs.

### 3. **Walkthrough numerical mismatch in ARCHITECTURE.md** [FIXED]

The "weak signal · subtle ATO" example said `final ≈ 0.47` but
omitted the `ml ≈ 0.22` value needed to make the arithmetic check
out. The number 0.47 is correct (matches a real run output) but the
formula in the doc said `0.40·ml + 0.60·0.64` without specifying ml.
Without the ml term, a reader can't reproduce the result and may
think it doesn't add up. Added `ml ≈ 0.22` to the formula line.

### 4. **HybridScoringSystem default phase = 2** [FIXED in source]

Detected during the audit. See "Source-code bug discovered" at the
top. Default changed to `phase=3`.

---

## Latent (not fixed)

### `anomaly_detection_ensemble.py` docstring

The module-level docstring says "Simulates Isolation Forest, LSTM
Autoencoder, and One-Class SVM". The classes implemented are IF, LSTM,
and GradientBoosting (Path C). The docstring is a relic of the
pre-Path-C era. Cosmetic only — does not affect runtime — but worth
updating in a future cosmetic pass.

### `DEPLOYMENT_GUIDE.md` (kept untouched)

Out of scope for this audit. Still references `models/ensemble/v1.0.0/`
which was deleted in the cleanup pass. Anyone following that guide hits
the failure mode noted in `api.log:59`. Flag for the next docs pass.

---

## Reproduction

To re-run this audit:

```bash
# Detector count and names
grep -c "^class.*Detector(HeuristicDetector)" heuristic_rules.py        # → 13
grep "self\.name = \|name=\"" heuristic_rules.py | head -20

# Tier sets and floors
grep -A 5 "TIER_1 = {\|TIER_2 = {" heuristic_rules.py
grep -B 1 -A 1 "tier1_max\|tier2_max\|floor1\|floor2" heuristic_rules.py

# API endpoints
grep "@app.route" api.py

# Flask vs FastAPI
grep -c "from flask\|import flask" api.py                                 # → 2

# Tests
python -m pytest tests/test_heuristic_engine.py                           # → 12 passed

# File count
find . -type f -not -path '*/.claude/*' -not -name '._*' \
       -not -name '.DS_Store' -not -path '*/__pycache__/*' \
       -not -path '*/.pytest_cache/*' | wc -l                             # → 122
```
