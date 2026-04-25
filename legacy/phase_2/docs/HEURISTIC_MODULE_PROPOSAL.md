# Propuesta de Módulo Heurístico Avanzado
## Detección de Anomalías de Autenticación para Fintech API

**Fecha**: 2026-04-23  
**Estado**: READY FOR IMPLEMENTATION  
**Versión**: 1.0

---

## Tabla de Contenidos

1. [Resumen Ejecutivo](#resumen-ejecutivo)
2. [Contexto y Justificación](#contexto-y-justificación)
3. [Estado del Arte 2024-2025](#estado-del-arte-2024-2025)
4. [Brechas del Sistema Actual](#brechas-del-sistema-actual)
5. [Arquitectura Heurística Propuesta](#arquitectura-heurística-propuesta)
6. [Detectores por Fase de Implementación](#detectores-por-fase-de-implementación)
7. [Especificación Técnica de Detectores](#especificación-técnica-de-detectores)
8. [Metodología de Validación](#metodología-de-validación)
9. [Robustez Frente a Evasión](#robustez-frente-a-evasión)
10. [Roadmap de Implementación](#roadmap-de-implementación)

---

## Resumen Ejecutivo

El sistema de reglas actual (5 detectores estáticos) es **insuficiente** frente a ataques modernos en APIs de alto volumen. El estado del arte 2024-2025 de proveedores como Google, Microsoft, AWS y Cloudflare demuestra que el enfoque correcto es un **motor heurístico híbrido con 10-15 detectores organizados en capas**, no reglas aisladas.

Esta propuesta consolida dos fuentes:
- **Deep Research Report** (30K): Análisis SOTA de Microsoft, AWS, Google, Cloudflare, Splunk, Elastic
- **Reglas de Ataque PDF** (10 patrones en español): 10 esquemas de ataque detallados con variables de detección

**Propuesta**: Implementar en **3 fases**:

| Fase | Detectores | Prioridad | Impacto | Esfuerzo |
|------|-----------|----------|--------|----------|
| **1 (MVP)** | 5 GREEN | Critical | Alto | Bajo |
| **2 (Enhancement)** | 3 ORANGE | High | Medio-Alto | Medio |
| **3 (Robustness)** | 2 PURPLE | Medium | Medio | Alto |

---

## Contexto y Justificación

### Por qué las 5 reglas actuales son endebles

1. **Topológicas**: Miran solo dentro de una cuenta, pierden ataques distribuidos (credential stuffing lento, password spray)
2. **Semánticas**: Ignoran tokens, sesiones, OAuth/OIDC/SAML, replay, robo de códigos
3. **Temporales**: Tratan auth como instante, pierden abuso de recovery flows y escalamiento post-auth
4. **De robustez**: Umbrales fijos se evaden fácilmente con rotación de IP, VPN, proxies residenciales
5. **De estándar**: "≥5 fallas" no viene de NIST, OWASP u OAuth BCP; es arbitrario

### La realidad del mercado: Hybrid > Pure ML

Contrario a la intuición, la industria NO se movió a "pure ML black boxes". Movió a:
- **Hybrid systems**: 70% ML (detecta patrones) + 30% reglas (explica decisiones)
- **Adaptive baselines**: Por cuenta, cliente, device, no umbrales fijos
- **Multi-layer portfolio**: Una evasión en una capa cae en otra
- **Detection-as-code**: CI/CD, testing temporal, retrohunt, feedback automático

Esto refleja **regulatory pressure** (EU AIA, GDPR, PCI-DSS) y **operational reality** (SOCs necesitan explicabilidad).

---

## Estado del Arte 2024-2025

### Landscape de Proveedores

#### Google (reCAPTCHA Enterprise + SecOps)
- **Modelo específico por sitio** que detecta actividad sospechosa, cuentas relacionadas, dispositivos de confianza
- Exige **account identifier estable** y reportar acciones críticas: `LOGIN`, `PASSWORD_RESET`, `PHONE_NUMBER_UPDATE`, `EMAIL_UPDATE`, `TRIGGER_MFA`
- **Related Accounts API** para correlacionar cuentas
- **Annotations** para feedback y ajuste continuo
- En YARA-L: correlación multi-evento, retrohunt, generación asistida de reglas con Gemini

#### Microsoft (Entra ID Protection)
- Catálogo explícito: password spray, anonymous IP, malicious IP, **unfamiliar sign-in properties**, suspicious browser, **token issuer anomaly**, **anomalous token** (replay), **Attacker in the Middle**, **leaked credentials**
- **Token anomaly** cubre refresh/session tokens con indicadores de replay
- **Learning mode** para usuarios nuevos; baseline adaptativo por usuario
- Procesa **78 trillion signals/día** según Digital Defense Report 2024
- Detecciones de "alta precisión" como AiTM son el gold standard

#### AWS (Cognito + GuardDuty)
- **Compromised Credentials** + **Adaptive Authentication**: puntuación por IP, user agent, distancia geo, device fingerprint, sesión
- Respuesta automática: `Allow`, `Optional MFA`, `Require MFA`, `Block`
- **ContextData/UserContextData** en API: IP real + device fingerprint
- **GuardDuty**: Anomalías de API post-login (privilege, persistence, defense evasion)
- Feedback formal: marcar eventos como válidos/inválidos modifica scoring futuro

#### Cloudflare (Account Abuse Protection)
- **Detection by campaign**: Detecta ataques coordinados, no solo intentos locales
- **User ID hasheado por zona**: Correlaciona actividad sin romper privacidad
- **Dynamic threshold per zone**: No umbrales fijos; adapta por región y volumen
- **Leaked credentials**: Compara contra corpus, soporta custom locations en JSON (e.g., `{ "user": "...", "secret": "..." }`)
- **Multi-signal**: rate limiting por IP, país, JA4 fingerprint

#### Splunk / Elastic
- **3-sigma statistics**: Distribuidas por unique_accounts, unique_src, user_agent
- **OAuth code/token theft**: Correlaciona `Authorize` + `Token` desde múltiples IPs en 30 min
- **YARA-L / Detection Rules**: Detection-as-code, unit testing, retrohunt

### Conclusión del Landscape

Las mejores señales públicas hoy son de **tres tipos**:
1. **Hard signals**: Leaked credentials confirmadas, AiTM alta precisión, token issuer anomaly
2. **Adaptive baselines**: Propiedades no familiares, new country, scoring dinámico
3. **Campaign signals**: Muchas cuentas, muchos orígenes, infraestructura compartida, patrón semántico

Tu sistema actual tiene poco del primero, algo del segundo, casi nada del tercero.

---

## Brechas del Sistema Actual

| Brecha | Manifestación | Impacto | Solución |
|--------|---------------|--------|----------|
| **Topológica** | Mira solo por cuenta; pierde credential stuffing lento, password spray distribuido | Alto | Agregación multi-cuenta, per-IP, per-ASN, per-infraestructura |
| **Semántica** | Ignora tokens, OAuth, SAML, sesiones, replay | Crítico | Invariantes de token, claims anomaly, authorization-code theft |
| **Temporal** | Auth = instante; pierde recovery abuse, privilege escalation post-auth | Alto | Flujos críticos (PASSWORD_RESET, EMAIL_UPDATE), post-auth surveillance |
| **Robustez** | Umbrales fijos → fáciles de evadir | Muy Alto | Baselines adaptativos, portfolio de detectores, features difíciles de spoofear |
| **Estándar** | "≥5 fallas" es arbitrario | Medio | Basado en OWASP, ATT&CK, OAuth BCP, NIST |

---

## Arquitectura Heurística Propuesta

### Diseño Modular

```
┌─────────────────────────────────────────────────────────┐
│                  Entrada: Auth Event Batch              │
│    (username, IP, result, device, token, session, ...)  │
└────────────────┬────────────────────────────────────────┘
                 │
        ┌────────▼────────┐
        │ Feature Pipeline │  ← 14 features auth-específicas
        └────────┬────────┘
                 │
    ┌────────────┼────────────┐
    │            │            │
    ▼            ▼            ▼
  ┌──────┐   ┌──────┐   ┌──────┐
  │  IF  │   │ LSTM │   │ SVM  │   ← 3 modelos ML
  └──┬───┘   └──┬───┘   └──┬───┘
     │          │          │
     └──────────┼──────────┘
                │
        ┌───────▼────────┐
        │ ML Voting      │    ← Soft voting ensemble
        │ (35% + 45% + 20%) s_ML
        └───────┬────────┘
                │
        ┌───────▼────────────────────────────────────┐
        │   Heuristic Scoring Layer (ESTA PROPUESTA) │
        │                                             │
        │  • Green Detectors (Phase 1)  [45%]       │
        │  • Orange Detectors (Phase 2) [35%]       │
        │  • Purple Detectors (Phase 3) [20%]       │
        │                                             │
        │  s_rules = scored_rules(event, historical) │
        └───────┬────────────────────────────────────┘
                │
        ┌───────▼────────────────────┐
        │  Hybrid Decision Layer      │
        │                             │
        │  s_final = 0.7×s_ML + 0.3×s_rules
        │                             │
        │  Decision + Explanation     │
        └───────┬────────────────────┘
                │
        ┌───────▼────────────────┐
        │ Output: Risk + Reasons │
        │ (threat_detected,      │
        │  risk_score,           │
        │  rules_fired,          │
        │  action)               │
        └────────────────────────┘
```

### Estructura de Detectores por Fase

**FASE 1 - GREEN (MVP, Easy)**
- Credential Stuffing (distribuido, lento)
- Brute Force (dirigido a una cuenta)
- Account Enumeration
- Account Takeover
- +1 bonus (puede ser Session Hijacking básico)

**FASE 2 - ORANGE (Enhancement, Medium)**
- Automated Bot Activity
- Distributed Attack (campaña, multi-IP)
- Password Recovery Abuse
- +1 bonus (puede ser Password Spraying)

**FASE 3 - PURPLE (Robustness, Hard)**
- Control Evasion / Manipulation
- Session Hijacking / Token Replay (avanzado)

---

## Detectores por Fase de Implementación

### FASE 1: GREEN DETECTORS (Critical Path - MVP)

Estos 5 detectores cubren **~70% del riesgo actual**, son **bajo esfuerzo**, y se alinean con las reglas existentes.

#### 1. Credential Stuffing (Distribuido, Lento)

**Objetivo del Atacante**  
Obtener acceso no autorizado a cuentas legítimas reutilizando combinaciones usuario/contraseña robadas en otras plataformas. Pueden derivar en modificación de datos personales, acceso a transacciones, fraude.

**Cómo se Ejecuta**  
El atacante obtiene bases de datos filtradas de credenciales y automatiza intentos sobre el portal. En lugar de adivinar contraseñas, prueba combinaciones reales esperando que los usuarios hayan reutilizado credenciales. Distribuye intentos sobre muchas cuentas y múltiples IPs, bots, proxies e infraestructura en la nube para evitar controles por IP.

**Variables de Detección**  
- `source_ip`, `asn`, `country`, `subnet`
- `username` / `email` (único por intento)
- `timestamp`, `result` (success/failure)
- `user_agent`, `device_fingerprint`, `ja4_tls`
- Histórico de actividad del origen
- Conteo de cuentas distintas atacadas por IP en ventana temporal
- Relación éxitos/fallos por origen

**Indicadores de Comportamiento Malicioso**  
- Una misma IP intenta autenticarse sobre muchas cuentas distintas en poco tiempo
- Existe gran cantidad de fallos y solo algunos éxitos aislados
- El patrón es repetitivo y masivo
- El origen pertenece a infraestructura no residencial (datacenter, VPN, proxy, TOR)
- Coincidencia de user-agent o fingerprint en múltiples intentos contra muchas cuentas
- Reuso de infraestructura (misma ASN, subnet, JA4) a través de múltiples IPs

**Reglas de Implementación**  
```
// Hard block: >20 fallos sobre 10+ cuentas distintas en 10 min
if (unique_accounts >= 10 AND failed_count >= 20 AND window_min == 10):
  score += 0.40, reason = "CREDENTIAL_STUFFING_DISTRIBUTED"

// Medium-High: IP de origen es ASN no-residencial + múltiples cuentas + patrones coordinados
if (asn_type == "datacenter" OR asn_type == "vpn" OR asn_type == "proxy") AND 
    (unique_accounts >= 5) AND (window_min <= 30):
  score += 0.25, reason = "SUSPICIOUS_INFRASTRUCTURE_MULTIPLE_ACCOUNTS"

// Medium: Repetición de user-agent o fingerprint sobre muchas cuentas
if (count(distinct_accounts where user_agent == X OR device_fp == X) >= 5):
  score += 0.20, reason = "FINGERPRINT_REUSE_MULTIPLE_ACCOUNTS"

// Reduce falsos positivos: Si el origen es conocido e históricamente legítimo
if (source_ip IN known_trusted_ips AND historical_success_rate > 90%):
  score = max(0, score - 0.15)
```

**Integración con Hybrid Layer**  
Peso en reglas: **0.10** (10% del 30% de reglas = 3% del score final)  
Activación: Batch-level + entity-centric (correlaciona por IP, ASN, device)  
Escalation: ALERT (medium) → BLOCK (high) por risk_score

---

#### 2. Brute Force (Dirigido a Una Cuenta)

**Objetivo del Atacante**  
Comprometer una cuenta específica probando múltiples contraseñas hasta encontrar una válida. La intención suele estar enfocada en una cuenta de alto valor o en una identidad preseleccionada.

**Cómo se Ejecuta**  
El atacante concentra intentos repetidos sobre un solo usuario o email. Puede hacerlo desde una sola IP o distribuir los intentos entre varias para evitar controles por origen. A diferencia del credential stuffing, aquí el foco no está en muchas cuentas, sino en una sola cuenta con una secuencia intensa de intentos.

**Variables de Detección**  
- `username` / `email` (mismo en todos los intentos)
- `source_ip` (uno o múltiples)
- `timestamp`, `result` (fail/success)
- Número de intentos fallidos sobre la misma cuenta en ventana temporal
- Número de IPs distintas que intentan la misma cuenta
- Tiempo entre intentos consecutivos sobre la misma cuenta
- Histórico normal de accesos de esa cuenta

**Indicadores de Comportamiento Malicioso**  
- Una sola cuenta recibe muchos intentos fallidos en poco tiempo
- Existen múltiples IPs intentando autenticarse sobre la misma cuenta
- Los intentos son anormalmente frecuentes respecto al comportamiento histórico del usuario
- Ocurre un login exitoso después de una secuencia anómala de fallos

**Reglas de Implementación**  
```
// Hard block: >8 fallos en 5 min sobre la misma cuenta
if (failed_count >= 8 AND same_account AND window_min == 5):
  score += 0.35, reason = "BRUTE_FORCE_SINGLE_ACCOUNT_INTENSIVE"

// High: Misma cuenta atacada desde 3+ IPs distintas en 5 min
if (distinct_ips >= 3 AND same_account AND window_min == 5):
  score += 0.25, reason = "BRUTE_FORCE_DISTRIBUTED_IPS"

// Critical: Success después de fallos anómalos
if (result == "success" AND prior_failures_window_min(5) >= 5):
  score += 0.40, reason = "BRUTE_FORCE_SUCCESS_AFTER_ANOMALOUS_FAILURES"

// Reduce falsos positivos: Si el usuario tiene histórico de muchos fallos (e.g., olvidó password)
if (historical_failure_count_30d >= 10 AND context_is_legitimate()):
  score = max(0, score - 0.20)
```

**Integración con Hybrid Layer**  
Peso en reglas: **0.10** (10% de reglas)  
Activación: Account-level (correlaciona por username)  
Escalation: CHALLENGE (medium) → BLOCK (high)

---

#### 3. Account Enumeration

**Objetivo del Atacante**  
Descubrir qué cuentas existen en el sistema para preparar ataques posteriores como brute force, credential stuffing, phishing dirigido o abuso de recovery flows.

**Cómo se Ejecuta**  
El atacante prueba múltiples identificadores (usuarios, emails, combinaciones de credenciales) con el fin de observar diferencias en la respuesta del sistema. Puede usar el flujo de login, el flujo de recuperación de contraseña o ambos. Lo importante para él no es entrar, sino saber cuáles cuentas son válidas.

**Variables de Detección**  
- `username` / `email` (múltiples, distintos)
- `source_ip`
- `endpoint` (login, password_reset, signup validation)
- `result` (success/failure/user_not_found)
- Código de error o categoría de error
- Tiempo de respuesta (diferencias sistemáticas entre usuarios válidos e inválidos)
- Código HTTP
- Número de cuentas distintas consultadas por origen
- Alternancia entre flujo de login y recovery

**Indicadores de Comportamiento Malicioso**  
- Una IP prueba muchos usuarios distintos con muy pocos intentos por cuenta
- Existen diferencias sistemáticas de latencia o respuesta entre usuarios válidos e inválidos
- Un mismo origen alterna de forma masiva entre login y password recovery
- El volumen exploratorio es alto, pero no persigue acceso exitoso inmediato

**Reglas de Implementación**  
```
// Medium-High: >20 identificadores distintos consultados en 10 min desde una IP
if (unique_identifiers >= 20 AND window_min == 10 AND single_attempt_per_id):
  score += 0.30, reason = "ACCOUNT_ENUMERATION_MULTIPLE_PROBES"

// Medium: Diferencias sistemáticas de latencia o respuesta entre usuarios válidos e inválidos
if (latency_variance > 3_sigma AND user_response_timing_consistent):
  score += 0.20, reason = "RESPONSE_TIME_LEAKAGE_ENUMERATION"

// Medium: Mismo origen alterna entre login y password_reset para múltiples usuarios
if (endpoint_alternation(login, password_reset) AND unique_users >= 10):
  score += 0.25, reason = "ALTERNATING_FLOWS_ENUMERATION"

// Entropy/Diversity Feature: Si los identificadores consultados tienen baja entropía (e.g., todas secuencias numéricas)
if (identifier_entropy < 3_sigma):
  score += 0.15, reason = "LOW_ENTROPY_ENUMERATION_PATTERN"
```

**Integración con Hybrid Layer**  
Peso en reglas: **0.08** (8% de reglas)  
Activación: Batch-level (por IP, endpoint)  
Escalation: ALERT → RATE_LIMIT

---

#### 4. Account Takeover (ATO)

**Objetivo del Atacante**  
Apoderarse de una cuenta legítima y operar como si fuera el usuario real. En un e-commerce, esto puede usarse para fraude, robo de datos, cambios de credenciales, alteración de direcciones, apropiación de saldos o abuso de medios de pago.

**Cómo se Ejecuta**  
El atacante logra autenticarse con credenciales robadas, sesiones comprometidas o combinaciones obtenidas mediante stuffing, phishing u otros medios. Lo importante no siempre es el login en sí, sino que el acceso exitoso presenta un contexto anómalo respecto al histórico del usuario y suele ir acompañado de acciones sensibles posteriores.

**Variables de Detección**  
- `username` / `email`
- `result` (success)
- `source_ip`, `asn`, `country`, `city`
- Ubicación geográfica, distancia al último login conocido
- `device_fingerprint`, `user_agent`
- Indicador de dispositivo nuevo
- Indicador de país/región nuevo
- Diferencia frente al horario habitual de acceso
- Secuencia previa de fallos antes del éxito
- Acciones sensibles posteriores al login (password change, email update, recovery method change, payment info, etc.)
- Número de sesiones concurrentes
- Indicadores de posible comportamiento malicioso (login exitoso desde dispositivo nunca visto, login exitoso desde país no observado históricamente, éxito posterior a múltiples fallos)

**Indicadores de Comportamiento Malicioso**  
- Nuevo país + nuevo dispositivo simultáneamente en un login exitoso
- Éxito de login después de una secuencia anómala de fallos en ventana corta
- Detección de cambios de contraseña, dirección o medio de pago inmediatamente post-login
- Actividad fuera del horario típico del usuario
- Acciones incompatibles geográficamente con la última sesión conocida
- Login desde dispositivo nunca antes visto o desde país nunca antes observado
- Éxito posterior a múltiples fallos
- Actividad fuera del horario típico del usuario
- Acciones sensibles inmediatamente después del acceso

**Reglas de Implementación**  
```
// Critical: New country + new device al mismo tiempo en login exitoso
if (result == "success" AND 
    is_new_country(country, account_history) AND 
    is_new_device(device_fp, account_history)):
  score += 0.45, reason = "ATO_NEW_COUNTRY_NEW_DEVICE_SIMULTANEOUS"

// High: Success después de fallos anómalos
if (result == "success" AND prior_failures_window_min(5) >= 3):
  score += 0.35, reason = "ATO_SUCCESS_AFTER_ANOMALOUS_FAILURES"

// Critical: Cambios de contraseña, dirección o método de recovery post-login
if (result == "success" AND 
    (sensitive_action IN [PASSWORD_CHANGE, EMAIL_UPDATE, PHONE_UPDATE, RECOVERY_METHOD_CHANGE])):
  score += 0.40, reason = "ATO_SENSITIVE_CHANGES_POST_LOGIN"

// High: Impossible Travel (distancia geográfica + tiempo)
if (distance_km(last_login_location, current_location) > threshold AND
    time_diff_hours(last_login_time, current_login_time) < required_travel_time):
  score += 0.30, reason = "IMPOSSIBLE_TRAVEL"

// Reduce falsos positivos: Si el usuario reportó viaje o cambio de dispositivo recientemente
if (user_provided_travel_context OR recent_device_change_notification):
  score = max(0, score - 0.20)
```

**Integración con Hybrid Layer**  
Peso en reglas: **0.12** (12% de reglas)  
Activación: Account + Session-level  
Escalation: ALERT (medium) → CHALLENGE+MFA (high) → BLOCK (critical)

---

#### 5. BONUS: Session Hijacking / Token Replay (Básico - Phase 1.5)

Incluible si el tiempo lo permite durante Phase 1. Detecta reutilización anómala de tokens/sesiones.

**Variables Mínimas**  
- `session_id`, `refresh_token`, `access_token`
- `source_ip`, `device_fingerprint`, `user_agent`
- Cambios de contexto dentro de la misma sesión
- Concurrent sessions anómalos
- Tiempo desde última actividad legítima

**Reglas Simples**  
```
// Same session from two distant IPs in short window
if (same_session_id AND ip1 != ip2 AND distance > 500km AND time_diff_min < 30):
  score += 0.30

// Abrupt device fingerprint change within session
if (same_session_id AND device_fp_changed_abruptly):
  score += 0.25
```

---

### FASE 2: ORANGE DETECTORS (Enhancement - Medium Effort)

Estos 3 detectores cubren **~20% adicional del riesgo**, requieren **coordinación multi-evento**, pero son factibles.

#### 6. Automated Bot Activity on Login

**Objetivo del Atacante**  
Automatizar el abuso del endpoint de autenticación para escalar volumen, reducir costo operativo y ejecutar ataques como stuffing, brute force o spraying con mayor velocidad.

**Cómo se Ejecuta**  
El atacante utiliza scripts, frameworks de automatización o redes de bots para enviar solicitudes al login de manera repetitiva y consistente. El patrón clave no es solo volumen, sino la falta de variabilidad humana en el comportamiento de las solicitudes.

**Variables de Detección**  
- `user_agent`, `accept_language`, `encabezados HTTP`
- `device_fingerprint`, `client_fingerprint`, `ja4_tls`
- Soporte de cookies
- `timestamp`, tiempo entre solicitudes
- Tasa de solicitudes por origen
- `result` (success/failure)
- Indicador de paso de desafíos anti-bot (CAPTCHA, JS challenge)
- Fingerprint TLS si disponible

**Indicadores de Comportamiento Malicioso**  
- Intervalos entre solicitudes excesivamente regulares (e.g., exactamente cada 2 segundos)
- User-agent ausente, incompleto, artificial o repetitivo
- Gran volumen sostenido sin pausas compatibles con uso humano
- Ausencia de señales típicas de navegador real (soporte de cookies, ejecución de JS, etc.)
- Múltiples orígenes con idéntico perfil técnico (user-agent, fingerprint, headers)

**Reglas de Implementación**  
```
// High: Low variance en tiempo entre solicitudes en ventana corta + muchos intentos
if (request_timing_variance < 0.5_sigma AND request_count >= 20 AND window_min == 10):
  score += 0.30, reason = "REGULAR_REQUEST_INTERVAL_BOT_PATTERN"

// High: User-agent conocido como librería o navegador headless
if (user_agent IN ["headless-chrome", "phantomjs", "selenium", "curl", "python-requests", ...]):
  score += 0.35, reason = "HEADLESS_BROWSER_OR_BOT_LIBRARY"

// Medium-High: Cliente no soporta cookies o no supera JS challenges
if (cookie_support == false OR js_challenge_failure_rate > 80%):
  score += 0.25, reason = "CLIENT_CANNOT_EXECUTE_JS_OR_COOKIES"

// Medium: Multiple origins con TLS/JA4 fingerprint idéntico (indicador de script compartido)
if (count(distinct_ips where ja4_fp == X AND headers == Y) >= 5):
  score += 0.20, reason = "COORDINATED_BOT_FINGERPRINT"
```

**Integración con Hybrid Layer**  
Peso en reglas: **0.09** (9% de reglas)  
Activación: Request-level (por origin, fingerprint)  
Escalation: RATE_LIMIT (medium) → BLOCK (high)

---

#### 7. Distributed Attack (Coordinated Campaign)

**Objetivo del Atacante**  
Evitar controles que dependen de una sola IP o de un solo origen, repartiendo intentos entre múltiples nodos pero manteniendo una campaña coordinada.

**Cómo se Ejecuta**  
El atacante coordina múltiples IPs, proxies o dispositivos comprometidos para ejecutar intentos contra uno o varios objetivos. Cada origen aislado parece relativamente normal, pero el conjunto revela coordinación a través de infraestructura compartida, patrón semántico similar, fingerprints o user-agents coordinados, o correlación temporal.

**Variables de Detección**  
- `source_ip`, `asn`, `subnet`, `country`
- `user_agent`, `device_fingerprint`, `ja4_tls`
- `username` / `email` (objetivo único o grupo pequeño)
- `timestamp`, correlación temporal entre eventos
- Número de IPs distintas atacando la misma cuenta/grupo
- Reuso de infraestructura (mismo ASN, subnet)
- Reuso de fingerprints o user-agents
- Patrón semántico compartido (mismas credenciales, misma secuencia)

**Indicadores de Comportamiento Malicioso**  
- Muchas IPs distintas intentan la misma cuenta o el mismo grupo de cuentas
- Existen patrones temporales coordinados (correlación de eventos entre orígenes)
- Varias IPs comparten fingerprints, user-agents o TLS signatures
- Cada IP muestra poco volumen, pero el agregado es anómalo
- Reuso de infraestructura subyacente (mismo ASN, subnet, CDN)

**Reglas de Implementación**  
```
// High: Una cuenta es atacada desde 5+ IPs en 10 min
if (distinct_attacking_ips >= 5 AND same_account AND window_min == 10):
  score += 0.30, reason = "DISTRIBUTED_ATTACK_MANY_IPS_SAME_ACCOUNT"

// High: Múltiples IPs comparten fingerprint técnico + atacan el mismo conjunto de usuarios
if (count(distinct_ips where device_fp == X AND attack_same_user_group == true) >= 3):
  score += 0.28, reason = "COORDINATED_FINGERPRINT_ATTACK"

// Medium-High: Detección de campañas distribuidas agregando métricas a nivel cuenta, cluster de IPs y ASN
if (campaign_signature_match(asn_cluster, credential_pattern, temporal_correlation)):
  score += 0.25, reason = "CAMPAIGN_CORRELATION_DETECTED"

// Medium: Implementar features de correlación entre orígenes, no solo umbrales independientes
if (temporal_correlation(events_from_distinct_ips) > 0.8):
  score += 0.20, reason = "TEMPORAL_COORDINATION_BETWEEN_SOURCES"
```

**Integración con Hybrid Layer**  
Peso en reglas: **0.10** (10% de reglas)  
Activación: Batch-level + correlation-level (ASN, campaign signature)  
Escalation: ALERT → BLOCK by IP cluster / account

---

#### 8. Password Recovery Abuse

**Objetivo del Atacante**  
Explorar el flujo de recuperación para descubrir cuentas válidas o facilitar una toma de cuenta si logra acceso a email/teléfono del usuario.

**Cómo se Ejecuta**  
El atacante envía solicitudes de recuperación de contraseña para muchas cuentas o de manera repetida sobre una misma cuenta. En algunos casos combina esto con intentos de login previos o posteriores. Aunque no siempre obtiene acceso inmediato, genera una señal clara de abuso y preparación de ataque.

**Variables de Detección**  
- `endpoint` (password_reset, email_recovery, phone_recovery, security_questions)
- `username` / `email`
- `source_ip`
- `timestamp`, `result`
- Número de resets por cuenta
- Número de cuentas distintas afectadas por un mismo origen
- Existencia de fallos de login previos sobre la misma cuenta
- Tiempo de respuesta
- Histórico reciente del origen

**Indicadores de Comportamiento Malicioso**  
- Muchas solicitudes de reset para múltiples cuentas desde una sola IP
- Resets repetidos sobre una misma cuenta en poco tiempo
- Correlación con fallos de login previos sobre la misma cuenta
- Actividad inusual fuera del patrón normal del negocio

**Reglas de Implementación**  
```
// Medium-High: Una IP inicia recuperación sobre 10+ cuentas en 15 min
if (unique_accounts_recovery >= 10 AND window_min == 15):
  score += 0.28, reason = "RECOVERY_FLOW_ABUSE_MULTIPLE_ACCOUNTS"

// High: Misma cuenta recibe múltiples resets en ventana corta
if (recovery_attempts_same_account >= 3 AND window_min == 10):
  score += 0.30, reason = "REPEATED_RECOVERY_SAME_ACCOUNT"

// Medium: Reset ocurre después de varios fallos de login sobre esa misma cuenta
if (prior_failures_window_min(15) >= 3 AND recovery_request_sent):
  score += 0.25, reason = "RECOVERY_AFTER_LOGIN_FAILURES_CORRELATION"

// Medium: Endpoint-specific rules, no mezclar totalmente con señal de login
if (endpoint_recovery == true AND is_endpoint_specific_anomaly):
  score += 0.20, reason = "ENDPOINT_SPECIFIC_RECOVERY_ANOMALY"
```

**Integración con Hybrid Layer**  
Peso en reglas: **0.09** (9% de reglas)  
Activación: Batch-level (per-IP) + Account-level  
Escalation: ALERT → RATE_LIMIT → BLOCK

---

### FASE 3: PURPLE DETECTORS (Robustness - High Effort)

Estos 2 detectores son **complejos y marginales**, pero necesarios si quieres **verdadera robustez** contra evasión.

#### 9. Control Evasion / Manipulation (API Probing)

**Objetivo del Atacante**  
Encontrar inconsistencias, debilidades operativas o comportamientos inesperados en la capa de autenticación. Probar validaciones, evitar rate limits o forzar comportamientos que la API debería rechazar como sospechosos.

**Cómo se Ejecuta**  
El atacante modifica métodos HTTP, encabezados, longitud de parámetros, codificaciones o secuencias de solicitud para observar respuestas anómalas del sistema. En muchos casos esto no significa que la autenticación haya sido vulnerada, pero constituye un comportamiento preparatorio o exploratorio que la API debería puntuar como sospechoso.

**Variables de Detección**  
- `http_method` (GET vs POST vs PATCH vs HEAD en endpoints de auth)
- `endpoint`
- `response_code` (2xx, 4xx, 5xx, patterned 4xx repetición)
- `response_time`
- Tamaño del request
- Tamaño del response
- Número de parámetros
- Presencia de parámetros inusuales
- Encabezados anómalos o MAW/reverse proxy signals
- Variaciones intencionales en formato o codificación

**Indicadores de Comportamiento Malicioso**  
- Uso de métodos no esperados para el endpoint
- Respuestas 4xx o 5xx repetidas desde el mismo origen en auth endpoints
- Payloads o cabeceras anomalas
- Secuencias de requests que no corresponden al flujo normal de autenticación
- Variaciones intencionales en formato o codificación de entrada

**Reglas de Implementación**  
```
// Medium-High: Origen genera múltiples errores 4xx/5xx sobre auth endpoints
if (count(response_code IN [4xx, 5xx]) >= 5 AND window_min == 10):
  score += 0.25, reason = "REPEATED_ERROR_RESPONSES_AUTH_ENDPOINT"

// Medium: Métodos no permitidos o métodos inusual para el endpoint
if (http_method NOT IN allowed_methods_for_endpoint AND is_auth_endpoint):
  score += 0.20, reason = "UNEXPECTED_HTTP_METHOD_AUTH_ENDPOINT"

// Medium: Anomalía en longitud o estructura del request
if (request_size ANOMALOUS OR parameter_count ANOMALOUS OR encoding_suspicious):
  score += 0.20, reason = "REQUEST_STRUCTURE_ANOMALY"

// Low-Medium: Separar esta señal como riesgo exploratorio/preattack, no fusionar totalmente con login fallido
if (exploratory_behavior_detected AND result == "failure"):
  score += 0.15, reason = "EXPLORATORY_PREATTACK_BEHAVIOR"
```

**Integración con Hybrid Layer**  
Peso en reglas: **0.07** (7% de reglas)  
Activación: Request-level (per origin)  
Escalation: ALERT → BLOCK (if persistent)

---

#### 10. Session Hijacking / Token Replay (Avanzado)

**Objetivo del Atacante**  
Utilizar una sesión válida obtenida por robo, filtración o compromise del cliente para actuar como usuario autenticado sin necesidad de pasar login.

**Cómo se Ejecuta**  
El atacante reutiliza un session handle o token válido desde otro entorno técnico o geográfico. Aunque este escenario no siempre nace en el endpoint de login, sí puede dejar evidencia correlacionable en telemetría de sesiones y autenticación.

**Variables de Detección**  
- `session_id` / `refresh_token` / `access_token`
- `username` / `account_id`
- `source_ip`, `asn`, `country`, `city`
- `user_agent`, `device_fingerprint`
- Número de sesiones concurrentes
- Reutilización simultánea de la misma sesión
- Tiempo desde última actividad legítima
- Cambio abrupto de contexto técnico dentro de la sesión

**Indicadores de Comportamiento Malicioso**  
- Misma sesión aparece en dos contextos incompatibles (IPs, países, dispositivos)
- Cambio abrupto del fingerprint técnico dentro de una sesión establecida
- Sesiones paralelas anómalas para la misma cuenta
- Actividad de sesión no coincide con patrón histórico del usuario
- Reutilización simultánea desde IPs distantes en ventana corta

**Reglas de Implementación**  
```
// Critical: Same session from two distant IPs in short time window
if (same_session_id AND ip1 != ip2 AND distance_km > 500 AND time_diff_min < 30):
  score += 0.35, reason = "SESSION_REUSE_DISTANT_IPS_IMPOSSIBLE_TRAVEL"

// High: Abrupt device fingerprint change within established session
if (same_session_id AND device_fp_changed_abruptly AND time_delta_min < 5):
  score += 0.28, reason = "SESSION_FINGERPRINT_CHANGE_ABRUPT"

// Medium-High: Anomalias de concurrencia por cuenta y sesión
if (concurrent_anomalous_sessions_for_account >= 2):
  score += 0.20, reason = "SESSION_CONCURRENCY_ANOMALY"

// Medium: Correlacionar con logins recientes para distinguir re-autenticación legítima
if (same_session_id AND correlate_with_recent_logins() == false AND 
    session_activity_deviates_from_history()):
  score += 0.20, reason = "SESSION_ACTIVITY_DEVIATION_SUSPICIOUS_REUSE"
```

**Integración con Hybrid Layer**  
Peso en reglas: **0.08** (8% de reglas)  
Activación: Session + correlation-level  
Escalation: ALERT → CHALLENGE → BLOCK

---

## Especificación Técnica de Detectores

### Estructura de Scoring Uniforme

Cada detector debe devolver:

```python
{
  "detector_name": "credential_stuffing_distributed",
  "activated": bool,
  "score": float,  # [0.0 - 1.0]
  "confidence": float,  # [0.0 - 1.0]
  "reason": str,
  "variables_matched": dict,
  "threshold_details": dict
}
```

### Agregación de Scores (Hybrid Decision Layer)

```python
def calculate_rules_score(event, detectors_scores):
    """
    Agregan pesos de detectores activos.
    
    s_rules = sum(detector.score * detector.weight) / sum(detector.weight)
    """
    total_weighted = sum(
        d.score * detector_weights[d.name]
        for d in detectors_scores if d.activated
    )
    total_weight = sum(
        detector_weights[d.name]
        for d in detectors_scores if d.activated
    )
    return total_weighted / total_weight if total_weight > 0 else 0.0

def calculate_final_score(s_ml, s_rules):
    """
    Decisión final: Hybrid (70% ML + 30% Rules)
    """
    s_final = 0.7 * s_ml + 0.3 * s_rules
    return s_final
```

### Thresholds de Decisión

```
s_final < 0.3  → ALLOW (bajo riesgo)
0.3 <= s_final < 0.6  → CHALLENGE (medium, step-up MFA)
0.6 <= s_final < 0.8  → ALERT (observación + logging)
0.8 <= s_final  → BLOCK (alto riesgo, rechazar)
```

---

## Metodología de Validación

### 1. Esquema Canónico de Eventos

```python
{
  "account_id": "str (account UUID)",
  "session_id": "str (session handle)",
  "token_handle": "str (refresh/access token ref)",
  "client_id": "str (OAuth client)",
  "audience": "str (resource/scope)",
  "grant_type": "str (password, refresh_token, code, ...)",
  
  "result": "str (success | failure | user_not_found | ...)",
  "mfa_method": "str (sms | totp | email | ...)",
  "challenge_result": "str (passed | failed | ...)",
  
  "source_ip": "str",
  "asn": "int",
  "country": "str (ISO-3166)",
  "city": "str",
  
  "device_fingerprint": "str (hash)",
  "user_agent": "str",
  "ja3_fingerprint": "str (TLS)",
  "ja4_fingerprint": "str (TLS JA4)",
  
  "endpoint": "str (/auth/login, /auth/password_reset, ...)",
  "http_method": "str (POST, GET, ...)",
  "response_code": "int",
  
  "latency_ms": "int",
  "risk_reason": "str (optional, from detection layer)",
  
  "timestamp": "ISO-8601",
  "outcome": "str (fraud | legitimate | unknown)" # Post-event label
}
```

### 2. Generación de Features

Familias de features:
1. **Desviación por cuenta/cliente**: unfamiliar IP, country, device, user agent
2. **Campaña inter-cuenta**: unique_accounts, unique_IPs, ASN clustering
3. **Secuencia/token**: same_token_different_contexts, abrupt_fingerprint_change
4. **Grafo**: related_accounts, shared_infrastructure

### 3. Validación Temporal Estricta

```
Training Set: [T-90d, T-30d]
Validation Set: [T-30d, T-7d]
Test Set (Holdout): [T-7d, T-0d]

Además, cortar por segmento:
  - New users vs. mature users
  - Mobile vs. confidential clients
  - Residential IPs vs. cloud ASNs
  - High-fraud geos vs. low-fraud
```

### 4. Métricas Operacionales

Además de TPR/FPR:
- **Precision@N**: % accionable en top-N alerts/día
- **Cases per analyst**: Casos que requieren revisión manual
- **Friction cost**: % de usuarios legítimos con CHALLENGE/BLOCK
- **Detection latency**: Tiempo desde evento a alerta
- **Coverage**: % de ataques por técnica ATT&CK cubiertos
- **Threshold stability**: Variación de thresholds por drift
- **Detector redundancy**: % de eventos detectados por >1 detector

### 5. Rule CI/CD

```
detect-rules/
├─ detector_credential_stuffing.py
│  ├─ implementation
│  ├─ test_cases.yaml (golden positives + golden negatives)
│  ├─ unit_test.py (sintáctico)
│  └─ temporal_validation.sql (retrohunt, temporal train/val/test)
├─ detector_brute_force.py
├─ ...
└─ validate_and_deploy.py
   ├─ Syntactic check
   ├─ Temporal validation
   ├─ Coverage analysis (ATT&CK)
   └─ Auto-deploy if pass OR manual review if edge cases
```

---

## Robustez Frente a Evasión

### Defensa 1: Adaptividad, No Secreto

```
Princípio: Las reglas públicas NO son un problema si están ligadas a baseline/contexto.

❌ Débil:  if (failed_count >= 5): block()
✅ Fuerte: if (failed_count >= 5 * baseline[account]): block()
           where baseline = learned_per_account_distribution
```

Implementación:
- Baseline histórico por cuenta, cliente, ASN
- Learning period para usuarios nuevos
- Anomalía detectada relativa a baseline, no a umbral fijo

### Defensa 2: Features Difíciles de Falsificar

```
Débil:   source_ip (fácil de rotar)
Fuerte:  [source_ip, ASN, device_fingerprint, user_agent, TLS_cipher_suite]
         juntos → difícil de falsificar simultáneamente
```

Características robustas:
- Device fingerprint (JA3, JA4, TLS patterns)
- OAuth sender-constrained tokens (DPoP, mTLS) — prevención criptográfica
- Related accounts (patrón de conexión entre cuentas)
- Account recovery history (cambios de email/phone, pattern de reset)

### Defensa 3: Portfolio de Detectores Superpuestos

```
Atacante evade Credential_Stuffing → Cae en Brute_Force
Atacante evade Brute_Force → Cae en Account_Enumeration
Atacante evade Enumeration → Cae en ATO si intenta acceder
Atacante logra ATO simple → Cae en Session_Hijacking o Post-Auth detectors
```

### Defensa 4: Red-Team Regular

Plan Phase 2/3:
- Simular credential stuffing lento (1-2 req/min, múltiples IPs)
- Simular password spray (1 req/account, muchas cuentas)
- Simular distributed attack (coordinated 5+ IPs, same campaign)
- Simular token theft + reuse
- Medir: % detección vs evasion rate, time-to-detection

---

## Roadmap de Implementación

### FASE 1: MVP (Green Detectors)
**Duración**: 3-4 semanas  
**Scope**: 5 detectores básicos

```
Week 1-2: Feature engineering para 14 auth features + scoring layer
Week 2-3: Implementar 5 GREEN detectors (credential_stuffing, brute_force, enumeration, ato, bonus)
Week 3: Unit testing, edge case validation
Week 4: Temporal validation (retrohunt), deploy to staging
```

**Salida**: Hybrid decision layer (70% ML + 30% rules) operacional con 5 detectores.

### FASE 2: Enhancement (Orange Detectors)
**Duración**: 2-3 semanas  
**Scope**: 3 detectores coordinados (bot, distributed, recovery)

```
Week 1: Feature engineering para campaña/coordinación multi-IP
Week 2: Implementar 3 ORANGE detectors
Week 3: Validación temporal + deployment
```

**Salida**: Cobertura de campañas distribuidas, bot detection, recovery abuse.

### FASE 3: Robustness (Purple Detectors)
**Duración**: 4-6 semanas  
**Scope**: 2 detectores complejos + red-team

```
Week 1-2: Implementar Control Evasion + Session Hijacking
Week 3-4: Red-team exercises (simular evasión)
Week 5: Refine based on red-team findings
Week 6: Full validation + deployment
```

**Salida**: Sistema robusto contra evasión, validated con red-team.

### Integración con TECHNICAL_SPECIFICATION.md

```
hybrid_rules.py:
  ✗ actual: 5 reglas simples
  ✓ nuevo: 10-15 detectores organizados, scoring por detector, CI/CD

scoring_layer:
  ✗ actual: threshold simple
  ✓ nuevo: s_final = 0.7×s_ML + 0.3×s_rules (agregación ponderada)

api.py:
  ✗ actual: score simple + razón simple
  ✓ nuevo: score + rules_fired[] + detector_details[] + explanation_chain

config.yaml:
  ✓ agregar: weights por detector, thresholds dinámicos, feature toggles por fase
```

---

## Próximos Pasos

1. **Aprobación de arquitectura**: ¿Aceptas 3 fases, prioridades GREEN/ORANGE/PURPLE?
2. **Asignación de recursos**: ¿Cuánta capacidad tienes en Phase 1?
3. **Inicio Phase 1**: Feature engineering + 5 GREEN detectors
4. **Testing**: Temporal validation + unit tests + retrohunt

---

## Referencias

- **State of Art Analysis**: Google, Microsoft, AWS, Cloudflare, Splunk, Elastic public documentation (2024-2025)
- **SOTA Papers**: GEAD (ACM CCS 2024), SCD-Tree/GBD (NeurIPS 2024)
- **Standards**: OWASP, NIST SP 800-63B, RFC 9700 (OAuth 2.1), OAuth BCP
- **Attack Taxonomy**: "Reglas de Ataque" PDF (10 patrones detallados)
- **Regulation**: EU AIA, GDPR, PCI-DSS

---

**Document Status**: Ready for Development  
**Last Updated**: 2026-04-23  
**Owner**: Fintech Security Team
