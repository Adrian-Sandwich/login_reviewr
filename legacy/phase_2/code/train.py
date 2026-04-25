"""
Training Pipeline for Real ML Models
Trains Isolation Forest, LSTM, and One-Class SVM on RBA data
"""

import pandas as pd
import numpy as np
import logging
import json
from pathlib import Path
from typing import Tuple, Dict
import sys

from preprocessing import AuthenticationFeatureEngineer
from anomaly_detection_ensemble import AnomalyDetectionEnsemble
import joblib

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class TrainingPipeline:
    """Complete training pipeline for RBA data."""

    def __init__(self, config: Dict = None):
        """Initialize training pipeline."""
        self.config = config or self._default_config()
        self.engineer = AuthenticationFeatureEngineer()
        self.ensemble = None
        self.metrics = {}

        logger.info("TrainingPipeline initialized")
        logger.info(f"  Train/Val/Test split: {self.config['split']}")
        logger.info(f"  Model mode: {self.config['model_mode']}")

    def _default_config(self) -> Dict:
        """Default configuration."""
        return {
            'split': (0.7, 0.15, 0.15),  # train, val, test
            'model_mode': 'real',  # 'real' or 'mock'
            'random_state': 42,
            'ensemble_weights': [0.35, 0.45, 0.20],  # IF, LSTM, SVM
        }

    def load_data(self, data_path: str) -> pd.DataFrame:
        """Load events from JSON/JSONL file."""
        logger.info(f"Loading data from {data_path}")

        path = Path(data_path)

        if path.suffix == '.jsonl':
            # JSONL format (one event per line)
            events = []
            with open(path, 'r') as f:
                for line in f:
                    events.append(json.loads(line))
            df = pd.DataFrame(events)
        else:
            # JSON format (batch)
            with open(path, 'r') as f:
                data = json.load(f)
                if 'events' in data:
                    df = pd.DataFrame(data['events'])
                else:
                    df = pd.DataFrame(data)

        logger.info(f"  Loaded: {len(df)} events, {len(df.columns)} columns")

        # Ensure datetime (handle mixed formats)
        if 'timestamp' in df.columns:
            df['timestamp'] = pd.to_datetime(df['timestamp'], format='ISO8601', utc=True)
            df = df.sort_values('timestamp').reset_index(drop=True)

        return df

    def prepare_features(self, df: pd.DataFrame) -> pd.DataFrame:
        """Engineer features from events."""
        logger.info("Engineering features...")

        events = df.to_dict('records')
        features = self.engineer.engineer_features(events, fit_scaler=True)

        logger.info(f"  Generated: {features.shape[1]} features for {features.shape[0]} events")
        logger.info(f"  NaN count: {features.isna().sum().sum()}")
        logger.info(f"  Feature range: [{features.min().min():.4f}, {features.max().max():.4f}]")

        return features

    def temporal_split(self, df: pd.DataFrame) -> Tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
        """Split data temporally (chronological, no shuffling)."""
        logger.info("Temporal splitting (chronological order)...")

        total = len(df)
        train_size = int(total * self.config['split'][0])
        val_size = int(total * self.config['split'][1])

        train_idx = train_size
        val_idx = train_size + val_size

        X_train = df.iloc[:train_idx]
        X_val = df.iloc[train_idx:val_idx]
        X_test = df.iloc[val_idx:]

        logger.info(f"  Train: {len(X_train)} ({100*len(X_train)/total:.1f}%)")
        logger.info(f"  Val:   {len(X_val)} ({100*len(X_val)/total:.1f}%)")
        logger.info(f"  Test:  {len(X_test)} ({100*len(X_test)/total:.1f}%)")

        return X_train, X_val, X_test

    def train_ensemble(self, X_train: pd.DataFrame) -> AnomalyDetectionEnsemble:
        """Train ensemble on training data."""
        logger.info("Training ensemble...")

        ensemble = AnomalyDetectionEnsemble(
            mode=self.config['model_mode'],
            weights=self.config['ensemble_weights']
        )

        ensemble.fit(X_train)

        logger.info("  ✓ Ensemble training complete")

        return ensemble

    def evaluate_ensemble(self, X_val: pd.DataFrame, X_test: pd.DataFrame):
        """Evaluate ensemble on validation and test sets."""
        logger.info("Evaluating ensemble...")

        # Validation
        val_scores, _ = self.ensemble.predict_proba(X_val)
        self.metrics['val_mean_score'] = val_scores.mean()
        self.metrics['val_std_score'] = val_scores.std()
        self.metrics['val_high_risk'] = (val_scores > 0.5).sum()

        # Test
        test_scores, _ = self.ensemble.predict_proba(X_test)
        self.metrics['test_mean_score'] = test_scores.mean()
        self.metrics['test_std_score'] = test_scores.std()
        self.metrics['test_high_risk'] = (test_scores > 0.5).sum()

        logger.info(f"  Validation:")
        logger.info(f"    Mean score: {self.metrics['val_mean_score']:.4f}")
        logger.info(f"    High risk (>0.5): {self.metrics['val_high_risk']}/{len(X_val)}")
        logger.info(f"  Test:")
        logger.info(f"    Mean score: {self.metrics['test_mean_score']:.4f}")
        logger.info(f"    High risk (>0.5): {self.metrics['test_high_risk']}/{len(X_test)}")

    def save_models(self, output_dir: str):
        """Save trained ensemble and metadata."""
        logger.info(f"Saving models to {output_dir}...")

        output_path = Path(output_dir)
        output_path.mkdir(parents=True, exist_ok=True)

        # Save ensemble
        self.ensemble.save(str(output_path))

        # Save metrics
        metrics_file = output_path / 'metrics.json'
        with open(metrics_file, 'w') as f:
            # Convert numpy types to Python types for JSON
            metrics = {k: float(v) if isinstance(v, (np.floating, np.integer)) else v
                      for k, v in self.metrics.items()}
            json.dump(metrics, f, indent=2)

        # Save config
        config_file = output_path / 'config.json'
        with open(config_file, 'w') as f:
            json.dump(self.config, f, indent=2)

        logger.info(f"  ✓ Models saved to {output_path}")

    def run(self, data_path: str, output_dir: str = './models/ensemble/v1.0.0'):
        """Run complete training pipeline."""
        logger.info("="*70)
        logger.info("TRAINING PIPELINE: RBA DATA → REAL ML MODELS")
        logger.info("="*70)

        # 1. Load data
        df = self.load_data(data_path)

        # 2. Engineer features
        features = self.prepare_features(df)

        # 3. Temporal split
        X_train, X_val, X_test = self.temporal_split(features)

        # 4. Train
        self.ensemble = self.train_ensemble(X_train)

        # 5. Evaluate
        self.evaluate_ensemble(X_val, X_test)

        # 6. Save
        self.save_models(output_dir)

        logger.info("\n" + "="*70)
        logger.info("✅ TRAINING PIPELINE COMPLETE")
        logger.info("="*70)
        logger.info(f"\nModels saved to: {output_dir}")
        logger.info("Ready for deployment!")

        return self.ensemble


# ============================================================================
# CLI USAGE
# ============================================================================

def main():
    """Command-line interface."""
    import argparse

    parser = argparse.ArgumentParser(
        description='Train ML ensemble on RBA data'
    )
    parser.add_argument('data_path', help='Path to events JSON/JSONL file')
    parser.add_argument('--output', '-o', default='./models/ensemble/v1.0.0',
                       help='Output directory for models')
    parser.add_argument('--mode', '-m', choices=['real', 'mock'], default='real',
                       help='Training mode (default: real)')

    args = parser.parse_args()

    # Configure
    config = {
        'split': (0.7, 0.15, 0.15),
        'model_mode': args.mode,
        'random_state': 42,
        'ensemble_weights': [0.35, 0.45, 0.20],
    }

    # Run
    pipeline = TrainingPipeline(config)
    pipeline.run(args.data_path, args.output)


if __name__ == '__main__':
    main()
