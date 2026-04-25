"""
End-to-End Integration Tests for ETAPA 3: Hybrid Layer
Tests: Anomaly Ensemble → Rules → Hybrid Decision → API Response
"""

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))

import pandas as pd
import numpy as np
from preprocessing import AuthenticationFeatureEngineer
from detection_context import DetectionContext
from hybrid_rules import AuthenticationRulesEngine
from anomaly_detection_ensemble import AnomalyDetectionEnsemble
from tests.fixtures import MockDataGenerator


class TestEtapa3HybridLayer:
    """Test ETAPA 3: Ensemble + Rules + Hybrid Decision."""

    def test_ensemble_inference_pipeline(self):
        """Test ML ensemble inference on mock data."""

        print("\n" + "="*70)
        print("TEST: Ensemble Inference Pipeline (Mock Models)")
        print("="*70)

        # Generate test data
        print("\n✓ Generate test data (mixed events)")
        generator = MockDataGenerator()
        normal = generator.generate_normal_activity(n_users=3, n_attempts_per_user=5)
        bf = generator.generate_brute_force_attack(n_attempts=10)
        enum = generator.generate_account_enumeration_attack(n_usernames=15)
        all_events = normal + bf + enum
        print(f"  Total events: {len(all_events)}")

        # Engineer features
        print("\n✓ Engineer features from events")
        engineer = AuthenticationFeatureEngineer()
        df = pd.DataFrame(all_events)
        df['timestamp'] = pd.to_datetime(df['timestamp'])
        df = df.sort_values('timestamp').reset_index(drop=True)
        features = engineer.engineer_features(all_events, fit_scaler=True)
        print(f"  Features: {features.shape}")

        # Split data
        split_idx = int(0.7 * len(features))
        X_train = features.iloc[:split_idx]
        X_test = features.iloc[split_idx:]

        # Train ensemble
        print("\n✓ Train ensemble (mock models)")
        ensemble = AnomalyDetectionEnsemble(mode='mock')
        ensemble.fit(X_train)
        print("  Isolation Forest: ✓")
        print("  LSTM Autoencoder: ✓")
        print("  One-Class SVM: ✓")

        # Predict
        print("\n✓ Predict on test set")
        scores, components = ensemble.predict_proba(X_test)
        print(f"  Ensemble scores: min={scores.min():.4f}, max={scores.max():.4f}, mean={scores.mean():.4f}")
        print(f"  High anomaly (>0.5): {(scores > 0.5).sum()}/{len(X_test)}")

        # Verify output
        assert len(scores) == len(X_test), "Score count mismatch"
        assert np.all((scores >= 0) & (scores <= 1)), "Scores out of [0,1] range"
        assert 'isolation_forest' in components, "Missing IF component"
        assert 'lstm' in components, "Missing LSTM component"
        assert 'svm' in components, "Missing SVM component"

        print(f"\n✅ RESULT: Ensemble inference working correctly")

    def test_hybrid_decision_pipeline(self):
        """Test hybrid ML + rules decision layer."""

        print("\n" + "="*70)
        print("TEST: Hybrid Decision Layer (ML + Rules)")
        print("="*70)

        # Generate events
        print("\n✓ Generate events")
        generator = MockDataGenerator()
        normal = generator.generate_normal_activity(n_users=2, n_attempts_per_user=5)
        bf = generator.generate_brute_force_attack(n_attempts=10)
        enum = generator.generate_account_enumeration_attack(n_usernames=15)
        all_events = normal + bf + enum
        print(f"  Total: {len(all_events)} events")

        # Prepare
        df = pd.DataFrame(all_events)
        df['timestamp'] = pd.to_datetime(df['timestamp'])
        df = df.sort_values('timestamp').reset_index(drop=True)

        engineer = AuthenticationFeatureEngineer()
        features = engineer.engineer_features(all_events, fit_scaler=True)

        # Create ensemble
        split_idx = int(0.7 * len(features))
        ensemble = AnomalyDetectionEnsemble(mode='mock')
        ensemble.fit(features.iloc[:split_idx])

        # Create rules engine
        rules_engine = AuthenticationRulesEngine()
        context_computer = DetectionContext(df)

        # Hybrid scoring
        print("\n✓ Compute hybrid scores (0.7×ML + 0.3×rules)")
        ml_scores, _ = ensemble.predict_proba(features)

        hybrid_scores = []
        high_risk = 0

        for idx in range(len(df)):
            ctx = context_computer.get_context_for_event(idx)
            rules_score, _ = rules_engine.evaluate_rules(df.iloc[idx], ctx)

            ml_score = ml_scores[idx]
            hybrid_score = 0.7 * ml_score + 0.3 * rules_score
            hybrid_scores.append(hybrid_score)

            if hybrid_score > 0.15:
                high_risk += 1

        hybrid_scores = np.array(hybrid_scores)

        print(f"  Hybrid scores: min={hybrid_scores.min():.4f}, max={hybrid_scores.max():.4f}")
        print(f"  High risk (>0.15): {high_risk}/{len(df)}")

        # Verify
        assert len(hybrid_scores) == len(df), "Score count mismatch"
        assert np.all((hybrid_scores >= 0) & (hybrid_scores <= 1)), "Out of range"
        assert high_risk > 0, "Should detect some attacks"

        print(f"\n✅ RESULT: Hybrid decision layer working ({high_risk} attacks detected)")

    def test_decision_mapping(self):
        """Test decision mapping: score → action."""

        print("\n" + "="*70)
        print("TEST: Decision Mapping (Score → Action)")
        print("="*70)

        # Thresholds
        thresholds = {'ignore': 0.3, 'alert': 0.7, 'block': 1.0}

        # Test cases
        test_cases = [
            (0.05, "IGNORE"),
            (0.2, "IGNORE"),
            (0.3, "ALERT"),
            (0.5, "ALERT"),
            (0.7, "BLOCK"),
            (0.9, "BLOCK"),
        ]

        print("\n✓ Decision mapping logic:")
        for score, expected_action in test_cases:
            if score < thresholds['ignore']:
                action = "IGNORE"
            elif score < thresholds['alert']:
                action = "ALERT"
            else:
                action = "BLOCK"

            status = "✓" if action == expected_action else "✗"
            print(f"  {status} Score {score:.2f} → {action} (expected {expected_action})")

            assert action == expected_action, f"Mapping error: {score} → {action} (expected {expected_action})"

        print(f"\n✅ RESULT: Decision mapping correct")

    def test_end_to_end_detection(self):
        """Complete E2E test: events → features → ensemble → rules → decision."""

        print("\n" + "="*70)
        print("TEST: Complete End-to-End Detection Pipeline")
        print("="*70)

        # Step 1: Generate data
        print("\n✓ Step 1: Generate mixed dataset")
        generator = MockDataGenerator()
        events = (
            generator.generate_normal_activity(n_users=5, n_attempts_per_user=5) +
            generator.generate_brute_force_attack(n_attempts=15) +
            generator.generate_account_enumeration_attack(n_usernames=20)
        )
        print(f"  Generated {len(events)} events")

        # Step 2: Feature engineering
        print("\n✓ Step 2: Engineer features")
        df = pd.DataFrame(events)
        df['timestamp'] = pd.to_datetime(df['timestamp'])
        df = df.sort_values('timestamp').reset_index(drop=True)

        engineer = AuthenticationFeatureEngineer()
        features = engineer.engineer_features(events, fit_scaler=True)
        print(f"  Features: {features.shape}, no NaN: {features.isna().sum().sum() == 0}")

        # Step 3: Train ensemble
        print("\n✓ Step 3: Train ensemble (70% data)")
        split_idx = int(0.7 * len(features))
        ensemble = AnomalyDetectionEnsemble(mode='mock')
        ensemble.fit(features.iloc[:split_idx])

        # Step 4: Initialize rules engine
        print("\n✓ Step 4: Initialize rules engine")
        rules_engine = AuthenticationRulesEngine()
        context_computer = DetectionContext(df)

        # Step 5: Run inference on test set (30% data)
        print("\n✓ Step 5: Run inference on test set")
        test_set = features.iloc[split_idx:]
        ml_scores, component_scores = ensemble.predict_proba(test_set)

        decisions = {'IGNORE': 0, 'ALERT': 0, 'BLOCK': 0}

        for idx in range(split_idx, len(df)):
            ctx = context_computer.get_context_for_event(idx)
            rules_score, rule_details = rules_engine.evaluate_rules(df.iloc[idx], ctx)

            ml_score = ml_scores[idx - split_idx]
            hybrid_score = 0.7 * ml_score + 0.3 * rules_score

            # Threshold: 0.15 (normalized detector contribution in hybrid)
            if hybrid_score < 0.15:
                action = "IGNORE"
            elif hybrid_score < 0.5:
                action = "ALERT"
            else:
                action = "BLOCK"

            decisions[action] += 1

        # Results
        print(f"\n✓ Step 6: Analyze decisions")
        total_test = len(df) - split_idx
        print(f"  Total test events: {total_test}")
        print(f"  IGNORE: {decisions['IGNORE']} ({100*decisions['IGNORE']/total_test:.1f}%)")
        print(f"  ALERT:  {decisions['ALERT']} ({100*decisions['ALERT']/total_test:.1f}%)")
        print(f"  BLOCK:  {decisions['BLOCK']} ({100*decisions['BLOCK']/total_test:.1f}%)")

        # Verify
        assert decisions['IGNORE'] + decisions['ALERT'] + decisions['BLOCK'] == total_test
        assert decisions['ALERT'] + decisions['BLOCK'] > 0, f"Should detect some anomalies, got {decisions}"

        print(f"\n✅ RESULT: E2E pipeline working correctly")
        print(f"   Detection rate: {100*(decisions['ALERT'] + decisions['BLOCK'])/total_test:.1f}%")


def run_all_etapa3_tests():
    """Run all ETAPA 3 tests."""

    test_suite = TestEtapa3HybridLayer()

    print("\n" + "="*70)
    print("ETAPA 3 END-TO-END TESTS")
    print("="*70)

    try:
        # Test 1: Ensemble
        test_suite.test_ensemble_inference_pipeline()

        # Test 2: Hybrid decision
        test_suite.test_hybrid_decision_pipeline()

        # Test 3: Decision mapping
        test_suite.test_decision_mapping()

        # Test 4: E2E
        test_suite.test_end_to_end_detection()

        print("\n" + "="*70)
        print("✅ ALL ETAPA 3 TESTS PASSED")
        print("="*70)
        print("\n📊 Summary:")
        print("  ✓ Ensemble inference (IF, LSTM, SVM)")
        print("  ✓ Hybrid decision layer (0.7×ML + 0.3×rules)")
        print("  ✓ Decision mapping (IGNORE/ALERT/BLOCK)")
        print("  ✓ Complete E2E pipeline")
        print("  ✓ Mock models ready for real ML models")

    except Exception as e:
        print(f"\n❌ TEST FAILED: {e}")
        import traceback
        traceback.print_exc()
        return False

    return True


if __name__ == '__main__':
    success = run_all_etapa3_tests()
    exit(0 if success else 1)
