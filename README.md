# Hybrid Authentication Anomaly Detection

Production-ready authentication risk-scoring service for the
**MercadoPago Cybersecurity Challenge — Module 3**. Combines a 13-detector
heuristic engine with a 3-model ML ensemble (Isolation Forest + LSTM +
Gradient Boosting) under a single Flask API.

**Status:** ROBUST · red-team average attack-event evasion **0.1%** ·
verdict from `red_team_adversarial.py`. Production model:
`./models/path_c_v1.0/`.

---

## Quick start

```bash
# Install runtime deps
pip install -r requirements.txt

# Run the API
python api.py
# → Flask listening on http://0.0.0.0:5000

# Smoke-test
curl http://localhost:5000/health

# Or with Docker
docker-compose up -d
```

For full setup details see [`docs/QUICKSTART.md`](docs/QUICKSTART.md)
and [`RUN_API.md`](RUN_API.md).

### Try the API

The full request/response contract — including required fields, validation
rules, and copy-paste curl examples that produce `ALLOW` and `BLOCK`
decisions — is in [`docs/API_CONTRACT.md`](docs/API_CONTRACT.md).

`GET /info` is also self-documenting and returns the live request schema:

```bash
curl http://localhost:5000/info | jq
```

---

## Repository structure

```
MP/
├── api.py                       Flask REST API (8 endpoints)
├── hybrid_scoring.py            Orchestrator — wires ML + rules
├── heuristic_rules.py           13 detectors + tier-based aggregation
├── preprocessing.py             14 features + RobustScaler
├── anomaly_detection_ensemble.py   ML ensemble (Path C: IF + LSTM + GB)
├── red_team_adversarial.py      Validation harness, 10 attack scenarios
│
├── Dockerfile, docker-compose.yml, requirements.txt, config.yaml
├── README.md, PRODUCTION_STATUS.md, RUN_API.md
│
├── docs/                        All documentation — start at INDEX.md
│   ├── INDEX.md                 Entry point with role-based navigation
│   ├── ARCHITECTURE.md          Component diagrams (ASCII)
│   ├── PIPELINE.md              Data / scoring / training flows
│   ├── CHANGELOG.md             Phase 1 → 4.5 timeline
│   ├── TECHNICAL_SPECIFICATION.md   Master technical contract
│   ├── REPO_INVENTORY.md        Production vs legacy classification
│   ├── FILE_INDEX.md            Per-directory file inventory
│   ├── AUDIT_REPORT.md          Doc ↔ code consistency audit
│   ├── metrics/                 Visual evidence (4 PNGs + script)
│   └── ... (existing reference docs)
│
├── tests/                       Active regression tests
│   ├── test_heuristic_engine.py     12 tests pinning the 5 Phase 4.5 fixes
│   ├── test_preprocessing.py        InputValidator + feature engineer
│   └── fixtures.py                  Mock data generators
│
├── models/
│   ├── path_c_v1.0/             PRODUCTION ensemble (loaded at boot)
│   └── path_c_gpu_v1.0/         Phase 4 PyTorch experiment (archived)
│
├── data/
│   └── rba-dataset/             Norwegian SSO dataset (33M logins)
│
└── legacy/                      Historical artifacts by phase
    ├── phase_1/   {docs/}       MVP era
    ├── phase_2/   {code/, docs/, examples/, tests/}
    │                            Hardening era — most legacy code
    ├── phase_3/   {code/, docs/, PHASE_3_DOCUMENTATION/}
    │                            Failed retraining attempt + postmortem
    ├── phase_4/   {code/, docs/}
    │                            PyTorch GPU retraining experiment
    ├── phase_4b/  {code/}       10M scale-up experiment
    └── cruft/                   Logs and backups (delete candidates)
```

For the rationale behind this layout and a per-file inventory, see
[`docs/REPO_INVENTORY.md`](docs/REPO_INVENTORY.md).

---

## How detection works

A single-process Flask app scores each authentication event through:

1. **Feature engineering** — 14 features (RobustScaler, multi-scale
   temporal windows: 5m, 1h, 24h)
2. **ML ensemble** — Path C: IF + LSTM + GB (current ML side gives
   ~random scores on these 14 features; the heuristic engine carries
   detection)
3. **Heuristic engine** — 13 detectors in 3 tiers (cryptographic,
   specific, generic), aggregated via `max(weighted_avg, tier-1 floor,
   tier-2 floor)`
4. **Hybrid decision** — dynamic ml/rules weighting (0.15/0.85,
   0.25/0.75, or 0.40/0.60 based on signal strength) → `ALLOW |
   CHALLENGE | ALERT | BLOCK`

For the diagrams, see
[`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md). For the full data and
scoring flows, see [`docs/PIPELINE.md`](docs/PIPELINE.md).

---

## Verification

```bash
# Run the regression suite (12 tests, ~0.5s)
python -m pytest tests/test_heuristic_engine.py -v

# Run the red-team battery (10 attack scenarios)
python red_team_adversarial.py
# → expect verdict ROBUST, 0/10 HIGH evasion

# Regenerate the metric figures
python docs/metrics/generate_metrics.py
```

---

## License & data

The included RBA dataset (`data/rba-dataset/`) is the public *Login Data
Set for Risk-Based Authentication* from the Norwegian SSO study. See
its [`LICENSE`](data/rba-dataset/LICENSE) and
[`README.md`](data/rba-dataset/README.md) for terms.
