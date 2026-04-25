"""
Unit tests for preprocessing module - Feature Engineering
Tests InputValidator and AuthenticationFeatureEngineer
"""

import pytest
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
import sys
from pathlib import Path

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from preprocessing import (
    InputValidator, AuthenticationFeatureEngineer, ValidationError
)


class TestInputValidator:
    """Test suite for InputValidator."""

    def test_validate_valid_event(self):
        """Should accept well-formed event."""
        event = {
            'timestamp': '2026-04-23T10:30:45Z',
            'source_ip': '203.0.113.42',
            'username': 'user@example.com',
            'login_result': 'success',
            'http_method': 'POST',
            'path': '/oauth/token',
            'status_code': 200,
            'user_agent': 'Mozilla/5.0',
            'session_id': 'sess_123',
            'request_id': 'req_456'
        }
        result = InputValidator.validate_event(event)
        assert result['username'] == event['username']

    def test_validate_missing_fields(self):
        """Should reject event with missing required fields."""
        event = {
            'timestamp': '2026-04-23T10:30:45Z',
            'source_ip': '203.0.113.42',
            # Missing username and other fields
        }
        with pytest.raises(ValidationError):
            InputValidator.validate_event(event)

    def test_validate_invalid_ip(self):
        """Should reject invalid IP addresses."""
        event = {
            'timestamp': '2026-04-23T10:30:45Z',
            'source_ip': '999.999.999.999',
            'username': 'user@example.com',
            'login_result': 'success',
            'http_method': 'POST',
            'path': '/oauth/token',
            'status_code': 200,
            'user_agent': 'Mozilla/5.0',
            'session_id': 'sess_123',
            'request_id': 'req_456'
        }
        with pytest.raises(ValidationError):
            InputValidator.validate_event(event)

    def test_validate_invalid_login_result(self):
        """Should reject invalid login_result values."""
        event = {
            'timestamp': '2026-04-23T10:30:45Z',
            'source_ip': '203.0.113.42',
            'username': 'user@example.com',
            'login_result': 'maybe',  # Invalid
            'http_method': 'POST',
            'path': '/oauth/token',
            'status_code': 200,
            'user_agent': 'Mozilla/5.0',
            'session_id': 'sess_123',
            'request_id': 'req_456'
        }
        with pytest.raises(ValidationError):
            InputValidator.validate_event(event)

    def test_validate_invalid_status_code(self):
        """Should reject invalid HTTP status codes."""
        event = {
            'timestamp': '2026-04-23T10:30:45Z',
            'source_ip': '203.0.113.42',
            'username': 'user@example.com',
            'login_result': 'success',
            'http_method': 'POST',
            'path': '/oauth/token',
            'status_code': 999,  # Invalid
            'user_agent': 'Mozilla/5.0',
            'session_id': 'sess_123',
            'request_id': 'req_456'
        }
        with pytest.raises(ValidationError):
            InputValidator.validate_event(event)

    def test_normalize_event(self):
        """Should normalize event fields correctly."""
        event = {
            'timestamp': '2026-04-23T10:30:45Z',
            'source_ip': '203.0.113.42',
            'username': 'USER@EXAMPLE.COM',  # Should be lowercased
            'login_result': 'SUCCESS',  # Should be lowercased
            'http_method': 'POST',
            'path': '/oauth/token',
            'status_code': '200',  # String should be converted
            'user_agent': 'Mozilla/5.0',
            'session_id': 'sess_123',
            'request_id': 'req_456'
        }
        normalized = InputValidator.normalize_event(event)
        assert normalized['username'] == 'user@example.com'
        assert normalized['login_result'] == 'success'
        assert normalized['status_code'] == 200
        assert isinstance(normalized['timestamp'], pd.Timestamp)

    def test_ipv6_support(self):
        """Should support IPv6 addresses."""
        event = {
            'timestamp': '2026-04-23T10:30:45Z',
            'source_ip': '2001:0db8:85a3:0000:0000:8a2e:0370:7334',  # IPv6
            'username': 'user@example.com',
            'login_result': 'success',
            'http_method': 'POST',
            'path': '/oauth/token',
            'status_code': 200,
            'user_agent': 'Mozilla/5.0',
            'session_id': 'sess_123',
            'request_id': 'req_456'
        }
        result = InputValidator.validate_event(event)
        assert result['source_ip'] == event['source_ip']


class TestAuthenticationFeatureEngineer:
    """Test suite for AuthenticationFeatureEngineer."""

    @pytest.fixture
    def normal_events(self):
        """Generate sample normal authentication events."""
        base_time = pd.Timestamp('2026-04-23T10:00:00Z')
        events = []
        for i in range(50):
            events.append({
                'timestamp': (base_time + pd.Timedelta(minutes=i)).isoformat() + 'Z',
                'source_ip': f'203.0.113.{10 + (i % 10)}',
                'username': f'user{i % 5}@example.com',
                'login_result': 'success',
                'http_method': 'POST',
                'path': '/oauth/token',
                'status_code': 200,
                'user_agent': 'Mozilla/5.0',
                'session_id': f'sess_{i}',
                'request_id': f'req_{i}'
            })
        return events

    @pytest.fixture
    def brute_force_events(self):
        """Generate sample brute-force attack events."""
        base_time = pd.Timestamp('2026-04-23T11:00:00Z')
        events = []
        for i in range(20):
            events.append({
                'timestamp': (base_time + pd.Timedelta(seconds=i)).isoformat() + 'Z',
                'source_ip': '203.0.113.200',  # Same IP
                'username': 'victim@example.com',  # Same user
                'login_result': 'failure',  # All failures
                'http_method': 'POST',
                'path': '/oauth/token',
                'status_code': 401,
                'user_agent': 'curl/7.64.1',
                'session_id': f'sess_bf_{i}',
                'request_id': f'req_bf_{i}'
            })
        return events

    @pytest.fixture
    def enumeration_events(self):
        """Generate sample account enumeration events."""
        base_time = pd.Timestamp('2026-04-23T12:00:00Z')
        events = []
        for i in range(30):
            events.append({
                'timestamp': (base_time + pd.Timedelta(seconds=i)).isoformat() + 'Z',
                'source_ip': '203.0.113.201',  # Same IP
                'username': f'user{i}@example.com',  # Different usernames
                'login_result': 'failure',
                'http_method': 'POST',
                'path': '/oauth/token',
                'status_code': 401,
                'user_agent': 'Mozilla/5.0',
                'session_id': f'sess_enum_{i}',
                'request_id': f'req_enum_{i}'
            })
        return events

    def test_engineer_features_shape(self, normal_events):
        """Should produce 14 features."""
        engineer = AuthenticationFeatureEngineer()
        features = engineer.engineer_features(normal_events)

        assert features.shape[1] == 14, f"Expected 14 features, got {features.shape[1]}"
        assert features.shape[0] == len(normal_events)
        assert list(features.columns) == engineer.FEATURE_NAMES

    def test_engineer_features_range(self, normal_events):
        """All features should be normalized to [0, 1]."""
        engineer = AuthenticationFeatureEngineer()
        features = engineer.engineer_features(normal_events)

        # All values should be in [0, 1]
        assert (features.values >= 0).all(), "Features have values < 0"
        assert (features.values <= 1).all(), "Features have values > 1"

    def test_brute_force_detection(self, brute_force_events):
        """Should detect brute-force attack patterns."""
        engineer = AuthenticationFeatureEngineer()
        features = engineer.engineer_features(brute_force_events)

        # Brute-force features should have high values
        # consecutive_failures, failure_velocity should be elevated
        bf_features = features[['consecutive_failures', 'failure_velocity']]

        # At least some events should have elevated brute-force indicators
        assert (bf_features.max() > 0.3).any(), \
            "Brute-force features should detect attack"

    def test_enumeration_detection(self, enumeration_events):
        """Should detect account enumeration patterns."""
        engineer = AuthenticationFeatureEngineer()
        features = engineer.engineer_features(enumeration_events)

        # Enumeration features should have high values
        enum_features = features[['username_diversity_ratio', 'account_spray_score']]

        # Should detect high diversity of usernames
        assert (enum_features.max() > 0.3).any(), \
            "Enumeration features should detect attack"

    def test_feature_consistency(self, normal_events):
        """Feature values should be consistent across runs."""
        engineer1 = AuthenticationFeatureEngineer()
        features1 = engineer1.engineer_features(normal_events)

        engineer2 = AuthenticationFeatureEngineer()
        features2 = engineer2.engineer_features(normal_events)

        # Features should be identical
        pd.testing.assert_frame_equal(features1, features2)

    def test_temporal_ordering(self, normal_events):
        """Features should respect temporal ordering."""
        engineer = AuthenticationFeatureEngineer()
        features = engineer.engineer_features(normal_events)

        # Events are in temporal order
        # failure_velocity should correlate with event position
        assert len(features) == len(normal_events)

    def test_fit_scaler(self, normal_events):
        """Should fit scaler on training data."""
        engineer = AuthenticationFeatureEngineer()
        features = engineer.engineer_features(normal_events, fit_scaler=True)

        assert engineer.scaler_fitted, "Scaler should be fitted"
        assert features.shape[0] == len(normal_events)

    def test_no_nan_values(self, normal_events):
        """Should not produce NaN values."""
        engineer = AuthenticationFeatureEngineer()
        features = engineer.engineer_features(normal_events)

        assert not features.isna().any().any(), "Features contain NaN values"

    def test_mixed_events(self, normal_events, brute_force_events):
        """Should handle mixed normal and anomalous events."""
        all_events = normal_events + brute_force_events
        engineer = AuthenticationFeatureEngineer()
        features = engineer.engineer_features(all_events)

        assert features.shape[0] == len(all_events)
        assert (features.values >= 0).all()
        assert (features.values <= 1).all()

    def test_single_event(self):
        """Should handle single event gracefully."""
        event = [{
            'timestamp': '2026-04-23T10:30:45Z',
            'source_ip': '203.0.113.42',
            'username': 'user@example.com',
            'login_result': 'success',
            'http_method': 'POST',
            'path': '/oauth/token',
            'status_code': 200,
            'user_agent': 'Mozilla/5.0',
            'session_id': 'sess_1',
            'request_id': 'req_1'
        }]
        engineer = AuthenticationFeatureEngineer()
        features = engineer.engineer_features(event)

        assert features.shape[0] == 1
        assert features.shape[1] == 14

    def test_error_handling_invalid_event(self, normal_events):
        """Should raise error on invalid event."""
        invalid_events = normal_events.copy()
        invalid_events[0]['source_ip'] = 'invalid_ip'  # Invalid IP

        engineer = AuthenticationFeatureEngineer()
        with pytest.raises(ValidationError):
            engineer.engineer_features(invalid_events)


class TestFeatureInterpretation:
    """Test interpretation of individual features."""

    def test_failed_attempts_rate_with_failures(self):
        """Failed attempts rate should be high with many failures."""
        base_time = pd.Timestamp('2026-04-23T10:00:00Z')
        events = []

        # 10 failures from same IP
        for i in range(10):
            events.append({
                'timestamp': (base_time + pd.Timedelta(minutes=i)).isoformat() + 'Z',
                'source_ip': '203.0.113.200',
                'username': f'user{i}@example.com',
                'login_result': 'failure',
                'http_method': 'POST',
                'path': '/oauth/token',
                'status_code': 401,
                'user_agent': 'Mozilla/5.0',
                'session_id': f'sess_{i}',
                'request_id': f'req_{i}'
            })

        engineer = AuthenticationFeatureEngineer()
        features = engineer.engineer_features(events)

        # failed_attempts_rate should be high (mostly failures)
        assert features['failed_attempts_rate'].mean() > 0.3

    def test_off_peak_activity(self):
        """Off-peak activity should be detected at night."""
        # Create events at 3 AM
        base_time = pd.Timestamp('2026-04-23T03:00:00Z')
        events = []

        for i in range(10):
            events.append({
                'timestamp': (base_time + pd.Timedelta(minutes=i)).isoformat() + 'Z',
                'source_ip': '203.0.113.200',
                'username': 'user@example.com',
                'login_result': 'failure',
                'http_method': 'POST',
                'path': '/oauth/token',
                'status_code': 401,
                'user_agent': 'Mozilla/5.0',
                'session_id': f'sess_{i}',
                'request_id': f'req_{i}'
            })

        engineer = AuthenticationFeatureEngineer()
        features = engineer.engineer_features(events)

        # off_peak_activity_concentration should detect night activity
        assert features['off_peak_activity_concentration'].max() > 0


if __name__ == '__main__':
    pytest.main([__file__, '-v', '--tb=short'])
