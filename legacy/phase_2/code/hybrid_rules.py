"""
Hybrid Rules Layer - Modular Detector Framework for Authentication Anomalies
Part of hybrid architecture: s_final = 0.7 × s_ML + 0.3 × s_rules

Detectors organized in 3 phases:
- PHASE 1 (GREEN): 5 core detectors (MVP)
- PHASE 2 (ORANGE): 3 enhancement detectors (optional)
- PHASE 3 (PURPLE): 2 advanced detectors (optional)
"""

import numpy as np
import pandas as pd
from typing import Dict, List, Tuple, Optional
import logging
import yaml
from pathlib import Path

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class DetectorRegistry:
    """Registry of all available detectors with their implementation methods."""

    def __init__(self):
        self.detectors = {
            'credential_stuffing': self._detect_credential_stuffing,
            'brute_force': self._detect_brute_force,
            'account_enumeration': self._detect_account_enumeration,
            'account_takeover': self._detect_account_takeover,
            'session_hijacking_basic': self._detect_session_hijacking_basic,
            'bot_activity': self._detect_bot_activity,
            'distributed_attack': self._detect_distributed_attack,
            'recovery_abuse': self._detect_recovery_abuse,
            'control_evasion': self._detect_control_evasion,
            'session_hijacking_advanced': self._detect_session_hijacking_advanced,
        }

    def get_detector(self, name: str):
        """Get detector function by name."""
        return self.detectors.get(name)

    def _detect_credential_stuffing(self, event: pd.Series, context: Dict, params: Dict) -> float:
        """Distributed slow attack: multi-IP + multi-account."""
        score = 0.0
        unique_accounts = context.get('unique_accounts_from_ips', 0)
        unique_ips = context.get('unique_ips_for_accounts', 0)
        if unique_accounts >= params['unique_accounts_threshold']:
            score += min(unique_accounts / (params['unique_accounts_threshold'] * 2), 1.0)
        if params['unique_ips_bonus'] and unique_ips >= 5:
            score += 0.3
        return min(score, 1.0)

    def _detect_brute_force(self, event: pd.Series, context: Dict, params: Dict) -> float:
        """Directed attack: single account, multiple failures."""
        score = 0.0
        consecutive = context.get('consecutive_failures', 0)
        velocity = context.get('failure_velocity', 0)
        if consecutive >= params['consecutive_failure_threshold']:
            score = min(consecutive / (params['consecutive_failure_threshold'] * 2), 1.0)
        if velocity >= 5 and params['distributed_ips_check']:
            distributed_ips = context.get('unique_ips_for_failures', 0)
            if distributed_ips == 1:
                score += 0.3
        return min(score, 1.0)

    def _detect_account_enumeration(self, event: pd.Series, context: Dict, params: Dict) -> float:
        """Rapid username switching."""
        score = 0.0
        unique_users = context.get('username_diversity_1h', 0)
        if unique_users >= params['unique_identifiers_threshold']:
            score = min(unique_users / (params['unique_identifiers_threshold'] * 2), 1.0)
        if params['entropy_feature']:
            entropy = context.get('username_entropy', 0)
            if entropy > 3.0:
                score += 0.3
        return min(score, 1.0)

    def _detect_account_takeover(self, event: pd.Series, context: Dict, params: Dict) -> float:
        """Context anomalies: new location, new device, failed then success."""
        score = 0.0
        if event.get('status') == 'success':
            if params['new_country_bonus'] and context.get('new_country', False):
                score += 0.25
            if params['new_device_bonus'] and context.get('new_device', False):
                score += 0.25
            if params['failed_before_success_check']:
                failures = context.get('failures_before_success', 0)
                if failures >= 2:
                    score += min(failures / 10, 0.3)
            if params['impossible_travel_check']:
                if context.get('geographic_impossibility', 0):
                    score += 0.3
        return min(score, 1.0)

    def _detect_session_hijacking_basic(self, event: pd.Series, context: Dict, params: Dict) -> float:
        """Session reuse: same session different IP."""
        score = 0.0
        if event.get('status') == 'success':
            session_distance = context.get('session_ip_distance_km', 0)
            time_since_last = context.get('time_since_last_session_use_min', float('inf'))
            if session_distance > params['session_distance_km']:
                if time_since_last < params['time_window_min']:
                    score = 1.0
        return score

    def _detect_bot_activity(self, event: pd.Series, context: Dict, params: Dict) -> float:
        """Automated requests: regular intervals, headless."""
        score = 0.0
        if params['timing_variance_threshold']:
            timing_var = context.get('request_timing_variance', 1.0)
            if timing_var < params['timing_variance_threshold']:
                score += 0.5
        if params['headless_detection']:
            if context.get('headless_browser_detected', False):
                score += 0.3
        return min(score, 1.0)

    def _detect_distributed_attack(self, event: pd.Series, context: Dict, params: Dict) -> float:
        """Coordinated campaign: 5+ IPs, same target."""
        score = 0.0
        distinct_ips = context.get('distinct_ips_for_target', 0)
        if distinct_ips >= params['distinct_ips_threshold']:
            score = min(distinct_ips / (params['distinct_ips_threshold'] * 3), 1.0)
        if params['asn_clustering']:
            if context.get('ips_from_same_asn', 0) >= 3:
                score += 0.3
        return min(score, 1.0)

    def _detect_recovery_abuse(self, event: pd.Series, context: Dict, params: Dict) -> float:
        """Password reset abuse: multi-account or repeated."""
        score = 0.0
        reset_count = context.get('recovery_endpoint_calls', 0)
        if reset_count >= params['reset_threshold']:
            score = min(reset_count / (params['reset_threshold'] * 2), 1.0)
        if params['correlation_with_login_fails']:
            if context.get('recovery_after_login_failures', False):
                score += 0.3
        return min(score, 1.0)

    def _detect_control_evasion(self, event: pd.Series, context: Dict, params: Dict) -> float:
        """API probing: unexpected methods, anomalous payloads."""
        score = 0.0
        if params['unexpected_methods_check']:
            if context.get('unexpected_http_method', False):
                score += 0.4
        if params['error_pattern_detection']:
            error_patterns = context.get('error_response_count', 0)
            if error_patterns >= 5:
                score += 0.3
        return min(score, 1.0)

    def _detect_session_hijacking_advanced(self, event: pd.Series, context: Dict, params: Dict) -> float:
        """Token replay: invariants, abrupt changes."""
        score = 0.0
        if params['token_invariant_check']:
            if context.get('token_invariant_violation', False):
                score += 0.4
        if params['fingerprint_change_detection']:
            if context.get('device_fingerprint_mismatch', False):
                score += 0.3
        if params['concurrent_session_analysis']:
            concurrent = context.get('concurrent_sessions', 0)
            if concurrent >= 5:
                score += 0.3
        return min(score, 1.0)


class AuthenticationRulesEngine:
    """
    Modular detector framework for authentication anomalies.
    Loads detectors from config.yaml and evaluates enabled detectors.
    """

    def __init__(self, config_path: Optional[str] = None):
        """Initialize rules engine from config file."""
        if config_path is None:
            config_path = Path(__file__).parent / 'config.yaml'

        self.registry = DetectorRegistry()
        self.config = self._load_config(config_path)
        self.detectors = self._build_detector_list()
        self.total_weight = sum(d['weight'] for d in self.detectors)

    def _load_config(self, config_path: str) -> Dict:
        """Load configuration from YAML."""
        with open(config_path) as f:
            return yaml.safe_load(f)

    def _build_detector_list(self) -> List[Dict]:
        """Build list of enabled detectors from config."""
        detectors = []
        config_detectors = self.config.get('detectors', {})

        for phase in ['phase_1_green', 'phase_2_orange', 'phase_3_purple']:
            phase_detectors = config_detectors.get(phase, {})
            for name, config in phase_detectors.items():
                if config.get('enabled', False):
                    detectors.append({
                        'name': name,
                        'weight': config.get('weight', 0),
                        'params': config.get('params', {}),
                        'phase': phase,
                        'func': self.registry.get_detector(name)
                    })

        return detectors

    def evaluate_rules(self, event: pd.Series, context: Dict) -> Tuple[float, Dict]:
        """
        Evaluate all enabled detectors for a single event.

        Args:
            event: Series with columns: timestamp, source_ip, username, status, etc.
            context: Dictionary with detector-specific context variables

        Returns:
            Tuple of (rules_score, details) where rules_score is normalized to [0, 1]
        """
        detector_scores = {}
        fired_detectors = []

        for detector in self.detectors:
            name = detector['name']
            func = detector['func']
            params = detector['params']

            if func is None:
                logger.warning(f"Detector {name} not found in registry")
                continue

            try:
                score = func(event, context, params)
                detector_scores[name] = score
                if score > 0:
                    fired_detectors.append(name)
            except Exception as e:
                logger.error(f"Error evaluating detector {name}: {e}")
                detector_scores[name] = 0.0

        if not self.detectors:
            return 0.0, {'detector_scores': {}, 'fired_detectors': [], 'weighted_score': 0.0}

        weighted_score = sum(
            detector_scores.get(d['name'], 0) * d['weight'] / self.total_weight
            for d in self.detectors
        ) if self.total_weight > 0 else 0.0

        details = {
            'detector_scores': detector_scores,
            'fired_detectors': fired_detectors,
            'weighted_score': min(weighted_score, 1.0),
            'active_detectors': len(self.detectors),
            'detectors_by_phase': self._group_by_phase()
        }

        return min(weighted_score, 1.0), details

    def _group_by_phase(self) -> Dict[str, List[str]]:
        """Group active detectors by phase."""
        by_phase = {'phase_1_green': [], 'phase_2_orange': [], 'phase_3_purple': []}
        for detector in self.detectors:
            phase = detector['phase']
            by_phase[phase].append(detector['name'])
        return by_phase

    def get_rule_info(self) -> Dict:
        """Return information about all detectors."""
        return {
            'total_detectors': len(self.detectors),
            'active_by_phase': self._group_by_phase(),
            'detectors': [
                {
                    'name': d['name'],
                    'weight': d['weight'],
                    'phase': d['phase'],
                    'params': d['params']
                }
                for d in self.detectors
            ]
        }


class HybridDecisionLayer:
    """
    Combines ML ensemble scores with explicit rules.
    Final anomaly score: s_final = 0.7 × s_ML + 0.3 × s_rules

    This hybrid approach:
    - Leverages ML for complex pattern detection (70%)
    - Guarantees detection of critical patterns via rules (30%)
    - Maintains interpretability through explicit rule documentation
    """

    def __init__(self, ml_weight: float = 0.7, rules_weight: float = 0.3):
        """
        Initialize hybrid decision layer.

        Args:
            ml_weight: Weight for ML ensemble score (default: 0.7)
            rules_weight: Weight for rules score (default: 0.3)
        """
        assert abs(ml_weight + rules_weight - 1.0) < 1e-6, "Weights must sum to 1.0"

        self.ml_weight = ml_weight
        self.rules_weight = rules_weight
        self.rules_engine = AuthenticationRulesEngine()
        self.threshold = 0.5

    def make_decision(self, ml_score: float, event: pd.Series,
                     context: Dict) -> Tuple[int, Dict]:
        """
        Make final anomaly classification decision.

        Args:
            ml_score: Score from ML ensemble, in [0, 1]
            event: Event being classified
            context: Historical context for explicit rules

        Returns:
            Tuple of (prediction, explanation)
            prediction: 0 (normal) or 1 (anomaly)
            explanation: Dict with scores, rule firings, and reasoning
        """
        # Get rule score
        rules_score, rule_details = self.rules_engine.evaluate_rules(event, context)

        # Combine scores
        final_score = (self.ml_weight * ml_score +
                      self.rules_weight * rules_score)

        # Classify
        prediction = 1 if final_score > self.threshold else 0

        explanation = {
            'ml_score': ml_score,
            'rules_score': rules_score,
            'final_score': final_score,
            'threshold': self.threshold,
            'prediction': prediction,
            'decision_reasoning': self._explain_decision(
                ml_score, rules_score, final_score, rule_details, prediction
            ),
            'rule_details': rule_details,
            'weights': {
                'ml_weight': self.ml_weight,
                'rules_weight': self.rules_weight
            }
        }

        return prediction, explanation

    def _explain_decision(self, ml_score: float, rules_score: float,
                         final_score: float, rule_details: Dict,
                         prediction: int) -> str:
        """Generate human-readable explanation for decision."""
        explanation_parts = []

        if prediction == 1:
            explanation_parts.append(f"🚨 ANOMALY DETECTED (score: {final_score:.3f})")
        else:
            explanation_parts.append(f"✓ Normal activity (score: {final_score:.3f})")

        explanation_parts.append(
            f"\nScore Breakdown:\n"
            f"  ML Ensemble:      {ml_score:.3f} × {self.ml_weight} = {ml_score * self.ml_weight:.3f}\n"
            f"  Detectors:        {rules_score:.3f} × {self.rules_weight} = {rules_score * self.rules_weight:.3f}\n"
            f"  Final Score:      {final_score:.3f} (threshold: {self.threshold})"
        )

        if rule_details.get('fired_detectors'):
            explanation_parts.append(f"\nFired Detectors:")
            for detector in rule_details['fired_detectors']:
                score = rule_details['detector_scores'].get(detector, 0)
                explanation_parts.append(f"  • {detector}: {score:.3f}")
        else:
            explanation_parts.append("\nNo detectors fired.")

        return "\n".join(explanation_parts)

    def set_threshold(self, threshold: float) -> None:
        """Update decision threshold."""
        if not 0 <= threshold <= 1:
            raise ValueError("Threshold must be in [0, 1]")
        self.threshold = threshold
        logger.info(f"Hybrid decision threshold updated to {threshold}")

    def get_config(self) -> Dict:
        """Return hybrid layer configuration."""
        return {
            'ml_weight': self.ml_weight,
            'rules_weight': self.rules_weight,
            'detection_threshold': self.threshold,
            'rules_info': self.rules_engine.get_rule_info()
        }


if __name__ == '__main__':
    print("Hybrid Detector Framework Module")
    print("Combines ML scores (70%) with explicit detectors (30%)")
    try:
        engine = AuthenticationRulesEngine()
        info = engine.get_rule_info()
        print(f"\nActive Detectors: {info['total_detectors']}")
        by_phase = info['active_by_phase']
        print(f"  Phase 1 (GREEN): {len(by_phase['phase_1_green'])} detectors")
        print(f"  Phase 2 (ORANGE): {len(by_phase['phase_2_orange'])} detectors")
        print(f"  Phase 3 (PURPLE): {len(by_phase['phase_3_purple'])} detectors")
        if info['detectors']:
            print("\nDetector List:")
            for d in info['detectors']:
                print(f"  • {d['name']} ({d['phase']}, weight={d['weight']:.2f})")
    except Exception as e:
        print(f"Error loading detectors: {e}")
        print("Make sure config.yaml is in the same directory")
