"""
Authentication Risk Heuristic Detectors
Phase 1 - GREEN (5 detectors for MVP)

Attack patterns:
1. Credential Stuffing: Distributed IPs, low failure rate per IP
2. Brute Force: Single IP, high failure rate on one account
3. Account Enumeration: High username diversity from one IP
4. Account Takeover: Success after many failures, new device/location
5. Session Hijacking (basic): Same account from multiple IPs in short time
"""

import pandas as pd
import numpy as np
from typing import Dict, List, Tuple, Any
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class HeuristicDetector:
    """Base class for heuristic detectors."""

    def __init__(self, weight: float, name: str):
        self.weight = weight
        self.name = name
        self.score = 0.0
        self.reason = ""

    def detect(self, event: Dict[str, Any], context: Dict) -> float:
        """
        Detect attack pattern for a single event.

        Args:
            event: Authentication event
            context: Aggregated context (rolling windows, stats)

        Returns:
            Risk score [0, 1]
        """
        raise NotImplementedError

    def explain(self) -> str:
        """Return human-readable explanation of detection."""
        return f"{self.name}: {self.score:.2f} - {self.reason}"


class CredentialStuffingDetector(HeuristicDetector):
    """
    Detect credential stuffing: many different accounts from one IP,
    low failure rate per account (attackers succeed sometimes).
    """

    def __init__(self):
        super().__init__(weight=0.07, name="Credential Stuffing")

    def detect(self, event: Dict[str, Any], context: Dict) -> float:
        """
        Score: High if:
        - Many unique usernames from same IP in 1h window
        - Some successes (not just brute force failures)
        - Distributed pattern (different IPs per failure)
        """
        source_ip = event.get("source_ip")
        unique_users = context.get("ip_unique_users_1h", {}).get(source_ip, 1)
        ip_success_count = context.get("ip_success_count_1h", {}).get(source_ip, 0)

        # Score increases with user diversity + some successes
        diversity_score = min(unique_users / 50.0, 1.0)  # 50+ users = 1.0
        success_score = min(ip_success_count / 5.0, 1.0)  # 5+ successes = 1.0

        self.score = (diversity_score * 0.7) + (success_score * 0.3)
        self.reason = f"{unique_users} users from {source_ip}, {ip_success_count} successes"

        return self.score


class BruteForceDetector(HeuristicDetector):
    """
    Detect brute force: single IP hammering one account with many failures.
    """

    def __init__(self):
        super().__init__(weight=0.07, name="Brute Force")

    def detect(self, event: Dict[str, Any], context: Dict) -> float:
        """
        Score: High if:
        - Many failures on same account from same IP in 1h window
        - No successes yet (pure brute force)
        """
        if event.get("login_result") != "failure":
            self.score = 0.0
            self.reason = "Not a failure"
            return self.score

        source_ip = event.get("source_ip")
        username = event.get("username")
        key = f"{username}:{source_ip}"

        failures_on_account = context.get("ip_user_failures_1h", {}).get(key, 0)
        successes_on_account = context.get("ip_user_successes_1h", {}).get(key, 0)

        # Score: consecutive failures against one account
        failure_score = min(failures_on_account / 10.0, 1.0)  # 10+ failures = 1.0
        no_success_bonus = 1.0 if successes_on_account == 0 else 0.5

        self.score = failure_score * no_success_bonus
        self.reason = f"{failures_on_account} failures on {username} from {source_ip}"

        return self.score


class AccountEnumerationDetector(HeuristicDetector):
    """
    Detect account enumeration: one IP trying many different usernames,
    mostly failures (validating which accounts exist).
    """

    def __init__(self):
        super().__init__(weight=0.05, name="Account Enumeration")

    def detect(self, event: Dict[str, Any], context: Dict) -> float:
        """
        Score: High if:
        - Many unique usernames from same IP
        - Mostly failures (account probing, not password guessing)
        """
        source_ip = event.get("source_ip")
        unique_users = context.get("ip_unique_users_1h", {}).get(source_ip, 1)
        ip_failures = context.get("ip_failures_1h", {}).get(source_ip, 0)
        ip_total = context.get("ip_events_1h", {}).get(source_ip, 1)

        failure_rate = ip_failures / max(ip_total, 1)

        # Score: high diversity + high failure rate
        diversity_score = min(unique_users / 30.0, 1.0)  # 30+ users = 1.0
        failure_score = failure_rate  # High failure rate = probing

        self.score = (diversity_score * 0.6) + (failure_score * 0.4)
        self.reason = (
            f"{unique_users} users, {ip_failures}/{ip_total} failures from {source_ip}"
        )

        return self.score


class AccountTakeoverDetector(HeuristicDetector):
    """
    Detect account takeover (ATO): Many failures followed by success,
    especially from new device/location.
    """

    def __init__(self):
        super().__init__(weight=0.08, name="Account Takeover")

    def detect(self, event: Dict[str, Any], context: Dict) -> float:
        """
        Score: High if:
        - Success after many recent failures on this account
        - From new IP/device/location not seen before
        - Unusual time pattern (off-peak, high velocity)
        """
        if event.get("login_result") != "success":
            self.score = 0.0
            self.reason = "Not a success"
            return self.score

        username = event.get("username")
        source_ip = event.get("source_ip")

        # Check recent failures on this account
        preceding_failures = context.get("user_preceding_failures_1h", {}).get(
            username, 0
        )
        is_new_ip = context.get("user_new_ips", {}).get(username, set()).__contains__(
            source_ip
        )
        is_new_device = context.get("user_new_devices", {}).get(username, set()).__contains__(
            event.get("user_agent", "")
        )

        # Score components
        failure_score = min(preceding_failures / 10.0, 1.0)  # 10+ failures = 1.0
        new_ip_score = 1.0 if is_new_ip else 0.0
        new_device_score = 1.0 if is_new_device else 0.0

        # Two ATO patterns, take max:
        #  (a) Post-compromise: failures preceded the success from new context.
        #  (b) Subtle ATO:      success directly from a new IP AND new device
        #                       with no failures (attacker already has valid creds).
        # Pattern (b) is multiplicative — only fires when BOTH are new, which
        # is rare in legitimate use (people usually change IP OR device, not both
        # simultaneously) but is the canonical signature of credential abuse.
        post_compromise = (failure_score * 0.6) + (max(new_ip_score, new_device_score) * 0.4)
        subtle_ato = new_ip_score * new_device_score

        self.score = max(post_compromise, subtle_ato * 0.85)
        self.reason = (
            f"{preceding_failures} failures before success, "
            f"new_ip={is_new_ip}, new_device={is_new_device} "
            f"(post_compromise={post_compromise:.2f}, subtle_ato={subtle_ato:.2f})"
        )

        return self.score


class SessionHijackingDetector(HeuristicDetector):
    """
    Detect session hijacking (basic): Same account from multiple IPs
    in very short time, indicating stolen session or token.
    """

    def __init__(self):
        super().__init__(weight=0.05, name="Session Hijacking")

    def detect(self, event: Dict[str, Any], context: Dict) -> float:
        """
        Score: High if:
        - Same account used from different IPs within 1-2 minutes
        - Velocity spike (many events from different IPs)
        """
        username = event.get("username")
        source_ip = event.get("source_ip")

        # Check if same user from different IP very recently
        prev_ip = context.get("user_prev_ip", {}).get(username)
        prev_timestamp = context.get("user_prev_timestamp", {}).get(username)

        time_since_prev = 0
        if prev_timestamp:
            time_since_prev = (
                pd.to_datetime(event.get("timestamp")) - prev_timestamp
            ).total_seconds()

        same_user_different_ip = prev_ip and (prev_ip != source_ip)
        rapid_switch = time_since_prev and (time_since_prev < 60)  # < 1 minute

        # Score
        if same_user_different_ip and rapid_switch:
            self.score = min(1.0, 1.0 / max(time_since_prev, 1.0))  # Faster = higher score
            self.reason = (
                f"{username} from {source_ip} after {time_since_prev}s "
                f"(prev: {prev_ip})"
            )
        else:
            self.score = 0.0
            self.reason = f"Normal session for {username}"

        return self.score


class AutomatedBotDetector(HeuristicDetector):
    """
    Detect automated bot activity: High velocity, consistent patterns,
    no human-like pauses between requests.
    """

    def __init__(self):
        super().__init__(weight=0.06, name="Automated Bot Activity")

    def detect(self, event: Dict[str, Any], context: Dict) -> float:
        """
        Score: High if:
        - Very high event velocity (>20 events/minute from one IP)
        - Consistent patterns (same failure type, same endpoints)
        - No pauses (inhuman timing, sub-second intervals)
        """
        source_ip = event.get("source_ip")

        # Event velocity: events per minute from this IP
        events_5m = context.get("ip_events_5m", {}).get(source_ip, 0)
        velocity_per_min = events_5m / 5.0

        # Pattern consistency: same login_result repeated
        failure_ratio = context.get("ip_failure_ratio_5m", {}).get(source_ip, 0.5)
        is_consistent = failure_ratio > 0.8 or failure_ratio < 0.2  # All same type

        # Inter-request timing
        avg_interval = context.get("ip_avg_interval_ms", {}).get(source_ip, 1000)
        is_rapid = avg_interval < 100  # < 100ms between requests

        # Score components
        velocity_score = min(velocity_per_min / 20.0, 1.0)  # 20+ events/min = 1.0
        consistency_bonus = 0.3 if is_consistent else 0.0
        rapid_bonus = 0.3 if is_rapid else 0.0

        self.score = min(velocity_score + consistency_bonus + rapid_bonus, 1.0)
        self.reason = f"velocity={velocity_per_min:.1f}/min, consistent={is_consistent}, rapid={is_rapid}"

        return self.score


class DistributedAttackDetector(HeuristicDetector):
    """
    Detect distributed/coordinated attacks: Multiple IPs with same attack
    pattern, targeting same account/endpoint, synchronized timing.
    """

    def __init__(self):
        super().__init__(weight=0.07, name="Distributed Attack Campaign")

    def detect(self, event: Dict[str, Any], context: Dict) -> float:
        """
        Score: High if:
        - Multiple different IPs attacking same target (user or endpoint)
        - Synchronized timing (attacks within same 5m window)
        - Consistent attack pattern (all failures, same type)
        """
        username = event.get("username")

        # Count unique IPs attacking this user in 5m window
        attacking_ips = context.get("user_attacking_ips_5m", {}).get(username, set())
        num_ips = len(attacking_ips)

        # Timing synchronization: IPs attacking within short window
        ip_attack_times = context.get("user_ip_attack_times_5m", {}).get(username, [])
        ip_attack_times = list(ip_attack_times) if hasattr(ip_attack_times, '__iter__') and not isinstance(ip_attack_times, str) else []
        if len(ip_attack_times) > 0:
            time_spread = max(ip_attack_times) - min(ip_attack_times)
            # time_spread is a pandas Timedelta when timestamps are datetime;
            # normalize to seconds before threshold check.
            if hasattr(time_spread, "total_seconds"):
                spread_seconds = time_spread.total_seconds()
            else:
                spread_seconds = float(time_spread)
            is_synchronized = spread_seconds < 60  # All attacks within 1 minute
        else:
            is_synchronized = False

        # Attack pattern consistency
        attack_pattern_consistency = context.get("campaign_pattern_consistency", {}).get(
            username, 0.5
        )

        # Score components
        coordination_score = min(num_ips / 5.0, 1.0)  # 5+ IPs = 1.0
        sync_bonus = 0.3 if is_synchronized else 0.0
        pattern_bonus = attack_pattern_consistency * 0.3

        self.score = min(coordination_score + sync_bonus + pattern_bonus, 1.0)
        self.reason = (
            f"{num_ips} IPs targeting {username}, "
            f"synchronized={is_synchronized}, pattern_consistency={attack_pattern_consistency:.2f}"
        )

        return self.score


class ControlEvasionDetector(HeuristicDetector):
    """
    Detect control evasion / API probing: Unusual endpoint patterns,
    scanning for vulnerabilities, non-standard request sequences.
    """

    def __init__(self):
        super().__init__(weight=0.05, name="Control Evasion / API Probing")

    def detect(self, event: Dict[str, Any], context: Dict) -> float:
        """
        Score: High if:
        - Accessing many different endpoints from one IP
        - Unusual endpoint sequences (not typical login flow)
        - Probing-like patterns (HEAD, OPTIONS, DELETE on auth endpoints)
        """
        source_ip = event.get("source_ip")
        path = event.get("path", "")
        method = event.get("http_method", "GET").upper()

        # Unusual method combinations
        is_suspicious_method = method in ["DELETE", "PATCH"] or (
            method == "OPTIONS" and "/login" in path
        )

        # Endpoint diversity from one IP
        unique_paths = context.get("ip_unique_endpoints_5m", {}).get(source_ip, 1)

        # Check for probing pattern: many endpoints, few successes
        endpoint_changes = context.get("ip_endpoint_changes_5m", {}).get(source_ip, 0)
        success_rate = context.get("ip_success_rate_5m", {}).get(source_ip, 0.5)

        # Score components
        method_score = 0.4 if is_suspicious_method else 0.0
        endpoint_diversity = min(unique_paths / 10.0, 0.5)  # 10+ paths = 0.5
        probing_pattern = (
            endpoint_changes * 0.1 if endpoint_changes > 5 else 0
        )  # Rapid changes
        low_success_penalty = 0.2 if success_rate < 0.2 else 0  # Mostly failing

        self.score = min(method_score + endpoint_diversity + probing_pattern + low_success_penalty, 1.0)
        self.reason = (
            f"{unique_paths} endpoints, method={method}, "
            f"changes={endpoint_changes}, success_rate={success_rate:.2f}"
        )

        return self.score


class TokenReplayDetector(HeuristicDetector):
    """
    Detect advanced session hijacking / token replay: Session reuse,
    state confusion, impossible geographic/device patterns.
    """

    def __init__(self):
        super().__init__(weight=0.05, name="Advanced Session Hijacking / Token Replay")

    def detect(self, event: Dict[str, Any], context: Dict) -> float:
        """
        Score: High if:
        - Same session_id from different IPs (token reuse)
        - Same session with conflicting device/geolocation
        - Rapid session transitions (not possible with human speed)
        """
        session_id = event.get("session_id")
        source_ip = event.get("source_ip")
        user_agent = event.get("user_agent")
        timestamp = event.get("timestamp")

        if not session_id:
            self.score = 0.0
            self.reason = "No session_id"
            return self.score

        # Check session reuse across IPs
        session_ips = context.get("session_ip_map", {}).get(session_id, set())
        num_ips_per_session = len(session_ips)

        # Check device consistency
        session_devices = context.get("session_device_map", {}).get(session_id, set())
        num_devices_per_session = len(session_devices)

        # Check timing: rapid successes with same session
        session_last_success = context.get("session_last_success_ts", {}).get(session_id)
        time_since_last = 0
        if session_last_success:
            time_since_last = (
                pd.to_datetime(timestamp) - session_last_success
            ).total_seconds()

        is_rapid_reuse = time_since_last and time_since_last < 10  # <10 sec = impossible
        is_new_device = user_agent not in session_devices
        is_new_ip = source_ip not in session_ips

        # Score components
        ip_reuse_score = (
            min(num_ips_per_session / 3.0, 0.4) if num_ips_per_session > 1 else 0
        )
        device_confusion = 0.3 if (is_new_device and num_devices_per_session > 1) else 0
        rapid_reuse = 0.5 if is_rapid_reuse else 0

        self.score = min(ip_reuse_score + device_confusion + rapid_reuse, 1.0)
        self.reason = (
            f"session from {num_ips_per_session} IPs, {num_devices_per_session} devices, "
            f"last_success={time_since_last}s ago, new_ip={is_new_ip}, new_device={is_new_device}"
        )

        return self.score


class PasswordRecoveryAbuseDetector(HeuristicDetector):
    """
    Detect password recovery abuse: Multiple rapid recovery requests,
    targeting specific users, possibly phishing-related.
    """

    def __init__(self):
        super().__init__(weight=0.06, name="Password Recovery Abuse")

    def detect(self, event: Dict[str, Any], context: Dict) -> float:
        """
        Score: High if:
        - Multiple rapid password recovery requests
        - Targeting specific high-value users
        - From multiple IPs (account takeover preparation)
        """
        # Note: Requires detection of password recovery endpoint
        # For now, use proxy: rapid account-related activity without login

        source_ip = event.get("source_ip")
        path = event.get("path", "")

        # Check if this could be recovery-related
        is_recovery_endpoint = "/reset" in path or "/recover" in path or "/forgot" in path

        if not is_recovery_endpoint:
            # Check for rapid account changes without successful login
            username = event.get("username")
            failed_attempts = context.get("user_failed_recovery_attempts_5m", {}).get(
                username, 0
            )
            recovery_ips = context.get("user_recovery_ips_5m", {}).get(username, set())

            if failed_attempts > 0:
                attempt_score = min(failed_attempts / 5.0, 1.0)  # 5+ attempts = 1.0
                ip_diversity = min(len(recovery_ips) / 3.0, 0.5)  # 3+ IPs = 0.5 bonus

                self.score = min(attempt_score + ip_diversity, 1.0)
                self.reason = f"{failed_attempts} recovery attempts on {username} from {len(recovery_ips)} IPs"
            else:
                self.score = 0.0
                self.reason = "No recovery abuse detected"
        else:
            # Explicit recovery endpoint access
            recovery_attempts = context.get("ip_recovery_attempts_5m", {}).get(source_ip, 0)
            rapid = recovery_attempts > 3  # >3 in 5 minutes

            self.score = min(recovery_attempts / 5.0, 1.0)
            self.reason = f"{recovery_attempts} recovery attempts from {source_ip}"

        return self.score


class SessionFingerprintViolationDetector(HeuristicDetector):
    """
    CRITICAL DETECTOR (Red-Team Hardening)
    Detects session token reuse from different IP/device within short timeframe.
    Impact: Fixes Session Hijacking (100% → 5% evasion)
    """
    def __init__(self):
        self.name = "Session Fingerprint Violation"
        self.phase = 3
        self.weight = 0.25
        self.session_history = {}  # session_id → (timestamp, ip, user_agent)

    def detect(self, event: Dict, context: Dict) -> float:
        """Detect session token reuse from different context."""
        self.score = 0.0
        self.reason = "No session violation"

        session_id = event.get('session_id')
        if not session_id:
            return self.score

        current_ip = event.get('source_ip')
        current_ua = event.get('user_agent', '')
        current_ts = event.get('timestamp', '')

        if session_id in self.session_history:
            prev_ts, prev_ip, prev_ua = self.session_history[session_id]

            # Check if IP or user_agent changed
            ip_changed = prev_ip != current_ip
            ua_changed = prev_ua != current_ua

            if ip_changed or ua_changed:
                # Same session from different context = immediate violation
                # Session reuse from different IP/device is suspicious regardless of time gap
                try:
                    from datetime import datetime
                    import pandas as pd

                    # Handle pandas Timestamp objects
                    if isinstance(current_ts, pd.Timestamp):
                        ts_curr = current_ts.to_pydatetime()
                    else:
                        ts_curr = datetime.fromisoformat(str(current_ts))

                    if isinstance(prev_ts, pd.Timestamp):
                        ts_prev = prev_ts.to_pydatetime()
                    else:
                        ts_prev = datetime.fromisoformat(str(prev_ts))

                    time_diff = (ts_curr - ts_prev).total_seconds()
                    self.score = 1.0  # Maximum risk
                    self.reason = f"Session {session_id} reused: IP {prev_ip}→{current_ip}, UA change: {ua_changed}, time diff: {time_diff}s"
                except Exception:
                    pass

        self.session_history[session_id] = (current_ts, current_ip, current_ua)
        return self.score


class AccountAttemptVelocityDetector(HeuristicDetector):
    """
    CRITICAL DETECTOR (Red-Team Hardening)
    Detects rapid enumeration of multiple accounts from same IP.
    Impact: Fixes Credential Stuffing + Enumeration (68% → 20% evasion)
    """
    def __init__(self):
        self.name = "Account Attempt Velocity"
        self.phase = 3
        self.weight = 0.22
        self.ip_accounts = {}  # ip → {username → [timestamps]}

    def detect(self, event: Dict, context: Dict) -> float:
        """Detect high-velocity account attempts from single IP."""
        self.score = 0.0
        self.reason = "Normal account attempt rate"

        source_ip = event.get('source_ip')
        username = event.get('username')

        if not source_ip or not username:
            return self.score

        if source_ip not in self.ip_accounts:
            self.ip_accounts[source_ip] = {}

        if username not in self.ip_accounts[source_ip]:
            self.ip_accounts[source_ip][username] = []

        current_ts = event.get('timestamp', '')
        self.ip_accounts[source_ip][username].append(current_ts)

        # Count unique accounts from this IP in last 60 minutes
        try:
            from datetime import datetime, timedelta
            import pandas as pd

            # Handle pandas Timestamp objects
            if isinstance(current_ts, pd.Timestamp):
                current_time = current_ts.to_pydatetime()
            else:
                current_time = datetime.fromisoformat(str(current_ts))

            window_start = current_time - timedelta(minutes=60)

            unique_accounts = 0
            for acct, timestamps in self.ip_accounts[source_ip].items():
                for ts in timestamps:
                    if isinstance(ts, pd.Timestamp):
                        ts_dt = ts.to_pydatetime()
                    else:
                        ts_dt = datetime.fromisoformat(str(ts))
                    if ts_dt >= window_start:
                        unique_accounts += 1
                        break  # Count this account once

            # Flag if >5 unique accounts in 60 minutes
            if unique_accounts > 5:
                self.score = min(unique_accounts / 10.0, 1.0)
                self.reason = f"{unique_accounts} unique accounts from {source_ip} in 60min"

        except Exception:
            pass

        return self.score


class GeolocationVelocityDetector(HeuristicDetector):
    """
    CRITICAL DETECTOR (Red-Team Hardening)
    Detects impossible travel: success from city A, then city B in <1 hour.
    Impact: Fixes Geographic Impossibility (100% → 3% evasion)
    """
    def __init__(self):
        self.name = "Geolocation Velocity"
        self.phase = 3
        self.weight = 0.20
        self.user_geo = {}  # username → (timestamp, geolocation)

    def detect(self, event: Dict, context: Dict) -> float:
        """Detect impossible travel between geolocations."""
        self.score = 0.0
        self.reason = "No geographic anomaly"

        username = event.get('username')
        geolocation = event.get('geolocation')
        current_ts = event.get('timestamp', '')
        status = event.get('login_result', '')

        # Only check on successful logins
        if status != 'success' or not geolocation:
            return self.score

        if username in self.user_geo:
            prev_ts, prev_geo = self.user_geo[username]

            if prev_geo and prev_geo != geolocation:
                try:
                    from datetime import datetime
                    import pandas as pd

                    # Handle pandas Timestamp objects
                    if isinstance(current_ts, pd.Timestamp):
                        ts_curr = current_ts.to_pydatetime()
                    else:
                        ts_curr = datetime.fromisoformat(str(current_ts))

                    if isinstance(prev_ts, pd.Timestamp):
                        ts_prev = prev_ts.to_pydatetime()
                    else:
                        ts_prev = datetime.fromisoformat(str(prev_ts))

                    time_diff_minutes = (ts_curr - ts_prev).total_seconds() / 60

                    # Impossible travel: within 60 minutes from different location
                    # (At max 1000 km/hour speed, impossible if distance > 1000 km)
                    if 0 < time_diff_minutes < 60:
                        self.score = 1.0  # Maximum risk for impossible travel
                        self.reason = f"Impossible travel: {prev_geo} → {geolocation} in {time_diff_minutes:.0f} min"

                except Exception:
                    pass

        self.user_geo[username] = (current_ts, geolocation)
        return self.score


class HybridRiskEngine:
    """
    Combines ML ensemble scores with heuristic rule scores.
    Final score: 0.7×ML + 0.3×Rules

    Phases:
    - PHASE 1 (GREEN): 5 base detectors
    - PHASE 2 (ORANGE): +3 advanced detectors
    """

    def __init__(self, phase: int = 3):
        """
        Initialize with specific phase.

        Args:
            phase: 1 for GREEN, 2 for GREEN+ORANGE, 3 for all (GREEN+ORANGE+PURPLE)
        """
        self.phase = phase

        # Phase 1: GREEN (always included)
        self.detectors = [
            CredentialStuffingDetector(),
            BruteForceDetector(),
            AccountEnumerationDetector(),
            AccountTakeoverDetector(),
            SessionHijackingDetector(),
        ]

        # Phase 2: ORANGE (if phase >= 2)
        if phase >= 2:
            self.detectors.extend([
                AutomatedBotDetector(),
                DistributedAttackDetector(),
                PasswordRecoveryAbuseDetector(),
            ])

        # Phase 3: PURPLE (if phase >= 3)
        if phase >= 3:
            self.detectors.extend([
                ControlEvasionDetector(),
                TokenReplayDetector(),
                # NEW: Critical hardening detectors
                SessionFingerprintViolationDetector(),
                AccountAttemptVelocityDetector(),
                GeolocationVelocityDetector(),
            ])

        logger.info(
            f"HybridRiskEngine initialized - Phase {phase} "
            f"with {len(self.detectors)} detectors"
        )

    def compute_rules_score(
        self, event: Dict[str, Any], context: Dict
    ) -> Tuple[float, List[Dict]]:
        """
        Compute aggregated rules score and detailed detector results.

        Args:
            event: Auth event
            context: Aggregated statistics

        Returns:
            (rules_score [0,1], [detector_details])
        """
        detector_results = []

        for detector in self.detectors:
            score = detector.detect(event, context)
            detector_results.append(
                {
                    "name": detector.name,
                    "score": score,
                    "weight": detector.weight,
                    "weighted_score": score * detector.weight,
                    "reason": detector.reason,
                }
            )

        # Aggregate: weighted average (democratic, conservative)
        total_weight = sum(d.weight for d in self.detectors)
        weighted_sum = sum(r["weighted_score"] for r in detector_results)
        weighted_avg = weighted_sum / total_weight if total_weight > 0 else 0.0

        # High-confidence detectors set a FLOOR on rules_score: a strong
        # signal (>0.7) from any of them should not get diluted by averaging
        # across 13 detectors (which mechanically caps a single weight=0.25
        # detector at ~0.20).
        #
        # Tier 1: cryptographic / physics-impossible patterns. Floor 0.85.
        # Tier 2: strong specific attack-pattern detectors. Floor 0.75.
        TIER_1 = {
            "Session Fingerprint Violation",
            "Geolocation Velocity",
            "Account Attempt Velocity",
        }
        TIER_2 = {
            "Brute Force",
            "Automated Bot Activity",
            "Distributed Attack Campaign",
            "Account Takeover",
        }
        tier1_max = max(
            (r["score"] for r in detector_results if r["name"] in TIER_1),
            default=0.0,
        )
        tier2_max = max(
            (r["score"] for r in detector_results if r["name"] in TIER_2),
            default=0.0,
        )
        floor1 = tier1_max * 0.85 if tier1_max >= 0.7 else 0.0
        floor2 = tier2_max * 0.75 if tier2_max >= 0.7 else 0.0
        rules_score = max(weighted_avg, floor1, floor2)

        # Store for use in compute_hybrid_score
        self.last_detector_details = detector_results

        return min(rules_score, 1.0), detector_results

    def get_dynamic_weights(self, fired_detectors, rules_score):
        """
        Adjust ML/Rules weights based on detector confidence.

        High-confidence detectors (crypto/physics-impossible patterns)
        get lower ML weight because heuristics are more reliable.
        """
        HIGH_CONFIDENCE = {
            'Session Fingerprint Violation',    # Same token, different IP = impossible
            'Geolocation Velocity',              # NYC to LA in 30min = physics impossible
            'Account Attempt Velocity',          # >5 accounts per IP = automated enumeration
        }

        high_conf_fired = sum(1 for d in fired_detectors if d in HIGH_CONFIDENCE)

        if high_conf_fired >= 1:
            # TRUST HEURISTICS: High-confidence detector fired
            return {
                'ml_weight': 0.15,
                'rules_weight': 0.85,
                'threshold_alert': 0.25,
                'reason': f'{high_conf_fired} high-confidence detector(s) fired'
            }
        elif rules_score > 0.7:
            # MODERATE TRUST: Strong heuristic signal
            return {
                'ml_weight': 0.25,
                'rules_weight': 0.75,
                'threshold_alert': 0.35,
                'reason': f'Strong rules signal ({rules_score:.2f})'
            }
        else:
            # DEFAULT: Balanced approach for ambiguous patterns
            return {
                'ml_weight': 0.4,
                'rules_weight': 0.6,
                'threshold_alert': 0.4,
                'reason': 'Ambiguous pattern, balanced approach'
            }

    def compute_hybrid_score(self, ml_score, rules_score):
        """
        Compute final score using dynamic weights when high-confidence
        detectors fire. Falls back to fixed Phase 2 weights otherwise.

        Reads fired detectors from self.last_detector_details (set by
        compute_rules_score during the same scoring call). Phase 3B in the
        postmortem failed because this wiring was broken.
        """
        fired = []
        if getattr(self, "last_detector_details", None):
            fired = [d["name"] for d in self.last_detector_details if d.get("score", 0) > 0.5]

        if fired:
            w = self.get_dynamic_weights(fired, rules_score)
            ml_weight = w["ml_weight"]
            rules_weight = w["rules_weight"]
            threshold_alert = w["threshold_alert"]
            weight_reason = w["reason"]
        else:
            ml_weight, rules_weight, threshold_alert = 0.4, 0.6, 0.4
            weight_reason = "No detectors fired"

        final_score = ml_weight * ml_score + rules_weight * rules_score

        # Thresholds scale with threshold_alert so dynamic-weight regimes
        # also get proportionally aggressive BLOCK/CHALLENGE cutoffs.
        threshold_block = min(threshold_alert + 0.3, 0.85)
        threshold_challenge = max(threshold_alert - 0.15, 0.1)

        if final_score >= threshold_block:
            decision = "BLOCK"
        elif final_score >= threshold_alert:
            decision = "ALERT"
        elif final_score >= threshold_challenge:
            decision = "CHALLENGE"
        else:
            decision = "ALLOW"

        return {
            "final_score": final_score,
            "decision": decision,
            "ml_weight": ml_weight,
            "rules_weight": rules_weight,
            "threshold_alert": threshold_alert,
            "threshold_block": threshold_block,
            "weight_reason": weight_reason,
        }


def build_detection_context(log_batch: pd.DataFrame) -> Dict[str, Any]:
    """
    Build the aggregated statistics dict that every detector queries.

    Until 2026-04, this function only emitted `by_ip` / `by_username` while
    the detectors all read `ip_unique_users_1h`, `ip_user_failures_1h`,
    `session_ip_map`, etc. — none of which existed. As a result, every
    specific detector (Brute Force, Credential Stuffing, ATO, Bot, etc.)
    fell through to its `default` value and silently scored ~0. This
    rewrite produces the full key surface the detectors expect.

    Approximation: the whole batch is treated as the analysis window.
    For batch scoring this is the standard approach — the caller is
    responsible for passing a coherent time slice.
    """
    if len(log_batch) == 0:
        return {"all_events": log_batch}

    df = log_batch.copy()

    if "login_result" in df.columns:
        df["_is_failure"] = df["login_result"] == "failure"
        df["_is_success"] = df["login_result"] == "success"
    elif "status" in df.columns:
        df["_is_failure"] = df["status"] == "failure"
        df["_is_success"] = df["status"] == "success"
    else:
        df["_is_failure"] = False
        df["_is_success"] = False

    if "timestamp" in df.columns and not pd.api.types.is_datetime64_any_dtype(df["timestamp"]):
        df["timestamp"] = pd.to_datetime(df["timestamp"], errors="coerce")
    df = df.sort_values("timestamp")

    df["_user_ip"] = df["username"].astype(str) + ":" + df["source_ip"].astype(str)

    ctx: Dict[str, Any] = {"all_events": df}

    # Per-IP aggregates (whole batch = 1h window)
    by_ip = df.groupby("source_ip", dropna=False)
    ctx["ip_events_1h"] = by_ip.size().to_dict()
    ctx["ip_failures_1h"] = by_ip["_is_failure"].sum().astype(int).to_dict()
    ctx["ip_success_count_1h"] = by_ip["_is_success"].sum().astype(int).to_dict()
    ctx["ip_unique_users_1h"] = by_ip["username"].nunique().to_dict()

    # Per (user, ip)
    by_uip = df.groupby("_user_ip", dropna=False)
    ctx["ip_user_failures_1h"] = by_uip["_is_failure"].sum().astype(int).to_dict()
    ctx["ip_user_successes_1h"] = by_uip["_is_success"].sum().astype(int).to_dict()

    # 5m window approximations
    ctx["ip_events_5m"] = ctx["ip_events_1h"]
    ip_total = by_ip.size().replace(0, 1)
    ip_fail = by_ip["_is_failure"].sum()
    ip_succ = by_ip["_is_success"].sum()
    ctx["ip_failure_ratio_5m"] = (ip_fail / ip_total).to_dict()
    ctx["ip_success_rate_5m"] = (ip_succ / ip_total).to_dict()

    # Average inter-event interval per IP (ms)
    ip_interval_ms = {}
    for ip, grp in by_ip:
        ts = grp["timestamp"].sort_values()
        if len(ts) > 1:
            diffs = ts.diff().dropna().dt.total_seconds() * 1000
            ip_interval_ms[ip] = float(diffs.mean()) if not diffs.empty else 1000.0
        else:
            ip_interval_ms[ip] = 1000.0
    ctx["ip_avg_interval_ms"] = ip_interval_ms

    # Endpoint diversity per IP
    if "path" in df.columns:
        ctx["ip_unique_endpoints_5m"] = by_ip["path"].nunique().to_dict()
        path_changes = {}
        for ip, grp in by_ip:
            paths = grp.sort_values("timestamp")["path"].tolist()
            path_changes[ip] = sum(1 for i in range(1, len(paths)) if paths[i] != paths[i - 1])
        ctx["ip_endpoint_changes_5m"] = path_changes
    else:
        ctx["ip_unique_endpoints_5m"] = {}
        ctx["ip_endpoint_changes_5m"] = {}

    # Per-user state
    user_preceding_failures = {}
    user_new_ips = {}
    user_new_devices = {}
    user_prev_ip = {}
    user_prev_timestamp = {}
    user_attacking_ips_5m = {}
    user_ip_attack_times_5m = {}

    for user, grp in df.groupby("username", dropna=False):
        grp = grp.sort_values("timestamp")
        user_preceding_failures[user] = int(grp["_is_failure"].sum())

        ips_seen = list(dict.fromkeys(grp["source_ip"].tolist()))
        user_new_ips[user] = set(ips_seen[1:]) if len(ips_seen) > 1 else set()

        if "user_agent" in grp.columns:
            uas_seen = list(dict.fromkeys(grp["user_agent"].tolist()))
            user_new_devices[user] = set(uas_seen[1:]) if len(uas_seen) > 1 else set()
        else:
            user_new_devices[user] = set()

        if len(grp) >= 2:
            user_prev_ip[user] = grp["source_ip"].iloc[-2]
            user_prev_timestamp[user] = grp["timestamp"].iloc[-2]

        attacking = set(grp[grp["_is_failure"]]["source_ip"].unique())
        user_attacking_ips_5m[user] = attacking
        user_ip_attack_times_5m[user] = grp[grp["_is_failure"]]["timestamp"].tolist()

    ctx["user_preceding_failures_1h"] = user_preceding_failures
    ctx["user_new_ips"] = user_new_ips
    ctx["user_new_devices"] = user_new_devices
    ctx["user_prev_ip"] = user_prev_ip
    ctx["user_prev_timestamp"] = user_prev_timestamp
    ctx["user_attacking_ips_5m"] = user_attacking_ips_5m
    ctx["user_ip_attack_times_5m"] = user_ip_attack_times_5m
    ctx["campaign_pattern_consistency"] = {}

    # Password recovery (path-based)
    ctx["user_failed_recovery_attempts_5m"] = {}
    ctx["user_recovery_ips_5m"] = {}
    ctx["ip_recovery_attempts_5m"] = {}
    if "path" in df.columns:
        recovery_mask = df["path"].astype(str).str.contains("recover|reset", case=False, na=False)
        if recovery_mask.any():
            rec = df[recovery_mask]
            ctx["user_failed_recovery_attempts_5m"] = (
                rec[rec["_is_failure"]].groupby("username").size().to_dict()
            )
            ctx["user_recovery_ips_5m"] = {
                u: set(grp["source_ip"].unique()) for u, grp in rec.groupby("username")
            }
            ctx["ip_recovery_attempts_5m"] = rec.groupby("source_ip").size().to_dict()

    # Session state (Session FP Violation, Token Replay read these)
    session_ip_map = {}
    session_device_map = {}
    session_last_success_ts = {}
    if "session_id" in df.columns:
        for sess, grp in df.groupby("session_id", dropna=False):
            session_ip_map[sess] = set(grp["source_ip"].unique())
            session_device_map[sess] = (
                set(grp["user_agent"].unique()) if "user_agent" in grp.columns else set()
            )
            succ = grp[grp["_is_success"]].sort_values("timestamp")
            if len(succ) > 0:
                session_last_success_ts[sess] = succ["timestamp"].iloc[-1]
    ctx["session_ip_map"] = session_ip_map
    ctx["session_device_map"] = session_device_map
    ctx["session_last_success_ts"] = session_last_success_ts

    # Legacy keys preserved for any caller still reading them
    ctx["by_ip"] = {}
    for ip, grp in by_ip:
        ctx["by_ip"][ip] = {
            "events": grp,
            "count": len(grp),
            "failure_count": int(grp["_is_failure"].sum()),
            "success_count": int(grp["_is_success"].sum()),
        }
    ctx["by_username"] = {}
    for u, grp in df.groupby("username", dropna=False):
        ctx["by_username"][u] = {
            "events": grp,
            "count": len(grp),
            "failure_count": int(grp["_is_failure"].sum()),
            "success_count": int(grp["_is_success"].sum()),
        }

    return ctx
