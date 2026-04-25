# Matriz de Prioridad de Detectores
## Clasificación por Dificultad de Implementación

**Fecha**: 2026-04-23  
**Basado en**: Clasificación del usuario + Análisis de complejidad técnica

---

## Resumen Ejecutivo

| Fase | # | Detectores | Total Score | Esfuerzo | ROI | Estado |
|------|---|-----------|-------------|----------|-----|--------|
| **PHASE 1 GREEN** | 5 | Credential Stuffing, Brute Force, Enumeration, ATO, +1 Bonus | 10-15pts | ⭐ Bajo | ⭐⭐⭐⭐⭐ | **DEBE HACERSE YA** |
| **PHASE 2 ORANGE** | 3 | Bot Activity, Distributed Attack, Recovery Abuse | 7-10pts | ⭐⭐ Medio | ⭐⭐⭐ | Si hay tiempo |
| **PHASE 3 PURPLE** | 2 | Control Evasion, Session Hijacking | 5-8pts | ⭐⭐⭐ Alto | ⭐⭐ | Solo si tiempo |
| **BONUS** | - | Password Spraying | 3pts | ⭐⭐ Medio | ⭐⭐⭐ | Fit-as-you-go |

---

## PHASE 1: GREEN (Implementar AHORA - Fácil)

### 1. Credential Stuffing (Distribuido, Lento) ✅

```
┌─────────────────────────────────────────────────┐
│ ✅ PRIORITY: CRITICAL                           │
│ Esfuerzo: ⭐ Bajo                               │
│ Complejidad Técnica: Media                       │
│                                                  │
│ Features Necesarios:                            │
│   • IP aggregation (unique_accounts, success%)  │
│   • ASN/Country/Device fingerprint correlation  │
│   • Sliding windows (5min, 1h, 24h)            │
│                                                  │
│ Scoring:                                         │
│   • >20 fallos sobre 10+ cuentas → +0.40      │
│   • DataCenter/VPN + multi-account → +0.25    │
│   • Fingerprint reuse → +0.20                  │
│   • Known trusted source → -0.15               │
│                                                  │
│ Test Cases: 15-20 (stuffing lento, rápido,    │
│                     rotación IP, legitimate bulk)
│                                                  │
│ Estado: LISTA PARA CODIFICAR                   │
└─────────────────────────────────────────────────┘
```

**Por qué es fácil:**
- Features ya existen en datos de login
- Lógica es agregación + comparación (no ML)
- Umbrales bien documentados (Splunk, Cloudflare)
- Testing simple: generar eventos en batch

---

### 2. Brute Force (Dirigido a Una Cuenta) ✅

```
┌─────────────────────────────────────────────────┐
│ ✅ PRIORITY: CRITICAL                           │
│ Esfuerzo: ⭐ Bajo                               │
│ Complejidad Técnica: Baja                        │
│                                                  │
│ Features Necesarios:                            │
│   • Contador de fallos por cuenta               │
│   • Temporal window (5min)                      │
│   • Distinct IPs atacando misma cuenta          │
│   • Pre-failure vs success correlation          │
│                                                  │
│ Scoring:                                         │
│   • >8 fallos en 5 min → +0.35                │
│   • 3+ IPs mismo account en 5 min → +0.25    │
│   • Success after failures → +0.40             │
│   • User has history of failures → -0.20      │
│                                                  │
│ Test Cases: 10-15                              │
│                                                  │
│ Estado: YA EXISTE (mejorar)                    │
└─────────────────────────────────────────────────┘
```

**Por qué es fácil:**
- Ya tienes una regla similar
- Solo refinar umbrales + agregar distributed IP check
- Reducir false positives con baseline por usuario

---

### 3. Account Enumeration ✅

```
┌─────────────────────────────────────────────────┐
│ ✅ PRIORITY: HIGH                               │
│ Esfuerzo: ⭐ Bajo                               │
│ Complejidad Técnica: Media                       │
│                                                  │
│ Features Necesarios:                            │
│   • Unique identifiers consultados              │
│   • Resultado por ID (success/fail/not_found)  │
│   • Response time variance                      │
│   • Endpoint (login vs password_reset)         │
│                                                  │
│ Scoring:                                         │
│   • >20 IDs en 10 min, una prueba cada → +0.30│
│   • Latency leak + pattern → +0.20            │
│   • Alternate endpoints (login/reset) → +0.25 │
│   • Low entropy IDs → +0.15                    │
│                                                  │
│ Test Cases: 12-18                              │
│                                                  │
│ Estado: NUEVA (similar a username discovery)   │
└─────────────────────────────────────────────────┘
```

**Por qué es fácil:**
- Es un patrón de volumen + timing
- No requiere estado complejo
- Bien documentado en OWASP Automated Threats

---

### 4. Account Takeover (ATO) ✅

```
┌─────────────────────────────────────────────────┐
│ ✅ PRIORITY: CRITICAL                           │
│ Esfuerzo: ⭐ Bajo-Medio                         │
│ Complejidad Técnica: Media-Alta                  │
│                                                  │
│ Features Necesarios:                            │
│   • Device nuevo + país nuevo (simultáneo)     │
│   • Failures → success (tight window)          │
│   • Acciones sensibles post-login              │
│   • Imposible travel (distancia + tiempo)      │
│   • Session concurrency                        │
│                                                  │
│ Scoring:                                         │
│   • New country + new device → +0.45          │
│   • Success after failures → +0.35             │
│   • Sensitive action post-login → +0.40       │
│   • Impossible travel → +0.30                  │
│   • User reported travel → -0.20               │
│                                                  │
│ Test Cases: 20-25 (muchas combinaciones)      │
│                                                  │
│ Estado: YA EXISTE (expandir con device check)  │
└─────────────────────────────────────────────────┘
```

**Por qué tiene cierta complejidad:**
- Requiere tracking de acciones post-login
- Geo-location puede ser ruidoso
- Necesita reducción de false positives sofisticada

**Cómo simplificar:**
- Start con solo "new country + new device"
- Post-auth actions en Phase 2

---

### 5. BONUS: Session Hijacking Básico ⭐

```
┌─────────────────────────────────────────────────┐
│ ⭐ PRIORITY: MEDIUM (Fit if time)               │
│ Esfuerzo: ⭐ Bajo                               │
│ Complejidad Técnica: Baja                        │
│                                                  │
│ Features Necesarios:                            │
│   • Same session_id                            │
│   • Contexto cambió (IP, device_fp)           │
│   • Ventana temporal corta (< 30 min)         │
│                                                  │
│ Scoring:                                         │
│   • Same session, distant IPs → +0.30         │
│   • Abrupt device change in session → +0.25   │
│                                                  │
│ Test Cases: 8-10                               │
│                                                  │
│ Estado: NUEVA (basado en tokens existentes)     │
└─────────────────────────────────────────────────┘
```

**Por qué es fácil:**
- Solo necesita session_id + IP + device_fp
- Correlación simple
- Baja false positive rate

---

## PHASE 2: ORANGE (Si hay tiempo - Medio)

### 6. Automated Bot Activity on Login

```
┌─────────────────────────────────────────────────┐
│ 🟠 PRIORITY: HIGH                               │
│ Esfuerzo: ⭐⭐ Medio                            │
│ Complejidad Técnica: Media                       │
│                                                  │
│ Features Nuevos:                                │
│   • TLS fingerprint (JA3, JA4)                 │
│   • Request timing variance                    │
│   • Client fingerprint (headless detection)    │
│   • JS challenge pass/fail                     │
│                                                  │
│ Scoring:                                         │
│   • Regular intervals + many requests → +0.30  │
│   • Headless library user-agent → +0.35       │
│   • No cookies / no JS support → +0.25        │
│   • Multiple IPs same fingerprint → +0.20     │
│                                                  │
│ Desafío Técnico:                                │
│   • ✓ User-agent es simple                     │
│   • ✓ Request timing es directo                │
│   • ✗ TLS fingerprinting requiere IP stack    │
│                                                  │
│ Test Cases: 15-20                              │
│                                                  │
│ Estado: NUEVA (requiere features TLS)          │
└─────────────────────────────────────────────────┘
```

**Dependencia:**
- Requiere capturar TLS fingerprints en IP stack
- Si no están disponibles, versión simplificada: solo user-agent + request timing

---

### 7. Distributed Attack (Coordinated Campaign)

```
┌─────────────────────────────────────────────────┐
│ 🟠 PRIORITY: HIGH                               │
│ Esfuerzo: ⭐⭐ Medio-Alto                       │
│ Complejidad Técnica: Alta                        │
│                                                  │
│ Features Nuevos:                                │
│   • ASN clustering                             │
│   • Temporal correlation entre IPs             │
│   • Campaign signature matching                │
│   • Related accounts graph                     │
│                                                  │
│ Scoring:                                         │
│   • 5+ IPs same account en 10 min → +0.30     │
│   • IPs comparten fingerprint → +0.28         │
│   • Campaign correlation detected → +0.25     │
│   • Temporal coordination > 0.8 → +0.20       │
│                                                  │
│ Desafío Técnico:                                │
│   • ✓ ASN clustering es estándar               │
│   • ✗ Temporal correlation es compleja         │
│   • ✗ Campaign signature = ML feature          │
│                                                  │
│ Test Cases: 20-25                              │
│                                                  │
│ Estado: NUEVA (requiere agregación compleja)   │
└─────────────────────────────────────────────────┘
```

**Cómo simplificar:**
- Start con solo "5+ IPs same account"
- Agregar fingerprint clustering en iteración 2

---

### 8. Password Recovery Abuse

```
┌─────────────────────────────────────────────────┐
│ 🟠 PRIORITY: HIGH                               │
│ Esfuerzo: ⭐⭐ Medio                            │
│ Complejidad Técnica: Media                       │
│                                                  │
│ Features Nuevos:                                │
│   • Endpoint (password_reset specifico)        │
│   • Correlación con login failures previos     │
│   • Reset count por account                    │
│                                                  │
│ Scoring:                                         │
│   • 10+ resets para multi-account → +0.28     │
│   • Resets repetidos mismo account → +0.30    │
│   • Reset after login failures → +0.25        │
│   • Endpoint-specific anomaly → +0.20         │
│                                                  │
│ Desafío Técnico:                                │
│   • ✓ Features ya están disponibles            │
│   • ✓ Lógica es agregación + correlación       │
│   • ✓ Bajo riesgo de false positives          │
│                                                  │
│ Test Cases: 12-18                              │
│                                                  │
│ Estado: NUEVA (similar a enumeration)          │
└─────────────────────────────────────────────────┘
```

**Por qué es mejor que otros ORANGE:**
- Features completamente disponibles
- No requiere nuevos signals
- Podría hacerse en Phase 1 si tiempo

---

## PHASE 3: PURPLE (Complicado - Solo si tiempo)

### 9. Control Evasion / Manipulation (API Probing)

```
┌─────────────────────────────────────────────────┐
│ 🟣 PRIORITY: MEDIUM                             │
│ Esfuerzo: ⭐⭐⭐ Alto                            │
│ Complejidad Técnica: Alta                        │
│                                                  │
│ Features Nuevos:                                │
│   • HTTP method (GET vs POST)                  │
│   • Request/response size anomaly               │
│   • WAF/reverse proxy signals                  │
│   • Payload structure anomaly                  │
│                                                  │
│ Scoring:                                         │
│   • Multiple 4xx/5xx errors → +0.25           │
│   • Unexpected HTTP method → +0.20            │
│   • Request structure anomaly → +0.20         │
│   • Exploratory pre-attack signal → +0.15     │
│                                                  │
│ Desafío Técnico:                                │
│   • ✗ Features son débiles/noisy               │
│   • ✗ Muchos FP (bots legítimos fallando)    │
│   • ✗ Patrón es exploratorio, difícil validar │
│                                                  │
│ Test Cases: 25-30 (muchas variaciones)        │
│                                                  │
│ Estado: NUEVA (requiere fine-tuning)           │
└─────────────────────────────────────────────────┘
```

**Por qué es difícil:**
- Patrón es ruidoso y poco específico
- Muchos clientes legítimos generan estos errors
- Validación temporal es compleja

**Cuándo implementar:**
- Después de Phase 1 + 2 operacionales
- Si ves patrón específico en tus logs

---

### 10. Session Hijacking / Token Replay (Avanzado)

```
┌─────────────────────────────────────────────────┐
│ 🟣 PRIORITY: MEDIUM                             │
│ Esfuerzo: ⭐⭐⭐ Alto                            │
│ Complejidad Técnica: Muy Alta                    │
│                                                  │
│ Features Nuevos:                                │
│   • Token invariants (algo en token cambió?)   │
│   • Concurrent session anomalies               │
│   • Abrupt context change patterns             │
│   • Related-ness de IPs/devices en sesión      │
│                                                  │
│ Scoring:                                         │
│   • Same session distant IPs → +0.35          │
│   • Abrupt device fingerprint change → +0.28  │
│   • Concurrent session anomalies → +0.20      │
│   • Session activity deviation → +0.20        │
│                                                  │
│ Desafío Técnico:                                │
│   • ✗ Requiere análisis de tokens cifrados    │
│   • ✗ Correlación session-múltiple es compleja│
│   • ✗ Estado distribuido (múltiples sesiones) │
│   • ✗ Muchos false positives (re-auth válida) │
│                                                  │
│ Test Cases: 30-40 (scenarios complejos)       │
│                                                  │
│ Estado: NUEVA (requiere arquitectura robusta)  │
└─────────────────────────────────────────────────┘
```

**Por qué es difícil:**
- Requiere tracking session-level complejo
- Correlación entre múltiples sesiones de un usuario
- Difícil distinguir de re-auth legítima
- Muchas variables de confusión (viajes, múltiples dispositivos)

**Alternativa simplificada:**
- Detectar solo "same session, different IP" (Session Hijacking básico)
- Deixar token invariants para más tarde

---

## BONUS: Password Spraying (Variable - Orange/Green)

```
┌─────────────────────────────────────────────────┐
│ 🟠 PRIORITY: MEDIUM-HIGH                        │
│ Esfuerzo: ⭐⭐ Medio                            │
│ Complejidad Técnica: Media                       │
│                                                  │
│ Diferencia con Credential Stuffing:             │
│   • CS: Muchas cuentas, pocas contraseñas     │
│   • PS: Pocas cuentas, muchas contraseñas     │
│                                                  │
│ Features:                                        │
│   • Unique accounts                            │
│   • Attempts per account (few)                 │
│   • Temporal distribution (spread out)         │
│   • Shared user-agent / fingerprint           │
│                                                  │
│ Scoring:                                         │
│   • 15+ cuentas, 2 intentos c/u → +0.32      │
│   • Patrón repetido multi-origen → +0.25     │
│   • High dispersion (baja per-account vol) → +0.20
│                                                  │
│ Complejidad: Media                              │
│                                                  │
│ Estado: NUEVA (variante de CS, pero separada)  │
└─────────────────────────────────────────────────┘
```

**Dónde incluir:**
- Podría ser Phase 1.5 (después de Credential Stuffing)
- O Phase 2 (si el tiempo lo permite)
- Es más fácil que Bot Activity

---

## Matriz de Complejidad Técnica

```
                    Volumen de Código
           ┌─────────────────────────┐
           │  Bajo    │   Medio   │ Alto
           ├──────────┼───────────┼────
Low        │ Enum(1)  │  BF(2)    │
Dep.       │ Stuffing │  ATO(3)   │
           ├──────────┼───────────┼────
Medium     │ Sess(B)  │ Recovery  │ Bot(2)
Dep.       │          │           │ Dist(2)
           ├──────────┼───────────┼────
High       │          │  Evasion  │ Hijack(3)
Dep.       │          │  (many)   │ (state)
           └──────────┴───────────┴────
```

**Legend:**
- **(N)** = Número de features nuevos que requiere
- **Bajo/Medio/Alto Dep.** = Dependencias en features existentes

---

## Recomendación Ejecutiva

### Para MVP (Ahora - 3-4 semanas)

Implementar **EXACTAMENTE** estos 5:

1. ✅ **Credential Stuffing** (distribuido, lento)
2. ✅ **Brute Force** (refinar existente)
3. ✅ **Account Enumeration** (nuevo, fácil)
4. ✅ **Account Takeover** (expandir existente)
5. ⭐ **Session Hijacking Básico** (si sobra tiempo)

**Salida:**
- Hybrid decision layer operacional: `s_final = 0.7×s_ML + 0.3×s_rules`
- 5 detectores con scoring ponderado
- Explicabilidad: rules_fired[] + detector_details[] en respuesta

### Para Phase 2 (Si hay tiempo - 2-3 semanas más)

Agregar los 3 ORANGE que aumentan cobertura:

1. 🟠 **Password Recovery Abuse** (Features ya hay, baja complejidad)
2. 🟠 **Distributed Attack** (Campaign-level, más complejo)
3. 🟠 **Automated Bot Activity** (Si TLS fingerprints disponibles)

### Para Phase 3 (Después de Phase 2 validada)

Solo si el sistema está sólido:

1. 🟣 **Control Evasion** (Noisy, requiere tuning)
2. 🟣 **Session Hijacking Avanzado** (Arquitectura compleja)

---

## Próximos Pasos

1. **Hoy**: Aprobación de esta matriz
2. **Esta semana**: Empezar Phase 1 Week 1 (feature engineering)
3. **Semana 2**: Codificar 5 GREEN detectores
4. **Semana 3**: Testing + validación temporal
5. **Semana 4**: Deploy staging + ajustes

---

**Document Status**: Ready for Development  
**Last Updated**: 2026-04-23  
**Recommended Action**: START PHASE 1 NOW
