# Architecture

Hybrid Authentication Risk Scoring System — component-level architecture.

For data flow, see [`PIPELINE.md`](PIPELINE.md). For history of decisions,
see [`CHANGELOG.md`](CHANGELOG.md). For the operational state, see
[`../PRODUCTION_STATUS.md`](../PRODUCTION_STATUS.md).

---

## System overview

```
┌─────────────────────────────────────────────────────────────────────┐
│                       CLIENT APPLICATIONS                            │
│              (Web app, mobile, API consumers)                        │
└──────────────────────────┬──────────────────────────────────────────┘
                           │ HTTP/REST · port 5000
                           ▼
┌─────────────────────────────────────────────────────────────────────┐
│                     FLASK API · api.py                               │
│  /health      /info      /score/event      /score/batch (≤1000)     │
└──────────────────────────┬──────────────────────────────────────────┘
                           │
                           ▼
┌─────────────────────────────────────────────────────────────────────┐
│             HYBRID SCORING SYSTEM · hybrid_scoring.py                │
│                                                                      │
│   ┌──────────────────────────────────────────────────────────┐      │
│   │ Feature engineering · preprocessing.py                   │      │
│   │ (14 features, RobustScaler)                              │      │
│   └────────────────────────┬─────────────────────────────────┘      │
│                            │                                         │
│              ┌─────────────┴────────────┐                            │
│              ▼                          ▼                            │
│   ┌──────────────────────┐   ┌─────────────────────────────┐        │
│   │ ML ensemble          │   │ Heuristic engine             │       │
│   │ anomaly_detection_   │   │ heuristic_rules.py           │       │
│   │   ensemble.py        │   │ (13 detectors +              │       │
│   │ (IF + LSTM + GB)     │   │  dynamic weights)            │       │
│   └──────────┬───────────┘   └────────────┬────────────────┘        │
│              │                            │                          │
│              ▼                            ▼                          │
│   ┌──────────────────────────────────────────────────────────┐      │
│   │ Hybrid decision layer                                    │      │
│   │ tier-based aggregation + dynamic ml/rules weighting      │      │
│   └────────────────────────┬─────────────────────────────────┘      │
└────────────────────────────┼─────────────────────────────────────────┘
                             │
                             ▼
              ┌──────────────────────────────────┐
              │  Decision                         │
              │  ALLOW │ CHALLENGE │ ALERT │ BLOCK│
              └──────────────┬───────────────────┘
                             │ JSON response
                             ▼
                   (back to caller)

   ┌─────────────────────────────────┐
   │ ./models/path_c_v1.0/            │  …loaded into ML ensemble at boot
   │ Phase 2 ensemble (production)    │
   └─────────────────────────────────┘
```

The system is single-process by design. There is no internal RPC, no
database, no message queue. Every event is scored synchronously inside
`HybridScoringSystem.score_events()` and the result is returned to the
caller. Throughput on a CPU-only deployment: >1300 events/sec.

---

## Hybrid scoring — the actual decision logic

This is the part that determines the final decision. It's where Phase 4.5
spent its energy.

```
                         ┌─────────────┐
                         │   Event     │
                         └──────┬──────┘
                                │
                                ▼
                  ┌───────────────────────────┐
                  │ Feature engineering        │
                  └───────────┬───────────────┘
                              │
                ┌─────────────┴────────────┐
                ▼                          ▼
   ┌──────────────────────┐    ┌──────────────────────────┐
   │ ML ensemble          │    │ build_detection_context  │
   │ predict_proba        │    └────────────┬─────────────┘
   └─────────┬────────────┘                 │
             │                              ▼
             │                   ┌──────────────────────────┐
             │                   │ 13 detectors fire        │
             │                   │ compute_rules_score      │
             │                   └────────────┬─────────────┘
             │                                │
             │                                ▼
             │            ╔══════════════════════════════════╗
             │            ║ Aggregate (Phase 4.5):           ║
             │            ║   weighted_avg                   ║
             │            ║   max( …, Tier-1 floor × 0.85 )  ║
             │            ║   max( …, Tier-2 floor × 0.75 )  ║
             │            ╚════════════════╤═════════════════╝
             │                             │
             │                             ▼
             │            ╔══════════════════════════════════╗
             │            ║ get_dynamic_weights              ║
             │            ║ (based on fired detectors)       ║
             │            ╚════════════════╤═════════════════╝
             │                             │
             └──────────────┬──────────────┘
                            ▼
              ┌─────────────────────────────────┐
              │ compute_hybrid_score             │
              │ final = ml_w·ml + rules_w·rules  │
              └────────────┬────────────────────┘
                           │
                           ▼
                    ┌───────────┐
                    │  decision │
                    └───────────┘

   ╔═══╗  Phase 4.5 critical components (the fix that made detection work)
```

### Detector tiers

The 13 detectors are partitioned by reliability:

```
╔═══════════════════════════════════════════════════════════════════════╗
║  TIER 1 — Cryptographic / physics-impossible patterns                 ║
║  (floor 0.85 × score; dynamic ml_weight = 0.15 when fired ≥ 0.7)      ║
║                                                                       ║
║   • Session Fingerprint Violation                                     ║
║   • Geolocation Velocity                                              ║
║   • Account Attempt Velocity                                          ║
╚═══════════════════════════════════════════════════════════════════════╝

╔═══════════════════════════════════════════════════════════════════════╗
║  TIER 2 — Strong specific attack patterns                             ║
║  (floor 0.75 × score; dynamic ml_weight = 0.25 when rules_score>0.7)  ║
║                                                                       ║
║   • Brute Force                                                       ║
║   • Automated Bot Activity                                            ║
║   • Distributed Attack Campaign                                       ║
║   • Account Takeover  (post-compromise + subtle modes)                ║
╚═══════════════════════════════════════════════════════════════════════╝

┌───────────────────────────────────────────────────────────────────────┐
│  GENERIC — democratic weighted average                                │
│  (default ml/rules = 0.40 / 0.60)                                     │
│                                                                       │
│   • Credential Stuffing                                               │
│   • Account Enumeration                                               │
│   • Session Hijacking                                                 │
│   • Password Recovery Abuse                                           │
│   • Control Evasion / API Probing                                     │
│   • Adv. Session Hijacking / Token Replay                             │
└───────────────────────────────────────────────────────────────────────┘
```

The tiering is not arbitrary. Tier-1 detectors fire on patterns that
*cannot be benign*: a session token can't be cryptographically valid in
two places at once; a user can't be in NYC and LA in 30 minutes; a single
IP doesn't legitimately try logins for 100 distinct usernames in 100
seconds. These deserve a high floor on `rules_score` because their
information content is high.

Tier-2 detectors fire on patterns that are *strongly suspicious but not
provably malicious* — there's some probability of a legitimate cause
(e.g. a real password reset, a user with a buggy script). They get a
lower floor.

Generic detectors are the democratic majority: each contributes a small
share but together they form the ambient signal. They never fire alone
strongly enough to BLOCK; they shape the score in the middle range.

---

## Why this works (and why ML is not the bottleneck)

The system reaches **0.1% red-team evasion** with ML scoring at random
(ROC-AUC 0.50). That is not contradictory — it's the design point.

```
╔════════════════════════════════════════════════════════════════════════╗
║  STRONG SIGNAL · Session Hijack scenario                               ║
║                                                                        ║
║   Session FP fires 1.0                                                 ║
║      → Tier-1 floor → rules_score = 0.85                               ║
║      → dynamic weights ml=0.15, rules=0.85, threshold_block=0.55       ║
║      → final = 0.15·ml + 0.85·0.85 ≈ 0.74                              ║
║      → BLOCK                                                           ║
╚════════════════════════════════════════════════════════════════════════╝

╔════════════════════════════════════════════════════════════════════════╗
║  WEAK SIGNAL · subtle ATO                                              ║
║                                                                        ║
║   Account Takeover (subtle mode) fires 0.85                            ║
║      → Tier-2 floor → rules_score = 0.64                               ║
║      → dynamic weights default 0.40 / 0.60                             ║
║      → with ml ≈ 0.22, final = 0.40·0.22 + 0.60·0.64 ≈ 0.47            ║
║      → ALERT (human review, threshold_alert=0.40)                      ║
╚════════════════════════════════════════════════════════════════════════╝

┌────────────────────────────────────────────────────────────────────────┐
│  AMBIGUOUS · legitimate baseline event                                 │
│                                                                        │
│   No detector fires > 0.5                                              │
│      → rules_score = weighted_avg ≈ 0.10                               │
│      → default 0.40 / 0.60                                             │
│      → final ≈ 0.10                                                    │
│      → ALLOW                                                           │
└────────────────────────────────────────────────────────────────────────┘
```

The ML side is along for the ride. When detectors fire strongly, the
weight regime drops `ml_weight` to 0.15 and ML can't overpower or
undermine the heuristic decision. When detectors don't fire, the system
falls back to a 40/60 split — but rules_score is also low in that case,
so ML gets to vote on what's effectively "could be normal".

This is robust to ML scoring being random (Phase 4B confirmed) because
the ambient `rules_score` ≈ 0.10 in benign cases ensures `final ≈ 0.04 +
ml × 0.40 = 0.04 + 0.40 × 0.5 = 0.24`, comfortably below the alert
threshold of 0.40 even with a noisy 0.5 ML score. False positives don't
explode.

---

## Test coverage

```
┌─────────────────────────────────────────────────────────────────────┐
│ tests/test_heuristic_engine.py — 12 regression tests                │
│                                                                     │
│   TestContextBuilderKeys           (2)  ─┐                          │
│   TestAggregationFloor             (4)  ─┤                          │
│   TestDynamicWeightsNameMatching   (2)  ─┼──── pin the 5 cascading  │
│   TestAccountTakeoverSubtleMode    (3)  ─┤     bugs fixed in        │
│   TestDistributedAttackTimedeltaFix (1) ─┘     Phase 4.5            │
│                                                                     │
└─────────────────────────────────────────────────────────────────────┘

   Run:  python -m pytest tests/test_heuristic_engine.py -v
```

The tests are not just "did the code run" — they assert specific
numerical thresholds (`rules_score >= 0.7`, `dynamic ml_weight ==
0.15`). Any regression in the heuristic engine that re-introduces one of
the bugs will fail at least one test.

---

## Deployment

```
┌──────────────┐    ┌──────────────────┐    ┌──────────────┐
│ Developer    │ →  │ Dockerfile       │ →  │ Docker image │
│ machine      │    │ python:3.11-slim │    │              │
└──────────────┘    │ + requirements   │    └──────┬───────┘
                    │ + models/        │           │
                    │ + healthcheck    │           ▼
                    └──────────────────┘    ┌──────────────────┐
                                            │ docker-compose   │
                                            │ port 5000        │
                                            │ read-only model  │
                                            │   volume         │
                                            └──────┬───────────┘
                                                   │
                                                   ▼
                                            ┌──────────────────┐
                                            │ Single Flask     │
                                            │ container        │
                                            └──────┬───────────┘
                                                   │
                                                   ▼
                                       curl :5000/health
```

The model directory `./models/path_c_v1.0/` is mounted read-only at
runtime. Re-training writes to a new directory; the API has to be
restarted to pick up new artifacts.

---

## See also

- [`PIPELINE.md`](PIPELINE.md) — data, scoring, and training flows in
  more detail
- [`TECHNICAL_SPECIFICATION.md`](TECHNICAL_SPECIFICATION.md) — full
  technical contract (1700+ lines, includes API spec, deps, etc.)
- [`CHANGELOG.md`](CHANGELOG.md) — historical record of why the
  architecture is what it is
- [`metrics/`](metrics/) — visual evidence of the architecture's
  performance
