# Repository Inventory — Production vs Legacy

**Date:** 2026-04-25
**Purpose:** Classify every file in `MP/` into PRODUCTION (used at
runtime or part of the active maintenance surface) or LEGACY (historical
context, kept for reproducibility / postmortem reading) or CRUFT
(safe-to-delete artifacts).

**Status of Phase 4.5:** Phase 4.5 *is* current production. Files that
were created or modified during the Phase 4.5 work are filed under
`PRODUCTION` (not under a legacy phase). Phase 4.5 derivative work
(like `phase4b_*` experiments) lives in `LEGACY/Phase_4B`.

**Update 2026-04-25 (afternoon):** the physical layout of the repo now
matches this classification — legacy artifacts were moved into
`legacy/{phase_1,phase_2,phase_3,phase_4,phase_4b,cruft}/{code,docs}/`
subtrees so the root only contains production runtime files. The
classifications below describe **purpose**, not physical location;
specific paths are listed in [`FILE_INDEX.md`](FILE_INDEX.md).

**Nothing has been deleted as part of this inventory.** The CRUFT
section lists candidates for removal but the decision is yours; the
`legacy/cruft/` directory is set aside specifically so a single `rm
-rf legacy/cruft/` cleans them all in one shot.

Total: **122 files** in 17 directories.

---

## PRODUCTION

Files that ship in the running system, are part of the active test
suite, or are documentation reflecting the current state.

### Code (12 files)

| File | Purpose |
|---|---|
| `api.py` | Flask REST API. 8 endpoints. Boots `HybridScoringSystem(phase=3)`. |
| `hybrid_scoring.py` | Orchestrator. ML ensemble + heuristic engine wired together. |
| `heuristic_rules.py` | 13 detectors + `HybridRiskEngine`. The Phase 4.5 fixes live here (context builder, tier-based aggregation, dynamic weights, ATO subtle mode). |
| `preprocessing.py` | `AuthenticationFeatureEngineer` — 14 features, RobustScaler, input validation. |
| `anomaly_detection_ensemble.py` | Path C ensemble (IF + LSTM + GB) wrapper with `predict_proba`, `save`, `load`. |
| `red_team_adversarial.py` | Validation harness — 10 scenarios, `attack_indices` per scenario, `decision == ALLOW` evasion metric. |
| `tests/test_heuristic_engine.py` | 12 regression tests pinning the 5 Phase 4.5 cascading bugs. |
| `tests/test_preprocessing.py` | InputValidator + AuthenticationFeatureEngineer unit tests. |
| `tests/fixtures.py` | Shared mock data generators. |

### Models (6 files)

| File | Purpose |
|---|---|
| `models/path_c_v1.0/config.json` | Production ensemble config |
| `models/path_c_v1.0/ensemble_weights.json` | IF / LSTM / GB weights |
| `models/path_c_v1.0/gb_model.pkl` | Gradient Boosting (Path C) |
| `models/path_c_v1.0/if_model.pkl` | Isolation Forest |
| `models/path_c_v1.0/lstm_model.pkl` | LSTM autoencoder (stub returning ~random — confirmed harmless under Phase 4.5 dynamic weights) |
| `models/path_c_v1.0/metrics.json` | Train-time metrics summary |

### Config / Deploy (5 files)

| File | Purpose |
|---|---|
| `Dockerfile` | python:3.11-slim + curl healthcheck |
| `docker-compose.yml` | Production compose (port 5000, read-only model volume) |
| `requirements.txt` | Pinned production deps |
| `config.yaml` | Detector weights, thresholds, feature toggles |
| `.gitignore` | Includes `models/path_c_retrained_v2.0/` (Phase 3 output dir, deleted in cleanup) |

### Data (12 files)

| File | Purpose |
|---|---|
| `data/rba-dataset.zip` | Source archive (preserved) |
| `data/rba-dataset/rba-dataset.csv` | 33M Norwegian SSO logins — source of truth for all data work |
| `data/rba-dataset/README.md` | Upstream documentation |
| `data/rba-dataset/LICENSE` | Dataset license |
| `data/rba-dataset/RESULTS.md` | Upstream results from RBA paper |
| `data/rba-dataset/images/login-overview.png` | Upstream chart |
| `data/rba-dataset/images/rq1-general.png` | Upstream chart |
| `data/rba-dataset/images/rq1-login-frequency.png` | Upstream chart |
| `data/rba-dataset/images/rq2-attack-data.png` | Upstream chart |
| `data/rba-dataset/images/rq6-rtt-0_999.png` | Upstream chart |
| `data/rba-dataset/images/rtts-continents.png` | Upstream chart |
| `data/rba-dataset/images/rtts-global.png` | Upstream chart |

### Docs — current (29 files)

#### Root-level operational docs (2)

| File | Purpose |
|---|---|
| `PRODUCTION_STATUS.md` | Live operational state, last update 2026-04-25 (Phase 4.5 verdict ROBUST) |
| `RUN_API.md` | API run / smoke-test guide |

#### `docs/` — main bundle (16)

| File | Purpose |
|---|---|
| `docs/INDEX.md` | Documentation entry point with audience-based navigation |
| `docs/ARCHITECTURE.md` | Component diagrams (ASCII) — Phase 4.5 dynamic weights & tier system |
| `docs/PIPELINE.md` | Data / scoring / training flows + walkthrough of an event |
| `docs/CHANGELOG.md` | Phase 1 → 4.5 timeline of decisions and outcomes |
| `docs/FILE_INDEX.md` | Per-file inventory by directory (legacy view, kept for cross-reference) |
| `docs/REPO_INVENTORY.md` | This file (classification by maturity / phase) |
| `docs/AUDIT_REPORT.md` | Doc ↔ code consistency audit (2026-04-25) |
| `docs/TECHNICAL_SPECIFICATION.md` | Master technical contract (v2.0, post Phase 4.5 rewrite) |
| `docs/REQUIREMENTS_ALIGNMENT_AUDIT.md` | 14 directives → implementation mapping |
| `docs/DETECTOR_PRIORITY_MATRIX.md` | GREEN/ORANGE/PURPLE detector classification |
| `docs/EVALUATION_METRICS_PROTOCOL.md` | Evaluation methodology for high class imbalance |
| `docs/HEURISTIC_MODULE_PROPOSAL.md` | 10 attack patterns spec — current heuristic source of truth |
| `docs/QUICKSTART.md` | 5-minute local setup |
| `docs/README.md` | Documentation overview (legacy partial overlap with INDEX) |
| `docs/IMPLEMENTATION_SUMMARY.md` | Phase 2 implementation summary (still useful as overview) |
| `docs/STATE_OF_ART_AND_IMPROVEMENTS.md` | Why hybrid (vs pure ML or pure rules) |
| `docs/ML_MODEL_OPTIMIZATION_ROADMAP.md` | Original ML optimization analysis (predictions vs Phase 4B reality) |

#### `docs/` — originals & research (4)

| File | Purpose |
|---|---|
| `docs/Challenge - Compliance Cybersecurity Candidate.pdf` | Original challenge brief |
| `docs/Requerimentos.pdf` | Original requirements |
| `docs/heuristic_propose/Reglas de ataque (1).pdf` | Attack-rule reference |
| `docs/heuristic_propose/deep-research-report.md` | Heuristic research notes |

#### `docs/metrics/` — visual evidence (6)

| File | Purpose |
|---|---|
| `docs/metrics/README.md` | What each PNG shows + how to regenerate |
| `docs/metrics/generate_metrics.py` | Reproducible matplotlib script |
| `docs/metrics/evasion_by_scenario.png` | Pre/post Phase 4.5 fixes |
| `docs/metrics/roc_auc_by_phase.png` | ML detection ceiling — confirmed at 10M scale |
| `docs/metrics/evasion_timeline.png` | 100% → 0.1% over project lifetime |
| `docs/metrics/detector_firing_heatmap.png` | Detector × scenario activation matrix |

**Production total: 64 files**

---

## LEGACY

Files that reflect a past state of the project. They're kept because
they document decisions, are referenced from current docs, or could be
useful for reproducing historical experiments. They are **not** in the
runtime path.

### Phase 1 — MVP (3 files)

The initial implementation: 5 explicit rules, 14 features, three-model
ensemble, REST API. ~99.8% requirement alignment as documented in
`docs/REQUIREMENTS_ALIGNMENT_AUDIT.md`.

| File | Purpose |
|---|---|
| `PHASE_1_IMPLEMENTATION_PLAN.md` | Initial implementation plan |
| `ETAPA_1_COMPLETE.md` | Etapa 1 completion record |
| `PROGRESS.md` | Phase 1 progress notes |

### Phase 2 — Hardening (22 files)

13 detectors implemented, three Tier-1 critical detectors added during
hardening (SessionFingerprintViolation, AccountAttemptVelocity,
GeolocationVelocity). Path C upgrade (IF + LSTM + GB instead of
IF + LSTM + SVM). The detectors fired correctly individually but
aggregation had the bugs that Phase 4.5 later fixed — so red-team
average evasion was 94%.

| File | Purpose |
|---|---|
| `ETAPA_2_COMPLETE.md` | Etapa 2 completion |
| `ETAPA_3_COMPLETE.md` | Etapa 3 = Path C upgrade |
| `OPTION_A_COMPLETE.md` | Path A completion record |
| `RBA_PIPELINE_STATUS.md` | Pipeline status snapshot |
| `RED_TEAM_REPORT.md` | Initial red-team findings (showed 94% baseline) |
| `AUDIT_CLEANUP_PLAN.md` | Cleanup plan from Phase 2 audit |
| `OPTIMIZATION_ANALYSIS.md` | Performance optimization notes |
| `PHASE_COMPLETION_REPORT.md` | Phase 2 completion summary |
| `DEPLOYMENT_GUIDE.md` | Deployment guide — **stale**, references `models/ensemble/v1.0.0/` (deleted in cleanup pass) |
| `README.md` (root) | Project intro stub: "login_reviewr — Revisor de ataques en login" |
| `MEMORY.md` (root) | Single-line index for future memory; never populated |
| `hybrid_rules.py` | 5-rule framework (predecessor of `heuristic_rules.py`); imported only by `example_usage.py` |
| `detection_context.py` | Standalone context library (predecessor of `build_detection_context()` in `heuristic_rules.py`); imported only by Phase 2 tests |
| `data_converter.py` | One-shot RBA-CSV-to-schema helper, used during initial onboarding |
| `models.py` | Ensemble class definitions used by `train.py` and `example_usage.py` |
| `example_usage.py` | Phase 2 demo (training + inference end-to-end) |
| `test_api_client.py` | Phase 2 smoke client for the API |
| `train.py` | Phase 2 training pipeline (default output `./models/ensemble/v1.0.0/`, no longer present) |
| `run_full_pipeline.sh` | Phase 2 shell wrapper |
| `examples/api_test_examples.py` | Phase 2 API client examples |
| `tests/test_integration_etapa2.py` | Phase 2 integration tests (uses `hybrid_rules.py` + `detection_context.py`) |
| `tests/test_etapa3_e2e.py` | Phase 2 end-to-end tests (Path C era) |

### Phase 3 — ML retrain attempt (failed) (11 files)

Attempted to retrain ML on synthetic adversarial data and add dynamic
scoring. Failed: regressed from 94% to 100% evasion. Rolled back. The
postmortem analysis is still load-bearing for current docs because it
correctly diagnosed "features are the constraint, not models".

| File | Purpose |
|---|---|
| `PHASE3_DYNAMIC_SCORING_DESIGN.md` | Design doc for the failed Phase 3 |
| `PHASE3_POSTMORTEM_ANALYSIS.md` | **Still highly relevant** — diagnoses the bottleneck. Linked from current `CHANGELOG`, `INDEX`, `ARCHITECTURE`. Do not delete. |
| `PHASE_3_DOCUMENTATION/00_INDEX.md` | Phase 3 doc index |
| `PHASE_3_DOCUMENTATION/01_ARCHITECTURE_DESIGN.md` | Proposed Phase 3 architecture |
| `PHASE_3_DOCUMENTATION/02_IMPLEMENTATION_CHECKLIST.md` | Implementation checklist |
| `PHASE_3_DOCUMENTATION/03_EXPECTED_METRICS.md` | Predictions (proven wrong by reality) |
| `PHASE_3_DOCUMENTATION/04_RISK_ANALYSIS.md` | Pre-implementation risk analysis |
| `PHASE_3_DOCUMENTATION/05_ROLLBACK_PLAN.md` | The plan that was actually executed |
| `phase3_generate_adversarial_dataset.py` | Generated 10k synthetic adversarial dataset |
| `phase3_implement_dynamic_scoring.py` | First (broken) attempt at dynamic scoring |
| `phase3_retrain_models.py` | Retrained IF + LSTM + GB on synthetic data (ROC-AUC 0.49) |

Datasets generated by Phase 3 / Phase 4 prep, kept on disk:

| File | Purpose |
|---|---|
| `data/events.jsonl` | RBA-stratified normals (used by Phase 4 prep) |
| `data/training_adversarial_balanced.jsonl` | 10k adversarial-balanced dataset |

### Phase 4 — PyTorch GPU experiment (archived) (15 files)

Original Phase 4 plan called for TensorFlow GPU. TF doesn't support GPU
on Windows native since 2.10, so the LSTM script was ported to PyTorch.
Trained on RTX 4070, ROC-AUC 0.516. End-to-end validation
(`phase4_validate_endtoend.py`) showed Δ = +0.0pp evasion vs Phase 2 ML
in every red-team scenario. **Models archived, not promoted.**

| File | Purpose |
|---|---|
| `PHASE_4_GPU_ROADMAP.md` | Phase 4 plan (header now points to outcome) |
| `PHASE4_QUICK_START.md` | Phase 4 quick start (header now points to outcome) |
| `phase4_prepare_rba_dataset.py` | RBA CSV → 10k mixed dataset |
| `phase4_retrain_lstm_gpu.py` | Original TF/Keras LSTM retrain — **does not run** on Windows native |
| `phase4_retrain_lstm_torch.py` | PyTorch port of the LSTM retrain (this is what actually ran) |
| `phase4_enhance_ensemble.py` | Original TF ensemble enhancement — **does not run** on Windows native |
| `phase4_enhance_ensemble_torch.py` | PyTorch port: IF×3 + GB + LSTM + grid weight search |
| `phase4_validate_endtoend.py` | Side-by-side comparison Phase 2 ML vs Phase 4 ML |
| `models/path_c_gpu_v1.0/lstm_autoencoder.pt` | PyTorch LSTM state dict |
| `models/path_c_gpu_v1.0/feature_scaler.joblib` | RobustScaler from this experiment |
| `models/path_c_gpu_v1.0/gradient_boosting.joblib` | GB trained on the 10k mixed dataset |
| `models/path_c_gpu_v1.0/if_conservative.joblib` | IF variant 1 |
| `models/path_c_gpu_v1.0/if_medium.joblib` | IF variant 2 |
| `models/path_c_gpu_v1.0/if_aggressive.joblib` | IF variant 3 |
| `models/path_c_gpu_v1.0/ensemble_weights.json` | Grid-search-optimized weights |
| `models/path_c_gpu_v1.0/lstm_config.json` | LSTM threshold + metrics |

### Phase 4B — 10M scale-up experiment (2 files)

Streamed 10M events from RBA CSV; trained on a 2M sample with 200,000
real attacks (133× the Phase 4 attack count). Every model returned
ROC-AUC ~0.5. Empirically settled the "more data will help" hypothesis.
Models and 5.4 GB of generated JSONL files were deleted after the
experiment; the scripts are kept as reproducible evidence.

| File | Purpose |
|---|---|
| `phase4b_prepare_10m_rba.py` | Streaming sampler that produces 10M events from RBA CSV |
| `phase4b_train_10m.py` | Trains IF×3 + HistGB + LSTM on the 2M sample |

**Legacy total: 51 files**

---

## CRUFT — cleanup candidates (7 files)

Decision is yours. None of these are referenced by current code or
docs except in `api.log:59` which records a failure mode that's now
irrelevant.

| File | Size | Why cruft |
|---|---|---|
| `preprocessing.py.backup` | ~32KB | Stale Apr 24 backup, no longer needed |
| `api.log` | ~5KB | Mixed dev logs; contains a failure message for the deleted `models/ensemble/v1.0.0/` |
| `training.log` | ~2KB | Phase 1 training log |
| `training_small.log` | ~1KB | Phase 1 small-data training log |
| `conversion.log` | ~3KB | One-shot data conversion log |
| `push.log` | <1KB | git push log |
| `red_team_validation_hardened.log` | ~12KB | One-shot red-team output dump (now superseded by current red-team output written each run) |

To delete:

```bash
rm preprocessing.py.backup
rm api.log conversion.log push.log training.log training_small.log
rm red_team_validation_hardened.log
```

Plus 68 macOS `._*` / `.DS_Store` AppleDouble metadata files (~280 KB)
not listed individually here. Delete with:

```bash
find . -type f \( -name '._*' -o -name '.DS_Store' \) -delete
```

---

## Summary

| Category | Files | Notes |
|---|---|---|
| PRODUCTION | 64 | Code (12), Models (6), Config (5), Data (12), Docs (29) |
| LEGACY · Phase 1 | 3 | MVP era |
| LEGACY · Phase 2 | 22 | Hardening era — most legacy code lives here |
| LEGACY · Phase 3 | 11 | Failed retrain (postmortem still load-bearing) |
| LEGACY · Phase 4 | 15 | PyTorch GPU experiment (models archived) |
| LEGACY · Phase 4B | 2 | 10M scale-up scripts (artifacts deleted) |
| CRUFT | 7 + 68 | Logs, backups, macOS metadata |
| **Total** | **122** real files (+ 68 macOS metadata not counted) | |

Phase 4.5 is **not** a separate category — it is the current
production state. Phase 4.5 work product (heuristic-engine fixes,
regression tests, the Phase 4.5 docs) lives in the PRODUCTION sections
above.

For a flat per-directory index of the same files, see
[`FILE_INDEX.md`](FILE_INDEX.md). For the timeline of decisions that
produced this layout, see [`CHANGELOG.md`](CHANGELOG.md).
