"""
REST API for Hybrid Authentication Risk Scoring System
Endpoints for real-time anomaly detection with ML + Heuristic Rules
"""

from flask import Flask, request, jsonify
from flask_cors import CORS
from datetime import datetime
import logging
from hybrid_scoring import HybridScoringSystem
from preprocessing import ValidationError

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = Flask(__name__)
CORS(app)

try:
    scoring_system = HybridScoringSystem(phase=3)
    logger.info("✓ Hybrid scoring system initialized (Phase 3)")
except Exception as e:
    logger.error(f"Failed to initialize: {e}")
    scoring_system = None


@app.route("/health", methods=["GET"])
def health():
    """Health check."""
    return jsonify({
        "status": "healthy",
        "timestamp": datetime.utcnow().isoformat(),
        "system": "Hybrid Risk Scoring (Phase 3)",
    }), 200


@app.route("/info", methods=["GET"])
def info():
    """System information."""
    if not scoring_system:
        return jsonify({"error": "System not initialized"}), 503

    return jsonify({
        "system": "Hybrid Authentication Risk Scoring",
        "phase": 3,
        "detectors": len(scoring_system.rules_engine.detectors),
        "weighting": "dynamic (Phase 4.5)",
        "weight_regimes": {
            "tier1_high_confidence": {
                "trigger": "Tier-1 detector fired (Session FP / Geo Velocity / Account Attempt Velocity) >= 0.7",
                "ml_weight": 0.15,
                "rules_weight": 0.85,
                "threshold_alert": 0.25,
                "threshold_block": 0.55,
            },
            "tier2_strong_signal": {
                "trigger": "rules_score > 0.7 (no Tier-1)",
                "ml_weight": 0.25,
                "rules_weight": 0.75,
                "threshold_alert": 0.35,
                "threshold_block": 0.65,
            },
            "default": {
                "trigger": "no strong signal",
                "ml_weight": 0.40,
                "rules_weight": 0.60,
                "threshold_alert": 0.40,
                "threshold_block": 0.70,
            },
        },
        "decisions": ["ALLOW", "CHALLENGE", "ALERT", "BLOCK"],
        "endpoints": [
            "GET /health",
            "GET /info",
            "GET /config",
            "POST /score/event",
            "POST /score/batch",
            "PUT /set-threshold",
            "POST /save-model",
            "POST /load-model",
        ],
        "request_schema": {
            "required": {
                "timestamp": "ISO 8601 string (e.g. 2026-04-26T22:50:00Z)",
                "source_ip": "valid IPv4 or IPv6 (strict)",
                "username": "1-256 chars, email or alphanumeric",
                "login_result": "'success' or 'failure'",
                "http_method": "GET | POST | PUT | DELETE | PATCH | OPTIONS | HEAD",
                "path": "must start with /",
                "status_code": "int in 100-599",
                "user_agent": "non-empty string",
                "session_id": "non-empty string",
                "request_id": "non-empty string",
            },
            "optional": {
                "geolocation": "free-form region key (e.g. 'MX-CDMX'); used by Geolocation Velocity detector",
                "rtt_ms": "float 0-1e7; validated but not consumed by current detectors",
            },
            "notes": [
                "Use POST /score/batch for evaluation — temporal detectors need shared context across events.",
                "POST /score/event scores in isolation; most temporal detectors return 0.",
                "Full contract with curl examples: docs/API_CONTRACT.md",
            ],
        },
    }), 200


@app.route("/score/event", methods=["POST"])
def score_event():
    """Score a single authentication event."""
    if not scoring_system:
        return jsonify({"error": "System not initialized"}), 503

    try:
        event = request.get_json()
        if not event:
            return jsonify({"error": "No JSON body"}), 400

        results_df, _ = scoring_system.score_events([event])
        if len(results_df) == 0:
            return jsonify({"error": "Failed to score"}), 400

        result = results_df.iloc[0]
        return jsonify({
            "final_score": float(result["final_score"]),
            "decision": result["decision"],
            "ml_score": float(result["ml_score"]),
            "rules_score": float(result["rules_score"]),
            "detectors_fired": [
                {"name": d["name"], "score": float(d["score"]), "reason": d["reason"]}
                for d in result["detectors_fired"]
            ],
            "timestamp": datetime.utcnow().isoformat(),
        }), 200

    except ValidationError as e:
        return jsonify({"error": f"Validation error: {str(e)}"}), 400
    except Exception as e:
        logger.error(f"Error: {e}")
        return jsonify({"error": str(e)}), 500


@app.route("/score/batch", methods=["POST"])
def score_batch():
    """Score a batch of events."""
    if not scoring_system:
        return jsonify({"error": "System not initialized"}), 503

    try:
        data = request.get_json()
        if not data or "events" not in data:
            return jsonify({"error": "Missing 'events' array"}), 400

        events = data["events"]
        if not isinstance(events, list) or len(events) == 0:
            return jsonify({"error": "'events' must be non-empty"}), 400

        if len(events) > 1000:
            return jsonify({"error": "Too many events (max 1000)"}), 413

        results_df, summary = scoring_system.score_events(events)

        formatted_results = []
        for idx, row in results_df.iterrows():
            formatted_results.append({
                "final_score": float(row["final_score"]),
                "decision": str(row["decision"]),
                "ml_score": float(row["ml_score"]),
                "rules_score": float(row["rules_score"]),
                "detectors_fired": [
                    {"name": d["name"], "score": float(d["score"])}
                    for d in row["detectors_fired"]
                ],
            })

        formatted_decisions = {str(k): int(v) for k, v in summary["decisions"].items()}

        return jsonify({
            "summary": {
                "total_events": int(summary["total_events"]),
                "decisions": formatted_decisions,
                "high_risk": int(summary["high_risk_count"]),
                "ml_mean": float(summary["ml_mean_score"]),
                "rules_mean": float(summary["rules_mean_score"]),
                "hybrid_mean": float(summary["hybrid_mean_score"]),
            },
            "results": formatted_results,
        }), 200

    except Exception as e:
        logger.error(f"Error: {e}")
        return jsonify({"error": str(e)}), 500


@app.route("/config", methods=["GET"])
def get_config():
    """Get system configuration."""
    if not scoring_system:
        return jsonify({"error": "System not initialized"}), 503

    try:
        detectors = {}
        for i, detector in enumerate(scoring_system.rules_engine.detectors):
            detectors[f"detector_{i}"] = {
                "name": detector.__class__.__name__,
                "phase": getattr(detector, "phase", "N/A"),
            }

        return jsonify({
            "ensemble_weights": {
                "isolation_forest": 0.35,
                "lstm": 0.45,
                "svm": 0.2,
            },
            "hybrid_weights": {
                "ml_score": 0.7,
                "rules_score": 0.3,
            },
            "thresholds": {
                "low_risk": 0.3,
                "medium_risk": 0.5,
                "high_risk": 0.7,
            },
            "detectors": detectors,
        }), 200
    except Exception as e:
        logger.error(f"Error: {e}")
        return jsonify({"error": str(e)}), 500


@app.route("/set-threshold", methods=["PUT"])
def set_threshold():
    """Update decision thresholds."""
    if not scoring_system:
        return jsonify({"error": "System not initialized"}), 503

    try:
        data = request.get_json()
        if not data:
            return jsonify({"error": "No JSON body"}), 400

        low_risk = data.get("low_risk")
        medium_risk = data.get("medium_risk")
        high_risk = data.get("high_risk")

        if low_risk is not None:
            scoring_system.low_risk_threshold = low_risk
        if medium_risk is not None:
            scoring_system.medium_risk_threshold = medium_risk
        if high_risk is not None:
            scoring_system.high_risk_threshold = high_risk

        return jsonify({
            "message": "Thresholds updated",
            "current_thresholds": {
                "low_risk": scoring_system.low_risk_threshold,
                "medium_risk": scoring_system.medium_risk_threshold,
                "high_risk": scoring_system.high_risk_threshold,
            },
        }), 200

    except Exception as e:
        logger.error(f"Error: {e}")
        return jsonify({"error": str(e)}), 500


@app.route("/save-model", methods=["POST"])
def save_model():
    """Save trained models to disk."""
    if not scoring_system:
        return jsonify({"error": "System not initialized"}), 503

    try:
        data = request.get_json() or {}
        model_path = data.get("path", "./models/api_saved")

        import os
        os.makedirs(model_path, exist_ok=True)
        scoring_system.ml_ensemble.save(model_path)

        return jsonify({
            "message": "Models saved successfully",
            "path": model_path,
            "models": ["if_model.pkl", "lstm_model.pkl", "svm_model.pkl"],
        }), 200

    except Exception as e:
        logger.error(f"Error saving models: {e}")
        return jsonify({"error": str(e)}), 500


@app.route("/load-model", methods=["POST"])
def load_model():
    """Load trained models from disk."""
    if not scoring_system:
        return jsonify({"error": "System not initialized"}), 503

    try:
        data = request.get_json() or {}
        model_path = data.get("path", "./models/api_saved")

        scoring_system.ml_ensemble.load(model_path)

        return jsonify({
            "message": "Models loaded successfully",
            "path": model_path,
            "status": "ready",
        }), 200

    except FileNotFoundError:
        return jsonify({"error": f"Models not found at {model_path}"}), 404
    except Exception as e:
        logger.error(f"Error loading models: {e}")
        return jsonify({"error": str(e)}), 500


if __name__ == "__main__":
    logger.info("Starting API on 0.0.0.0:5000")
    logger.info("Phase 3 - All 10 detectors active")
    logger.info("Endpoints: /health, /info, /config, /score/event, /score/batch, /set-threshold, /save-model, /load-model")
    app.run(host="0.0.0.0", port=5000, debug=False)
