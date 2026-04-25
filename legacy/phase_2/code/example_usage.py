"""
Complete Example: Training and Inference with Authentication Anomaly Detection
Demonstrates all phases of the refined proposal:
1. Feature Engineering
2. Model Training
3. Batch Inference
4. Hybrid Decision Making with Explainability
"""

import pandas as pd
import numpy as np
from datetime import datetime, timedelta
import json

# Import our modules
from preprocessing import AuthenticationFeatureEngineer
from models import AnomalyDetectionEnsemble
from hybrid_rules import HybridDecisionLayer


def generate_sample_logs(n_normal: int = 100, n_anomalies: int = 20) -> pd.DataFrame:
    """
    Generate sample authentication logs for demonstration.

    Args:
        n_normal: Number of normal login events
        n_anomalies: Number of anomalous events

    Returns:
        DataFrame with synthetic logs
    """
    events = []
    base_time = datetime(2024, 3, 15, 9, 0, 0)

    # Normal events: legitimate users logging in
    normal_users = ['alice@example.com', 'bob@example.com', 'charlie@example.com']
    normal_ips = ['192.168.1.100', '192.168.1.101', '203.0.113.45']

    for i in range(n_normal):
        user = np.random.choice(normal_users)
        ip = np.random.choice(normal_ips)
        timestamp = base_time + timedelta(seconds=i*30)

        events.append({
            'timestamp': timestamp.isoformat() + 'Z',
            'source_ip': ip,
            'username': user,
            'status': 'success',
            'user_agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64)',
            'geolocation': 'US'
        })

    # Anomalous events: attack patterns

    # 1. Brute-force attack (consecutive failures)
    for i in range(5):
        timestamp = base_time + timedelta(seconds=n_normal*30 + i*5)
        events.append({
            'timestamp': timestamp.isoformat() + 'Z',
            'source_ip': '198.51.100.50',
            'username': 'admin@example.com',
            'status': 'failure',
            'user_agent': 'curl/7.68.0',
            'geolocation': 'RU'
        })

    # 2. Credential compromise (failures → success)
    for i in range(8):
        timestamp = base_time + timedelta(seconds=n_normal*30 + 100 + i*3)
        events.append({
            'timestamp': timestamp.isoformat() + 'Z',
            'source_ip': '198.51.100.51',
            'username': 'alice@example.com',
            'status': 'failure' if i < 7 else 'success',
            'user_agent': 'Python-Requests/2.28.1',
            'geolocation': 'CN'
        })

    # 3. Account enumeration (rapid username switching)
    for i in range(10):
        timestamp = base_time + timedelta(seconds=n_normal*30 + 200 + i*0.5)
        events.append({
            'timestamp': timestamp.isoformat() + 'Z',
            'source_ip': '198.51.100.52',
            'username': f'user{i}@example.com',
            'status': 'failure',
            'user_agent': 'Python-Requests/2.28.1',
            'geolocation': 'IN'
        })

    # 4. Impossible travel (different geolocation)
    for i in range(2):
        timestamp = base_time + timedelta(seconds=n_normal*30 + 300 + i*60)
        events.append({
            'timestamp': timestamp.isoformat() + 'Z',
            'source_ip': '198.51.100.53' if i == 0 else '198.51.100.54',
            'username': 'bob@example.com',
            'status': 'success',
            'user_agent': 'Mozilla/5.0 (iPhone; CPU iPhone OS 17_3)',
            'geolocation': 'JP' if i == 0 else 'BR'
        })

    # 5. Device takeover (unknown user-agent)
    timestamp = base_time + timedelta(seconds=n_normal*30 + 400)
    events.append({
        'timestamp': timestamp.isoformat() + 'Z',
        'source_ip': '198.51.100.55',
        'username': 'charlie@example.com',
        'status': 'success',
        'user_agent': 'UnknownBot/1.0',
        'geolocation': 'US'
    })

    return pd.DataFrame(events)


def demonstrate_feature_engineering():
    """Demonstrate feature engineering phase."""
    print("\n" + "="*70)
    print("PHASE 1: FEATURE ENGINEERING")
    print("="*70)

    # Generate sample data
    logs = generate_sample_logs(n_normal=100, n_anomalies=20)
    print(f"\nGenerated {len(logs)} authentication events")
    print(f"\nSample events:")
    print(logs[['timestamp', 'source_ip', 'username', 'status']].head(10).to_string())

    # Engineer features
    engineer = AuthenticationFeatureEngineer()
    features = engineer.engineer_features(logs)

    print(f"\n✓ Engineered {features.shape[1]} features")
    print(f"\nFeature names:")
    for i, name in enumerate(engineer.feature_names, 1):
        print(f"  {i:2d}. {name}")

    print(f"\nFeature statistics (first 5 samples):")
    print(features.iloc[:5].to_string())

    return logs, features


def demonstrate_model_training(features):
    """Demonstrate model training phase."""
    print("\n" + "="*70)
    print("PHASE 2: MODEL TRAINING")
    print("="*70)

    # Split data
    split_idx = int(len(features) * 0.8)
    X_train = features.iloc[:split_idx].values.astype(np.float32)
    X_test = features.iloc[split_idx:].values.astype(np.float32)

    print(f"\nTraining set: {len(X_train)} samples")
    print(f"Test set: {len(X_test)} samples")

    # Train ensemble
    print("\nTraining ensemble...")
    ensemble = AnomalyDetectionEnsemble(feature_dim=14)

    # Note: For demonstration, we'll use a small number of epochs
    metrics = ensemble.train(
        X_train,
        batch_size=16,
        epochs=3,  # Reduced for demo speed
        validation_split=0.2
    )

    print(f"\n✓ Training completed")
    print(f"  Isolation Forest: Trained")
    print(f"  LSTM Autoencoder: Trained (final loss: {metrics['lstm_loss_final']:.6f})")
    print(f"  One-Class SVM: Trained")

    return ensemble


def demonstrate_inference(ensemble, features, logs):
    """Demonstrate inference and anomaly detection."""
    print("\n" + "="*70)
    print("PHASE 3: ANOMALY DETECTION")
    print("="*70)

    # Get ML scores
    X = features.values.astype(np.float32)
    scores, components = ensemble.predict(X, return_components=True)

    print(f"\nML Ensemble Scores (first 10):")
    for i in range(min(10, len(scores))):
        print(f"  Event {i+1}: {scores[i]:.4f} "
              f"(IF:{components['isolation_forest'][i]:.3f}, "
              f"LSTM:{components['lstm_autoencoder'][i]:.3f}, "
              f"SVM:{components['one_class_svm'][i]:.3f})")

    # Hybrid decision making
    hybrid_layer = HybridDecisionLayer(ml_weight=0.7, rules_weight=0.3)

    print(f"\n" + "-"*70)
    print("HYBRID DECISIONS (ML 70% + Rules 30%)")
    print("-"*70)

    detected_anomalies = []

    for idx in range(len(logs)):
        event = logs.iloc[idx]
        context = {
            'consecutive_failures': components['isolation_forest'][idx] * 10,
            'failure_velocity': components['isolation_forest'][idx] * 10,
            'username_diversity_1h': features.iloc[idx]['username_diversity_ratio'] * 50,
            'failures_before_success': features.iloc[idx]['failed_then_success_pattern'] * 10,
            'geographic_impossibility': features.iloc[idx]['geographic_impossibility'],
            'device_fingerprint_mismatch': features.iloc[idx]['device_fingerprint_mismatch'],
            'anomalous_source_after_success': features.iloc[idx]['anomalous_source_after_success'],
            'rapid_account_changes': features.iloc[idx]['rapid_account_changes'],
            'time_since_last_location': 3600,
            'is_new_device': features.iloc[idx]['device_fingerprint_mismatch'] > 0.5
        }

        prediction, explanation = hybrid_layer.make_decision(scores[idx], event, context)

        if prediction == 1:
            detected_anomalies.append({
                'index': idx,
                'username': event['username'],
                'source_ip': event['source_ip'],
                'score': explanation['final_score'],
                'ml_score': scores[idx],
                'rules_score': explanation['rules_score'],
                'fired_rules': explanation['rule_details']['fired_rules']
            })

    # Display detected anomalies
    print(f"\n✓ Detected {len(detected_anomalies)} anomalies")
    print(f"\nAnomaly Details:")

    for i, anomaly in enumerate(detected_anomalies[:5], 1):
        print(f"\n{i}. Event #{anomaly['index']}")
        print(f"   User: {anomaly['username']}")
        print(f"   Source IP: {anomaly['source_ip']}")
        print(f"   Final Score: {anomaly['score']:.4f}")
        print(f"     └─ ML Score: {anomaly['ml_score']:.4f} × 0.70 = {anomaly['ml_score']*0.7:.4f}")
        print(f"     └─ Rules Score: {anomaly['rules_score']:.4f} × 0.30 = {anomaly['rules_score']*0.3:.4f}")
        if anomaly['fired_rules']:
            print(f"   Fired Rules: {', '.join(anomaly['fired_rules'])}")

    return hybrid_layer


def demonstrate_score_distribution(ensemble, features):
    """Show score distribution analysis."""
    print("\n" + "="*70)
    print("PHASE 4: SCORE DISTRIBUTION ANALYSIS")
    print("="*70)

    X = features.values.astype(np.float32)
    scores, components = ensemble.predict(X, return_components=True)

    print(f"\nAnomaloy Score Statistics:")
    print(f"  Mean:            {np.mean(scores):.4f}")
    print(f"  Median:          {np.median(scores):.4f}")
    print(f"  Std Dev:         {np.std(scores):.4f}")
    print(f"  Min:             {np.min(scores):.4f}")
    print(f"  Max:             {np.max(scores):.4f}")
    print(f"  95th percentile: {np.percentile(scores, 95):.4f}")
    print(f"  99th percentile: {np.percentile(scores, 99):.4f}")

    print(f"\nModel Contributions:")
    if_mean = np.mean(components['isolation_forest'])
    lstm_mean = np.mean(components['lstm_autoencoder'])
    svm_mean = np.mean(components['one_class_svm'])

    print(f"  Isolation Forest: {if_mean:.4f} × 0.35 = {if_mean * 0.35:.4f}")
    print(f"  LSTM Autoencoder: {lstm_mean:.4f} × 0.45 = {lstm_mean * 0.45:.4f}")
    print(f"  One-Class SVM:    {svm_mean:.4f} × 0.20 = {svm_mean * 0.20:.4f}")
    print(f"  Total Contribution: {if_mean * 0.35 + lstm_mean * 0.45 + svm_mean * 0.20:.4f}")

    # Detection rate at different thresholds
    print(f"\nDetection Rates at Different Thresholds:")
    for threshold in [0.3, 0.4, 0.5, 0.6, 0.7]:
        detections = (scores > threshold).sum()
        rate = detections / len(scores)
        print(f"  Threshold {threshold}: {detections:3d} detections ({rate:.1%})")


def main():
    """Run complete demonstration."""
    print("\n" + "█"*70)
    print("█  Authentication Anomaly Detection - Complete Demonstration")
    print("█  Refined Proposal Implementation")
    print("█"*70)

    # Phase 1: Feature Engineering
    logs, features = demonstrate_feature_engineering()

    # Phase 2: Training
    ensemble = demonstrate_model_training(features)

    # Phase 3: Inference
    hybrid_layer = demonstrate_inference(ensemble, features, logs)

    # Phase 4: Analysis
    demonstrate_score_distribution(ensemble, features)

    # Summary
    print("\n" + "="*70)
    print("DEMONSTRATION COMPLETE")
    print("="*70)
    print("\nKey Takeaways:")
    print("  ✓ 14 authentication-specific features engineered")
    print("  ✓ Hybrid ensemble trained (IF, LSTM, SVM)")
    print("  ✓ Anomalies detected with full explainability")
    print("  ✓ ML + Rules hybrid decision layer in action")
    print("\nNext Steps:")
    print("  1. Train on your actual authentication logs")
    print("     python train.py --data-path your_logs.csv")
    print("  2. Deploy the API")
    print("     python -m uvicorn api:app --port 8000")
    print("  3. Monitor authentication events in real-time")
    print("\nFor more information, see README.md")
    print("="*70 + "\n")


if __name__ == '__main__':
    main()
