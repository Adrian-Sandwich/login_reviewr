#!/bin/bash
set -e

echo "========================================================================"
echo "RBA FULL PIPELINE: Data Conversion → Training → Verification"
echo "========================================================================"

DATA_CSV="/Users/adrianmedina/Desktop/MP/data/rba-dataset/rba-dataset.csv"
DATA_JSONL="/Users/adrianmedina/Desktop/MP/data/events.jsonl"
MODEL_DIR="/Users/adrianmedina/Desktop/MP/models/ensemble/v1.0.0"

# Step 1: Convert (if not already done)
if [ ! -f "$DATA_JSONL" ]; then
    echo ""
    echo "STEP 1: Convert RBA CSV → JSON"
    echo "========================================================================"
    python3 data_converter.py "$DATA_CSV" \
        --output "$DATA_JSONL" \
        --sample 500000 \
        --format jsonl
fi

# Step 2: Train models
echo ""
echo "STEP 2: Train Ensemble Models"
echo "========================================================================"
python3 train.py "$DATA_JSONL" \
    --output "$MODEL_DIR" \
    --mode real

# Step 3: Verify
echo ""
echo "STEP 3: Verify Models Created"
echo "========================================================================"
echo "Checking models at: $MODEL_DIR"
ls -lh "$MODEL_DIR"/ | grep -E "\.pkl|\.json"

echo ""
echo "========================================================================"
echo "✅ PIPELINE COMPLETE"
echo "========================================================================"
echo ""
echo "Next steps:"
echo "1. Start API: python3 api.py"
echo "2. Load models: curl -X POST 'http://127.0.0.1:8000/load-model?model_version=1.0.0&model_path=$MODEL_DIR'"
echo "3. Test endpoints: python3 examples/api_test_examples.py"
