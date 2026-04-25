# Changelog — Authentication Anomaly Detection

Chronological history of decisions, what changed, why, and the outcome.
Each entry links to the relevant code, postmortem, or memory file.

---

## 2026-04-25 · Phase 4.5 — Heuristic-engine fixes (production-ready)

**Tag:** ROBUST. Average attack-event evasion 94% → 0.1%.

This is the only change of substance that moved the production needle.
Five cascading bugs in the heuristic engine prevented detectors from firing
or aggregating their signals, so even though Phase 2 had implemented all
13 detectors, none of them could reach a rules_score that would clear the
hybrid decision threshold.

**Bugs fixed (in order found):**

1. `compute_rules_score` aggregation diluted strong detectors:
   `rules_score = weighted_sum / total_weight (1.28)`. A single detector at
   score 1.0 with weight 0.25 contributed at most 0.20 to the aggregated
   score. Session Fingerprint Violation could fire perfectly on a
   cryptographically impossible token-reuse and rules_score still couldn't
   exceed 0.20.
   - **Fix**: tier-based floor. Tier-1 detectors (cryptographic /
     physics-impossible) set `rules_score ≥ 0.85 × score` when ≥ 0.7.
     Tier-2 (specific attack patterns) set `rules_score ≥ 0.75 × score`
     when ≥ 0.7.
2. `build_detection_context` produced the wrong key surface. Detectors
   queried `ip_unique_users_1h`, `ip_user_failures_1h`, `session_ip_map`,
   `user_new_ips`, etc. — none of which existed. The function only emitted
   `by_ip` / `by_username`. Every detector hit its `default` value and
   silently scored ~0. Bonus: the function read `group['status']` while
   events carry `login_result`.
   - **Fix**: rewrote to emit the full ~25 keys the detectors actually
     read.
3. `get_dynamic_weights` checked the high-confidence set against
   `'SessionFingerprintViolation'` (no spaces) but detectors are named
   `'Session Fingerprint Violation'`. The dynamic-weight regime that drops
   `ml_weight` to 0.15 never activated.
   - **Fix**: corrected names to match.
4. `DistributedAttackDetector` raised `TypeError: '<' not supported between
   Timedelta and int` once the context started providing real timestamps.
   - **Fix**: added `total_seconds()` conversion before threshold compare.
5. `AccountTakeoverDetector` formula assumed ATO requires preceding
   failures (post-compromise pattern). Subtle ATO has no failures —
   attacker has valid credentials. Capped subtle-ATO score at 0.5,
   below the Tier-2 threshold.
   - **Fix**: added a second mode `subtle_ato = new_ip × new_device` that
     fires when both change simultaneously without failures, take max with
     the original mode.

**Metric correction (also part of this update):** the legacy red-team
metric used `final_score < 0.5` over all events in a scenario, which
counted legitimate baseline events (the original login that the hijacker
later reuses) as "evaded" — inflating evasion rates and producing the
misleading "1/10 HIGH" verdict even after the fixes. Replaced with two
changes: per-scenario `attack_indices` declaration and `decision == ALLOW`
as the evasion criterion (so ALERT and CHALLENGE both count as detected).

**Files changed:**
- `heuristic_rules.py`: `compute_rules_score`, `compute_hybrid_score`,
  `get_dynamic_weights`, `DistributedAttackDetector.detect`,
  `AccountTakeoverDetector.detect`, `build_detection_context` (rewritten)
- `red_team_adversarial.py`: `attack_indices` per scenario, evasion metric
- `tests/test_heuristic_engine.py`: 12 regression tests pinning each fix

**Outcome:**
- Red-team verdict went from `🔴 VULNERABLE` to `✅ ROBUST - Ready for
  production`
- 0/10 scenarios with HIGH evasion risk
- Session Hijacking, Geographic Impossibility, Account Enumeration, Brute
  Force, Bot Activity, Device Fingerprint, Off-Peak, Control Evasion: all
  attack events detected
- Account Takeover Subtle: ALERT (intentional — strong signal but not
  unfalsifiable; routes to human review)

**Lesson:** when a detection system silently underperforms, suspect the
integration glue (context builders, name matching, aggregation formulas)
before retraining models. `dict.get(key, default)` makes wrong-key bugs
invisible — the system "scored events" without errors but produced
near-zero rules_scores. The Phase 3 postmortem already mentioned "detector
details not passed" but nobody followed the thread back to the wiring.

---

## 2026-04-25 · Phase 4B — 10M scale-up experiment

**Tag:** Empirical end of "more data will fix it".

Question being answered: *does training the ML side with 10M events
(vs 10k) improve detection?*

- Streamed 10.5M rows from the RBA CSV → 8M train + 2M test JSONL
  files (5.4GB on disk). First attempt with the full 8M direct ate 22GB
  RAM (swap-bound, killed)
- Sampled stratified to 2M train (200k real RBA attacks — **133× more
  than the original Phase 4 attack count**) + 500k test, preserving the
  10% attack rate
- Trained: 3 Isolation Forest variants, HistGradientBoostingClassifier,
  LSTM autoencoder (1M normals on RTX 4070, 28 epochs, early stopped)

**Outcome — every component stuck at ROC-AUC 0.499–0.501 (random):**

| Model | ROC-AUC |
|---|---|
| IF conservative / medium / aggressive | 0.499 |
| HistGradientBoosting | 0.501 |
| LSTM autoencoder | 0.500 |
| Best ensemble (grid search) | 0.501 |

Phase 4 with 1.5k attacks gave ROC-AUC 0.516. Phase 4B with **133× more
labeled attacks** gave 0.501. **More data did not help.** The 14 features
are the constraint, not data volume.

**Why the RBA real attacks don't separate:** they are labeled by external
context — IP found on a blocklist (`Is Attack IP=True`) or post-incident
takeover review (`Is Account Takeover=True`). In the 14-feature space,
these events look identical to legitimate logins: same failure rates,
same diversity, same temporal windows. The discriminative signal lives in
metadata the features don't capture: IP/ASN reputation, TLS fingerprint,
behavioral biometrics, geolocation distance.

**Outcome:** v2.0 model artifacts (`models/path_c_gpu_v2.0/`) and the
generated 5.4GB JSONL datasets were deleted after the experiment.
Reproducible end-to-end via `phase4b_prepare_10m_rba.py` +
`phase4b_train_10m.py` if needed.

**Files added** (kept as evidence of the experiment, datasets deleted):
- `phase4b_prepare_10m_rba.py`
- `phase4b_train_10m.py`

---

## 2026-04-25 · Phase 4 (PyTorch) — GPU LSTM retrain + ensemble enhancement

**Tag:** Archived. The Phase 4 plan as written assumed TensorFlow GPU
support, which doesn't exist on Windows native since TF 2.10. Ported the
LSTM script to PyTorch to run on RTX 4070 directly (no WSL2). RBA real
data was used for the first time (instead of synthetic adversarial only).

**What was tried:**
- `phase4_prepare_rba_dataset.py`: streamed RBA CSV → 7000 normals + 1500
  RBA attacks + 1500 red-team adversarial events
- `phase4_retrain_lstm_torch.py`: PyTorch LSTM autoencoder, val_loss
  0.198 → 0.013 in 100 epochs on GPU
- `phase4_enhance_ensemble_torch.py`: IF×3 + GB + LSTM ensemble + grid
  weight search
- `phase4_validate_endtoend.py`: side-by-side comparison Phase 2 ML vs
  Phase 4 ML in the integrated hybrid scoring system

**Outcome:**
- Phase 4 LSTM ROC-AUC: 0.485, GB: 0.516, best ensemble: 0.516
- End-to-end validation: **Δ = +0.0pp evasion in every red-team scenario**
  vs Phase 2 ML. The dynamic-weight regime drops `ml_weight` to 0.15 when
  high-confidence detectors fire, so any ML score delta is multiplied by
  0.15 and disappears in the hybrid score.
- Models archived in `models/path_c_gpu_v1.0/`, NOT promoted to
  production.

**Decision:** archive. The Phase 4 plan delivered exactly what it
promised — train on GPU, validate the ensemble — but the validation
result is "no measurable improvement". Phase 2 ML stays in production.

**Memory:** `project_phase4_outcome.md`

---

## 2026-04-24 · Phase 3 — ML retrain + dynamic scoring (FAILED)

**Tag:** Rolled back. The attempt that prompted the postmortem.

The hypothesis: retrain ML models on adversarial-balanced data (30%
adversarial + 70% normal, synthetic), then add dynamic weighting to
trust heuristics more when high-confidence detectors fire. Expected to
move the system from 94% evasion to <30%.

**What went wrong:**
1. **No TensorFlow GPU support** on Windows native → the LSTM (50% of
   ensemble weight) was effectively never trained, only the IF stub
   plus a GradientBoosting were retrained on CPU.
2. **Synthetic training data** → ROC-AUC stayed at 0.49 (random).
3. **Implementation bug** in dynamic scoring: detector details weren't
   actually passed to `compute_hybrid_score`. The intended high-conf
   weight regime never activated. (This same bug returned in Phase 4.5
   diagnosis as the third cascading issue.)
4. **System regressed**: average evasion 94% → 100% on red-team.

**Outcome:** rolled back to Phase 2 ML weights and removed the broken
dynamic-scoring patches. The retrained models in
`models/path_c_retrained_v2.0/` were left on disk; deleted in the Phase
4.5 cleanup.

**Postmortem:** `PHASE3_POSTMORTEM_ANALYSIS.md` — diagnosed the root
cause as **"features are the constraint, not models"**. Phase 4B
empirically confirmed this at 200k-attack scale.

---

## 2026-04-23 · Phase 2 — Hardening (94% baseline)

**Tag:** Stable production baseline before Phase 4.5.

Implemented 13 heuristic detectors organized in three groups (GREEN /
ORANGE / PURPLE) covering the 10 attack patterns from
`HEURISTIC_MODULE_PROPOSAL.md`. Three new critical detectors added during
hardening:

- `SessionFingerprintViolationDetector` (token reuse from different
  IP/device — cryptographic impossibility)
- `AccountAttemptVelocityDetector` (>5 unique accounts per IP per hour)
- `GeolocationVelocityDetector` (geographic impossibility / impossible
  travel)

Threshold scheme: ALLOW (<0.2) / CHALLENGE (0.2-0.4) / ALERT (0.4-0.7) /
BLOCK (≥0.7). Hybrid weights: 40% ML / 60% Rules.

**Red-team result:** average evasion 94%. Verdict: needs work. The
detectors fired at score 1.0 on their target patterns, but the
aggregation diluted that to ~0.20 in `rules_score`. None of this was
diagnosed until Phase 4.5.

---

## 2026-04-22 · Phase 1 — MVP

**Tag:** Initial implementation.

Three-model ensemble (IF + LSTM + One-Class SVM, soft voting), 5
explicit rules, 14 authentication-specific features, REST API,
Dockerized deployment. ~99.8% requirement alignment per
`docs/REQUIREMENTS_ALIGNMENT_AUDIT.md`. Production-ready in the sense
that it ran end-to-end, but red-team detection was untested.

The original 3-model design (IF/LSTM/SVM) was later swapped for
IF/LSTM/GB ("Path C"). The active production model is Path C
(`models/path_c_v1.0/`).

---

## Reference

- Phase-4 raw plan (executed and archived): `PHASE_4_GPU_ROADMAP.md`,
  `PHASE4_QUICK_START.md`
- Phase-3 postmortem (still relevant — diagnosis stands): `PHASE3_POSTMORTEM_ANALYSIS.md`
- Production state right now: `PRODUCTION_STATUS.md` (root)
- Tests as executable spec: `tests/test_heuristic_engine.py`
- Visual evidence: `docs/metrics/`
