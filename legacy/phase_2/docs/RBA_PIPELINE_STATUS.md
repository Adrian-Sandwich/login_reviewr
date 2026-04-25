# RBA Data Pipeline - Execution Report

**Date**: 2026-04-23  
**Status**: 🔄 IN PROGRESS (Data Conversion Phase)

## Executive Summary

Transitioning authentication anomaly detection system from **mock mode** to **real ML models** using RBA dataset.

### Key Metrics
- **Dataset**: 31.2M events, 8.4GB CSV file
- **Sample**: 500k events for training
- **Processing**: Distributed across 3 phases

---

## Phase 1: Data Conversion ⏳ IN PROGRESS

### Command
```bash
python3 data_converter.py ./data/rba-dataset/rba-dataset.csv \
  --output ./data/events.jsonl \
  --sample 500000 \
  --format jsonl
```

### Status
- **Input**: 31.2M events from RBA CSV (8.4GB)
- **Output**: events.jsonl (awaiting ~45MB)
- **Sample Size**: 500,000 events (stratified random)
- **Expected Duration**: 30-45 minutes
- **Actual Elapsed**: ~10+ minutes
- **Process Resource**: 7.4% CPU, 16.8% RAM

### Completed Sub-Tasks
✅ Data compatibility analysis
✅ Round-Trip Time (RTT) feature enabled
✅ Column detection bug fixed (pattern matching)
✅ preprocessing.py updated for RTT validation

### Technical Improvements Made
1. **data_converter.py**: Fixed column detection logic
   - Was: Exact key matching (`if pattern in columns_lower`)
   - Now: Substring matching in column names (`if pattern in col_lower`)
   
2. **preprocessing.py**: RTT support
   - Added `_validate_rtt()` method
   - RTT imputability for sparse values (95.7% missing)
   - Integration into normalize_event()

3. **RBA Dataset Integration**:
   - Column Mapping: Login Timestamp → timestamp
   - Column Mapping: IP Address → source_ip  
   - Column Mapping: User ID → username
   - Column Mapping: Login Successful → login_result
   - Column Mapping: User Agent String → user_agent
   - Column Mapping: Round-Trip Time → rtt_ms
   - Optional Fields: Country, City, Device Type, ASN

---

## Phase 2: Model Training ⏳ PENDING

### Command (Ready)
```bash
python3 train.py ./data/events.jsonl \
  --output ./models/ensemble/v1.0.0 \
  --mode real
```

### Expected Execution
- **Duration**: 2-3 hours (500k events)
- **CPU**: Parallel processing (Isolation Forest, LSTM, SVM)
- **Memory**: ~2GB for model training
- **Output**: 
  - `if_model.pkl` (Isolation Forest)
  - `lstm_model.pkl` (LSTM Autoencoder)
  - `svm_model.pkl` (One-Class SVM)
  - `ensemble_weights.json`
  - `metrics.json`
  - `config.json`

### Temporal Split
- Train: 70% (350k)
- Val: 15% (75k)
- Test: 15% (75k)
- **Order**: Chronological (no shuffle - temporal integrity)

---

## Phase 3: API Integration & Testing ⏳ PENDING

### Workflow
1. Start API server: `python3 api.py`
2. Load models: `curl -X POST /load-model`
3. Run tests: `python3 examples/api_test_examples.py`

### Expected Tests
- ✅ 8/8 endpoint tests (same as mock, now with real models)
- Expected latency: 20-30ms per event (vs 11ms with mock)
- Throughput: ~30-50 events/sec (vs 90/sec with mock)

---

## Automation Available

### Full Pipeline Script
```bash
chmod +x run_full_pipeline.sh
./run_full_pipeline.sh
```

Automatically executes:
1. Data conversion (if not done)
2. Model training
3. Verification

---

## Key Decision: RTT Feature

After analyzing RBA dataset README:

**Finding**: 95.7% RTT values missing, but non-null values show:
- Mean: 698ms
- Range: 10ms - 34,284ms (14 > 10s outliers)
- No strong correlation with attacks (-2.7% difference)

**Decision**: Include RTT for future use
- Handle sparsity via imputationif needed
- RobustScaler handles outliers
- May be useful for latency anomaly detection

---

## Current Bottleneck

**CSV Loading**: 8.4GB file requires full pandas load before sampling
- Estimated: 15-20 minutes for load
- Estimated: 10-15 minutes for conversion
- Total Phase 1: ~30-40 minutes

---

## Next Steps

1. **Monitor**: Await conversion completion (Event: Monitor brc18zypg)
2. **Verify**: Check events.jsonl has 500k+ lines
3. **Train**: Execute Phase 2 (train.py)
4. **Test**: Phase 3 API integration
5. **Deploy**: Production-ready ensemble

---

## Timeline Projection

| Phase | Status | Duration | Completion |
|-------|--------|----------|------------|
| 1: Convert | 🔄 IN PROGRESS | 30-45m | ~21:10 |
| 2: Train | ⏳ Queued | 2-3h | ~00:10 (next day) |
| 3: Test | ⏳ Queued | 10m | ~00:20 (next day) |
| **TOTAL** | **~4 hours** | | **Production Ready** |

---

## Risks & Mitigations

| Risk | Impact | Mitigation |
|------|--------|-----------|
| OOM during conversion | High | Implemented sample=500k |
| CSV parsing errors | Medium | Try-catch + skip logic |
| Memory spike during training | Medium | Temporal split prevents full load |
| RTT sparsity (95.7%) | Low | Not used in feature engineering (yet) |

---

**Last Updated**: 2026-04-23 20:35  
**Next Check**: When Monitor brc18zypg fires (conversion done)

