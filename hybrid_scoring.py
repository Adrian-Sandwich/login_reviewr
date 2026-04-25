"""
Hybrid Scoring System: ML Ensemble + Heuristic Rules
Final score: 0.7×ML + 0.3×Rules
Decision logic: ALLOW | CHALLENGE | ALERT | BLOCK
"""

import pandas as pd
import numpy as np
from typing import Dict, List, Tuple, Any
from pathlib import Path
import logging
import json

from preprocessing import AuthenticationFeatureEngineer
from anomaly_detection_ensemble import AnomalyDetectionEnsemble
from heuristic_rules import HybridRiskEngine, build_detection_context

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class HybridScoringSystem:
    """
    Complete risk assessment: ML ensemble + heuristic rules.
    """

    def __init__(self, model_path: str = "./models/path_c_v1.0", phase: int = 3):
        """
        Initialize both ML and rules components.

        Args:
            model_path: Path to trained ensemble models
            phase: 1 = GREEN (5 detectors); 2 = GREEN+ORANGE (8); 3 = all
                   (13, includes the Tier-1 critical detectors:
                    Session Fingerprint Violation, Account Attempt
                    Velocity, Geolocation Velocity).
                   Default is 3 — production and red-team validation
                   both run on phase 3. Earlier phases are kept for
                   regression testing only.
        """
        logger.info("Initializing HybridScoringSystem...")

        # ML Component
        self.feature_engineer = AuthenticationFeatureEngineer()
        self.ml_ensemble = AnomalyDetectionEnsemble(mode="real")
        self.ml_ensemble.load(model_path)
        logger.info(f"  ✓ ML ensemble loaded from {model_path}")

        # Rules Component
        self.rules_engine = HybridRiskEngine(phase=phase)
        logger.info(f"  ✓ Rules engine initialized with {len(self.rules_engine.detectors)} detectors")

    def score_events(
        self, events: List[Dict[str, Any]]
    ) -> Tuple[pd.DataFrame, Dict[str, Any]]:
        """
        Score a batch of authentication events with hybrid system.

        Args:
            events: List of auth event dicts

        Returns:
            (results_df, summary_stats)
        """
        # Step 1: Engineer features
        logger.info(f"Scoring {len(events)} events...")
        features = self.feature_engineer.engineer_features(events, fit_scaler=False)
        logger.info(f"  ✓ Engineered {features.shape[1]} ML features")

        # Step 2: Get ML scores
        ml_scores, _ = self.ml_ensemble.predict_proba(features)
        logger.info(f"  ✓ ML scoring complete (mean: {ml_scores.mean():.4f})")

        # Step 3: Build detection context for rules
        log_batch = pd.DataFrame(events)
        log_batch["timestamp"] = pd.to_datetime(log_batch["timestamp"])
        context = build_detection_context(log_batch)
        logger.info(f"  ✓ Detection context built")

        # Step 4: Score with rules and combine
        results = []
        for idx, event in enumerate(log_batch.itertuples()):
            event_dict = event._asdict()

            # Rules score
            rules_score, detector_details = self.rules_engine.compute_rules_score(
                event_dict, context
            )

            # Hybrid score
            hybrid = self.rules_engine.compute_hybrid_score(ml_scores[idx], rules_score)

            # Result
            results.append(
                {
                    "username": event_dict["username"],
                    "source_ip": event_dict["source_ip"],
                    "timestamp": event_dict["timestamp"],
                    "login_result": event_dict["login_result"],
                    "ml_score": ml_scores[idx],
                    "rules_score": rules_score,
                    "final_score": hybrid["final_score"],
                    "decision": hybrid["decision"],
                    "detectors_fired": [
                        d for d in detector_details if d["score"] > 0.1
                    ],
                }
            )

        results_df = pd.DataFrame(results)

        # Summary stats
        summary = {
            "total_events": len(results),
            "decisions": results_df["decision"].value_counts().to_dict(),
            "high_risk_count": (results_df["final_score"] > 0.5).sum(),
            "blocked_count": (results_df["decision"] == "BLOCK").sum(),
            "ml_mean_score": ml_scores.mean(),
            "rules_mean_score": results_df["rules_score"].mean(),
            "hybrid_mean_score": results_df["final_score"].mean(),
        }

        logger.info("\nRisk Assessment Summary:")
        logger.info(f"  Decisions: {summary['decisions']}")
        logger.info(
            f"  High Risk (>0.5): {summary['high_risk_count']}/{summary['total_events']}"
        )

        return results_df, summary


def demonstrate_hybrid_scoring():
    """Demo: score a sample of real events."""
    import json

    # Load test events
    events = []
    with open("./data/events.jsonl", "r") as f:
        for i, line in enumerate(f):
            if 20000 <= i < 20100:  # Last 100 events as test
                events.append(json.loads(line))

    # Initialize hybrid system
    system = HybridScoringSystem()

    # Score events
    results_df, summary = system.score_events(events)

    print("\n" + "=" * 70)
    print("HYBRID SCORING RESULTS")
    print("=" * 70)

    # Show high-risk events
    print("\nHigh-Risk Events (Final Score > 0.5):")
    high_risk = results_df[results_df["final_score"] > 0.5].sort_values(
        "final_score", ascending=False
    )

    for idx, row in high_risk.head(10).iterrows():
        print(f"\n  {row['username']} from {row['source_ip']} @ {row['timestamp']}")
        print(f"    ML Score: {row['ml_score']:.3f}")
        print(f"    Rules Score: {row['rules_score']:.3f}")
        print(f"    Final Score: {row['final_score']:.3f}")
        print(f"    Decision: {row['decision']}")
        if row["detectors_fired"]:
            print(f"    Detectors:")
            for d in row["detectors_fired"]:
                print(f"      - {d['name']}: {d['score']:.3f}")

    # Summary statistics
    print("\n" + "=" * 70)
    print("SUMMARY STATISTICS")
    print("=" * 70)
    for key, value in summary.items():
        print(f"  {key}: {value}")

    # Save results
    results_df.to_csv("./results/hybrid_scoring_results.csv", index=False)
    with open("./results/hybrid_scoring_summary.json", "w") as f:
        json.dump(summary, f, indent=2)

    logger.info("\n✅ Results saved to ./results/")

    return results_df, summary


if __name__ == "__main__":
    results_df, summary = demonstrate_hybrid_scoring()
