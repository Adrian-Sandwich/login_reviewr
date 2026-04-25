"""
Mock data generators and fixtures for testing without real data
Supports Phases 1-3 of implementation
"""

import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from typing import List, Dict, Any

# Optional pytest fixtures - only imported if pytest is available
try:
    import pytest
    HAS_PYTEST = True
except ImportError:
    HAS_PYTEST = False

    # Fallback decorator if pytest not available
    def pytest_fixture(func):
        return func


class MockDataGenerator:
    """Generates synthetic authentication events for testing."""

    @staticmethod
    def generate_normal_activity(
        n_users: int = 10,
        n_attempts_per_user: int = 5,
        success_rate: float = 0.95
    ) -> List[Dict[str, Any]]:
        """
        Generate typical normal authentication patterns.

        Args:
            n_users: Number of unique users
            n_attempts_per_user: Attempts per user
            success_rate: Ratio of successes

        Returns:
            List of auth event dicts
        """
        base_time = pd.Timestamp('2026-04-23T08:00:00Z')
        events = []
        idx = 0

        for user_id in range(n_users):
            for attempt in range(n_attempts_per_user):
                is_success = np.random.rand() < success_rate
                events.append({
                    'timestamp': (base_time + pd.Timedelta(minutes=idx)).isoformat().replace('+00:00', '') + 'Z',
                    'source_ip': f'203.0.113.{10 + user_id}',
                    'username': f'user{user_id}@example.com',
                    'login_result': 'success' if is_success else 'failure',
                    'http_method': 'POST',
                    'path': '/oauth/token',
                    'status_code': 200 if is_success else 401,
                    'user_agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64)',
                    'session_id': f'sess_{user_id}_{attempt}',
                    'request_id': f'req_{user_id}_{attempt}'
                })
                idx += 1

        return events

    @staticmethod
    def generate_brute_force_attack(
        n_attempts: int = 20,
        source_ip: str = '203.0.113.200',
        target_username: str = 'victim@example.com'
    ) -> List[Dict[str, Any]]:
        """
        Generate brute-force attack: same IP + same user, all failures.

        Detector targets: consecutive_failures, failure_velocity

        Args:
            n_attempts: Number of rapid failures
            source_ip: Attacker's IP
            target_username: Target account

        Returns:
            List of auth event dicts (all failures)
        """
        base_time = pd.Timestamp('2026-04-23T11:00:00Z')
        events = []

        for i in range(n_attempts):
            events.append({
                'timestamp': (base_time + pd.Timedelta(seconds=i)).isoformat().replace('+00:00', '') + 'Z',
                'source_ip': source_ip,
                'username': target_username,
                'login_result': 'failure',
                'http_method': 'POST',
                'path': '/oauth/token',
                'status_code': 401,
                'user_agent': 'curl/7.64.1',
                'session_id': f'sess_bf_{i}',
                'request_id': f'req_bf_{i}'
            })

        return events

    @staticmethod
    def generate_credential_stuffing_attack(
        n_unique_accounts: int = 25,
        n_unique_ips: int = 5,
        attempts_per_account: int = 2
    ) -> List[Dict[str, Any]]:
        """
        Generate credential stuffing: multiple IPs, multiple accounts, slow.

        Detector targets: username_diversity_ratio, unique_ips_bonus

        Args:
            n_unique_accounts: Different usernames tried
            n_unique_ips: Different source IPs
            attempts_per_account: Attempts per username

        Returns:
            List of auth event dicts
        """
        base_time = pd.Timestamp('2026-04-23T12:00:00Z')
        events = []
        idx = 0

        for account_id in range(n_unique_accounts):
            for attempt in range(attempts_per_account):
                ip_id = account_id % n_unique_ips
                events.append({
                    'timestamp': (base_time + pd.Timedelta(seconds=idx)).isoformat().replace('+00:00', '') + 'Z',
                    'source_ip': f'203.0.113.{100 + ip_id}',
                    'username': f'target_user{account_id}@company.com',
                    'login_result': 'failure',
                    'http_method': 'POST',
                    'path': '/oauth/token',
                    'status_code': 401,
                    'user_agent': 'Mozilla/5.0',
                    'session_id': f'sess_cs_{account_id}_{attempt}',
                    'request_id': f'req_cs_{account_id}_{attempt}'
                })
                idx += 2  # Slow, 2-second intervals

        return events

    @staticmethod
    def generate_account_enumeration_attack(
        n_usernames: int = 30,
        source_ip: str = '203.0.113.201'
    ) -> List[Dict[str, Any]]:
        """
        Generate account enumeration: one IP, many usernames, rapid.

        Detector targets: username_diversity_ratio, rapid_account_changes

        Args:
            n_usernames: Number of unique usernames to try
            source_ip: Attacker's IP

        Returns:
            List of auth event dicts
        """
        base_time = pd.Timestamp('2026-04-23T13:00:00Z')
        events = []

        for i in range(n_usernames):
            events.append({
                'timestamp': (base_time + pd.Timedelta(seconds=i)).isoformat().replace('+00:00', '') + 'Z',
                'source_ip': source_ip,
                'username': f'user{i}@example.com',
                'login_result': 'failure',
                'http_method': 'POST',
                'path': '/oauth/token',
                'status_code': 401,
                'user_agent': 'Mozilla/5.0',
                'session_id': f'sess_enum_{i}',
                'request_id': f'req_enum_{i}'
            })

        return events

    @staticmethod
    def generate_account_takeover_attack(
        n_events: int = 10,
        username: str = 'legitimate_user@example.com',
        initial_failures: int = 5
    ) -> List[Dict[str, Any]]:
        """
        Generate account takeover: failures then success from new source.

        Detector targets: failed_then_success_pattern, new_country, new_device

        Args:
            n_events: Total events (failures + success)
            username: Compromised account
            initial_failures: Number of failures before success

        Returns:
            List of auth event dicts
        """
        base_time = pd.Timestamp('2026-04-23T14:00:00Z')
        events = []
        attacker_ip = '203.0.113.202'

        # Failures from attacker's IP
        for i in range(initial_failures):
            events.append({
                'timestamp': (base_time + pd.Timedelta(seconds=i)).isoformat().replace('+00:00', '') + 'Z',
                'source_ip': attacker_ip,
                'username': username,
                'login_result': 'failure',
                'http_method': 'POST',
                'path': '/oauth/token',
                'status_code': 401,
                'user_agent': 'curl/7.64.1',
                'session_id': f'sess_ato_{i}',
                'request_id': f'req_ato_{i}'
            })

        # Success from same attacker IP
        events.append({
            'timestamp': (base_time + pd.Timedelta(seconds=initial_failures)).isoformat().replace('+00:00', '') + 'Z',
            'source_ip': attacker_ip,
            'username': username,
            'login_result': 'success',
            'http_method': 'POST',
            'path': '/oauth/token',
            'status_code': 200,
            'user_agent': 'curl/7.64.1',
            'session_id': f'sess_ato_success',
            'request_id': f'req_ato_success'
        })

        return events

    @staticmethod
    def generate_session_hijacking_attack(
        n_events: int = 5,
        session_id: str = 'sess_hijacked',
        initial_ip: str = '203.0.113.50',
        second_ip: str = '203.0.113.250'
    ) -> List[Dict[str, Any]]:
        """
        Generate session hijacking: same session from different IPs.

        Detector targets: session_persistence_violation, session_distance_km

        Args:
            n_events: Number of events
            session_id: Session being hijacked
            initial_ip: Original IP
            second_ip: Attacker's IP

        Returns:
            List of auth event dicts
        """
        base_time = pd.Timestamp('2026-04-23T15:00:00Z')
        events = []

        # Normal use from original IP
        events.append({
            'timestamp': (base_time).isoformat().replace('+00:00', '') + 'Z',
            'source_ip': initial_ip,
            'username': 'user@example.com',
            'login_result': 'success',
            'http_method': 'POST',
            'path': '/oauth/token',
            'status_code': 200,
            'user_agent': 'Mozilla/5.0',
            'session_id': session_id,
            'request_id': 'req_sh_0'
        })

        # Immediate reuse from different IP (hijack)
        events.append({
            'timestamp': (base_time + pd.Timedelta(minutes=5)).isoformat().replace('+00:00', '') + 'Z',
            'source_ip': second_ip,
            'username': 'user@example.com',
            'login_result': 'success',
            'http_method': 'POST',
            'path': '/oauth/token',
            'status_code': 200,
            'user_agent': 'Mozilla/5.0',
            'session_id': session_id,  # Same session ID
            'request_id': 'req_sh_1'
        })

        return events

    @staticmethod
    def generate_off_peak_attack(
        n_events: int = 10,
        source_ip: str = '203.0.113.203'
    ) -> List[Dict[str, Any]]:
        """
        Generate attack during off-peak hours (3 AM).

        Detector targets: off_peak_activity_concentration

        Args:
            n_events: Number of attack events
            source_ip: Attacker IP

        Returns:
            List of auth event dicts
        """
        base_time = pd.Timestamp('2026-04-23T03:00:00Z')  # 3 AM
        events = []

        for i in range(n_events):
            events.append({
                'timestamp': (base_time + pd.Timedelta(seconds=i)).isoformat().replace('+00:00', '') + 'Z',
                'source_ip': source_ip,
                'username': f'user{i}@example.com',
                'login_result': 'failure',
                'http_method': 'POST',
                'path': '/oauth/token',
                'status_code': 401,
                'user_agent': 'Mozilla/5.0',
                'session_id': f'sess_offpeak_{i}',
                'request_id': f'req_offpeak_{i}'
            })

        return events


# ============================================================================
# PYTEST FIXTURES
# ============================================================================

def get_normal_events():
    """Fixture: Normal authentication events (95% success rate)."""
    return MockDataGenerator.generate_normal_activity(
        n_users=5, n_attempts_per_user=10, success_rate=0.95
    )


def get_brute_force_events():
    """Fixture: Brute-force attack (20 consecutive failures)."""
    return MockDataGenerator.generate_brute_force_attack(n_attempts=20)


def get_credential_stuffing_events():
    """Fixture: Credential stuffing attack (multi-IP, multi-account)."""
    return MockDataGenerator.generate_credential_stuffing_attack(
        n_unique_accounts=25, n_unique_ips=5
    )


def get_enumeration_events():
    """Fixture: Account enumeration attack (30 usernames, 1 IP)."""
    return MockDataGenerator.generate_account_enumeration_attack(n_usernames=30)


def get_account_takeover_events():
    """Fixture: Account takeover (failures then success)."""
    return MockDataGenerator.generate_account_takeover_attack(
        n_events=10, initial_failures=5
    )


def get_session_hijacking_events():
    """Fixture: Session hijacking attack (same session, different IPs)."""
    return MockDataGenerator.generate_session_hijacking_attack()


def get_off_peak_events():
    """Fixture: Off-peak attack (3 AM)."""
    return MockDataGenerator.generate_off_peak_attack(n_events=15)


def get_mixed_dataset():
    """Fixture: Mixed normal + anomalous events (55 total)."""
    normal = MockDataGenerator.generate_normal_activity(n_users=3)
    bf = MockDataGenerator.generate_brute_force_attack(n_attempts=15)
    enum = MockDataGenerator.generate_account_enumeration_attack(n_usernames=20)

    all_events = normal + bf + enum
    # Sort by timestamp
    all_events.sort(key=lambda e: e['timestamp'])
    return all_events


def get_attack_matrix():
    """
    Fixture: All 7 attack patterns for comprehensive testing.

    Returns dict with keys:
    - normal: Normal activity
    - brute_force: Brute-force
    - credential_stuffing: Credential stuffing
    - enumeration: Account enumeration
    - account_takeover: Account takeover
    - session_hijacking: Session hijacking
    - off_peak: Off-peak attack
    """
    return {
        'normal': MockDataGenerator.generate_normal_activity(n_users=5),
        'brute_force': MockDataGenerator.generate_brute_force_attack(n_attempts=20),
        'credential_stuffing': MockDataGenerator.generate_credential_stuffing_attack(),
        'enumeration': MockDataGenerator.generate_account_enumeration_attack(n_usernames=30),
        'account_takeover': MockDataGenerator.generate_account_takeover_attack(),
        'session_hijacking': MockDataGenerator.generate_session_hijacking_attack(),
        'off_peak': MockDataGenerator.generate_off_peak_attack(n_events=15),
    }


if __name__ == '__main__':
    # Example usage
    gen = MockDataGenerator()

    print("Normal activity sample:")
    normal = gen.generate_normal_activity(n_users=2, n_attempts_per_user=3)
    print(f"  Generated {len(normal)} events")

    print("\nBrute-force attack sample:")
    bf = gen.generate_brute_force_attack(n_attempts=10)
    print(f"  Generated {len(bf)} events")
    print(f"  All failures: {all(e['login_result'] == 'failure' for e in bf)}")

    print("\nEnumeration attack sample:")
    enum = gen.generate_account_enumeration_attack(n_usernames=15)
    print(f"  Generated {len(enum)} events")
    usernames = {e['username'] for e in enum}
    print(f"  Unique usernames: {len(usernames)}")
