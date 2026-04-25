FROM python:3.11-slim

WORKDIR /app

# Install system dependencies (gcc for any pip builds, curl for HEALTHCHECK)
RUN apt-get update && apt-get install -y \
    gcc \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Copy requirements and install Python dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application code
COPY preprocessing.py .
COPY anomaly_detection_ensemble.py .
COPY heuristic_rules.py .
COPY hybrid_scoring.py .
COPY api.py .

# Copy trained models
COPY models/ models/

# Expose port
EXPOSE 5000

# Health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=40s --retries=3 \
    CMD curl -f http://localhost:5000/health || exit 1

# Run API
CMD ["python", "api.py"]
