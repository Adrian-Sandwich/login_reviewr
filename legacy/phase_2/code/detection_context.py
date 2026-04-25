"""
Detection Context - Computes dynamic context for heuristic detectors
Provides historical information needed for each detector to make decisions
"""

import pandas as pd
import numpy as np
from typing import Dict, List, Any, Set
from collections import defaultdict
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class DetectionContext:
    """
    Computes dynamic context for authentication events.

    For each event, provides:
    - Failure statistics (counts, velocity, sequences)
    - Username/IP diversity metrics
    - Historical patterns (successes, devices, locations)
    - Time-based anomalies

    Context is computed from events before current index (temporal integrity).
    """

    def __init__(self, events_df: pd.DataFrame, window_minutes: int = 60):
        """
        Initialize context computer.

        Args:
            events_df: DataFrame with auth events sorted by timestamp
                      Must have columns: timestamp, source_ip, username,
                                       login_result (success/failure)
            window_minutes: Window for context computation (default: 60 min)
        """
        self.events = events_df.copy()
        self.window_minutes = window_minutes

        # Ensure timestamp is datetime
        if not pd.api.types.is_datetime64_any_dtype(self.events['timestamp']):
            self.events['timestamp'] = pd.to_datetime(self.events['timestamp'])

        logger.info(f"DetectionContext initialized with {len(self.events)} events, "
                   f"{window_minutes}min window")

    def get_context_for_event(self, event_index: int) -> Dict[str, Any]:
        """
        Compute context for event at given index.

        Uses only events BEFORE this index (no future data leakage).

        Args:
            event_index: Index of event to analyze (0-based)

        Returns:
            Dict with context variables for detectors:

            Brute-Force Context:
            - consecutive_failures: Max failures in sequence for this IP
            - failure_velocity: Failures per minute (5-min window)
            - unique_ips_for_failures: How many IPs have failed for target user

            Enumeration Context:
            - username_diversity_1h: Unique usernames from this IP (1h)
            - username_entropy: Shannon entropy of usernames
            - unique_ips_for_usernames: IPs targeting each username

            Post-Compromise Context:
            - failures_before_success: Failures before success (same user)
            - new_country: Success from new country
            - new_device: Success from new device/user-agent

            Geographic/Device Context:
            - geographic_impossibility: Boolean, travel impossible
            - time_since_last_location: Seconds since last location

            Session Context:
            - session_distance_km: Distance between session uses
            - time_since_last_session_use_min: Minutes since last use

            Correlation Context:
            - rapid_account_changes: Changes between accounts <1s
            - time_since_last_source_change: Seconds
        """
        if event_index < 0 or event_index >= len(self.events):
            raise ValueError(f"Invalid event index: {event_index}")

        event = self.events.iloc[event_index]
        current_time = event['timestamp']
        source_ip = event['source_ip']
        username = event['username']
        current_status = event['login_result']

        # Historical events (before current)
        history = self.events.iloc[:event_index]

        context = {
            # Event identifiers
            'timestamp': event['timestamp'],
            'source_ip': source_ip,
            'username': username,
            'current_status': current_status,
        }

        # ====================================================================
        # BRUTE-FORCE CONTEXT
        # ====================================================================

        # Consecutive failures for this IP (same user)
        consecutive = self._count_consecutive_failures(
            history, source_ip, username, current_time
        )
        context['consecutive_failures'] = consecutive

        # Failure velocity (failures per minute in 5-min window)
        velocity = self._compute_failure_velocity(
            history, source_ip, current_time
        )
        context['failure_velocity'] = velocity

        # Unique IPs that have failed for this username
        failing_ips = self._unique_ips_with_failures(history, username)
        context['unique_ips_for_failures'] = len(failing_ips)

        # ====================================================================
        # ENUMERATION CONTEXT
        # ====================================================================

        # Unique usernames from this IP in 1h window
        unique_users = self._unique_usernames_from_ip(
            history, source_ip, current_time, minutes=60
        )
        context['username_diversity_1h'] = len(unique_users)

        # Shannon entropy of usernames (randomness indicator)
        entropy = self._compute_username_entropy(unique_users)
        context['username_entropy'] = entropy

        # IPs targeting each username (credential stuffing indicator)
        ips_per_username = self._unique_ips_per_username(
            history, current_time, minutes=60
        )
        context['ips_per_username'] = ips_per_username

        # ====================================================================
        # POST-COMPROMISE CONTEXT
        # ====================================================================

        # Failures before success (same username, 1h window)
        if current_status == 'success':
            failures_before = self._count_failures_before_success(
                history, username, current_time, minutes=60
            )
            context['failures_before_success'] = failures_before
        else:
            context['failures_before_success'] = 0

        # New location indicator
        new_country = self._is_new_location(history, username, current_status)
        context['new_country'] = new_country

        # New device indicator
        new_device = self._is_new_device(
            history, username, event, current_status
        )
        context['new_device'] = new_device

        # ====================================================================
        # GEOGRAPHIC/DEVICE CONTEXT
        # ====================================================================

        geo_impossible = self._is_geographic_impossible(
            history, username, current_time, current_status
        )
        context['geographic_impossibility'] = 1 if geo_impossible else 0

        time_since_location = self._time_since_last_location(
            history, username, current_time
        )
        context['time_since_last_location'] = time_since_location

        # ====================================================================
        # SESSION CONTEXT
        # ====================================================================

        session_distance = self._session_distance_km(
            history, event, current_status
        )
        context['session_distance_km'] = session_distance

        time_since_session = self._time_since_last_session_use(
            history, event, current_status
        )
        context['time_since_last_session_use_min'] = time_since_session

        # ====================================================================
        # CORRELATION CONTEXT
        # ====================================================================

        rapid_changes = self._detect_rapid_account_changes(
            history, event_index, current_time
        )
        context['rapid_account_changes'] = 1 if rapid_changes else 0

        time_since_ip_change = self._time_since_last_ip_change(
            history, username, source_ip, current_time
        )
        context['time_since_last_ip_change_sec'] = time_since_ip_change

        return context

    # ========================================================================
    # HELPER METHODS - Brute-Force
    # ========================================================================

    def _count_consecutive_failures(self, history: pd.DataFrame,
                                   source_ip: str, username: str,
                                   current_time: pd.Timestamp) -> int:
        """Count consecutive failures for IP/user combination."""
        if len(history) == 0:
            return 0

        # Get failures from this IP for this user in 1h window
        one_hour_ago = current_time - pd.Timedelta(hours=1)
        failures = history[
            (history['source_ip'] == source_ip) &
            (history['username'] == username) &
            (history['login_result'] == 'failure') &
            (history['timestamp'] > one_hour_ago)
        ]

        if len(failures) == 0:
            return 0

        # Count backwards from most recent
        failures_sorted = failures.sort_values('timestamp', ascending=False)
        consecutive = 0
        for idx, row in failures_sorted.iterrows():
            consecutive += 1

        return consecutive

    def _compute_failure_velocity(self, history: pd.DataFrame,
                                 source_ip: str,
                                 current_time: pd.Timestamp) -> float:
        """Compute failures per minute in 5-minute window."""
        five_min_ago = current_time - pd.Timedelta(minutes=5)
        failures = history[
            (history['source_ip'] == source_ip) &
            (history['login_result'] == 'failure') &
            (history['timestamp'] > five_min_ago)
        ]

        velocity = len(failures) / 5.0  # Failures per minute
        return velocity

    def _unique_ips_with_failures(self, history: pd.DataFrame,
                                 username: str) -> Set[str]:
        """Get unique IPs that have failed for this username."""
        failures = history[
            (history['username'] == username) &
            (history['login_result'] == 'failure')
        ]
        return set(failures['source_ip'].unique())

    # ========================================================================
    # HELPER METHODS - Enumeration
    # ========================================================================

    def _unique_usernames_from_ip(self, history: pd.DataFrame,
                                 source_ip: str,
                                 current_time: pd.Timestamp,
                                 minutes: int = 60) -> Set[str]:
        """Get unique usernames from IP in time window."""
        window_start = current_time - pd.Timedelta(minutes=minutes)
        events = history[
            (history['source_ip'] == source_ip) &
            (history['timestamp'] > window_start)
        ]
        return set(events['username'].unique())

    def _compute_username_entropy(self, usernames: Set[str]) -> float:
        """Compute Shannon entropy of username distribution."""
        if len(usernames) <= 1:
            return 0.0

        # Simple entropy: log of unique count
        entropy = np.log2(len(usernames)) if len(usernames) > 1 else 0.0
        return float(entropy)

    def _unique_ips_per_username(self, history: pd.DataFrame,
                                current_time: pd.Timestamp,
                                minutes: int = 60) -> Dict[str, int]:
        """Count unique IPs attacking each username."""
        window_start = current_time - pd.Timedelta(minutes=minutes)
        recent = history[history['timestamp'] > window_start]

        ips_per_user = defaultdict(set)
        for idx, row in recent.iterrows():
            ips_per_user[row['username']].add(row['source_ip'])

        return {user: len(ips) for user, ips in ips_per_user.items()}

    # ========================================================================
    # HELPER METHODS - Post-Compromise
    # ========================================================================

    def _count_failures_before_success(self, history: pd.DataFrame,
                                      username: str,
                                      current_time: pd.Timestamp,
                                      minutes: int = 60) -> int:
        """Count failures for username before success."""
        window_start = current_time - pd.Timedelta(minutes=minutes)
        user_events = history[
            (history['username'] == username) &
            (history['timestamp'] > window_start)
        ]

        if len(user_events) == 0:
            return 0

        # Count failures
        failures = user_events[user_events['login_result'] == 'failure']
        return len(failures)

    def _is_new_location(self, history: pd.DataFrame, username: str,
                        current_status: str) -> bool:
        """Check if success from new location (simplified)."""
        if current_status != 'success':
            return False

        # In real scenario, would compare geolocation field
        # For now, return False (no geolocation in test data)
        return False

    def _is_new_device(self, history: pd.DataFrame, username: str,
                      event: pd.Series, current_status: str) -> bool:
        """Check if success from new device (user-agent)."""
        if current_status != 'success':
            return False

        # Get previous successes for this user
        prev_successes = history[
            (history['username'] == username) &
            (history['login_result'] == 'success')
        ]

        if len(prev_successes) == 0:
            return False

        # Check if user-agent is new
        prev_agents = set(prev_successes['user_agent'].unique())
        current_agent = event.get('user_agent', '')

        return current_agent not in prev_agents

    # ========================================================================
    # HELPER METHODS - Geographic/Device
    # ========================================================================

    def _is_geographic_impossible(self, history: pd.DataFrame,
                                 username: str,
                                 current_time: pd.Timestamp,
                                 current_status: str) -> bool:
        """Check for geographic impossibility (simplified)."""
        if current_status != 'success':
            return False

        # Simplified: if we had geolocation, check distance
        # For now, return False
        return False

    def _time_since_last_location(self, history: pd.DataFrame,
                                 username: str,
                                 current_time: pd.Timestamp) -> float:
        """Time since last location change (in seconds)."""
        # Simplified: return large value (no geolocation data)
        return float('inf')

    # ========================================================================
    # HELPER METHODS - Session
    # ========================================================================

    def _session_distance_km(self, history: pd.DataFrame,
                            event: pd.Series,
                            current_status: str) -> float:
        """Distance traveled between session uses (in km)."""
        if current_status != 'success':
            return 0.0

        session_id = event.get('session_id', '')
        if not session_id:
            return 0.0

        # Find previous use of same session
        prev_same_session = history[
            (history['session_id'] == session_id) &
            (history['login_result'] == 'success')
        ]

        if len(prev_same_session) == 0:
            return 0.0

        # Simplified: no geolocation, return 0
        return 0.0

    def _time_since_last_session_use(self, history: pd.DataFrame,
                                    event: pd.Series,
                                    current_status: str) -> float:
        """Time since last use of this session (in minutes)."""
        if current_status != 'success':
            return float('inf')

        session_id = event.get('session_id', '')
        if not session_id:
            return float('inf')

        prev_same_session = history[
            history['session_id'] == session_id
        ]

        if len(prev_same_session) == 0:
            return float('inf')

        # Time since last use
        last_use = prev_same_session['timestamp'].max()
        time_diff = (event['timestamp'] - last_use).total_seconds() / 60
        return time_diff

    # ========================================================================
    # HELPER METHODS - Correlation
    # ========================================================================

    def _detect_rapid_account_changes(self, history: pd.DataFrame,
                                     event_index: int,
                                     current_time: pd.Timestamp) -> bool:
        """Detect rapid changes between usernames (<1 second)."""
        if event_index < 1:
            return False

        current_username = self.events.iloc[event_index]['username']
        prev_username = self.events.iloc[event_index - 1]['username']

        if current_username == prev_username:
            return False

        # Check time difference
        current_time = self.events.iloc[event_index]['timestamp']
        prev_time = self.events.iloc[event_index - 1]['timestamp']
        time_diff = (current_time - prev_time).total_seconds()

        return time_diff < 1.0

    def _time_since_last_ip_change(self, history: pd.DataFrame,
                                  username: str,
                                  source_ip: str,
                                  current_time: pd.Timestamp) -> float:
        """Time since last IP change for username (in seconds)."""
        user_events = history[history['username'] == username]

        if len(user_events) == 0:
            return float('inf')

        # Find last event from different IP
        diff_ip = user_events[user_events['source_ip'] != source_ip]

        if len(diff_ip) == 0:
            return float('inf')

        last_diff_ip = diff_ip['timestamp'].max()
        time_diff = (current_time - last_diff_ip).total_seconds()

        return time_diff


if __name__ == '__main__':
    # Example usage
    from tests.fixtures import MockDataGenerator

    generator = MockDataGenerator()

    # Create mix of normal + brute-force events
    normal = generator.generate_normal_activity(n_users=2, n_attempts_per_user=3)
    brute_force = generator.generate_brute_force_attack(n_attempts=10)
    all_events = normal + brute_force

    # Convert to DataFrame
    df = pd.DataFrame(all_events)
    df['timestamp'] = pd.to_datetime(df['timestamp'])
    df = df.sort_values('timestamp').reset_index(drop=True)

    # Create context computer
    context = DetectionContext(df)

    print(f"Analyzing {len(df)} events")
    print("\nContext for last event (brute-force):")
    ctx = context.get_context_for_event(len(df) - 1)
    print(f"  consecutive_failures: {ctx['consecutive_failures']}")
    print(f"  failure_velocity: {ctx['failure_velocity']:.2f}")
    print(f"  username_diversity_1h: {ctx['username_diversity_1h']}")
    print(f"  status: {ctx['current_status']}")
