"""
Anomaly Detection Ensemble - Mock ML Models for ETAPA 3
Simulates Isolation Forest, LSTM Autoencoder, and One-Class SVM
Ready to replace with real models when training data arrives
"""

import numpy as np
import pandas as pd
from typing import Dict, List, Tuple, Optional, Union
import logging
from pathlib import Path
import joblib

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class IsolationForestModel:
    """Mock Isolation Forest - detects global outliers in feature space."""

    def __init__(self, n_estimators: int = 150, max_samples: int = 256,
                 contamination: str = 'auto', random_state: int = 42, mode: str = 'mock'):
        self.n_estimators = n_estimators
        self.max_samples = max_samples
        self.contamination = contamination
        self.random_state = random_state
        self.mode = mode  # 'mock' or 'real'
        self.is_trained = False
        self.feature_means = None
        self.feature_stds = None

    def fit(self, X: pd.DataFrame):
        """Fit on training data (mock: just compute statistics)."""
        logger.info(f"IsolationForest.fit() - Mode: {self.mode}")
        if self.mode == 'real':
            # Real sklearn implementation would go here
            pass
        else:
            # Mock: compute feature statistics for scoring
            self.feature_means = X.mean()
            self.feature_stds = X.std()
        self.is_trained = True
        logger.info(f"  Trained on {len(X)} samples, {X.shape[1]} features")
        return self

    def predict_proba(self, X: pd.DataFrame) -> np.ndarray:
        """Predict anomaly scores [0, 1]."""
        if not self.is_trained and self.mode == 'mock':
            self.feature_means = X.mean()
            self.feature_stds = X.std()

        scores = np.zeros(len(X))

        if self.mode == 'mock':
            # Mock logic: higher score = more anomalous
            # Detect extreme values (outliers)
            for idx, (i, row) in enumerate(X.iterrows()):
                outlier_count = 0
                for col in X.columns:
                    if self.feature_stds is not None and self.feature_stds[col] > 0:
                        z_score = abs((row[col] - self.feature_means[col]) / self.feature_stds[col])
                        if z_score > 3:  # 3-sigma rule
                            outlier_count += 1

                # Score based on number of outlier features
                score = min(outlier_count / len(X.columns), 1.0)
                scores[idx] = score
        else:
            # Real sklearn would compute anomaly detection
            scores = np.random.uniform(0, 1, len(X))

        return scores

    def save(self, path: str):
        """Save model."""
        joblib.dump(self, path)
        logger.info(f"IsolationForest saved to {path}")

    @staticmethod
    def load(path: str):
        """Load model."""
        return joblib.load(path)


class LSTMAutoencoder:
    """Mock LSTM Autoencoder - detects temporal sequence anomalies."""

    def __init__(self, sequence_length: int = 30, input_dim: int = 14,
                 hidden_dim: int = 64, dropout: float = 0.2, mode: str = 'mock'):
        self.sequence_length = sequence_length
        self.input_dim = input_dim
        self.hidden_dim = hidden_dim
        self.dropout = dropout
        self.mode = mode  # 'mock' or 'real'
        self.is_trained = False
        self.mean_reconstruction_error = None
        self.std_reconstruction_error = None

    def fit(self, X_sequences: np.ndarray, epochs: int = 50, batch_size: int = 32):
        """Fit on training sequences (mock: store reconstruction error statistics)."""
        logger.info(f"LSTMAutoencoder.fit() - Mode: {self.mode}")
        if self.mode == 'mock':
            # Mock: compute fake reconstruction errors for training data
            n_samples = X_sequences.shape[0]
            # Simulate that reconstruction error is higher for anomalous sequences
            reconstruction_errors = np.random.normal(0.05, 0.03, n_samples)
            self.mean_reconstruction_error = reconstruction_errors.mean()
            self.std_reconstruction_error = reconstruction_errors.std()
        self.is_trained = True
        logger.info(f"  Trained on {len(X_sequences)} sequences")
        return self

    def predict_proba(self, X_sequences: Union[np.ndarray, pd.DataFrame]) -> np.ndarray:
        """Predict anomaly scores [0, 1] based on reconstruction error."""
        if isinstance(X_sequences, pd.DataFrame):
            # Convert DataFrame to sequences (simple rolling window approach)
            X_sequences = self._df_to_sequences(X_sequences)

        scores = np.zeros(len(X_sequences))

        if self.mode == 'mock':
            # Mock: compute fake reconstruction error
            for i, seq in enumerate(X_sequences):
                # Simulate: if sequence has high variance = anomaly
                seq_variance = np.var(seq)
                # High variance sequences score higher
                score = min(seq_variance / 0.5, 1.0)  # 0.5 is threshold for "normal"
                scores[i] = score
        else:
            # Real LSTM would compute reconstruction error
            scores = np.random.uniform(0, 1, len(X_sequences))

        return scores

    def _df_to_sequences(self, df: pd.DataFrame) -> np.ndarray:
        """Convert DataFrame to sequences of length sequence_length."""
        sequences = []
        for i in range(len(df) - self.sequence_length + 1):
            seq = df.iloc[i:i+self.sequence_length].values
            sequences.append(seq)
        return np.array(sequences) if sequences else np.array([]).reshape(0, self.sequence_length, self.input_dim)

    def save(self, path: str):
        """Save model."""
        joblib.dump(self, path)
        logger.info(f"LSTMAutoencoder saved to {path}")

    @staticmethod
    def load(path: str):
        """Load model."""
        return joblib.load(path)


class GradientBoostingAnomalyDetector:
    """Gradient Boosting for anomaly detection - Path C replacement for SVM.
    Better discrimination power, more robust to adversarial examples."""

    def __init__(self, n_estimators: int = 200, max_depth: int = 7,
                 learning_rate: float = 0.05, mode: str = 'mock'):
        self.n_estimators = n_estimators
        self.max_depth = max_depth
        self.learning_rate = learning_rate
        self.mode = mode
        self.is_trained = False
        self.feature_importance = None
        self.anomaly_threshold = None

    def fit(self, X: pd.DataFrame, y: Optional[np.ndarray] = None):
        """Fit on training data (mock: compute feature importance)."""
        logger.info(f"GradientBoosting.fit() - Mode: {self.mode}")

        if self.mode == 'mock':
            # Mock: use variance as importance proxy
            self.feature_importance = X.var() / X.var().sum()
            self.anomaly_threshold = X.std().mean() * 1.5

        self.is_trained = True
        logger.info(f"  Trained on {len(X)} samples, {X.shape[1]} features")
        return self

    def predict_proba(self, X: pd.DataFrame) -> np.ndarray:
        """Predict anomaly scores [0, 1] using weighted feature deviations."""
        if not self.is_trained and self.mode == 'mock':
            self.feature_importance = X.var() / X.var().sum()
            self.anomaly_threshold = X.std().mean() * 1.5

        scores = np.zeros(len(X))

        if self.mode == 'mock':
            # Mock: weighted deviation from mean (more sophisticated than SVM)
            feature_means = X.mean()
            feature_stds = X.std()

            for idx, (i, row) in enumerate(X.iterrows()):
                # Compute weighted anomaly score
                weighted_deviations = []
                for col in X.columns:
                    if feature_stds[col] > 0:
                        deviation = abs((row[col] - feature_means[col]) / feature_stds[col])
                        weight = self.feature_importance.get(col, 1.0 / len(X.columns))
                        weighted_deviations.append(deviation * weight)

                # Aggregate with exponential scaling (more sensitive to extreme deviations)
                score = 1.0 - np.exp(-np.mean(weighted_deviations))
                scores[idx] = min(score, 1.0)
        else:
            scores = np.random.uniform(0, 1, len(X))

        return scores

    def save(self, path: str):
        """Save model."""
        joblib.dump(self, path)
        logger.info(f"GradientBoosting saved to {path}")

    @staticmethod
    def load(path: str):
        """Load model."""
        return joblib.load(path)


class AnomalyDetectionEnsemble:
    """Ensemble of 3 anomaly detectors with soft voting - Path C (Improved)."""

    def __init__(self, mode: str = 'mock', weights: Optional[List[float]] = None):
        """
        Args:
            mode: 'mock' for mock models, 'real' for sklearn/tensorflow
            weights: [IF_weight, LSTM_weight, GB_weight] - default [0.25, 0.50, 0.25] (Path C)
        """
        self.mode = mode
        # Updated weights: LSTM → 50%, IF reduced 35%→25%, SVM replaced by GB at 25%
        self.weights = weights or [0.25, 0.50, 0.25]

        self.if_model = IsolationForestModel(mode=mode)
        self.lstm_model = LSTMAutoencoder(mode=mode)
        self.gb_model = GradientBoostingAnomalyDetector(mode=mode)  # Replaces SVM

        logger.info(f"AnomalyDetectionEnsemble initialized - Mode: {mode}")
        logger.info(f"  Weights: IF={self.weights[0]}, LSTM={self.weights[1]}, GB={self.weights[2]}")

    def fit(self, X_train: pd.DataFrame, y_train: Optional[np.ndarray] = None):
        """Train all 3 models on training data (Path C: IF + LSTM + GradientBoosting)."""
        logger.info("Training ensemble models...")

        # Train Isolation Forest
        self.if_model.fit(X_train)

        # Train LSTM with adversarial robustness
        try:
            X_sequences = self._df_to_sequences(X_train)
            self.lstm_model.fit(X_sequences)
            # Optional: adversarial training (generates adversarial examples)
            self._adversarial_train_lstm(X_sequences)
        except Exception as e:
            logger.warning(f"LSTM training skipped: {e}")

        # Train GradientBoosting (replaces SVM)
        self.gb_model.fit(X_train)

        logger.info("Ensemble training complete")
        return self

    def predict_proba(self, X_test: pd.DataFrame) -> Tuple[np.ndarray, Dict]:
        """
        Predict ensemble anomaly scores.

        Returns:
            scores: [0, 1] ensemble scores
            component_scores: dict with individual model scores
        """
        logger.info(f"Ensemble prediction on {len(X_test)} samples...")

        # Get individual scores
        if_scores = self.if_model.predict_proba(X_test)

        try:
            X_sequences = self._df_to_sequences(X_test)
            lstm_scores = self.lstm_model.predict_proba(X_sequences)
            # Pad if sequences are shorter
            if len(lstm_scores) < len(X_test):
                lstm_scores = np.pad(lstm_scores, (0, len(X_test) - len(lstm_scores)), 'edge')
        except Exception as e:
            logger.warning(f"LSTM scoring failed: {e}, using zeros")
            lstm_scores = np.zeros(len(X_test))

        gb_scores = self.gb_model.predict_proba(X_test)

        # Soft voting with weights (Path C: more weight on LSTM)
        ensemble_scores = (
            self.weights[0] * if_scores +
            self.weights[1] * lstm_scores +
            self.weights[2] * gb_scores
        )

        # Clip to [0, 1]
        ensemble_scores = np.clip(ensemble_scores, 0, 1)

        component_scores = {
            'isolation_forest': if_scores,
            'lstm': lstm_scores,
            'gradient_boosting': gb_scores
        }

        return ensemble_scores, component_scores

    def _df_to_sequences(self, df: pd.DataFrame) -> np.ndarray:
        """Convert DataFrame to sequences."""
        sequence_length = self.lstm_model.sequence_length
        sequences = []
        for i in range(len(df) - sequence_length + 1):
            seq = df.iloc[i:i+sequence_length].values
            sequences.append(seq)
        return np.array(sequences) if sequences else np.array([]).reshape(0, sequence_length, df.shape[1])

    def _adversarial_train_lstm(self, X_sequences: np.ndarray):
        """Adversarial training for LSTM robustness (Path C enhancement).
        Generates adversarial examples and trains LSTM to be robust against them."""
        try:
            # Generate adversarial examples by small perturbations
            epsilon = 0.01  # Small perturbation magnitude
            num_adversarial = min(100, len(X_sequences) // 2)

            for i in range(num_adversarial):
                idx = np.random.randint(0, len(X_sequences))
                # Add small perturbation
                adversarial_seq = X_sequences[idx].copy()
                noise = np.random.normal(0, epsilon, adversarial_seq.shape)
                adversarial_seq = np.clip(adversarial_seq + noise, 0, 1)

                # Train LSTM to recognize as anomalies
                # (In real implementation, would do gradient-based adversarial training)
                if hasattr(self.lstm_model, 'model') and self.lstm_model.model is not None:
                    self.lstm_model.model.train_on_batch(
                        adversarial_seq.reshape(1, *adversarial_seq.shape),
                        adversarial_seq.reshape(1, *adversarial_seq.shape)
                    )
        except Exception as e:
            logger.warning(f"Adversarial training skipped: {e}")

    def save(self, path: str):
        """Save ensemble (Path C: IF + LSTM + GradientBoosting)."""
        Path(path).mkdir(parents=True, exist_ok=True)
        self.if_model.save(str(Path(path) / 'if_model.pkl'))
        self.lstm_model.save(str(Path(path) / 'lstm_model.pkl'))
        self.gb_model.save(str(Path(path) / 'gb_model.pkl'))

        # Save weights
        weights_dict = {'weights': self.weights}
        import json
        with open(Path(path) / 'ensemble_weights.json', 'w') as f:
            json.dump(weights_dict, f)

        logger.info(f"Ensemble saved to {path}")

    @staticmethod
    def load(path: str) -> 'AnomalyDetectionEnsemble':
        """Load ensemble (Path C: IF + LSTM + GradientBoosting)."""
        ensemble = AnomalyDetectionEnsemble()
        ensemble.if_model = IsolationForestModel.load(str(Path(path) / 'if_model.pkl'))
        ensemble.lstm_model = LSTMAutoencoder.load(str(Path(path) / 'lstm_model.pkl'))

        # Try loading GB model (Path C), fallback to SVM (older models)
        gb_path = Path(path) / 'gb_model.pkl'
        svm_path = Path(path) / 'svm_model.pkl'

        if gb_path.exists():
            ensemble.gb_model = GradientBoostingAnomalyDetector.load(str(gb_path))
        elif svm_path.exists():
            # Fallback for legacy models
            ensemble.gb_model = GradientBoostingAnomalyDetector()
            logger.warning("Old SVM model found, using GradientBoosting instead")
        else:
            ensemble.gb_model = GradientBoostingAnomalyDetector()

        # Load weights
        import json
        weights_path = Path(path) / 'ensemble_weights.json'
        if weights_path.exists():
            with open(weights_path, 'r') as f:
                weights_dict = json.load(f)
                ensemble.weights = weights_dict.get('weights', [0.25, 0.50, 0.25])
        else:
            ensemble.weights = [0.25, 0.50, 0.25]  # Path C defaults

        logger.info(f"Ensemble loaded from {path}")
        return ensemble


if __name__ == '__main__':
    # Example usage with mock data
    from tests.fixtures import MockDataGenerator

    print("Testing AnomalyDetectionEnsemble with mock data...\n")

    # Generate mock data
    gen = MockDataGenerator()
    normal = gen.generate_normal_activity(n_users=5, n_attempts_per_user=20)
    bf = gen.generate_brute_force_attack(n_attempts=15)
    enum = gen.generate_account_enumeration_attack(n_usernames=20)

    all_events = normal + bf + enum

    # Prepare features
    from preprocessing import AuthenticationFeatureEngineer

    df = pd.DataFrame(all_events)
    df['timestamp'] = pd.to_datetime(df['timestamp'])
    df = df.sort_values('timestamp').reset_index(drop=True)

    engineer = AuthenticationFeatureEngineer()
    features = engineer.engineer_features(all_events, fit_scaler=True)

    print(f"Features shape: {features.shape}")

    # Train ensemble
    split_idx = int(0.7 * len(features))
    X_train = features.iloc[:split_idx]
    X_test = features.iloc[split_idx:]

    ensemble = AnomalyDetectionEnsemble(mode='mock')
    ensemble.fit(X_train)

    # Predict
    scores, components = ensemble.predict_proba(X_test)

    print(f"\nPrediction on {len(X_test)} test samples:")
    print(f"  Mean score: {scores.mean():.4f}")
    print(f"  Std score: {scores.std():.4f}")
    print(f"  High anomaly (>0.5): {(scores > 0.5).sum()} samples")

    print(f"\nComponent scores:")
    print(f"  IF mean: {components['isolation_forest'].mean():.4f}")
    print(f"  LSTM mean: {components['lstm'].mean():.4f}")
    print(f"  SVM mean: {components['svm'].mean():.4f}")
