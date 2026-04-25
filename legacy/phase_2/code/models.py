"""
Authentication Anomaly Detection - ML Models & Ensemble
Three-model soft voting ensemble for detection:
- Isolation Forest (α₁ = 0.35): Detects isolated patterns in feature space
- LSTM Autoencoder (α₂ = 0.45): Learns temporal feature sequences
- One-Class SVM (α₃ = 0.20): Local density estimation via RBF kernel
"""

import numpy as np
import pandas as pd
from typing import Tuple, Dict, List
import joblib
from sklearn.ensemble import IsolationForest
from sklearn.svm import OneClassSVM
from sklearn.preprocessing import StandardScaler
import tensorflow as tf
from tensorflow import keras
from tensorflow.keras import layers, Sequential
from tensorflow.keras.optimizers import Adam
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class LSTMAutoencoder(keras.Model):
    """
    LSTM Autoencoder for temporal anomaly detection.
    Learns to reconstruct normal authentication sequences;
    reconstruction error indicates anomalies.

    Architecture:
    - Encoder: 2-layer LSTM with GRU-like gating (128→64 dims)
    - Bottleneck: 32-dim latent space
    - Decoder: 2-layer LSTM (64→128 dims) + Dense output
    """

    def __init__(self, input_dim: int, latent_dim: int = 32):
        super().__init__()
        self.input_dim = input_dim
        self.latent_dim = latent_dim

        # Encoder: compress sequence to latent representation
        self.encoder = Sequential([
            layers.LSTM(128, activation='relu', input_shape=(None, input_dim),
                       return_sequences=True),
            layers.Dropout(0.2),
            layers.LSTM(64, activation='relu', return_sequences=False),
            layers.Dropout(0.2),
            layers.Dense(latent_dim, activation='relu', name='bottleneck')
        ])

        # Decoder: reconstruct sequence from latent representation
        self.decoder = Sequential([
            layers.RepeatVector(None),  # Will be set during call
            layers.LSTM(64, activation='relu', return_sequences=True),
            layers.Dropout(0.2),
            layers.LSTM(128, activation='relu', return_sequences=True),
            layers.Dropout(0.2),
            layers.TimeDistributed(layers.Dense(input_dim, activation='sigmoid'))
        ])

    def call(self, x, training=False):
        """Forward pass: encode and decode."""
        encoded = self.encoder(x, training=training)

        # RepeatVector to match input sequence length
        seq_len = tf.shape(x)[1]
        repeated = tf.repeat(tf.expand_dims(encoded, 1), seq_len, axis=1)

        decoded = self.decoder(repeated, training=training)
        return decoded

    def get_encoder(self):
        """Return encoder for inference."""
        return self.encoder


class AnomalyDetectionEnsemble:
    """
    Three-model soft voting ensemble for authentication anomaly detection.

    Models:
    1. Isolation Forest: Isolates anomalous points using random forests
       - Weight (α₁): 0.35 - detects feature space outliers
       - Output: anomaly score in [0, 1]

    2. LSTM Autoencoder: Learns normal sequence patterns
       - Weight (α₂): 0.45 - primary temporal detector
       - Output: reconstruction error normalized to [0, 1]

    3. One-Class SVM: RBF kernel for local density estimation
       - Weight (α₃): 0.20 - catches density-based anomalies
       - Output: decision function normalized to [0, 1]

    Final Score: s_final = α₁·s_IF + α₂·s_LSTM + α₃·s_SVM
    Threshold: τ = 0.5 (events with s_final > 0.5 are anomalies)
    """

    def __init__(self, feature_dim: int = 14):
        self.feature_dim = feature_dim
        self.weights = {
            'isolation_forest': 0.35,
            'lstm_autoencoder': 0.45,
            'one_class_svm': 0.20
        }
        self.threshold = 0.5

        # Initialize models
        self.isolation_forest = IsolationForest(
            contamination=0.1,
            random_state=42,
            n_estimators=100
        )

        self.lstm_autoencoder = LSTMAutoencoder(input_dim=feature_dim)

        self.one_class_svm = OneClassSVM(
            kernel='rbf',
            gamma='auto',
            nu=0.1  # Expected proportion of anomalies
        )

        self.scalers = {
            'isolation_forest': StandardScaler(),
            'lstm_autoencoder': StandardScaler(),
            'one_class_svm': StandardScaler()
        }

        self.is_trained = False

    def train(self, X_train: np.ndarray, batch_size: int = 32, epochs: int = 50,
              validation_split: float = 0.2) -> Dict:
        """
        Train all three models on normal (non-anomalous) data.

        Args:
            X_train: (n_samples, n_features) array of normal samples
            batch_size: Batch size for LSTM training
            epochs: Number of epochs for LSTM training
            validation_split: Fraction of data for validation

        Returns:
            Dictionary with training metrics
        """
        logger.info(f"Training ensemble on {len(X_train)} normal samples...")

        metrics = {}

        # Train Isolation Forest
        logger.info("Training Isolation Forest...")
        X_scaled_if = self.scalers['isolation_forest'].fit_transform(X_train)
        self.isolation_forest.fit(X_scaled_if)
        metrics['isolation_forest_trained'] = True

        # Train LSTM Autoencoder
        logger.info("Training LSTM Autoencoder...")
        X_scaled_lstm = self.scalers['lstm_autoencoder'].fit_transform(X_train)

        # Reshape for LSTM: (n_samples, n_timesteps, n_features)
        # Use sliding windows: each sequence is a batch of 5 consecutive events
        X_sequences = self._create_sequences(X_scaled_lstm, seq_length=5)

        optimizer = Adam(learning_rate=0.001)
        self.lstm_autoencoder.compile(optimizer=optimizer, loss='mse')

        history = self.lstm_autoencoder.fit(
            X_sequences, X_sequences,
            batch_size=batch_size,
            epochs=epochs,
            validation_split=validation_split,
            verbose=1
        )

        metrics['lstm_loss_final'] = float(history.history['loss'][-1])
        metrics['lstm_trained'] = True

        # Train One-Class SVM
        logger.info("Training One-Class SVM...")
        X_scaled_svm = self.scalers['one_class_svm'].fit_transform(X_train)
        self.one_class_svm.fit(X_scaled_svm)
        metrics['one_class_svm_trained'] = True

        self.is_trained = True
        logger.info("Ensemble training completed")

        return metrics

    def predict(self, X: np.ndarray, return_components: bool = False) -> Tuple[np.ndarray, Dict]:
        """
        Predict anomaly scores using soft voting ensemble.

        Args:
            X: (n_samples, n_features) array
            return_components: If True, also return individual model scores

        Returns:
            Tuple of (anomaly_scores, component_dict)
            anomaly_scores: (n_samples,) array with values in [0, 1]
            component_dict: Individual scores from each model if requested
        """
        if not self.is_trained:
            raise ValueError("Ensemble must be trained before prediction")

        n_samples = len(X)
        ensemble_scores = np.zeros(n_samples)
        components = {
            'isolation_forest': np.zeros(n_samples),
            'lstm_autoencoder': np.zeros(n_samples),
            'one_class_svm': np.zeros(n_samples)
        }

        # Model 1: Isolation Forest scores
        X_scaled_if = self.scalers['isolation_forest'].transform(X)
        if_scores = self.isolation_forest.score_samples(X_scaled_if)
        # Convert from negative scores to [0, 1] anomaly scores
        if_normalized = self._normalize_scores(if_scores, model='isolation_forest')
        components['isolation_forest'] = if_normalized
        ensemble_scores += self.weights['isolation_forest'] * if_normalized

        # Model 2: LSTM Autoencoder reconstruction error
        X_scaled_lstm = self.scalers['lstm_autoencoder'].transform(X)
        X_sequences = self._create_sequences(X_scaled_lstm, seq_length=5)

        if len(X_sequences) > 0:
            lstm_predictions = self.lstm_autoencoder.predict(X_sequences, verbose=0)
            reconstruction_errors = np.mean(np.square(X_sequences - lstm_predictions), axis=(1, 2))

            # Pad to match original size
            lstm_scores = np.zeros(n_samples)
            lstm_scores[:len(reconstruction_errors)] = self._normalize_scores(
                reconstruction_errors, model='lstm_autoencoder'
            )
            components['lstm_autoencoder'] = lstm_scores
            ensemble_scores += self.weights['lstm_autoencoder'] * lstm_scores

        # Model 3: One-Class SVM decision function
        X_scaled_svm = self.scalers['one_class_svm'].transform(X)
        svm_scores = self.one_class_svm.decision_function(X_scaled_svm)
        svm_normalized = self._normalize_scores(svm_scores, model='one_class_svm')
        components['one_class_svm'] = svm_normalized
        ensemble_scores += self.weights['one_class_svm'] * svm_normalized

        if return_components:
            return ensemble_scores, components
        else:
            return ensemble_scores, {}

    def classify(self, X: np.ndarray) -> Tuple[np.ndarray, Dict]:
        """
        Classify events as anomalies (1) or normal (0) using threshold.

        Args:
            X: (n_samples, n_features) array

        Returns:
            Tuple of (predictions, full_scores_dict)
            predictions: (n_samples,) binary array (0=normal, 1=anomaly)
            full_scores_dict: Contains scores and decision threshold
        """
        scores, components = self.predict(X, return_components=True)
        predictions = (scores > self.threshold).astype(int)

        return predictions, {
            'scores': scores,
            'predictions': predictions,
            'threshold': self.threshold,
            'component_scores': components
        }

    def _create_sequences(self, X: np.ndarray, seq_length: int = 5) -> np.ndarray:
        """Create sliding window sequences for LSTM."""
        sequences = []

        for i in range(len(X) - seq_length + 1):
            sequences.append(X[i:i + seq_length])

        return np.array(sequences) if sequences else np.array([]).reshape(0, seq_length, self.feature_dim)

    def _normalize_scores(self, scores: np.ndarray, model: str) -> np.ndarray:
        """Normalize model scores to [0, 1] range."""
        if len(scores) == 0:
            return scores

        # Use quantile-based normalization for robustness
        q1, q99 = np.percentile(scores, [1, 99])

        normalized = (scores - q1) / (q99 - q1 + 1e-10)
        normalized = np.clip(normalized, 0, 1)

        return normalized

    def set_threshold(self, threshold: float) -> None:
        """Update anomaly detection threshold (default: 0.5)."""
        if not 0 <= threshold <= 1:
            raise ValueError("Threshold must be in [0, 1]")
        self.threshold = threshold
        logger.info(f"Threshold updated to {threshold}")

    def save(self, path_prefix: str) -> None:
        """Save all models and scalers."""
        logger.info(f"Saving ensemble to {path_prefix}...")

        joblib.dump(self.isolation_forest, f"{path_prefix}_isolation_forest.pkl")
        joblib.dump(self.scalers, f"{path_prefix}_scalers.pkl")

        self.lstm_autoencoder.save(f"{path_prefix}_lstm_autoencoder.h5")
        joblib.dump(self.one_class_svm, f"{path_prefix}_one_class_svm.pkl")

        joblib.dump({
            'weights': self.weights,
            'threshold': self.threshold,
            'feature_dim': self.feature_dim
        }, f"{path_prefix}_config.pkl")

        logger.info("Ensemble saved successfully")

    def load(self, path_prefix: str) -> None:
        """Load all models and scalers."""
        logger.info(f"Loading ensemble from {path_prefix}...")

        self.isolation_forest = joblib.load(f"{path_prefix}_isolation_forest.pkl")
        self.scalers = joblib.load(f"{path_prefix}_scalers.pkl")

        self.lstm_autoencoder = keras.models.load_model(f"{path_prefix}_lstm_autoencoder.h5")
        self.one_class_svm = joblib.load(f"{path_prefix}_one_class_svm.pkl")

        config = joblib.load(f"{path_prefix}_config.pkl")
        self.weights = config['weights']
        self.threshold = config['threshold']
        self.feature_dim = config['feature_dim']

        self.is_trained = True
        logger.info("Ensemble loaded successfully")

    def get_model_info(self) -> Dict:
        """Return information about ensemble configuration."""
        return {
            'model_weights': self.weights,
            'detection_threshold': self.threshold,
            'input_dimensions': self.feature_dim,
            'is_trained': self.is_trained,
            'models': {
                'isolation_forest': {
                    'type': 'Isolation Forest',
                    'contamination': 0.1,
                    'n_estimators': 100
                },
                'lstm_autoencoder': {
                    'type': 'LSTM Autoencoder',
                    'input_dim': self.feature_dim,
                    'latent_dim': 32,
                    'sequence_length': 5
                },
                'one_class_svm': {
                    'type': 'One-Class SVM',
                    'kernel': 'rbf',
                    'nu': 0.1
                }
            }
        }


if __name__ == '__main__':
    # Example usage
    print("Anomaly Detection Ensemble Module")
    print("Models: Isolation Forest (α=0.35), LSTM Autoencoder (α=0.45), One-Class SVM (α=0.20)")
    print("\nUsage:")
    print("  from models import AnomalyDetectionEnsemble")
    print("  ensemble = AnomalyDetectionEnsemble(feature_dim=14)")
    print("  ensemble.train(X_normal)")
    print("  scores, components = ensemble.predict(X_test, return_components=True)")
    print("  predictions, results = ensemble.classify(X_test)")
