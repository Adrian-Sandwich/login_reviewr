# File Index

Per-directory inventory of every file in `MP/`. The repo is organized
into a clean PRODUCTION root and a `legacy/` tree by phase. For the
maturity-based classification (PRODUCTION vs LEGACY by phase), see
[`REPO_INVENTORY.md`](REPO_INVENTORY.md).

After the 2026-04-25 reorganization, the legacy artifacts that used to
clutter the root are now under `legacy/{phase_1,phase_2,phase_3,phase_4,phase_4b,cruft}/`.

---

## Root (`./`)

Production runtime — only what is needed for the API to boot and serve.

| File | Purpose |
|---|---|
| `api.py` | Flask REST API. 8 endpoints (`/health`, `/info`, `/score/event`, `/score/batch`, `/config`, `/set-threshold`, `/save-model`, `/load-model`). Boots `HybridScoringSystem(phase=3)`. |
| `hybrid_scoring.py` | `HybridScoringSystem` orchestrator. Wires ML ensemble + rules engine into one per-event decision. Default model_path → `./models/path_c_v1.0`. |
| `heuristic_rules.py` | 13 detector classes + `HybridRiskEngine`. The Phase 4.5 fixes live here — context builder, tier-based aggregation, dynamic weights, ATO subtle mode. |
| `preprocessing.py` | `AuthenticationFeatureEngineer` — 14 features, RobustScaler, input validation. |
| `anomaly_detection_ensemble.py` | Path C ensemble wrapper (IF + LSTM + GB) with `predict_proba`, `save`, `load`. |
| `red_team_adversarial.py` | Validation harness — 10 scenarios, `attack_indices` per scenario, `decision == ALLOW` evasion metric. |
| `Dockerfile` | python:3.11-slim + curl healthcheck |
| `docker-compose.yml` | Production compose (port 5000, read-only model volume) |
| `requirements.txt` | Pinned production deps |
| `config.yaml` | Detector weights, thresholds, feature toggles |
| `.gitignore` | Standard ignores |
| `README.md` | Repo entry point — quick start, structure, verification |
| `PRODUCTION_STATUS.md` | Live operational state (Phase 4.5 verdict ROBUST) |
| `RUN_API.md` | API run / smoke-test guide |

---

## `data/`

| File | Purpose |
|---|---|
| `data/events.jsonl` | RBA-stratified normals (used by Phase 4 prep) |
| `data/training_adversarial_balanced.jsonl` | 10k adversarial-balanced dataset (Phase 4 era) |
| `data/rba-dataset.zip` | Source archive |
| `data/rba-dataset/rba-dataset.csv` | 33M Norwegian SSO logins — source of truth |
| `data/rba-dataset/README.md`, `LICENSE`, `RESULTS.md` | Upstream documentation |
| `data/rba-dataset/images/*.png` (7 files) | Charts from the upstream paper |

---

## `docs/`

### Production documentation

| File | Purpose |
|---|---|
| `INDEX.md` | Documentation entry point with role-based navigation |
| `ARCHITECTURE.md` | Component diagrams (ASCII) — Phase 4.5 dynamic weights & tier system |
| `PIPELINE.md` | Data / scoring / training flows + walkthrough of an event |
| `CHANGELOG.md` | Phase 1 → 4.5 timeline of decisions and outcomes |
| `TECHNICAL_SPECIFICATION.md` | Master technical contract (v2.0) |
| `REPO_INVENTORY.md` | Production vs legacy classification |
| `FILE_INDEX.md` | This file |
| `AUDIT_REPORT.md` | Doc ↔ code consistency audit (2026-04-25) |
| `REQUIREMENTS_ALIGNMENT_AUDIT.md` | 14 directives → implementation mapping |
| `DETECTOR_PRIORITY_MATRIX.md` | GREEN/ORANGE/PURPLE detector classification |
| `EVALUATION_METRICS_PROTOCOL.md` | Evaluation methodology |
| `HEURISTIC_MODULE_PROPOSAL.md` | 10 attack patterns spec — current source |
| `QUICKSTART.md` | 5-minute local setup |
| `README.md` | Documentation overview (legacy partial overlap with INDEX) |
| `IMPLEMENTATION_SUMMARY.md` | Phase 2 implementation summary |
| `STATE_OF_ART_AND_IMPROVEMENTS.md` | Why hybrid (vs pure ML or pure rules) |
| `ML_MODEL_OPTIMIZATION_ROADMAP.md` | Original ML optimization analysis |

### Originals (PDFs)

| File | Purpose |
|---|---|
| `Challenge - Compliance Cybersecurity Candidate.pdf` | Original challenge brief |
| `Requerimentos.pdf` | Original requirements |
| `heuristic_propose/Reglas de ataque (1).pdf` | Attack-rule reference |
| `heuristic_propose/deep-research-report.md` | Heuristic research notes |

### `docs/metrics/` — visual evidence

| File | Purpose |
|---|---|
| `metrics/README.md` | What each PNG shows + how to regenerate |
| `metrics/generate_metrics.py` | Reproducible matplotlib script |
| `metrics/evasion_by_scenario.png` | Pre/post Phase 4.5 fixes |
| `metrics/roc_auc_by_phase.png` | ML detection ceiling at 10M scale |
| `metrics/evasion_timeline.png` | 100% → 0.1% over project lifetime |
| `metrics/detector_firing_heatmap.png` | Detector × scenario activation |

---

## `models/`

| Directory | Status | Files |
|---|---|---|
| `models/path_c_v1.0/` | PRODUCTION (loaded by `hybrid_scoring.py`) | `config.json`, `ensemble_weights.json`, `gb_model.pkl`, `if_model.pkl`, `lstm_model.pkl`, `metrics.json` |
| `models/path_c_gpu_v1.0/` | Phase 4 archived reference | `lstm_autoencoder.pt`, `feature_scaler.joblib`, `gradient_boosting.joblib`, `if_{conservative,medium,aggressive}.joblib`, `ensemble_weights.json`, `lstm_config.json` |

---

## `tests/`

| File | Purpose |
|---|---|
| `tests/test_heuristic_engine.py` | **Phase 4.5 regression** — 12 tests pinning the 5 cascading bugs |
| `tests/test_preprocessing.py` | InputValidator + AuthenticationFeatureEngineer unit tests (6 tests have pre-existing failures unrelated to Phase 4.5 — see AUDIT_REPORT) |
| `tests/fixtures.py` | Shared mock data generators |

---

## `legacy/`

Historical artifacts kept for reproducibility, postmortem reading, and
context. None of these are in the runtime path.

### `legacy/phase_1/` — MVP era

| File | Purpose |
|---|---|
| `phase_1/docs/PHASE_1_IMPLEMENTATION_PLAN.md` | Initial implementation plan |
| `phase_1/docs/ETAPA_1_COMPLETE.md` | Etapa 1 completion record |
| `phase_1/docs/PROGRESS.md` | Phase 1 progress notes |

### `legacy/phase_2/` — Hardening era (largest legacy block)

| File | Purpose |
|---|---|
| `phase_2/code/hybrid_rules.py` | 5-rule predecessor of `heuristic_rules.py` |
| `phase_2/code/detection_context.py` | Standalone context library, predecessor of `build_detection_context()` |
| `phase_2/code/models.py` | Ensemble class definitions used by `train.py` |
| `phase_2/code/data_converter.py` | One-shot RBA-CSV-to-schema helper |
| `phase_2/code/example_usage.py` | Phase 2 demo |
| `phase_2/code/test_api_client.py` | Phase 2 smoke client |
| `phase_2/code/train.py` | Phase 2 training pipeline |
| `phase_2/code/run_full_pipeline.sh` | Phase 2 shell wrapper |
| `phase_2/docs/ETAPA_2_COMPLETE.md` | Etapa 2 completion |
| `phase_2/docs/ETAPA_3_COMPLETE.md` | Etapa 3 = Path C upgrade |
| `phase_2/docs/OPTION_A_COMPLETE.md` | Path A completion |
| `phase_2/docs/RBA_PIPELINE_STATUS.md` | Pipeline status snapshot |
| `phase_2/docs/RED_TEAM_REPORT.md` | Initial red-team findings (94% baseline) |
| `phase_2/docs/AUDIT_CLEANUP_PLAN.md` | Phase 2 audit cleanup plan |
| `phase_2/docs/OPTIMIZATION_ANALYSIS.md` | Performance optimization notes |
| `phase_2/docs/PHASE_COMPLETION_REPORT.md` | Phase 2 completion summary |
| `phase_2/docs/DEPLOYMENT_GUIDE.md` | Stale — references deleted `models/ensemble/v1.0.0/` |
| `phase_2/docs/MEMORY.md` | One-line stub |
| `phase_2/examples/api_test_examples.py` | API client examples |
| `phase_2/tests/test_etapa3_e2e.py` | End-to-end tests (Path C era, imports legacy modules) |
| `phase_2/tests/test_integration_etapa2.py` | Phase 2 integration tests |

### `legacy/phase_3/` — Failed retraining attempt

| File | Purpose |
|---|---|
| `phase_3/code/phase3_generate_adversarial_dataset.py` | Generated 10k synthetic adversarial dataset |
| `phase_3/code/phase3_implement_dynamic_scoring.py` | First (broken) attempt at dynamic scoring |
| `phase_3/code/phase3_retrain_models.py` | Retrained IF + LSTM + GB on synthetic data (failed) |
| `phase_3/docs/PHASE3_DYNAMIC_SCORING_DESIGN.md` | Design doc for the failed Phase 3 |
| `phase_3/docs/PHASE3_POSTMORTEM_ANALYSIS.md` | **Still load-bearing** — diagnoses "features are the bottleneck" |
| `phase_3/PHASE_3_DOCUMENTATION/00_INDEX.md` | Phase 3 doc index |
| `phase_3/PHASE_3_DOCUMENTATION/01_ARCHITECTURE_DESIGN.md` | Proposed architecture |
| `phase_3/PHASE_3_DOCUMENTATION/02_IMPLEMENTATION_CHECKLIST.md` | Implementation checklist |
| `phase_3/PHASE_3_DOCUMENTATION/03_EXPECTED_METRICS.md` | Predictions (proven wrong) |
| `phase_3/PHASE_3_DOCUMENTATION/04_RISK_ANALYSIS.md` | Pre-implementation risks |
| `phase_3/PHASE_3_DOCUMENTATION/05_ROLLBACK_PLAN.md` | Rollback plan that was executed |

### `legacy/phase_4/` — PyTorch GPU experiment (archived)

| File | Purpose |
|---|---|
| `phase_4/code/phase4_prepare_rba_dataset.py` | Streamed RBA CSV → 10k mixed dataset |
| `phase_4/code/phase4_retrain_lstm_gpu.py` | Original TF/Keras (does NOT run on Windows native) |
| `phase_4/code/phase4_retrain_lstm_torch.py` | PyTorch port — what actually ran |
| `phase_4/code/phase4_enhance_ensemble.py` | Original TF (does NOT run on Windows) |
| `phase_4/code/phase4_enhance_ensemble_torch.py` | PyTorch port: IF×3 + GB + LSTM |
| `phase_4/code/phase4_validate_endtoend.py` | Phase 2 vs Phase 4 ML side-by-side comparison |
| `phase_4/docs/PHASE_4_GPU_ROADMAP.md` | Phase 4 plan (executed 2026-04-25) |
| `phase_4/docs/PHASE4_QUICK_START.md` | Phase 4 execution guide |

> Scripts here have `sys.path.insert(0, str(Path(__file__).resolve().parents[3]))`
> so they can still import production modules from the repo root if
> someone runs them for reproduction.

### `legacy/phase_4b/` — 10M scale-up experiment

| File | Purpose |
|---|---|
| `phase_4b/code/phase4b_prepare_10m_rba.py` | Streaming sampler for 10M RBA events |
| `phase_4b/code/phase4b_train_10m.py` | Train ensemble on 2M sample with 200k real attacks |

(Models and 5.4 GB JSONL artifacts were deleted after the experiment.)

### `legacy/cruft/` — cleanup candidates

| File | Why cruft |
|---|---|
| `cruft/preprocessing.py.backup` | Stale Apr 24 backup |
| `cruft/api.log` | Mixed dev logs |
| `cruft/training.log` | Phase 1 training log |
| `cruft/training_small.log` | Phase 1 small-data training log |
| `cruft/conversion.log` | One-shot data conversion log |
| `cruft/push.log` | git push log |
| `cruft/red_team_validation_hardened.log` | One-shot red-team output dump |

To delete the cruft directory wholesale:

```bash
rm -rf legacy/cruft/
```

---

## Counts

| Category | Files |
|---|---|
| PRODUCTION root code | 6 |
| PRODUCTION root config + entry docs | 9 |
| PRODUCTION docs | 17 (in `docs/`) + 2 PDFs + 2 research |
| PRODUCTION metrics | 6 (in `docs/metrics/`) |
| PRODUCTION models | 14 (across `path_c_v1.0/` + `path_c_gpu_v1.0/`) |
| PRODUCTION data | 12 (RBA dataset + generated JSONL) |
| PRODUCTION tests | 3 (in `tests/`) |
| LEGACY phase_1 | 3 |
| LEGACY phase_2 | 22 |
| LEGACY phase_3 | 11 |
| LEGACY phase_4 | 8 |
| LEGACY phase_4b | 2 |
| CRUFT (legacy/cruft/) | 7 |
| **Total real files** | **122** |

(macOS `._*` and `.DS_Store` metadata files were deleted in the
2026-04-25 cleanup pass.)
