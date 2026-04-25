# ML Model Optimization Roadmap
## Future Improvements for Phase 2-3

**Fecha**: 2026-04-23  
**Versión**: 1.0  
**Status**: Strategic Planning (Not Phase 1)  
**Audience**: Data Scientists, Tech Leads, Architecture Review

---

## Tabla de Contenidos

1. [Contexto](#contexto)
2. [Análisis de Redundancia](#análisis-de-redundancia)
3. [Evaluación Actual de Modelos](#evaluación-actual-de-modelos)
4. [Tres Paths de Optimización](#tres-paths-de-optimización)
5. [Decisión Trigger](#decisión-trigger)
6. [Implementación](#implementación)

---

## Contexto

### Pregunta Planteada
Con la expansión de 5 reglas heurísticas a 15 detectores explícitos, **¿siguen siendo relevantes los 3 modelos ML (IF, LSTM, SVM)?**

### Respuesta Corta
**SÍ, pero con matices. Son complementarios, no redundantes.**

**Decisión para MVP (Phase 1)**:  
Mantener arquitectura actual. Evaluar optimizaciones en Phase 2-3.

---

## Análisis de Redundancia

### 1. Isolation Forest (35% weight) - PARCIALMENTE REDUNDANTE ⚠️

#### Propósito Actual
Detectar "global outliers" — eventos raros distribuidos en el espacio de 14 features.

#### Análisis de Complementariedad

**Redundancia identificada**:
```
Heurísticos que cubren territorio similar:

✗ Credential Stuffing Detector
  - Agregación multi-IP + multi-account
  - Detecta distribuciones raras de IPs contra cuentas
  - IF también detecta "muchas IPs contra muchas cuentas"

✗ Distributed Attack Detector
  - Coordinación entre múltiples IPs
  - IF mira distribuciones anomalas globales
  - Posible overlap en "patrón distribuido"

✗ Account Takeover Detector
  - Contexto desviado (nuevo país + nuevo device)
  - IF detecta "combinaciones raras de features"
  - Overlap en "anomalía multidimensional"
```

**Sigue siendo útil para**:
- Ataques que no son "credential stuffing" pero sí distribuciones raras
- Anomalías en combinaciones de features que no tienen detector heurístico explícito
- Drift detection: cambios en la población base de eventos normales
- Portfolio defense: capas redundantes > resiliencia

#### Veredicto
**Parcialmente redundante. Candidato para optimización en Phase 2.**

---

### 2. LSTM Autoencoder (45% weight) - ALTAMENTE COMPLEMENTARIO ✅

#### Propósito Actual
Detectar anomalías en secuencias temporales — orden de eventos, timing, patrones dinámicos.

#### Análisis de Complementariedad

**Diferencia clave**:
```
Heurísticos:     Evalúan UN evento o UNA ventana fija
LSTM:            Evalúa SECUENCIAS de eventos (N depende de N-1, N-2, ...)

Ejemplo de patrón que solo LSTM ve:
  Event 1: Login fails (5 min)
  Event 2: 10 min pausa
  Event 3: Login fails (5 min)
  Event 4: 5 min pausa
  Event 5: Login SUCCESS

Detector heurístico brute-force: "3 fails in 5min → score +0.35"
LSTM: "Reconstrucción error alto → score +0.40" 
      (Porque la SECUENCIA es anómala, no coincide con patrones normales)
```

**Detecta sin sobreposición**:
- Comportamiento temporal anómalo que viola patrón histórico
- Transiciones inesperadas entre estados de login
- Reconstructión error como "algo está fuera de orden"
- Timing inusual entre intentos

**No hay heurístico que capture esto explícitamente.**

#### Veredicto
**Altamente complementario. NO cambiar. Considerar aumentar peso en Phase 2.**

---

### 3. One-Class SVM (20% weight) - MODERADAMENTE REDUNDANTE ⚠️

#### Propósito Actual
Detectar anomalías de densidad local — eventos que caen en regiones de baja densidad.

#### Análisis de Complementariedad

**Redundancia identificada**:
```
Heurísticos que cubren territorio similar:

✗ Unfamiliar Sign-In Properties
  - Aprende baseline por usuario/cliente
  - SVM también detecta "desviación de densidad local"
  - Posible overlap en "propiedades no familiares"

✗ Account Takeover Detector
  - Contexto desviado = baja densidad en esa región
  - SVM mira densidad multidimensional
  - Overlap en "anomalía de contexto"

✗ Session Hijacking Detector
  - Cambio abrupto de fingerprint = baja densidad
  - SVM detecta eso también
```

**Sigue siendo útil para**:
- Detección de densidad multi-dimensional (difícil capturar con reglas binarias)
- Combinaciones raras de features sin regla explícita
- Non-linear boundaries en feature space
- Patrón emergente no cubierto por detector heurístico

#### Veredicto
**Moderadamente redundante. Candidato para evaluación en Phase 2.**

---

## Evaluación Actual de Modelos

### Matriz de Redundancia (Conceptual)

```
                    Cobertura de Heurísticos
                         (15 detectores)
         ┌──────────────────────────────┐
         │ ALTO   │ MEDIO  │ BAJO       │
         ├────────┼────────┼────────────┤
IF       │  ███   │  ███   │            │  ← Redundancia ALTA
         │        │        │            │     Considera: 35%→25%
         ├────────┼────────┼────────────┤
LSTM     │        │        │  ✓✓✓       │  ← Complementario 100%
         │        │        │  KEEP      │     Mantener: 45%
         ├────────┼────────┼────────────┤
SVM      │  ██    │  ██    │  ??        │  ← Redundancia MEDIA
         │        │        │            │     Considera: 20%→15%
         └────────┴────────┴────────────┘
```

### Scoring Actual: 0.35×IF + 0.45×LSTM + 0.20×SVM

| Aspecto | IF | LSTM | SVM |
|---------|-----|------|-----|
| **Complementariedad** | Media | Muy Alta | Media |
| **Redundancia** | Alta | Baja | Media |
| **Costo de mantener** | Bajo | Medio | Bajo |
| **Poder detectivo** | Bueno | Excelente | Bueno |
| **Cambiar en P1?** | NO | NO | NO |
| **Evaluar en P2?** | SÍ (↓) | NO | SÍ (↓) |

---

## Tres Paths de Optimización

### Path A: Conservative (RECOMENDADO para MVP)

**Acción**: Mantener IF(35%) + LSTM(45%) + SVM(20%)

**Justificación**:
- ✓ Arquitectura probada, conocida
- ✓ LSTM es complementario, no hay riesgo
- ✓ IF y SVM aportan "cobertura de seguridad" aunque con algo de redundancia
- ✓ Sin riesgo de validación nueva
- ✓ Portfolio defense: redundancia aceptable (< 20%)

**Cuándo cambiar**: Phase 2-3, después de validar Phase 1

**Timeline**: NOW (Phase 1)

```
Phase 1 (3-4 weeks):
├─ Mantén modelos igual
├─ Implementa 5 detectores GREEN
├─ Valida que heurísticos + ML juntos > solo uno
└─ Mide redundancia real (% eventos atrapados por ambos)
```

---

### Path B: Balanced Reweighting (PHASE 2)

**Acción**: Ajustar pesos sin cambiar modelos

```
Actual:    IF(35%) + LSTM(45%) + SVM(20%)
Propuesto: IF(25%) + LSTM(50%) + SVM(15%)

Justificación:
- LSTM demuestra ser más valioso → aumentar a 50%
- IF tiene redundancia documentada → bajar a 25%
- SVM tiene valor moderado → bajar a 15%
- Total: sigue sumando 1.0
```

**Ventajas**:
- ✓ Sin cambio arquitectónico
- ✓ Solo ajuste de hiperparámetros
- ✓ Implementación simple (1 línea de config)
- ✓ Bajo riesgo

**Desventajas**:
- ✗ Requiere validación temporal en Phase 2 (2-3 weeks)
- ✗ No elimina redundancia, solo la rebalancéa

**Cuándo hacer**: Después de Phase 1 estable

**Timeline**: Phase 2, Week 1

```
Phase 2 Week 1:
├─ Analiza métricas de Phase 1
├─ ¿Es LSTM el 45% del éxito?
├─ ¿Es IF parcialmente redundante?
├─ Ajusta pesos → config.yaml
└─ Revalida en 2 weeks de datos históricos
```

---

### Path C: Aggressive Modernization (PHASE 3, Si Tiempo)

**Acción**: Reemplazar componentes

```
Actual:
  IF (35%)       → Detecta global outliers
  LSTM (45%)     → Detecta temporal anomalies
  SVM (20%)      → Detecta local density anomalies

Propuesto:
  LSTM Seq (30%)       → Detectar orden de eventos raro
  LSTM Seq2Seq (50%)   → Mejora temporal, reconstrucción mejorada
  GradientBoosting (20%) → Poder predictivo > IF/SVM
```

**Justificación**:
- ✓ Menos redundancia con heurísticos
- ✓ Modelos más modernos (2025 SOTA)
- ✓ Mejor poder detectivo (GB outperforms IF/SVM en muchos casos)
- ✓ 2x LSTM = temporal especializado

**Desventajas**:
- ✗ Requiere reentrenamiento completo (4-6 weeks)
- ✗ Nueva validación temporal completa
- ✗ Riesgo: desempeño podría bajar con nuevos modelos
- ✗ Complejidad: 2 LSTM + 1 GB es más difícil de debuggear
- ✗ Curva de aprendizaje: equipos necesitan expertise

**Cuándo hacer**: Phase 3, SOLO si Phase 1-2 validan que vale la pena

**Timeline**: Phase 3, Week 1-4 (entrenamiento) + Week 5-6 (validación)

```
Phase 3 Week 1-4:
├─ Preparar datos, features
├─ Entrenar 2 LSTM Seq + 1 GradientBoosting
├─ Validación temporal en Phase 1 data
└─ A/B test: Modelos viejo vs nuevo

Phase 3 Week 5-6:
├─ Retrohunt en 4 semanas históricas
├─ Si F1 > 5% mejor → SWITCH
├─ Si F1 peor o similar → REVERT
└─ Deploy con feature flags (gradual rollout)
```

---

## Decisión Trigger

### Cómo Decidir Qué Path Seguir

**En Phase 1.5 (post-validación de 5 detectores GREEN):**

#### Métrica 1: Redundancia Real
```python
# % de anomalías detectadas por AMBOS (ML AND Rules)

redundancy = (anomalies_detected_by_both / anomalies_detected_by_ml) * 100

Decision logic:
  if redundancy < 20%:
      → Path A: Mantener, IF/SVM son valiosos
  elif 20% <= redundancy <= 40%:
      → Path B: Considerar reweighting en Phase 2
  elif redundancy > 50%:
      → Path C: Strong case para reemplazar modelos
```

#### Métrica 2: Contribución por Modelo
```python
# ¿Cuál modelo atrapa cuál ataque?

for attack_type in [BruteForce, CredentialStuffing, ...]:
    tp_by_if = count(detected_by_IF_only)
    tp_by_lstm = count(detected_by_LSTM_only)
    tp_by_svm = count(detected_by_SVM_only)
    
    print(f"{attack_type}: IF={tp_by_if}, LSTM={tp_by_lstm}, SVM={tp_by_svm}")

Decision:
  - LSTM alta en ataques temporales → Aumentar peso
  - IF alta en ataques distribuidos (también heurísticos) → Bajar peso
  - SVM sin patrón claro → Considerar reemplazar
```

#### Métrica 3: Performance Delta
```python
# Impacto de remover cada modelo

f1_baseline = 0.47  # Con IF + LSTM + SVM

# Remover IF por 1 week, validate
f1_without_if = 0.44
delta_if = (0.47 - 0.44) / 0.47 = 6.4%  → IF contribuye 6.4%

# Remover LSTM por 1 week
f1_without_lstm = 0.38
delta_lstm = (0.47 - 0.38) / 0.47 = 19%  → LSTM contribuye 19%

# Remover SVM por 1 week
f1_without_svm = 0.45
delta_svm = (0.47 - 0.45) / 0.47 = 4.3%  → SVM contribuye 4.3%

Decision:
  - Si delta_lstm > 15%: LSTM es oro, aumentar peso
  - Si delta_if < 5%: IF es marginalmente útil, bajar peso
  - Si delta_svm < 5%: SVM es dispensable, considerar remover
```

---

## Implementación

### Path A (NOW - Phase 1)

**Archivo**: `config.yaml`
```yaml
ensemble:
  weights: [0.35, 0.45, 0.20]  # IF, LSTM, SVM (UNCHANGED)
  normalization: quantile
```

**Acción**: Nada. Procede con Phase 1.

---

### Path B (Phase 2 - Post-Validation)

**Decisión Trigger**:
```
if redundancy_rate < 40% AND lstm_contribution > 15%:
    → Proceed with Path B
else:
    → Reconsider (Path A okay, or Path C)
```

**Implementación**:
```yaml
# Week 1 of Phase 2
ensemble:
  weights: [0.25, 0.50, 0.15]  # IF(↓), LSTM(↑), SVM(↓)
  normalization: quantile
```

**Validación**: 2 weeks retrohunt + A/B test

**Expected outcome**: F1 score +2-4% improvement

---

### Path C (Phase 3 - Aggressive)

**Decisión Trigger**:
```
if redundancy_rate > 50% OR (delta_lstm > 20% AND delta_if < 5%):
    → Consider Path C
else:
    → Path A or B sufficient
```

**Implementación**:
1. **Week 1-2**: Data prep + feature selection
2. **Week 3-4**: Train 2 LSTM Seq + GradientBoosting
3. **Week 5-6**: Validación temporal + retrohunt

**Expected outcome**: F1 score +5-10% improvement (if successful)

**Risk mitigation**:
- Keep old models in parallel (feature flagged)
- Gradual rollout (5% → 25% → 50% → 100%)
- Rollback plan if performance degrades

---

## Checklist: Decision Points

### Phase 1.5 (Week 4-5)

- [ ] Compute redundancy rate
- [ ] Analyze contribution by model
- [ ] Compute performance delta (IF, LSTM, SVM ablation)
- [ ] Decision meeting: Which path?
- [ ] Document decision in DECISION_LOG.md
- [ ] Notify stakeholders

### Phase 2 (If Path B chosen)

- [ ] Update config.yaml with new weights
- [ ] Validate on 2 weeks historical data
- [ ] A/B test new vs old weights (5% traffic)
- [ ] Monitor metrics (F1, TPR, FPR, Precision)
- [ ] Full rollout if F1 improves ≥ 2%

### Phase 3 (If Path C chosen)

- [ ] Assign ML engineer (6 weeks)
- [ ] Environment setup (GPU, libraries)
- [ ] Training pipeline (LSTM Seq, LSTM Seq2Seq, GB)
- [ ] Temporal validation (4-6 weeks)
- [ ] A/B test old vs new models
- [ ] Feature flag infrastructure
- [ ] Gradual rollout plan
- [ ] Rollback procedure

---

## Referencias y Contexto

### Por Qué Esta Decisión Importa

1. **Costo de mantener IF/SVM si redundante**: ~5-10% computational overhead
2. **Beneficio de optimizar**: +2-10% en F1 score = +200-1000 verdaderos ataques detectados
3. **Riesgo de no optimizar**: Sistema subóptimo pero funcional
4. **Riesgo de optimizar agresivamente**: Regresión en performance, reentrenamiento costoso

### Principios de Decisión

- **Phase 1**: De-risk. Use known components.
- **Phase 2**: Evaluate. Measure redundancy, make informed choice.
- **Phase 3**: Optimize. Only if data justifies investment.

### Alternativas No Consideradas

- **Remover IF/SVM completamente**: NO. Portfolio defense > single point of failure.
- **Usar solo ML (sin heurísticos)**: NO. Hybrid 70/30 es SOTA estándar.
- **Cambiar ML en Phase 1**: NO. MVP debe de-risk.

---

## Conclusión

**Recomendación Ejecutiva**:

1. **Ahora (Phase 1)**: Mantén IF + LSTM + SVM como está. Implementa 5 detectores GREEN.
2. **Phase 1.5**: Mide redundancia y contribución de cada modelo.
3. **Phase 2**: Elige Path B o Path C basado en datos de Phase 1.
4. **Phase 3**: Ejecuta optimización elegida con validación rigurosa.

**Línea de fondo**: No cambies nada ahora. Mide primero. Optimiza después, informado por datos.

---

**Document Status**: Ready for Strategic Review  
**Last Updated**: 2026-04-23  
**Owner**: Technical Architecture Team
