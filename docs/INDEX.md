# 📚 Documentation Index

Authentication Anomaly Detection System — MercadoPago Cybersecurity Challenge.

**Production state:** ROBUST (red-team avg attack-event evasion 0.1%) on
Phase 2 ML + Phase 4.5 heuristic engine. See
[`../PRODUCTION_STATUS.md`](../PRODUCTION_STATUS.md) for the live status.

---

## Recommended reading order (linear, ~90 min for the full path)

If you're new to this repo, read in this order:

| # | File | Time | Why this position |
|---|---|---|---|
| 1 | [`../README.md`](../README.md) | 5 min | Repo entry point — what this is, quick start, structure |
| 2 | [`INDEX.md`](INDEX.md) (this file) | 5 min | Documentation map with role-based navigation |
| 3 | [`Requerimentos.pdf`](Requerimentos.pdf) and [`Challenge - Compliance Cybersecurity Candidate.pdf`](Challenge%20-%20Compliance%20Cybersecurity%20Candidate.pdf) | 10 min | The challenge originals — understand the problem before the solution |
| 4 | [`../PRODUCTION_STATUS.md`](../PRODUCTION_STATUS.md) | 5 min | Current state: ROBUST verdict, 0.1% evasion. Sets the stage. |
| 5 | [`ARCHITECTURE.md`](ARCHITECTURE.md) | 10 min | ASCII diagrams of components, tier system, scoring logic |
| 6 | [`PIPELINE.md`](PIPELINE.md) | 10 min | How an event flows (data / scoring / training) + walkthrough |
| 7 | [`metrics/`](metrics/) — 4 PNGs + README | 5 min | Visual evidence of the verdict and the "more data" experiment |
| 8 | [`CHANGELOG.md`](CHANGELOG.md) | 15 min | **Critical.** Phase 1 → 4.5 timeline with decisions, why each thing was done, postmortems. Without this, the system looks arbitrary. |
| 9 | [`TECHNICAL_SPECIFICATION.md`](TECHNICAL_SPECIFICATION.md) | 30-40 min | Full technical contract — only if you'll touch code or audit deeply |
| 10 | [`REQUIREMENTS_ALIGNMENT_AUDIT.md`](REQUIREMENTS_ALIGNMENT_AUDIT.md) | 10 min | 14 directives → implementation mapping. For compliance/auditor. |
| 11 | [`AUDIT_REPORT.md`](AUDIT_REPORT.md) | 5 min | Doc ↔ code consistency check. Validates credibility of the docs. |
| 12 | [`REPO_INVENTORY.md`](REPO_INVENTORY.md) and [`FILE_INDEX.md`](FILE_INDEX.md) | 10 min | Search references — what's production / legacy / cruft |
| 13 | [`QUICKSTART.md`](QUICKSTART.md) and [`../RUN_API.md`](../RUN_API.md) | 5 min | How to run the system locally. For deployment. |

### Shortcuts by intent

| Intent | Time | Order |
|---|---|---|
| Just understand what this is | 10 min | 1 → 2 → 4 |
| Technical understanding without auditing | 35 min | 1 → 2 → 3 → 5 → 6 → 7 → 8 |
| Auditor / compliance | 40 min | 1 → 3 (PDFs) → 4 → 9 → 10 → 11 |
| Going to deploy | 15 min | 1 → 4 → 13 + run `pytest tests/test_heuristic_engine.py` |
| Going to touch code | 60 min | 1 → 2 → 5 → 6 → 8 → 9 → tests + `heuristic_rules.py` |

### If you only read one thing

**[`CHANGELOG.md`](CHANGELOG.md)**. It's where the "why" lives. Without
it you might wonder: why is the ML score ~random but the system works
(answered: Phase 4B), why is there a `legacy/` folder (Phase 3 fail),
why default `phase=3` (the AUDIT bug fix). The system architecture
makes sense backwards through the changelog.

---

## Start by who you are

### 👨‍💻 New developer onboarding (~30 min)
1. [`QUICKSTART.md`](QUICKSTART.md) — local setup, dependencies, first run (5 min)
2. [`ARCHITECTURE.md`](ARCHITECTURE.md) — component diagrams, hybrid scoring logic (10 min)
3. [`PIPELINE.md`](PIPELINE.md) — data flow, scoring flow, training history (10 min)
4. [`FILE_INDEX.md`](FILE_INDEX.md) — what every file in the repo does (5 min skim)

### 🛠️ Operator / on-call (~15 min)
1. [`../PRODUCTION_STATUS.md`](../PRODUCTION_STATUS.md) — current state, what production runs
2. [`../RUN_API.md`](../RUN_API.md) — start/stop the API
3. [`metrics/`](metrics/) — visual evidence of detection performance
4. [`../tests/test_heuristic_engine.py`](../tests/test_heuristic_engine.py) — `pytest` to verify the engine still passes

### 🔌 API consumer / integrator (~10 min)
1. [`API_CONTRACT.md`](API_CONTRACT.md) — payload schema, error format, copy-paste curl examples (legitimate + session-hijack + brute-force)
2. `GET /info` on the running service — same schema, returned live
3. [`../RUN_API.md`](../RUN_API.md) — only if you need to start the service yourself

### 🔍 Auditor / compliance reviewer (~45 min)
1. [`Requerimentos.pdf`](Requerimentos.pdf) — original requirements
2. [`REQUIREMENTS_ALIGNMENT_AUDIT.md`](REQUIREMENTS_ALIGNMENT_AUDIT.md) — 14 directives → implementation mapping
3. [`TECHNICAL_SPECIFICATION.md`](TECHNICAL_SPECIFICATION.md) — full technical contract
4. [`CHANGELOG.md`](CHANGELOG.md) — what changed and why

### 🧠 Decision historian / postmortem reader (~60 min)
1. [`CHANGELOG.md`](CHANGELOG.md) — Phase 1 → 4.5 timeline
2. [`../legacy/phase_3/docs/PHASE3_POSTMORTEM_ANALYSIS.md`](../legacy/phase_3/docs/PHASE3_POSTMORTEM_ANALYSIS.md) — why Phase 3 retraining failed
3. [`ML_MODEL_OPTIMIZATION_ROADMAP.md`](../legacy/phase_2/docs/ML_MODEL_OPTIMIZATION_ROADMAP.md) — original optimization plan (predictions vs reality)
4. [`metrics/roc_auc_by_phase.png`](metrics/roc_auc_by_phase.png) — empirical confirmation of "features are the bottleneck"

---

## All documents

### Operational
| Document | Purpose | Length |
|---|---|---|
| [`../PRODUCTION_STATUS.md`](../PRODUCTION_STATUS.md) | **Live status, current verdict, recent changes** | ~250 lines |
| [`API_CONTRACT.md`](API_CONTRACT.md) | **Authoritative request/response schema + curl examples** for `/score/event`, `/score/batch` (validated against the running container) | ~290 lines |
| [`QUICKSTART.md`](QUICKSTART.md) | 5-minute local setup | ~300 lines |
| [`../RUN_API.md`](../RUN_API.md) | API startup, endpoints, smoke test | ~200 lines |
| [`../legacy/phase_2/docs/DEPLOYMENT_GUIDE.md`](../legacy/phase_2/docs/DEPLOYMENT_GUIDE.md) | Docker / production deployment | ~430 lines |

### Architecture and design
| Document | Purpose | Length |
|---|---|---|
| [`TECHNICAL_SPECIFICATION.md`](TECHNICAL_SPECIFICATION.md) | **Master technical contract** — requirements, libs, API spec, model arch, evaluation metrics | ~1820 lines |
| [`ARCHITECTURE.md`](ARCHITECTURE.md) | ASCII component diagrams, detector tiers, scoring logic | ~280 lines |
| [`PIPELINE.md`](PIPELINE.md) | Data / scoring / training flows in ASCII + walkthrough | ~250 lines |
| [`HEURISTIC_MODULE_PROPOSAL.md`](../legacy/phase_2/docs/HEURISTIC_MODULE_PROPOSAL.md) | 10 attack patterns spec, SOTA review (proposal that became `heuristic_rules.py`) | ~30K |
| [`DETECTOR_PRIORITY_MATRIX.md`](../legacy/phase_2/docs/DETECTOR_PRIORITY_MATRIX.md) | GREEN/ORANGE/PURPLE detector classification | ~10K |
| [`EVALUATION_METRICS_PROTOCOL.md`](../legacy/phase_2/docs/EVALUATION_METRICS_PROTOCOL.md) | Evaluation methodology for high class imbalance | ~700 lines |

### History and decisions
| Document | Purpose | Length |
|---|---|---|
| [`CHANGELOG.md`](CHANGELOG.md) | Phase 1 → 4.5 timeline with decisions, why, outcomes | ~250 lines |
| [`FILE_INDEX.md`](FILE_INDEX.md) | Every file in the repo, categorized + cleanup candidates | ~200 lines |
| [`../legacy/phase_3/docs/PHASE3_POSTMORTEM_ANALYSIS.md`](../legacy/phase_3/docs/PHASE3_POSTMORTEM_ANALYSIS.md) | Why Phase 3 retrain failed, root-cause analysis | ~550 lines |
| [`../legacy/phase_4/docs/PHASE_4_GPU_ROADMAP.md`](../legacy/phase_4/docs/PHASE_4_GPU_ROADMAP.md) | Phase 4 plan (executed 2026-04-25) | ~430 lines |
| [`../legacy/phase_4/docs/PHASE4_QUICK_START.md`](../legacy/phase_4/docs/PHASE4_QUICK_START.md) | Phase 4 execution guide | ~430 lines |
| [`ML_MODEL_OPTIMIZATION_ROADMAP.md`](../legacy/phase_2/docs/ML_MODEL_OPTIMIZATION_ROADMAP.md) | Original ML optimization analysis (predictions vs reality) | ~120 lines |
| [`STATE_OF_ART_AND_IMPROVEMENTS.md`](../legacy/phase_2/docs/STATE_OF_ART_AND_IMPROVEMENTS.md) | Why hybrid (vs pure ML or pure rules), gaming-rules debate | ~600 lines |

### Compliance
| Document | Purpose |
|---|---|
| [`Requerimentos.pdf`](Requerimentos.pdf) | Original challenge requirements |
| [`Challenge - Compliance Cybersecurity Candidate.pdf`](Challenge%20-%20Compliance%20Cybersecurity%20Candidate.pdf) | Original challenge brief (filename has spaces — open via the file picker if the link doesn't resolve in your viewer) |
| [`REQUIREMENTS_ALIGNMENT_AUDIT.md`](REQUIREMENTS_ALIGNMENT_AUDIT.md) | 14 directives → implementation mapping |

### Visual evidence
| | |
|---|---|
| [`metrics/`](metrics/) | 4 PNGs + `generate_metrics.py` (reproducible) |
| [`metrics/evasion_by_scenario.png`](metrics/evasion_by_scenario.png) | Pre/post Phase 4.5 fixes per scenario |
| [`metrics/roc_auc_by_phase.png`](metrics/roc_auc_by_phase.png) | ML detection ceiling confirmed across Phase 2/4/4B |
| [`metrics/evasion_timeline.png`](metrics/evasion_timeline.png) | 100% → 0.1% over the project lifetime |
| [`metrics/detector_firing_heatmap.png`](metrics/detector_firing_heatmap.png) | Detector × scenario activation matrix |

### Other
| | |
|---|---|
| [`IMPLEMENTATION_SUMMARY.md`](../legacy/phase_2/docs/IMPLEMENTATION_SUMMARY.md) | Phase 2 implementation summary |

---

## What changed in 2026-04-25 (Phase 4.5 + docs pass)

| Doc | Status | What |
|---|---|---|
| `ARCHITECTURE.md` | NEW (moved from root, rewritten) | ASCII diagrams, dynamic weights, tier-based aggregation |
| `PIPELINE.md` | NEW | Data / scoring / training flows |
| `CHANGELOG.md` | NEW | Phase 1 → 4.5 timeline |
| `FILE_INDEX.md` | NEW | 122 files cataloged |
| `metrics/` | NEW | 4 PNGs + generator script |
| `TECHNICAL_SPECIFICATION.md` | UPDATED | Phase 4.5 section, paths corrected, summary table |
| `INDEX.md` | UPDATED | This file |
| `../PRODUCTION_STATUS.md` | UPDATED | Phase 4.5 section, model artifact decisions |

For the underlying code/test changes, see `CHANGELOG.md`.

---

## Repo structure (top level)

```
MP/
├── api.py, hybrid_scoring.py, heuristic_rules.py, preprocessing.py,
│   anomaly_detection_ensemble.py, red_team_adversarial.py    ← Source
├── Dockerfile, docker-compose.yml, requirements.txt, config.yaml
├── README.md, PRODUCTION_STATUS.md, RUN_API.md               ← Entry docs
├── docs/                       ← This documentation
│   ├── INDEX.md                ← You are here
│   ├── ARCHITECTURE.md         ← Component diagrams (ASCII)
│   ├── PIPELINE.md             ← Data/scoring/training flows
│   ├── CHANGELOG.md            ← Decisions timeline
│   ├── REPO_INVENTORY.md       ← Production vs legacy classification
│   ├── FILE_INDEX.md           ← Per-directory file inventory
│   ├── AUDIT_REPORT.md         ← Doc ↔ code consistency check
│   ├── TECHNICAL_SPECIFICATION.md
│   ├── metrics/                ← Visual evidence
│   └── ... (research, PDFs, etc.)
├── tests/                      ← Active production tests
├── models/
│   ├── path_c_v1.0/            ← Production
│   └── path_c_gpu_v1.0/        ← Phase 4 archived reference
├── data/                       ← RBA dataset
└── legacy/                     ← Historical artifacts by phase
    ├── phase_1/                ← MVP era
    ├── phase_2/                ← Hardening era (most legacy code lives here)
    ├── phase_3/                ← Failed retraining + postmortem
    ├── phase_4/                ← PyTorch GPU experiment
    ├── phase_4b/               ← 10M scale-up experiment
    └── cruft/                  ← Logs and backups (delete candidates)
```

See [`FILE_INDEX.md`](FILE_INDEX.md) for per-directory listings or
[`REPO_INVENTORY.md`](REPO_INVENTORY.md) for the maturity-based
classification.
