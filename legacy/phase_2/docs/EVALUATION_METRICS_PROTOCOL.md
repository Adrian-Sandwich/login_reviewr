# Protocolo de Evaluación de Métricas
## Anomalía Detection en Autenticación con Clases Desbalanceadas

**Fecha**: 2026-04-23  
**Versión**: 1.0  
**Audiencia**: Data Scientists, Security Engineers, Product Leads

---

## Tabla de Contenidos

1. [Resumen Ejecutivo](#resumen-ejecutivo)
2. [El Problema: Desbalance Severo](#el-problema-desbalance-severo)
3. [Filosofía de Métricas](#filosofía-de-métricas)
4. [Métricas Principales](#métricas-principales)
5. [Validación Temporal](#validación-temporal)
6. [Evaluación por Ataque](#evaluación-por-ataque)
7. [Trade-offs y Thresholds](#trade-offs-y-thresholds)
8. [Protocolo Completo](#protocolo-completo)
9. [Checklist de Implementación](#checklist-de-implementación)

---

## Resumen Ejecutivo

**Problema**: Datos de autenticación están desbalanceados ~100:1 a 1000:1 (anomalías : normales).
- Métodos estándar (Accuracy, Precision clásica) fallan en este régimen
- Interés primario: Reducir **falsos negativos** (TPR/Sensitivity > 95% requerido)
- Interés secundario: Mantener **falsos positivos manejables** (FPR < 5%)

**Solución**: Protocolo de métricas multi-capa:
1. **Core Metrics**: Precision-Recall, F1, ROC-AUC, PR-AUC
2. **Decision Point**: Threshold optimization para TPR ≥ 95%
3. **Operational Metrics**: Casos por analista, friction cost
4. **Temporal Validation**: No-shuffle splits (respetan orden temporal)
5. **Attack-Level Segmentation**: Métricas por tipo de ataque

---

## El Problema: Desbalance Severo

### Datos Típicos de Autenticación

```
Total eventos: 500,000 (5 días de logs)
  Normales:       495,000 (99.0%)
  Anomalías:        5,000 (1.0%)

Breakdown de anomalías:
  Brute Force:     1,200 (0.24%)
  Credential Stuffing: 1,500 (0.30%)
  Account Takeover:    800 (0.16%)
  Enumeration:         600 (0.12%)
  Otros:             900 (0.18%)
```

### ¿Por Qué Métricas Estándar Fallan?

```python
# Modelo "tonto" que siempre predice NORMAL
predictions = [0] * 500_000  # all normal

accuracy = (495_000 / 500_000) * 100  # ✗ 99.0% (parece excelente!)
precision = undefined (no positivos predichos)
recall = 0%  # ✗ Atrapó 0 de 5,000 anomalías (terrible)
```

**Lección**: Accuracy es inútil con desbalance severo.

---

## Filosofía de Métricas

### Principio 1: Minimizar Falsos Negativos
**Porque**: Un atacante sin detectar = breach.  
**Métrica**: TPR (True Positive Rate) / Sensitivity / Recall

```
TPR = TP / (TP + FN)

Target: TPR ≥ 95%  (Detectar al menos 95 de 100 anomalías)
```

### Principio 2: Mantener Falsos Positivos Manejables
**Porque**: Cada FP = trabajo manual de analista.  
**Métrica**: FPR (False Positive Rate), Precision

```
FPR = FP / (FP + TN)
Precision = TP / (TP + FP)

Target: FPR ≤ 5%  (No más de 1 en 20 alertas es falso)
        Precision ≥ 20% (mínimo acceptable en desbalance severo)
```

### Principio 3: Evaluar Trade-offs Explícitamente
**Porque**: No existe threshold que optimice TPR Y Precision simultáneamente.  
**Métrica**: Curvas ROC, Precision-Recall, Threshold analysis

---

## Métricas Principales

### 1. Precision-Recall Curve (PR Curve) ⭐ PRIMARY

**Por qué es mejor que ROC para desbalance**:
- ROC asume TP/FP espacios simétricos → engañoso con desbalance 100:1
- PR Curve fuerza a pensar en "de los positivos que predije, cuántos son correctos"
- Mejor refleja cost de false positives en decisión operacional

```python
from sklearn.metrics import precision_recall_curve, auc

precision, recall, thresholds = precision_recall_curve(y_true, y_score)
pr_auc = auc(recall, precision)

# Plot: X=Recall (TPR), Y=Precision
# Buscar punto donde Recall ≥ 0.95 y Precision es máxima
```

**Interpretación**:
- Recall (X-axis) = % de anomalías que atrapamos
- Precision (Y-axis) = % de nuestras predicciones que son correctas
- **Buscar threshold donde Recall ≥ 95% (TPR ≥ 95%)**

**Target**: PR-AUC ≥ 0.50 (excelente en desbalance severo)

---

### 2. F1-Score (Harmonic Mean) ⭐ SECONDARY

```
F1 = 2 × (Precision × Recall) / (Precision + Recall)

Rango: [0, 1], donde 1 = perfecto

Característica: Penaliza desproporcionadamente si Recall es bajo
  - Si Recall=95%, Precision=10%  → F1 ≈ 0.17 (penalización fuerte)
  - Si Recall=50%, Precision=50%  → F1 = 0.50 (mejor que anterior)

Uso: Optimizar para F1 cuando quieres balance entre TP/FP
```

**Target**: F1 ≥ 0.25 en desbalance 100:1 (razonable), ≥ 0.40 es bueno

---

### 3. ROC-AUC (Area Under Curve) ⭐ FOR MONITORING

```
Rango: [0.5, 1.0], donde 0.5 = random, 1.0 = perfecto

Problema: En desbalance severo, ROC-AUC puede ser engañoso
  - Modelo con TPR=90% y FPR=4% puede tener ROC-AUC=0.93
  - Pero 4% FPR = 19,800 falsos positivos (inaceptable)

Uso: Útil para monitoring (detectar degradación del modelo)
     NO para optimizar threshold
```

**Target**: ROC-AUC ≥ 0.85 (si es menor, modelo tiene problema)

---

### 4. Precision@k y Recall@k (OPERACIONAL)

```python
# "¿De mis top-K alertas, cuántas son reales?"
precision_at_100 = TP_in_top_100 / 100

# "¿De mis anomalías, cuántas están en top-K?"
recall_at_top_1pct = TP_in_top_1pct / total_anomalies
```

**Uso**: Entender carga operacional
- Si Precision@100 = 80%, significa: de mis 100 primeras alertas, 80 son reales
- Si Recall@top_1pct = 70%, significa: solo 70% de anomalías están en el 1% de mayor riesgo

**Target**: 
- Precision@100 ≥ 50% (de tus top 100 alertas, al menos 50 son reales)
- Recall@top_5pct ≥ 80% (80% de anomalías en top 5% de riesgo)

---

### 5. Calibración de Probabilidad

```python
from sklearn.calibration import calibration_curve

# "¿Cuándo dices 80% de confianza, es realmente 80%?"
# i.e., eventos con score 0.8 tienen 80% de ser verdadera anomalía?

prob_true, prob_pred = calibration_curve(y_true, y_score, n_bins=10)

# Graficar: x=pred_prob, y=true_prob
# Línea diagonal = perfectamente calibrado
```

**Importancia**: En sistemas de recomendación automática (ALERT/BLOCK), 
los scores deben ser interpretables.

**Target**: Calibration error ≤ 0.05 (close to diagonal)

---

### 6. Operational Metrics (CUSTOM)

#### 6a. Friction Cost
```
Friction Cost = (False Positive Rate) × (Cost per FP)

Ejemplo:
  - 495,000 eventos normales, FPR = 5% → 24,750 FP
  - Si cada FP = 2 minutos de analista
  - Costo = 24,750 × 2min = 49,500 minutos/día (826 horas)
  - Por 1 analista (8h/día) = 103 analistas needed ✗

Con FPR = 1%:
  - FP = 4,950 → 9,900 minutos (165 horas) → 21 analistas
```

**Target**: FPR ≤ 1% para ser operacionalmente viableSin esto, no es viable.

#### 6b. Efficiency Ratio (TP per analyst hour)

```
TP_per_analyst_hour = (True Positives caught) / (analyst_hours_spent)

Ejemplo:
  - Atrapamos 4,500 anomalías reales
  - Analista gasta 8 horas/día revisando alertas
  - TP_per_hour = 4,500 / (8 × number_of_days)

Target: ≥ 50 anomalías reales por hora analista
```

#### 6c. Coverage by Attack Type

```
Coverage_Brute_Force = TP_BF / (TP_BF + FN_BF)
Coverage_Credential_Stuffing = TP_CS / (TP_CS + FN_CS)
...

Target: Coverage ≥ 95% para CADA tipo de ataque
```

---

## Validación Temporal

### ❌ NO Hacer: Random Shuffle Split

```python
# ✗ INCORRECTO para logs de autenticación
X_train, X_test = train_test_split(X, y, test_size=0.2, random_state=42)
# Problema: Eventos temporal relacionados se mezclan
#          Modelo "aprende del futuro"
```

### ✅ HACER: Temporal Split

```python
# ✓ CORRECTO: Respeta orden temporal
n = len(X)
split_point = int(0.7 * n)

X_train, X_test = X[:split_point], X[split_point:]
y_train, y_test = y[:split_point], y[split_point:]

# Interpretación:
# - Train: Primeros 70% de tiempo (e.g., Semanas 1-3 de datos)
# - Test: Últimos 30% (e.g., Semanas 4-5)
```

### Validación en 3 Niveles

```
┌─────────────────────────────────────────────────────┐
│ TRAINING (60%)                                      │
│ Semana 1-2: Entrenar modelos                        │
│ [500K eventos normales]                             │
└──────────────────────┬──────────────────────────────┘
                       │
        ┌──────────────┴──────────────┐
        │                             │
┌───────▼────────────┐    ┌──────────▼──────────┐
│ VALIDATION (20%)   │    │ TEST (20%)          │
│ Semana 3:          │    │ Semana 4-5:         │
│ - Tune thresholds  │    │ - Final evaluation  │
│ - Select features  │    │ - Report metrics    │
│ [150K eventos]     │    │ [150K eventos]      │
└────────────────────┘    └────────────────────┘
```

### Retrohunt (Post-Deployment)

```python
# Después de deployar el modelo en producción:
# Ejecutar retrohunt en semanas anteriores (no usadas en entrenamiento)

retrohunt_window = get_historical_logs(
    start_date='2024-03-01',
    end_date='2024-03-15'  # Datos de 2 semanas atrás
)

# Re-score todo con modelo entrenado
y_pred_retrohunt = model.predict(retrohunt_window)

# Comparar contra ground truth (si disponible):
# - Incidents reportados por usuarios
# - Fraud confirmado post-analysis
# - Security team manual reviews

# Métrica: ¿Cuántos incidents reales habríamos atrapado hace 2 semanas?
```

---

## Evaluación por Ataque

### Attack-Stratified Metrics

**Por qué por tipo de ataque:**
- Diferentes ataques pueden tener diferentes características
- Un modelo podría ser excelente en brute-force, malo en enumeration
- Necesitas Coverage ≥ 95% para CADA ataque, no solo promedio

```python
# Para cada tipo de ataque T:

attack_subset = test_data[test_data['attack_type'] == T]
y_true_T = attack_subset['label']
y_pred_T = model.predict(attack_subset)

metrics_T = {
    'tpr': TP / (TP + FN),
    'fpr': FP / (FP + TN),
    'precision': TP / (TP + FP),
    'f1': ...,
    'count': len(attack_subset),
}
```

### Tabla de Evaluación por Ataque

| Attack Type | Count | TPR | FPR | Precision | F1 | Status |
|-------------|-------|-----|-----|-----------|-------|--------|
| Brute Force | 1,200 | 96% | 2% | 35% | 0.52 | ✅ PASS |
| Credential Stuffing | 1,500 | 92% | 4% | 28% | 0.44 | ⚠️ LOW TPR |
| Account Takeover | 800 | 98% | 1% | 45% | 0.62 | ✅ PASS |
| Enumeration | 600 | 88% | 6% | 22% | 0.35 | ❌ FAIL TPR |
| **OVERALL** | **5,000** | **93%** | **3.3%** | **30%** | **0.45** | ✅ PASS |

**Decisión**: If Enumeration TPR < 90%, investigate feature engineering for enumeration patterns.

---

## Trade-offs y Thresholds

### El Triángulo Imposible

```
         ┌─────────────┐
        /               \
       / RECALL (TPR)    \
      /   Target: 95%     \
     /_____________________ \
    │                        │
    │   X = Threshold        │
    │   Move right → TPR↑, FPR↑
    │   Move left  → TPR↓, FPR↓
    │                        │
    └─────────────────────────┘
    │                        │
    └───────────────────────┘
     PRECISION & FPR (conflict)
     Target: Prec ↑, FPR ↓
```

### Threshold Selection Protocol

```python
# 1. Compute Precision-Recall curve
precision, recall, thresholds = precision_recall_curve(y_test, y_scores)

# 2. Find threshold where Recall ≥ 0.95
candidates = [
    (t, p, r) for t, p, r in zip(thresholds, precision, recall)
    if r >= 0.95
]

# 3. Among candidates, pick one maximizing Precision
best_threshold = max(candidates, key=lambda x: x[1])

# 4. Validate on operational metrics
fps = count_false_positives(y_test, y_scores > best_threshold)
friction_cost = fps * cost_per_analyst_review
if friction_cost <= operational_budget:
    APPROVE_THRESHOLD(best_threshold)
else:
    ESCALATE("Friction cost too high")
```

### Example Threshold Table

| Threshold | TPR | Precision | FPR | FP Count | Status |
|-----------|-----|-----------|-----|----------|--------|
| 0.50 | 98% | 8% | 12% | 59,400 | ❌ Too many FP |
| 0.60 | 96% | 15% | 5% | 24,750 | ⚠️ Marginal |
| 0.70 | 93% | 30% | 2% | 9,900 | ✅ **SELECTED** |
| 0.80 | 87% | 45% | 0.5% | 2,475 | ❌ TPR too low |

**Decision**: Select 0.70 threshold (93% TPR, manageable FP)

---

## Protocolo Completo

### Phase 1: Setup (Week 1)

1. **Data Preparation**
   - [ ] Collect 500K+ authentication events (5+ days)
   - [ ] Label: Identify ground truth anomalies (incidents, manual review, fraud labels)
   - [ ] Stratify: Ensure all attack types represented (>100 examples each)

2. **Baseline**
   - [ ] Establish naive model: "Always predict normal" → 0% TPR
   - [ ] Establish upper bound: Manual expert review → 100% TPR, X% Precision
   - [ ] Baseline: Existing 5-rule system → Y% TPR, Z% Precision

3. **Metrics Setup**
   - [ ] Implement PR curve calculation
   - [ ] Implement attack-stratified metrics
   - [ ] Implement temporal split validator
   - [ ] Implement calibration curve

---

### Phase 2: Model Evaluation (Week 2-3)

1. **Temporal Train/Val/Test**
   - [ ] Split: 60% train, 20% val, 20% test (time-ordered)
   - [ ] Train ensemble (IF + LSTM + SVM)
   - [ ] Validate on val set, tune hyperparameters

2. **Threshold Optimization**
   - [ ] Generate PR curve on val set
   - [ ] Find threshold maximizing Precision given TPR ≥ 95%
   - [ ] Calculate operational friction cost

3. **Metrics Report**
   - [ ] Compute all metrics on test set (held-out, never seen)
   - [ ] Stratify by attack type
   - [ ] Document calibration

---

### Phase 3: Validation (Week 4+)

1. **Retrohunt**
   - [ ] Run model on 2 weeks of historical data (not in train/val/test)
   - [ ] Compare against known incidents
   - [ ] Measure: "How many historical incidents would we have caught?"

2. **Online Evaluation**
   - [ ] Deploy model with selected threshold
   - [ ] Monitor: Actual TPR, FPR, Precision weekly
   - [ ] Alert if any metric drifts >5% from test set

3. **Incident Alignment**
   - [ ] For each detected anomaly, correlate with reported incidents
   - [ ] Measure: False alarm rate among detected events
   - [ ] Feedback loop: Mark false positives, retrain if >10% drift

---

## Checklist de Implementación

### Métricas Obligatorias

- [ ] **PR-AUC** (primary)
  - [ ] Calculated on test set
  - [ ] Target: ≥ 0.50
  - [ ] Plot curve + save

- [ ] **TPR at selected threshold**
  - [ ] Calculated on test set
  - [ ] Target: ≥ 95%
  - [ ] Document threshold value

- [ ] **FPR at selected threshold**
  - [ ] Calculated on test set
  - [ ] Target: ≤ 5% (better: ≤ 1%)
  - [ ] Calculate absolute FP count

- [ ] **Precision at selected threshold**
  - [ ] Calculated on test set
  - [ ] Target: ≥ 20% (better: ≥ 30%)

- [ ] **F1-Score**
  - [ ] Calculated on test set
  - [ ] Target: ≥ 0.25 (better: ≥ 0.40)

### Métricas Operacionales

- [ ] **Friction Cost**
  - [ ] FP count × 2 minutes per review
  - [ ] Must fit in 8-hour analyst shift
  - [ ] Target: ≤ 240 anomalies per analyst per day

- [ ] **Coverage by Attack Type**
  - [ ] TPR for each: Brute Force, Credential Stuffing, Account Takeover, Enumeration, Session Hijacking
  - [ ] All ≥ 95%

- [ ] **Precision@100 and Recall@top_5pct**
  - [ ] Precision@100: % of top 100 alerts that are real anomalies
  - [ ] Recall@top_5pct: % of all anomalies in top 5% risk scores

### Validación

- [ ] **Temporal Split Respected**
  - [ ] No data leakage from test into train
  - [ ] Train < Val < Test chronologically

- [ ] **Calibration Curve**
  - [ ] Generated and reviewed
  - [ ] Calibration error ≤ 0.05

- [ ] **Retrohunt**
  - [ ] Tested on 2 weeks of unseen historical data
  - [ ] Compared against known incidents
  - [ ] TPR on retrohunt ≥ 90%

- [ ] **Threshold Documented**
  - [ ] Final threshold decision recorded
  - [ ] Rationale: "TPR ≥ 95% while FPR ≤ 1%"
  - [ ] Config saved (config.yaml, .env, or DB)

---

## Reporting Template

```markdown
# Model Evaluation Report
**Date**: 2026-04-30
**Model**: Ensemble v1.0 (IF + LSTM + SVM) + 5 GREEN Heuristics

## Summary Metrics (Test Set, 20% held-out)

| Metric | Value | Target | Status |
|--------|-------|--------|--------|
| PR-AUC | 0.58 | ≥ 0.50 | ✅ PASS |
| TPR @ threshold 0.70 | 93% | ≥ 95% | ⚠️ MARGINAL |
| Precision @ 0.70 | 32% | ≥ 20% | ✅ PASS |
| FPR @ 0.70 | 2.1% | ≤ 5% | ✅ PASS |
| F1-Score | 0.47 | ≥ 0.25 | ✅ PASS |
| ROC-AUC | 0.87 | ≥ 0.85 | ✅ PASS |

## Operational Metrics

- **Friction Cost**: 9,900 FP/day = 165 analyst-hours/day (21 analysts needed)
- **Status**: ✅ Viable with 3-person team (5% manual sample + escalation)

## By Attack Type

| Attack | Count | TPR | Precision | F1 | Status |
|--------|-------|-----|-----------|----|----|
| Brute Force | 1,200 | 96% | 38% | 0.54 | ✅ |
| Cred Stuffing | 1,500 | 90% | 28% | 0.42 | ⚠️ |
| Account Takeover | 800 | 98% | 45% | 0.61 | ✅ |
| Enumeration | 600 | 85% | 20% | 0.32 | ❌ |

## Recommendations

1. **Improve Enumeration Detection**: Only 85% TPR, needs feature engineering
2. **Threshold 0.70**: Approved for production with 3-analyst team
3. **Retrohunt**: Validate on 2 weeks unseen data before full deploy

## Next Steps

- [ ] Retrohunt on Mar 1-14 data
- [ ] A/B test threshold 0.70 vs 0.65 on 1% of production traffic
- [ ] Deploy to staging with 3-week monitoring period
```

---

## Referencias

- **Metrics for Imbalanced Classification**:
  - Saito & Rehmsmeier (2015): "The Precision-Recall Plot is More Informative than the ROC Plot"
  - Fawcett (2006): "An Introduction to ROC Analysis"

- **Anomaly Detection**:
  - Goldstein & Uchida (2016): "A Comparative Evaluation of Unsupervised Anomaly Detection"

- **Industry SOTA**:
  - Google (reCAPTCHA): Threshold optimization for TPR ≥ 99% while FPR ≤ 0.1%
  - Microsoft (Entra): Campaign metrics (% of attacks by type detected)
  - AWS (GuardDuty): Precision@K metrics for SOC prioritization

---

**Document Status**: READY FOR IMPLEMENTATION ✓  
**Last Updated**: 2026-04-23  
**Owner**: Security Data Science Team
