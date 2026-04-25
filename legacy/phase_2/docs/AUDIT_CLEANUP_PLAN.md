# Audit y Cleanup: Qué Queda, Qué Es Legacy
## Antes de Avanzar a Phase 1

**Fecha**: 2026-04-23  
**Revisión**: Completa, archivo por archivo

---

## 📊 Resumen Ejecutivo

| Categoría | Acción | Cantidad |
|-----------|--------|----------|
| **CORE - KEEP** | Mantener, crítico para Phase 1 | 7 archivos |
| **REFERENCE - KEEP** | Mantener como referencia/contexto | 5 archivos |
| **LEGACY - DELETE** | Borrar, obsoleto | 13 archivos |
| **CODE - KEEP** | Mantener, implementación | 6 archivos |

**Total actual**: 31 archivos  
**Después del cleanup**: 18 archivos (42% reducción)

---

## 🎯 CORE DOCUMENTS (Phase 1 Critical)

Mantén estos. Son la fuente de verdad para Phase 1.

### ✅ `/docs/TECHNICAL_SPECIFICATION.md`
**Status**: ✓ KEEP (v1.1 actualizado)  
**Tamaño**: 63K  
**Propósito**: Arquitectura principal del sistema  
**Por qué**: Define modelos, API, decisión híbrida, features  
**Criticidad**: CRÍTICA — Guía toda la implementación

**Checkpoints**:
- [x] Actualizado con heurísticos (Phase 1 update)
- [x] Input schema: core + enhanced fields
- [x] API endpoints documentados
- [x] Configuración de modelos específicada

---

### ✅ `/docs/HEURISTIC_MODULE_PROPOSAL.md`
**Status**: ✓ KEEP (v1.0 nueva)  
**Tamaño**: 30K  
**Propósito**: 10 patrones de ataque, 3 fases  
**Por qué**: Define los 5 detectores GREEN para Phase 1  
**Criticidad**: CRÍTICA — Especificación de detectores

**Checkpoints**:
- [x] SOTA analysis (Google, Microsoft, AWS, Cloudflare)
- [x] 10 attack patterns documentados
- [x] Scoring methodology
- [x] Phase 1 GREEN: Credential Stuffing, Brute Force, Enumeration, ATO, Session Hijacking Basic

---

### ✅ `/docs/DETECTOR_PRIORITY_MATRIX.md`
**Status**: ✓ KEEP (v1.0 nueva)  
**Tamaño**: 10K  
**Propósito**: Clasificación GREEN/ORANGE/PURPLE por dificultad  
**Por qué**: Define qué implementar primero (Phase 1 MVP)  
**Criticidad**: CRÍTICA — Roadmap de implementation

**Checkpoints**:
- [x] 5 GREEN = Phase 1 (3-4 weeks)
- [x] Matriz de complejidad
- [x] Recomendaciones prioritarias

---

### ✅ `/docs/EVALUATION_METRICS_PROTOCOL.md`
**Status**: ✓ KEEP (v1.0 nueva)  
**Tamaño**: 20K  
**Propósito**: Cómo evaluar con clases desbalanceadas  
**Por qué**: Define TPR ≥ 95%, FPR ≤ 5%, validación temporal  
**Criticidad**: CRÍTICA — Validación de Phase 1

**Checkpoints**:
- [x] PR-AUC como métrica principal
- [x] Temporal split (no shuffle)
- [x] Threshold selection protocol
- [x] Métricas operacionales (friction cost)

---

### ✅ `/docs/REQUIREMENTS_ALIGNMENT_AUDIT.md`
**Status**: ✓ KEEP (v1.0 existente)  
**Tamaño**: 34K  
**Propósito**: Verificación 99.8% compliance con 14 requisitos  
**Por qué**: Demuestra alineación con Requerimientos.pdf  
**Criticidad**: MEDIA — Compliance, no implementación

---

### ✅ `/docs/INDEX.md`
**Status**: ✓ KEEP (v1.1 actualizado)  
**Tamaño**: 5K  
**Propósito**: Navegación de documentación  
**Por qué**: Punto de entrada para equipo  
**Criticidad**: MEDIA — UX de docs

---

### ✅ `/docs/Requerimentos.pdf`
**Status**: ✓ KEEP (original)  
**Tamaño**: Source of truth  
**Propósito**: 14 Decision Logic Directives originales  
**Por qué**: Requisitos formales de MercadoPago  
**Criticidad**: CRÍTICA — Legal/compliance

---

## 📚 REFERENCE DOCUMENTS (Context, Keep pero no crítico)

Mantén como referencia. Útil para contexto, pero no bloquean Phase 1.

### 🟡 `/docs/STATE_OF_ART_AND_IMPROVEMENTS.md`
**Status**: ✓ KEEP (v1.0 existente)  
**Tamaño**: 30K  
**Propósito**: Análisis "ML purity vs rules" y evasión  
**Por qué**: Justificación arquitectónica, buena para design reviews  
**Criticidad**: BAJA — Contexto educativo  
**Acción**: Guardar, referencia opcional

---

### 🟡 `/docs/IMPLEMENTATION_SUMMARY.md`
**Status**: ✓ KEEP (v1.0 existente)  
**Tamaño**: 10K  
**Propósito**: Overview rápido de 10 componentes  
**Por qué**: Útil para comunicar a stakeholders  
**Criticidad**: BAJA — Comunicación  
**Acción**: Guardar, usar para onboarding

---

### 🟡 `/docs/QUICKSTART.md`
**Status**: ✓ KEEP (v1.0 existente)  
**Tamaño**: 5K  
**Propósito**: Setup rápido (5 minutos)  
**Por qué**: Desarrolladores nuevos necesitan esto  
**Criticidad**: BAJA — DX  
**Acción**: Guardar, actualizar con Phase 1 endpoints

---

### 🟡 `/docs/README.md`
**Status**: ✓ KEEP (v1.0 existente)  
**Tamaño**: 10K  
**Propósito**: Documentación general del proyecto  
**Por qué**: Punto de entrada estándar  
**Criticidad**: BAJA — Estándar repo  
**Acción**: Guardar

---

### 🟡 `/docs/ML_MODEL_OPTIMIZATION_ROADMAP.md`
**Status**: ✓ KEEP (v1.0 nueva)  
**Tamaño**: 20K  
**Propósito**: Análisis de modelos para Phase 2-3  
**Por qué**: Decisión futura, no bloquea Phase 1  
**Criticidad**: BAJA — Phase 2+  
**Acción**: Guardar, leer en Phase 1.5

---

## 💻 CODE FILES (Implementación)

Mantén todos. Son el esqueleto de la implementación.

### ✅ `/preprocessing.py`
**Status**: ✓ KEEP  
**Líneas**: 480  
**Propósito**: 14 features de autenticación  
**Fase**: Phase 1 (fundación)  
**Acción**: Revisar, ajustar con detectores GREEN si es necesario

---

### ✅ `/models.py`
**Status**: ✓ KEEP  
**Líneas**: 650  
**Propósito**: IF + LSTM + SVM ensemble  
**Fase**: Phase 1 (ML component)  
**Acción**: Mantener como está

---

### ✅ `/hybrid_rules.py`
**Status**: ✓ KEEP (requiere actualización para 5 GREEN detectores)  
**Líneas**: 520  
**Propósito**: Heurísticos + hybrid decision (0.7ML + 0.3Rules)  
**Fase**: Phase 1 (crítico)  
**Acción**: EXPANDIR con 5 detectores GREEN (credential_stuffing, brute_force, enumeration, ato, session_hijacking_basic)

---

### ✅ `/api.py`
**Status**: ✓ KEEP  
**Líneas**: 480  
**Propósito**: FastAPI endpoints (/detect, /batch-detect, /health, /config)  
**Fase**: Phase 1  
**Acción**: Mantener, agregar endpoint /metrics para monitoreo

---

### ✅ `/train.py`
**Status**: ✓ KEEP  
**Líneas**: 380  
**Propósito**: Training pipeline  
**Fase**: Phase 1 (data prep)  
**Acción**: Actualizar para validación temporal correcta (no shuffle)

---

### ✅ `/example_usage.py`
**Status**: ✓ KEEP  
**Líneas**: 420  
**Propósito**: Ejemplo de uso de la API  
**Fase**: Phase 1 (DX)  
**Acción**: Actualizar con detectores GREEN

---

### ✅ `/config.yaml`
**Status**: ✓ KEEP (v1.0 existente)  
**Propósito**: Configuración de modelos, detectores, thresholds  
**Fase**: Phase 1  
**Acción**: Actualizar con estructura de detectores por fase (GREEN/ORANGE/PURPLE enabled flags)

---

### ✅ `/requirements.txt`
**Status**: ✓ KEEP  
**Propósito**: Dependencies  
**Acción**: Revisar, actualizar si es necesario

---

## ❌ LEGACY DOCUMENTS (Delete, obsoleto)

Borrar estos. Fueron útiles para análisis, pero reemplazados por documentos más nuevos.

### 🗑️ `_old_versions/anomaly_detection_plan.md` (38K)
**Razón**: Supersedido por TECHNICAL_SPECIFICATION.md  
**Cuándo se creó**: 16 abr  
**Reemplazo**: TECHNICAL_SPECIFICATION.md (v1.1)  
**Acción**: DELETE

---

### 🗑️ `_old_versions/anomaly_detection_plan_draft.html` (65K)
**Razón**: HTML draft, reemplazado por markdown  
**Reemplazo**: TECHNICAL_SPECIFICATION.md  
**Acción**: DELETE

---

### 🗑️ `_old_versions/anomaly_detection_plan.tex` (29K)
**Razón**: LaTeX draft, nunca compiló  
**Reemplazo**: TECHNICAL_SPECIFICATION.md  
**Acción**: DELETE

---

### 🗑️ `_old_versions/gap_analysis_and_refined_proposal.txt` (44K)
**Razón**: Análisis antiguo, reemplazado por REQUIREMENTS_ALIGNMENT_AUDIT.md  
**Fecha**: 22 abr  
**Reemplazo**: REQUIREMENTS_ALIGNMENT_AUDIT.md (34K, más conciso)  
**Acción**: DELETE

---

### 🗑️ `_old_versions/gap_analysis_and_refined_proposal.html` (46K)
**Razón**: HTML draft, análisis reemplazado  
**Reemplazo**: REQUIREMENTS_ALIGNMENT_AUDIT.md  
**Acción**: DELETE

---

### 🗑️ `_old_versions/gap_analysis_refined.html` (30K)
**Razón**: Versión anterior de HTML  
**Acción**: DELETE

---

### 🗑️ `_old_versions/gap_analysis_refined.tex` (19K)
**Razón**: LaTeX draft, nunca compiló  
**Acción**: DELETE

---

### 🗑️ `_old_versions/COMPATIBILITY_ANALYSIS.md` (17K)
**Razón**: Análisis antiguo, contenido integrado en TECHNICAL_SPECIFICATION.md  
**Fecha**: 22 abr  
**Acción**: DELETE

---

### 🗑️ `_old_versions/COMPILE_PDF_INSTRUCTIONS.md` (2.8K)
**Razón**: Instrucciones de compilación LaTeX, no necesarias  
**Acción**: DELETE

---

### 🗑️ `_old_versions/DOCUMENTO_COMPLETO.txt` (68K)
**Razón**: Huge monolithic document, reemplazado por modularización  
**Fecha**: 22 abr  
**Reemplazo**: TECHNICAL_SPECIFICATION.md + HEURISTIC_MODULE_PROPOSAL.md + otros  
**Acción**: DELETE

---

### 🗑️ `_old_versions/METRICAS_EVALUACION.txt` (43K)
**Razón**: Análisis antiguo de métricas, reemplazado por EVALUATION_METRICS_PROTOCOL.md  
**Fecha**: 22 abr  
**Reemplazo**: EVALUATION_METRICS_PROTOCOL.md (v1.0, 20K, más estructurado)  
**Acción**: DELETE

---

### 🗑️ `_old_versions/propuesta_refinada_completa.html` (52K)
**Razón**: HTML draft antiguo  
**Acción**: DELETE

---

### 🗑️ `_old_versions/refined_proposal_complete.html` (29K)
**Razón**: HTML draft antiguo  
**Acción**: DELETE

---

## 📊 Resumen de Cambios

### Antes del Cleanup
```
/docs/
├─ TECHNICAL_SPECIFICATION.md              ✓
├─ HEURISTIC_MODULE_PROPOSAL.md            ✓
├─ DETECTOR_PRIORITY_MATRIX.md             ✓
├─ EVALUATION_METRICS_PROTOCOL.md          ✓
├─ ML_MODEL_OPTIMIZATION_ROADMAP.md        ✓
├─ REQUIREMENTS_ALIGNMENT_AUDIT.md         ✓
├─ STATE_OF_ART_AND_IMPROVEMENTS.md        ✓
├─ IMPLEMENTATION_SUMMARY.md               ✓
├─ QUICKSTART.md                           ✓
├─ README.md                               ✓
├─ INDEX.md                                ✓
├─ Requerimentos.pdf                       ✓
├─ Challenge - Compliance Cybersecurity Candidate.pdf  ✓
└─ heuristic_propose/
   ├─ Reglas de ataque (1).pdf             ✓
   └─ deep-research-report.md              ✓

_old_versions/ [13 archivos LEGACY]
  ├─ anomaly_detection_plan.md             ✗
  ├─ anomaly_detection_plan_draft.html     ✗
  ├─ anomaly_detection_plan.tex            ✗
  ├─ gap_analysis_and_refined_proposal.txt ✗
  ├─ gap_analysis_and_refined_proposal.html ✗
  ├─ gap_analysis_refined.html             ✗
  ├─ gap_analysis_refined.tex              ✗
  ├─ COMPATIBILITY_ANALYSIS.md             ✗
  ├─ COMPILE_PDF_INSTRUCTIONS.md           ✗
  ├─ DOCUMENTO_COMPLETO.txt                ✗
  ├─ METRICAS_EVALUACION.txt               ✗
  ├─ propuesta_refinada_completa.html      ✗
  └─ refined_proposal_complete.html        ✗

Code files/ [6 archivos]
  ├─ preprocessing.py                      ✓
  ├─ models.py                             ✓
  ├─ hybrid_rules.py                       ✓
  ├─ api.py                                ✓
  ├─ train.py                              ✓
  ├─ example_usage.py                      ✓
  ├─ config.yaml                           ✓
  └─ requirements.txt                      ✓
```

### Después del Cleanup (Recomendado)

```
/docs/                                      [12 archivos CORE + REFERENCE]
├─ INDEX.md                                ✓ (entrada)
├─ TECHNICAL_SPECIFICATION.md              ✓ (arquitectura)
├─ HEURISTIC_MODULE_PROPOSAL.md            ✓ (detectores)
├─ DETECTOR_PRIORITY_MATRIX.md             ✓ (roadmap)
├─ EVALUATION_METRICS_PROTOCOL.md          ✓ (validación)
├─ ML_MODEL_OPTIMIZATION_ROADMAP.md        ✓ (future)
├─ REQUIREMENTS_ALIGNMENT_AUDIT.md         ✓ (compliance)
├─ STATE_OF_ART_AND_IMPROVEMENTS.md        🟡 (referencia)
├─ IMPLEMENTATION_SUMMARY.md               🟡 (referencia)
├─ QUICKSTART.md                           🟡 (referencia)
├─ README.md                               🟡 (referencia)
├─ Requerimentos.pdf                       ✓ (legal)
├─ Challenge - Compliance Cybersecurity Candidate.pdf  ✓ (legal)
└─ heuristic_propose/
   ├─ Reglas de ataque (1).pdf             ✓ (source)
   └─ deep-research-report.md              ✓ (source)

Code files/ [8 archivos]
  ├─ preprocessing.py                      ✓
  ├─ models.py                             ✓
  ├─ hybrid_rules.py                       ✓ (REQUIERE UPDATE)
  ├─ api.py                                ✓
  ├─ train.py                              ✓ (REQUIERE UPDATE)
  ├─ example_usage.py                      ✓
  ├─ config.yaml                           ✓ (REQUIERE UPDATE)
  └─ requirements.txt                      ✓

_old_versions/                              [BORRAR COMPLETAMENTE]
```

---

## ✅ Checklist de Cleanup

**Immediate Actions** (ANTES de Phase 1):

- [ ] **DELETAR** `_old_versions/` completamente (13 archivos, 485K)
  ```bash
  rm -rf /Users/adrianmedina/Desktop/MP/_old_versions
  ```

**Code Updates Needed**:

- [ ] **ACTUALIZAR** `/hybrid_rules.py` 
  - Agregar 5 detectores GREEN
  - Refactorizar de "5 rules" a "detector objects"
  - Implementar scoring por detector
  
- [ ] **ACTUALIZAR** `/train.py`
  - Implementar temporal split correcto
  - Validación temporal: Train 60%, Val 20%, Test 20%
  - Sin shuffling
  
- [ ] **ACTUALIZAR** `/config.yaml`
  - Estructura con `detectors.phase_1_green`
  - Feature flags para fase 2/3
  - Per-detector weights

**Documentation Validation**:

- [ ] Verificar que TECHNICAL_SPECIFICATION.md sea la fuente de verdad
- [ ] Verificar que INDEX.md apunte a documentos correctos
- [ ] Verificar links entre documentos

---

## 📌 Estado Final (Listo para Phase 1)

**Documentación**: 18 archivos (7 CORE + 5 REFERENCE)  
**Código**: 8 archivos (requiere 3 actualizaciones)  
**Legado**: 0 archivos (limpio)  

**Status**: ✅ LISTO PARA PHASE 1

---

**Document Status**: CLEANUP PLAN READY  
**Action Required**: Execute cleanup + code updates  
**Timeline**: 1-2 horas

