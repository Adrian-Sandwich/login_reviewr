"""
Regression tests for the heuristic engine fixes (Phase 4.5, 2026-04-25).

These tests freeze the behaviour after the cascade of bugs documented in
PRODUCTION_STATUS.md was fixed:
  1. build_detection_context produced the wrong keys
  2. compute_rules_score aggregation diluted strong detectors
  3. get_dynamic_weights had name-mismatch bugs
  4. AccountTakeoverDetector required preceding failures (subtle ATO missed)

Each test pins the contract that resolved one of those bugs.
"""

import sys
from datetime import datetime, timedelta
from pathlib import Path

import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).parent.parent))

from heuristic_rules import (
    AccountTakeoverDetector,
    HybridRiskEngine,
    build_detection_context,
)


def _make_df(events):
    df = pd.DataFrame(events)
    df["timestamp"] = pd.to_datetime(df["timestamp"])
    return df


def _process_all(events, phase=3):
    """Run the full sequence (so per-detector state accumulates) and return
    the final (rules_score, detector_details) tuple."""
    df = _make_df(events)
    ctx = build_detection_context(df)
    engine = HybridRiskEngine(phase=phase)
    last = (0.0, [])
    for _, row in df.iterrows():
        last = engine.compute_rules_score(row.to_dict(), ctx)
    return last


# ---------------------------------------------------------------------------
# Bug 1 — context builder must emit the keys detectors actually read
# ---------------------------------------------------------------------------
class TestContextBuilderKeys:
    """Pre-fix: `build_detection_context` only emitted `by_ip`/`by_username`,
    so every detector read .get(key, default) → silently scored ~0."""

    REQUIRED_KEYS = {
        "ip_unique_users_1h",
        "ip_success_count_1h",
        "ip_failures_1h",
        "ip_events_1h",
        "ip_user_failures_1h",
        "ip_user_successes_1h",
        "ip_events_5m",
        "ip_failure_ratio_5m",
        "ip_success_rate_5m",
        "ip_avg_interval_ms",
        "ip_unique_endpoints_5m",
        "ip_endpoint_changes_5m",
        "user_preceding_failures_1h",
        "user_new_ips",
        "user_new_devices",
        "user_prev_ip",
        "user_prev_timestamp",
        "user_attacking_ips_5m",
        "user_ip_attack_times_5m",
        "session_ip_map",
        "session_device_map",
        "session_last_success_ts",
    }

    def _sample_batch(self):
        now = datetime(2026, 4, 25, 10, 0, 0)
        return _make_df([
            {
                "timestamp": (now - timedelta(seconds=i * 5)).isoformat(),
                "source_ip": f"10.0.0.{i % 5}",
                "username": f"user_{i % 3}",
                "login_result": "failure" if i % 2 == 0 else "success",
                "http_method": "POST",
                "path": "/api/login",
                "status_code": 401 if i % 2 == 0 else 200,
                "user_agent": f"Browser/{i % 2}",
                "session_id": f"sess_{i}",
                "request_id": f"req_{i}",
            }
            for i in range(10)
        ])

    def test_context_emits_all_required_keys(self):
        ctx = build_detection_context(self._sample_batch())
        missing = self.REQUIRED_KEYS - set(ctx.keys())
        assert not missing, f"Context missing keys: {missing}"

    def test_context_uses_login_result_not_status_column(self):
        """Pre-fix the builder read group['status'] but events carry 'login_result'.
        After the fix, failure counts must be non-zero given failures in the batch."""
        ctx = build_detection_context(self._sample_batch())
        total_failures = sum(ctx["ip_failures_1h"].values())
        assert total_failures > 0, (
            "ip_failures_1h is all zero — builder is probably reading the "
            "wrong column again (the bug was group['status'] vs 'login_result')."
        )


# ---------------------------------------------------------------------------
# Bug 2 — aggregation must let strong detectors push rules_score up
# ---------------------------------------------------------------------------
class TestAggregationFloor:
    """Pre-fix: rules_score = weighted_sum / total_weight (1.28). A single
    detector at score=1.0 with weight=0.25 contributed at most 0.20 to the
    aggregated score. Now high-confidence detectors set a floor."""

    def test_session_fingerprint_violation_lifts_rules_score(self):
        """Session token reused from a different IP — Session Fingerprint
        Violation must fire and rules_score must clear the dynamic-weight
        BLOCK threshold (0.55)."""
        now = datetime(2026, 4, 25, 10, 0, 0)
        events = [
            {
                "timestamp": (now - timedelta(minutes=60)).isoformat(),
                "source_ip": "203.0.113.10",
                "username": "alice@example.com",
                "login_result": "success",
                "http_method": "POST",
                "path": "/api/login",
                "status_code": 200,
                "user_agent": "Mozilla/5.0 (Mac)",
                "session_id": "token_X",
                "request_id": "req_legit",
            },
            {
                "timestamp": now.isoformat(),
                "source_ip": "203.0.113.99",  # different IP
                "username": "alice@example.com",
                "login_result": "success",
                "http_method": "GET",
                "path": "/api/profile",
                "status_code": 200,
                "user_agent": "curl/7.64",
                "session_id": "token_X",  # same token
                "request_id": "req_hijack",
            },
        ]
        rules_score, details = _process_all(events)

        sfv = next(d for d in details if d["name"] == "Session Fingerprint Violation")
        assert sfv["score"] >= 0.7, f"Detector should fire ≥0.7; got {sfv['score']}"

        # Tier-1 floor: 0.85 × score ≥ 0.85 × 0.7 = 0.595
        assert rules_score >= 0.55, (
            f"Tier-1 floor broken: detector at {sfv['score']:.2f} but "
            f"rules_score only {rules_score:.2f}"
        )

    def test_brute_force_lifts_rules_score(self):
        """50 failures on the same user from the same IP — Brute Force is
        Tier-2; floor 0.75 × score must apply."""
        now = datetime(2026, 4, 25, 10, 0, 0)
        events = [
            {
                "timestamp": (now - timedelta(seconds=i * 2)).isoformat(),
                "source_ip": "203.0.113.100",
                "username": "ceo@company.com",
                "login_result": "failure",
                "http_method": "POST",
                "path": "/api/login",
                "status_code": 401,
                "user_agent": "Mozilla/5.0",
                "session_id": f"sess_{i}",
                "request_id": f"req_{i}",
            }
            for i in range(50)
        ]
        rules_score, details = _process_all(events)
        bf = next(d for d in details if d["name"] == "Brute Force")
        assert bf["score"] >= 0.7, f"Brute Force should fire ≥0.7; got {bf['score']}"
        assert rules_score >= 0.5, (
            f"Tier-2 floor broken: Brute Force at {bf['score']:.2f} but "
            f"rules_score only {rules_score:.2f}"
        )

    def test_account_attempt_velocity_on_enumeration(self):
        """100 different usernames from one IP — Account Attempt Velocity (Tier-1)
        fires perfectly, rules_score must clear 0.7."""
        now = datetime(2026, 4, 25, 10, 0, 0)
        events = [
            {
                "timestamp": (now - timedelta(seconds=i)).isoformat(),
                "source_ip": "203.0.113.101",
                "username": f"user{i:04d}@company.com",
                "login_result": "failure",
                "http_method": "POST",
                "path": "/api/login",
                "status_code": 401,
                "user_agent": "Mozilla/5.0",
                "session_id": f"sess_{i}",
                "request_id": f"req_{i}",
            }
            for i in range(100)
        ]
        rules_score, details = _process_all(events)
        aav = next(d for d in details if d["name"] == "Account Attempt Velocity")
        assert aav["score"] >= 0.9, f"Account Attempt Velocity should fire ≥0.9 with 100 unique users; got {aav['score']}"
        assert rules_score >= 0.7

    def test_geolocation_velocity_on_impossible_travel(self):
        """Same user, two successes, different IPs 30 minutes apart."""
        now = datetime(2026, 4, 25, 10, 0, 0)
        events = [
            {
                "timestamp": (now - timedelta(minutes=30)).isoformat(),
                "source_ip": "1.2.3.4",
                "username": "bob@example.com",
                "login_result": "success",
                "http_method": "POST",
                "path": "/api/login",
                "status_code": 200,
                "user_agent": "Mozilla/5.0",
                "session_id": "sess_a",
                "request_id": "req_a",
                "geolocation": "New York, USA",
            },
            {
                "timestamp": now.isoformat(),
                "source_ip": "5.6.7.8",
                "username": "bob@example.com",
                "login_result": "success",
                "http_method": "POST",
                "path": "/api/login",
                "status_code": 200,
                "user_agent": "Mozilla/5.0",
                "session_id": "sess_b",
                "request_id": "req_b",
                "geolocation": "Los Angeles, USA",
            },
        ]
        rules_score, details = _process_all(events)
        gv = next(d for d in details if d["name"] == "Geolocation Velocity")
        assert gv["score"] >= 0.7, f"Geo Velocity should fire ≥0.7; got {gv['score']}"
        assert rules_score >= 0.55


# ---------------------------------------------------------------------------
# Bug 3 — get_dynamic_weights must match detector names with spaces
# ---------------------------------------------------------------------------
class TestDynamicWeightsNameMatching:
    """Pre-fix: HIGH_CONFIDENCE held 'SessionFingerprintViolation' (no spaces).
    Detectors are registered with 'Session Fingerprint Violation'. The high-conf
    regime never activated."""

    def test_high_confidence_path_activates_with_spaced_names(self):
        engine = HybridRiskEngine(phase=3)
        weights = engine.get_dynamic_weights(
            fired_detectors=["Session Fingerprint Violation"],
            rules_score=0.85,
        )
        assert weights["ml_weight"] == pytest.approx(0.15), (
            "High-confidence regime didn't fire — name match probably regressed"
        )
        assert weights["rules_weight"] == pytest.approx(0.85)

    def test_default_path_when_no_high_conf(self):
        engine = HybridRiskEngine(phase=3)
        weights = engine.get_dynamic_weights(fired_detectors=[], rules_score=0.3)
        assert weights["ml_weight"] == pytest.approx(0.4)
        assert weights["rules_weight"] == pytest.approx(0.6)


# ---------------------------------------------------------------------------
# Bug 4 — AccountTakeoverDetector must catch subtle ATO (no preceding failures)
# ---------------------------------------------------------------------------
class TestAccountTakeoverSubtleMode:
    """Pre-fix the formula required preceding failures, capping subtle ATO at
    0.5. The added subtle_ato = new_ip × new_device mode lifts that to 0.85
    when both change simultaneously."""

    def test_subtle_ato_with_no_failures_scores_high(self):
        det = AccountTakeoverDetector()
        ctx = {
            "user_preceding_failures_1h": {"john@example.com": 0},
            "user_new_ips": {"john@example.com": {"203.0.113.201"}},
            "user_new_devices": {"john@example.com": {"Mozilla/5.0 (Windows NT)"}},
        }
        event = {
            "username": "john@example.com",
            "source_ip": "203.0.113.201",
            "login_result": "success",
            "user_agent": "Mozilla/5.0 (Windows NT)",
        }
        score = det.detect(event, ctx)
        assert score >= 0.7, (
            f"Subtle ATO (new IP + new device, no failures) must score ≥0.7; "
            f"got {score:.2f}. The subtle_ato mode probably regressed."
        )

    def test_post_compromise_pattern_still_works(self):
        """The pre-existing post-compromise mode should still fire too."""
        det = AccountTakeoverDetector()
        ctx = {
            "user_preceding_failures_1h": {"alice@example.com": 8},
            "user_new_ips": {"alice@example.com": {"5.6.7.8"}},
            "user_new_devices": {"alice@example.com": set()},
        }
        event = {
            "username": "alice@example.com",
            "source_ip": "5.6.7.8",
            "login_result": "success",
            "user_agent": "Same/Browser",  # known device
        }
        score = det.detect(event, ctx)
        # failure_score = 0.8, max(new_ip=1, new_device=0) = 1 → 0.48 + 0.4 = 0.88
        assert score >= 0.7, f"Post-compromise mode regressed: score={score:.2f}"

    def test_no_attack_no_score(self):
        """Sanity: stable user, no IP/device change, no failures → 0."""
        det = AccountTakeoverDetector()
        ctx = {
            "user_preceding_failures_1h": {"alice@example.com": 0},
            "user_new_ips": {"alice@example.com": set()},
            "user_new_devices": {"alice@example.com": set()},
        }
        event = {
            "username": "alice@example.com",
            "source_ip": "10.0.0.1",
            "login_result": "success",
            "user_agent": "Same/Browser",
        }
        score = det.detect(event, ctx)
        assert score == 0.0, f"Stable user should score 0; got {score:.2f}"


# ---------------------------------------------------------------------------
# Bonus — DistributedAttackDetector must not crash on Timedelta
# ---------------------------------------------------------------------------
class TestDistributedAttackTimedeltaFix:
    """Pre-fix this raised TypeError comparing Timedelta < int once the
    context started providing real datetime timestamps."""

    def test_no_typeerror_on_real_timestamps(self):
        now = datetime(2026, 4, 25, 10, 0, 0)
        events = [
            {
                "timestamp": (now - timedelta(seconds=i * 3)).isoformat(),
                "source_ip": f"10.0.0.{i % 4}",
                "username": "victim@example.com",
                "login_result": "failure",
                "http_method": "POST",
                "path": "/api/login",
                "status_code": 401,
                "user_agent": "Mozilla/5.0",
                "session_id": f"sess_{i}",
                "request_id": f"req_{i}",
            }
            for i in range(20)
        ]
        # Should not raise
        rules_score, details = _process_all(events)
        dist = next(d for d in details if d["name"] == "Distributed Attack Campaign")
        assert dist["score"] >= 0.0  # just needs to not crash
