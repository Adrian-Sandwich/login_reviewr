# Plan de Implementación Fase 1
## Authentication Anomaly Detection System - MercadoPago Module 3

**Documento**: PHASE_1_IMPLEMENTATION_PLAN.md  
**Versión**: 1.0  
**Fecha**: 2026-04-23  
**Basado en**: TECHNICAL_SPECIFICATION.md v1.1  
**Alcance**: Fase 1 GREEN - 5 Detectores (MVP)  
**Restricción**: Sin datos en este momento (preparar estructura para testing futuro)

---

## Tabla de Contenidos

1. [Estrategia General](#estrategia-general)
2. [Etapa 1: Completar Feature Engineering](#etapa-1-completar-feature-engineering)
3. [Etapa 2: Implementar Detección (Heurísticas)](#etapa-2-implementar-detección-heurísticas)
4. [Etapa 3: Integración Hybrid Layer](#etapa-3-integración-hybrid-layer)
5. [Etapa 4: API REST](#etapa-4-api-rest)
6. [Etapa 5: Preparación para Testing](#etapa-5-preparación-para-testing)
7. [Checklist de Finalización](#checklist-de-finalización)

---

## Estrategia General

### Aproximación sin datos
Como no tenemos datos aún, nuestra estrategia es:

1. **Construir estructura completa**: Código listo para recibir datos
2. **Validación tipo-segura**: Type hints + Pydantic para evitar errores
3. **Interfaces claras**: Módulos desacoplados, fáciles de mockear
4. **Preparar para testing**: Incluir fixtures de ejemplo y puntos de extensión
5. **Documentar contratos**: Qué espera cada componente del siguiente

### Orden de implementación
```
preprocessing.py (features)
    ↓
models.py (ML ensemble)  [Sin training, solo estructura]
    ↓
hybrid_rules.py  [Ya hecho: detectors framework]
    ↓
api.py (REST endpoints)
    ↓
train.py (Pipeline listo para datos)
    ↓
tests/ + fixtures
```

---

## Etapa 1: Completar Feature Engineering

### Objetivo
Implementar `AuthenticationFeatureEngineer` en `preprocessing.py` para transformar logs crudos a 14 features.

### 1.1 Estructura de Input (Core Fields)
Según TECHNICAL_SPECIFICATION.md §3.1, input esperado:

```python
# Campos requeridos (Requerimiento #1: entrada en batch JSON)
{
    "timestamp": "2026-04-23T10:30:45Z",       # ISO 8601
    "source_ip": "203.0.113.42",               # IPv4/IPv6
    "username": "user@example.com",            # Normalizar a minúsculas
    "login_result": "success" | "failure",     # Binario
    "http_method": "POST",                     # GET/POST/etc
    "path": "/oauth/token",                    # Endpoint
    "status_code": 200,                        # HTTP code
    "user_agent": "Mozilla/5.0...",            # Browser string
    "session_id": "sess_xyz123",               # Identificador
    "request_id": "req_abc456"                 # Para trazabilidad
}

# Campos mejorados (opcionales, para detectives Phase 2+)
{
    "token_handle": "tok_...",
    "client_id": "client_...",
    "audience": "api.mercadopago.com",
    "grant_type": "password",
    "asn": "AS16509",
    "country": "AR",
    "city": "Buenos Aires",
    "device_fingerprint": "fp_...",
    "ja3_fingerprint": "ja3_...",
    "mfa_method": "sms" | "totp" | null,
    "challenge_result": "passed" | "failed" | null,
    "latency_ms": 145
}
```

### 1.2 Validación de Input

Crear clase `InputValidator` que:

```python
class InputValidator:
    """Valida y normaliza eventos de autenticación."""
    
    def validate_event(event: dict) -> ValidationResult:
        """
        Valida estructura y tipos.
        
        Validaciones:
        ✓ timestamp: ISO 8601, rango razonable (no futuro)
        ✓ source_ip: IPv4 o IPv6 válido
        ✓ username: no vacío, <256 caracteres
        ✓ login_result: "success" o "failure"
        ✓ http_method: GET/POST/PUT/DELETE/PATCH
        ✓ status_code: 100-599
        ✓ user_agent: no vacío
        ✓ session_id: no vacío
        ✓ request_id: no vacío
        
        Lanza: ValidationError con detalles específicos
        """
        pass
    
    def normalize_event(event: dict) -> dict:
        """
        Normaliza valores.
        
        Transformaciones:
        • username → lowercase
        • timestamp → datetime objeto
        • user_agent → estandarizar (extraer navegador/OS)
        • source_ip → validar, mantener como string
        """
        pass
```

**Ubicación**: `preprocessing.py:InputValidator`  
**Tests**: `tests/test_preprocessing.py::test_input_validation`

---

### 1.3 Construcción de 14 Features

Según TECHNICAL_SPECIFICATION.md §3.1, tabla de features:

#### **Categoría 1: BRUTE-FORCE (3 features)**

```python
def compute_brute_force_features(
    events: pd.DataFrame,
    windows: Dict[str, int] = {"short": 5, "medium": 60, "long": 1440}
) -> pd.DataFrame:
    """
    Compute 3 features para detectar brute-force attacks.
    
    Input: DataFrame con auth events ordenados temporalmente
    Output: DataFrame con 3 columnas normalizadas [0,1]
    
    Características:
    
    1. failed_attempts_rate: 
       Fracción de intentos fallidos en ventana móvil (1 hora)
       Fórmula: failures / (failures + successes)
       Valores: [0,1], 0.8+ = anomalía
       
    2. consecutive_failures:
       Cuántos intentos fallidos seguidos (mismo usuario/IP)
       Fórmula: max(n_failures_consecutivos) en 1h
       Normalización: min(count / 10, 1.0)
       Valores: [0,1], 0.5+ = inicio de anomalía, 0.9+ = crítico
       
    3. failure_velocity:
       Velocidad de fallos por minuto (5-min window)
       Fórmula: failures_count / 5
       Normalización: min(velocity / 10, 1.0)
       Valores: [0,1], 0.7+ = anomalía
    
    Ejemplo:
    • User intenta login 3 veces en 2 min → velocity = 1.5 → score 0.15
    • User intenta 8 veces seguidas → consecutive = 0.8 → anomalía
    """
    pass
```

#### **Categoría 2: ACCOUNT ENUMERATION (3 features)**

```python
def compute_enumeration_features(
    events: pd.DataFrame
) -> pd.DataFrame:
    """
    Detecta intentos de descubrir cuentas válidas.
    
    1. username_diversity_ratio:
       Cuántos usernames únicos desde una IP en 1h
       Fórmula: unique_usernames / max_expected
       Normalización: min(count / 20, 1.0)
       Valores: [0,1], 0.5+ = enumeration attempt
       
    2. rapid_account_changes:
       Cambios rápidos entre cuentas (subsecond)
       Fórmula: 1 si 2+ intentos en <1s, 0 si no
       Valores: {0,1}, boleano
       
    3. account_spray_score:
       Combinación de velocidad + diversidad
       Fórmula: (unique_users * velocity) / baseline
       Valores: [0,1]
    
    Ejemplo:
    • IP intenta 5 usernames en 10s → diversity=0.25, velocity=0.3 → spray=0.4
    """
    pass
```

#### **Categoría 3: POST-COMPROMISE (2 features)**

```python
def compute_post_compromise_features(
    events: pd.DataFrame
) -> pd.DataFrame:
    """
    Detecta acceso a cuenta comprometida (fallos previos → éxito).
    
    1. failed_then_success_pattern:
       N° de fallos antes del éxito para mismo username
       Fórmula: min(n_failed_before_success / 10, 1.0)
       Valores: [0,1], 0.3+ = potencial compromiso
       
    2. anomalous_source_after_success:
       Success desde source anómalo (IP nueva, país nuevo, etc)
       Fórmula: boolean → {0, 1}
       Valores: binario
    
    Ejemplo:
    • User intenta 5 veces → fail, fail, fail, fail, success
      → score = 0.5 (5 fallos antes del éxito)
    """
    pass
```

#### **Categoría 4: CONTEXT ANOMALIES (2 features)**

```python
def compute_context_features(
    events: pd.DataFrame,
    geolocation_db: Optional[GeoIP] = None
) -> pd.DataFrame:
    """
    Anomalías de contexto: ubicación, device.
    
    1. geographic_impossibility:
       Viaje imposible: success desde 2 países en tiempo muy corto
       Fórmula: 1 si dist_km > velocity_km/h * time_hours, 0 si no
       Valores: {0,1}, boleano
       
    2. device_fingerprint_mismatch:
       Device fingerprint nuevo para usuario
       Fórmula: 1 si fingerprint nuevo, 0 si conocido
       Valores: {0,1}, boleano
    
    Nota: Sin geolocation_db, usar 0 como default
    """
    pass
```

#### **Categoría 5: TEMPORAL (2 features)**

```python
def compute_temporal_features(
    events: pd.DataFrame
) -> pd.DataFrame:
    """
    Patrones temporales anómalos.
    
    1. off_peak_activity_concentration:
       Actividad fuera de horario laboral
       Fórmula: 1 si activity_hour in [0,6] or [20,23], 0 si no
       Valores: {0,1}
       
    2. sudden_activity_spike:
       Aumento abrupto en eventos vs baseline
       Fórmula: (current_rate / historical_avg) - 1
       Normalización: min(spike / 5, 1.0)
       Valores: [0,1], 0.7+ = anómalo
    
    Ejemplo:
    • Histórico: 10 eventos/min, súbitamente 45/min
      → spike = 4.5 → score = 0.9 (anomalía)
    """
    pass
```

#### **Categoría 6: CORRELATION (2 features)**

```python
def compute_correlation_features(
    events: pd.DataFrame
) -> pd.DataFrame:
    """
    Correlaciones entre dimensiones.
    
    1. ip_username_entropy:
       Entropia de combinaciones IP-username
       Fórmula: Shannon entropy de (IP, username) pairs
       Normalización: min(entropy / 3, 1.0)
       Valores: [0,1], 0.7+ = inusual
       
    2. session_persistence_violation:
       Session ID consistente entre intentos
       Fórmula: 1 si session cambia entre eventos, 0 si constante
       Valores: {0,1}
    
    Propósito: Detectar automatización o credential-stuffing
    """
    pass
```

### 1.4 Normalización de Features

```python
class FeatureNormalizer:
    """Normaliza 14 features a [0,1] usando RobustScaler."""
    
    def __init__(self):
        # RobustScaler: resistant to outliers
        from sklearn.preprocessing import RobustScaler
        self.scaler = RobustScaler(quantile_range=(25, 75))
    
    def fit(self, X: pd.DataFrame) -> None:
        """Fit en training data (60% de datos)."""
        self.scaler.fit(X)
    
    def transform(self, X: pd.DataFrame) -> np.ndarray:
        """Transforma a [0,1], clip si sale fuera."""
        scaled = self.scaler.transform(X)
        return np.clip(scaled, 0, 1)
```

### 1.5 Etapas de Procesamiento

```python
class AuthenticationFeatureEngineer:
    """Pipeline completo de features."""
    
    def __init__(self):
        self.validator = InputValidator()
        self.normalizer = FeatureNormalizer()
    
    def engineer_features(self, 
                         raw_events: List[dict],
                         fit: bool = False) -> pd.DataFrame:
        """
        Transforma eventos crudos → 14 features.
        
        Pipeline:
        1. Validación de input
        2. Normalización de campos
        3. Construcción de features (6 categorías)
        4. Normalización de features [0,1]
        5. Retorna DataFrame con 14 columnas
        
        Args:
            raw_events: Lista de dict con eventos crudos
            fit: Si True, fit scaler (solo en training)
        
        Returns:
            pd.DataFrame con 14 columnas, índices = request_id
        
        Columnas (orden):
        [
            'failed_attempts_rate',
            'consecutive_failures',
            'failure_velocity',
            'username_diversity_ratio',
            'rapid_account_changes',
            'account_spray_score',
            'failed_then_success_pattern',
            'anomalous_source_after_success',
            'geographic_impossibility',
            'device_fingerprint_mismatch',
            'off_peak_activity_concentration',
            'sudden_activity_spike',
            'ip_username_entropy',
            'session_persistence_violation'
        ]
        """
        # Step 1: Validar
        validated = [self.validator.validate_event(e) for e in raw_events]
        
        # Step 2: Normalizar
        normalized = [self.validator.normalize_event(e) for e in validated]
        
        # Step 3: A DataFrame
        df = pd.DataFrame(normalized)
        df = df.sort_values('timestamp')  # Crítico para temporal features
        
        # Step 4: Computar features (6 categorías)
        features_dict = {}
        features_dict.update(self._compute_brute_force(df))
        features_dict.update(self._compute_enumeration(df))
        features_dict.update(self._compute_post_compromise(df))
        features_dict.update(self._compute_context(df))
        features_dict.update(self._compute_temporal(df))
        features_dict.update(self._compute_correlation(df))
        
        features_df = pd.DataFrame(features_dict)
        
        # Step 5: Normalizar features
        if fit:
            self.normalizer.fit(features_df)
        
        X_normalized = self.normalizer.transform(features_df)
        return pd.DataFrame(X_normalized, columns=self.FEATURE_NAMES)
    
    FEATURE_NAMES = [
        'failed_attempts_rate', 'consecutive_failures', 'failure_velocity',
        'username_diversity_ratio', 'rapid_account_changes', 'account_spray_score',
        'failed_then_success_pattern', 'anomalous_source_after_success',
        'geographic_impossibility', 'device_fingerprint_mismatch',
        'off_peak_activity_concentration', 'sudden_activity_spike',
        'ip_username_entropy', 'session_persistence_violation'
    ]
```

### 1.6 Checklist Feature Engineering

- [ ] `InputValidator` implementado y type-safe
- [ ] 6 categorías de features implementadas
- [ ] Cada feature documentado con ejemplos
- [ ] `AuthenticationFeatureEngineer.engineer_features()` integrado
- [ ] `FeatureNormalizer` con RobustScaler
- [ ] Tests unitarios para cada categoría de feature
- [ ] Verificar que 14 features = 14 columnas output
- [ ] Documentar ventanas temporales (5min, 1h, 24h)

---

## Etapa 2: Implementar Detección (Heurísticas)

### Objetivo
Implementar 5 detectores Phase 1 GREEN con contexto dinámico.

### 2.1 Contexto Dinámico para Detectives

Cada detector necesita contexto histórico que se computa de los datos. Crear clase:

```python
class DetectionContext:
    """
    Contexto dinámico para detectives.
    Se computa para cada evento basado en su historia.
    """
    
    def __init__(self, events_df: pd.DataFrame, window_minutes: int = 60):
        """
        Args:
            events_df: DataFrame con eventos ordenados temporalmente
            window_minutes: Ventana para cálculos de contexto
        """
        self.events = events_df
        self.window = window_minutes
    
    def get_context_for_event(self, event_idx: int) -> Dict:
        """
        Computa contexto para evento en index event_idx.
        
        Retorna dict con:
        {
            'timestamp': event_timestamp,
            'source_ip': source_ip,
            'username': username,
            
            # Contexto de fallos
            'consecutive_failures': int,
            'failure_velocity': float (fails/min),
            'unique_ips_for_failures': int,
            
            # Contexto de enumeración
            'username_diversity_1h': int,
            'username_entropy': float,
            
            # Contexto de post-compromise
            'failures_before_success': int,
            'new_country': bool,
            'new_device': bool,
            
            # Contexto de viajes imposibles
            'geographic_impossibility': int,
            'time_since_last_location': float (seconds),
            
            # Contexto de sesiones
            'session_distance_km': float,
            'time_since_last_session_use_min': float,
        }
        """
        pass
```

### 2.2 Los 5 Detectores Phase 1

Están implementados en `hybrid_rules.py` como métodos del `DetectorRegistry`. Ahora, revisar e integrar:

#### Detector 1: Credential Stuffing (10% weight)
**Ubicación**: `hybrid_rules.py:DetectorRegistry._detect_credential_stuffing()`  
**Descripción**: Ataques distribuidos, lentos. Multi-IP + multi-account.  
**Parámetros** (de config.yaml):
```yaml
unique_accounts_threshold: 10      # Mínimo de cuentas únicas
failed_window_min: 10              # Ventana en minutos
unique_ips_bonus: true             # Bonus si múltiples IPs
```

**Lógica**:
```
Si unique_accounts >= 10 en ventana de 10 min:
  score = min(unique_accounts / 20, 1.0)
Si unique_ips >= 5 Y unique_ips_bonus = true:
  score += 0.3
Return min(score, 1.0)
```

#### Detector 2: Brute Force (10% weight)
**Ubicación**: `hybrid_rules.py:DetectorRegistry._detect_brute_force()`  
**Descripción**: Ataques dirigidos. Una cuenta, múltiples fallos.  
**Parámetros**:
```yaml
consecutive_failure_threshold: 8   # N° de fallos seguidos
failure_window_min: 5
distributed_ips_check: true
```

**Lógica**:
```
Si consecutive_failures >= 8:
  score = min(consecutive_failures / 16, 1.0)
Si distributed_ips_check Y unique_ips_for_failures == 1:
  score += 0.3 (bonus por no ser distribuido)
Return min(score, 1.0)
```

#### Detector 3: Account Enumeration (8% weight)
**Ubicación**: `hybrid_rules.py:DetectorRegistry._detect_account_enumeration()`  
**Descripción**: Intentos de descubrir cuentas válidas.  
**Parámetros**:
```yaml
unique_identifiers_threshold: 20
window_min: 10
entropy_feature: true
```

**Lógica**:
```
Si unique_usernames >= 20 en 10 min:
  score = min(unique_usernames / 40, 1.0)
Si entropy_feature Y username_entropy > 3.0:
  score += 0.3
Return min(score, 1.0)
```

#### Detector 4: Account Takeover (12% weight)
**Ubicación**: `hybrid_rules.py:DetectorRegistry._detect_account_takeover()`  
**Descripción**: Compromiso de cuenta legítima. Anomalías de contexto.  
**Parámetros**:
```yaml
new_country_bonus: true
new_device_bonus: true
failed_before_success_check: true
impossible_travel_check: true
```

**Lógica**:
```
Si evento.status == 'success':
  score = 0
  Si new_country_bonus Y new_country = true:
    score += 0.25
  Si new_device_bonus Y new_device = true:
    score += 0.25
  Si failed_before_success_check Y failures >= 2:
    score += min(failures / 10, 0.3)
  Si impossible_travel_check Y geographic_impossibility > 0:
    score += 0.3
Return min(score, 1.0)
```

#### Detector 5: Session Hijacking Basic (5% weight)
**Ubicación**: `hybrid_rules.py:DetectorRegistry._detect_session_hijacking_basic()`  
**Descripción**: Reutilización de sesión desde IP distinta.  
**Parámetros**:
```yaml
session_distance_km: 500
time_window_min: 30
```

**Lógica**:
```
Si evento.status == 'success':
  Si session_distance_km > 500 Y time_since_last_session < 30 min:
    Return 1.0  (session hijacking)
Return 0.0
```

### 2.3 Integración con Hybrid Layer

El `HybridDecisionLayer` ya está implementado. Lo que falta:

1. Asegurar que cada detector recibe contexto correcto
2. Agregar logs de auditoría para cada disparo de detector
3. Retornar explicación de por qué cada detector se dispara

```python
class HybridDecisionLayer:
    def make_decision(self, 
                     ml_score: float, 
                     event: pd.Series,
                     context: Dict) -> Tuple[int, Dict]:
        """
        Ya implementado en hybrid_rules.py.
        
        Pasos:
        1. Evalúa todos los detectores en 'context'
        2. Computa s_rules como suma ponderada
        3. Computa s_final = 0.7 * s_ML + 0.3 * s_rules
        4. Mapea a decisión: IGNORE / ALERT / BLOCK
        5. Retorna (prediction, explanation)
        """
        pass
```

### 2.4 Mockeando Detectores sin Datos

Para testing sin datos reales, crear fixtures:

```python
# tests/fixtures.py
import pytest

@pytest.fixture
def mock_detection_context():
    """Contexto de ejemplo para detector testing."""
    return {
        'timestamp': '2026-04-23T10:30:45Z',
        'source_ip': '203.0.113.42',
        'username': 'attacker@example.com',
        
        # Brute-force signals
        'consecutive_failures': 12,
        'failure_velocity': 4.5,  # Fallos/min
        'unique_ips_for_failures': 1,
        
        # Enumeration signals
        'username_diversity_1h': 35,  # 35 usernames únicos en 1h
        'username_entropy': 4.2,
        
        # Post-compromise
        'failures_before_success': 8,
        'new_country': True,
        'new_device': True,
        
        # Geographic
        'geographic_impossibility': 1,
        'time_since_last_location': 900,  # 15 minutos
    }

@pytest.fixture
def mock_normal_context():
    """Contexto sin anomalías."""
    return {
        'timestamp': '2026-04-23T10:30:45Z',
        'source_ip': '203.0.113.1',
        'username': 'normal_user@example.com',
        'consecutive_failures': 0,
        'failure_velocity': 0,
        'username_diversity_1h': 1,
        'username_entropy': 0.5,
        'failures_before_success': 0,
        'new_country': False,
        'new_device': False,
        'geographic_impossibility': 0,
    }

# Test example
def test_credential_stuffing_detector(mock_detection_context):
    """Detector debe disparar con 35 usernames únicos."""
    engine = AuthenticationRulesEngine()
    event = pd.Series({'status': 'failure'})
    score, details = engine.evaluate_rules(event, mock_detection_context)
    
    assert 'credential_stuffing' in details['fired_detectors']
    assert score > 0.5
```

### 2.5 Checklist Detectores

- [ ] Verificar que los 5 detectores están en `DetectorRegistry`
- [ ] Cada detector recibe parámetros correctos de config.yaml
- [ ] Crear fixtures de context para testing
- [ ] Tests unitarios para cada detector (normal + anomalía)
- [ ] Logging de auditoría cuando se dispara detector
- [ ] Explicación readable en caso de anomalía

---

## Etapa 3: Integración Hybrid Layer

### Objetivo
Asegurar que ML ensemble + rules se combinan correctamente.

### 3.1 Flujo de Decisión

```
Input: evento crudovalidated
    ↓
Feature Engineering: 14 features
    ↓
[Esperar datos para entrenar ML models]
    ↓
ML Ensemble Score: s_ML ∈ [0,1]
    ├→ Isolation Forest: 35%
    ├→ LSTM Autoencoder: 45%
    └→ One-Class SVM: 20%
    ↓
Detection Context: computar contexto histórico
    ↓
Heuristic Detectors: 5 x Phase 1
    ├→ Credential Stuffing
    ├→ Brute Force
    ├→ Account Enumeration
    ├→ Account Takeover
    └→ Session Hijacking Basic
    ↓
Rules Score: s_rules ∈ [0,1]
    ↓
Hybrid Combination: s_final = 0.7 * s_ML + 0.3 * s_rules
    ↓
Decision Mapping:
    [0.0, 0.3] → IGNORE
    (0.3, 0.7] → ALERT
    (0.7, 1.0] → BLOCK
```

### 3.2 Mock de ML Ensemble

Como no tenemos datos para entrenar:

```python
# En models.py
class AnomalyDetectionEnsemble:
    """Ensemble con mock para testing sin datos."""
    
    def __init__(self, feature_dim: int = 14, mock_mode: bool = False):
        self.feature_dim = feature_dim
        self.mock_mode = mock_mode
        
        if mock_mode:
            # Modo mock: retorna scores aleatorios reproducibles
            self.rng = np.random.RandomState(seed=42)
    
    def predict(self, X: np.ndarray, return_components: bool = False):
        """
        Predice anomalía scores para batch.
        
        Args:
            X: (n_samples, 14) array de features
            return_components: Si True, retorna scores de cada modelo
        
        Returns:
            Si return_components:
                (scores, components_dict)
            Si no:
                scores
        
        Mock mode:
            scores = 0.3 + 0.4 * sin(feature_sum / 10)
            (pseudoaleatorio pero determinístico)
        """
        if self.mock_mode:
            # Implementar predicción determinística para testing
            feature_sums = np.sum(X, axis=1)
            scores = 0.3 + 0.4 * np.sin(feature_sums / 10)
            
            if return_components:
                # Componentes ficticios
                components = {
                    'isolation_forest': scores * 0.35,
                    'lstm_autoencoder': scores * 0.45,
                    'one_class_svm': scores * 0.20
                }
                return scores, components
            return scores
        else:
            # Modo real: use trained models (cuando tengamos datos)
            raise NotImplementedError("Models not trained yet")
```

### 3.3 Testing End-to-End (sin datos reales)

```python
def test_hybrid_decision_flow():
    """E2E test del flujo decision sin datos reales."""
    
    # Setup
    engineer = AuthenticationFeatureEngineer()
    ensemble = AnomalyDetectionEnsemble(mock_mode=True)
    hybrid = HybridDecisionLayer(ml_weight=0.7, rules_weight=0.3)
    
    # Mock event
    mock_event_dict = {
        'timestamp': '2026-04-23T10:30:45Z',
        'source_ip': '203.0.113.42',
        'username': 'attacker@example.com',
        'login_result': 'failure',
        # ... más campos
    }
    
    # Mock data para feature engineering
    mock_events = [mock_event_dict] * 100  # 100 eventos similares
    features_df = engineer.engineer_features(mock_events)
    
    # Predict con ensemble
    scores = ensemble.predict(features_df.values)
    
    # Combinar con rules
    for idx, (event_dict, ml_score) in enumerate(
        zip(mock_events, scores)
    ):
        event = pd.Series(event_dict)
        context = {
            'consecutive_failures': 12,
            'username_diversity_1h': 35,
            # ... más contexto
        }
        prediction, explanation = hybrid.make_decision(
            ml_score, event, context
        )
        
        # Validar output
        assert prediction in [0, 1]
        assert 'ml_score' in explanation
        assert 'final_score' in explanation
        assert 'fired_detectors' in explanation
        
        print(f"Event {idx}: {explanation['decision_reasoning']}")
```

### 3.4 Checklist Hybrid Layer

- [ ] Mock ML ensemble funciona (mock_mode=True)
- [ ] Detection context se computa correctamente
- [ ] Todos los 5 detectores se evalúan
- [ ] s_final = 0.7 * s_ML + 0.3 * s_rules
- [ ] Decision mapping correcto: [0,0.3) = IGNORE, etc.
- [ ] Explicación readable para cada decisión
- [ ] E2E test pasa

---

## Etapa 4: API REST

### Objetivo
Implementar 7 endpoints FastAPI según TECHNICAL_SPECIFICATION.md §7.

### 4.1 Endpoints Requeridos

```python
# api.py
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field
import logging

app = FastAPI(
    title="Authentication Anomaly Detection API",
    version="1.0.0",
    description="MercadoPago Module 3 - Phase 1"
)

# ============================================================================
# 1. POST /detect - Análisis de batch de eventos
# ============================================================================

class AuthenticationEvent(BaseModel):
    """Evento de autenticación individual."""
    timestamp: str = Field(..., description="ISO 8601")
    source_ip: str = Field(..., description="IPv4 o IPv6")
    username: str = Field(..., description="User identifier")
    login_result: str = Field(..., regex="^(success|failure)$")
    http_method: str = Field(..., regex="^(GET|POST|PUT|DELETE)$")
    path: str = Field(...)
    status_code: int = Field(..., ge=100, le=599)
    user_agent: str = Field(...)
    session_id: str = Field(...)
    request_id: str = Field(...)
    
    # Campos opcionales para Phase 2+
    asn: Optional[str] = None
    country: Optional[str] = None
    device_fingerprint: Optional[str] = None
    mfa_method: Optional[str] = None
    latency_ms: Optional[int] = None

class DetectionRequest(BaseModel):
    """Request para análisis de batch."""
    events: List[AuthenticationEvent] = Field(
        ..., 
        description="Lista de eventos a analizar"
    )
    include_component_scores: bool = Field(
        default=False,
        description="Incluir scores de cada componente"
    )

class ComponentScores(BaseModel):
    """Scores de componentes ML + rules."""
    ml_score: float = Field(..., ge=0, le=1)
    isolation_forest: float = Field(..., ge=0, le=1)
    lstm_autoencoder: float = Field(..., ge=0, le=1)
    one_class_svm: float = Field(..., ge=0, le=1)
    rules_score: float = Field(..., ge=0, le=1)
    fired_detectors: List[str] = Field(
        default=[],
        description="Nombres de detectores que dispararon"
    )

class DetectionResult(BaseModel):
    """Resultado de análisis para un evento."""
    threat_detected: bool = Field(
        ...,
        description="True si anomalía detectada"
    )
    risk_score: float = Field(
        ..., 
        ge=0, 
        le=1,
        description="Score final [0,1]"
    )
    recommended_action: str = Field(
        ...,
        description="IGNORE | ALERT | BLOCK"
    )
    confidence: float = Field(
        ..., 
        ge=0, 
        le=1,
        description="Confianza en la decisión"
    )
    summary: str = Field(
        ...,
        description="Resumen legible en español"
    )
    fired_rules: List[str] = Field(
        default=[],
        description="Detectores que dispararon"
    )
    component_scores: Optional[ComponentScores] = None

class DetectionResponse(BaseModel):
    """Response de /detect."""
    threat_detected: bool
    risk_score: float
    recommended_action: str
    confidence: float
    summary: str
    records_analyzed: int
    anomalous_records: int
    analysis_window_start: str
    analysis_window_end: str
    model_version: str = "1.0.0"
    results: List[DetectionResult]

@app.post("/detect", response_model=DetectionResponse)
async def detect_anomalies(request: DetectionRequest) -> DetectionResponse:
    """
    Analiza batch de eventos de autenticación.
    
    Retorna:
    - threat_detected: True si algún evento es anomalía
    - risk_score: Score máximo entre todos eventos
    - recommended_action: Acción recomendada más severa
    - results: Array con resultado por evento
    
    Ejemplo request:
    {
        "events": [
            {
                "timestamp": "2026-04-23T10:30:45Z",
                "source_ip": "203.0.113.42",
                "username": "user@example.com",
                "login_result": "failure",
                "http_method": "POST",
                "path": "/oauth/token",
                "status_code": 401,
                "user_agent": "Mozilla/5.0...",
                "session_id": "sess_xyz",
                "request_id": "req_abc"
            }
        ],
        "include_component_scores": true
    }
    """
    pass

# ============================================================================
# 2. GET /health - Health check
# ============================================================================

class HealthResponse(BaseModel):
    """Response del health check."""
    status: str = Field(..., regex="^(healthy|degraded|unhealthy)$")
    version: str
    models_loaded: bool
    ensemble_available: bool
    rules_engine_available: bool
    timestamp: str

@app.get("/health", response_model=HealthResponse)
async def health_check() -> HealthResponse:
    """
    Verifica que el sistema está listo.
    
    Retorna:
    - status: healthy si todo está ok
    - models_loaded: True si modelos ML entrenados
    """
    pass

# ============================================================================
# 3. GET /config - Configuración actual
# ============================================================================

class DetectorConfig(BaseModel):
    """Config de un detector."""
    name: str
    weight: float
    phase: str  # "phase_1_green", etc
    params: Dict[str, Any]

class ConfigResponse(BaseModel):
    """Response de /config."""
    ml_weights: Dict[str, float]
    ml_weight: float  # 0.7
    rules_weight: float  # 0.3
    threshold: float  # 0.5
    detectors: List[DetectorConfig]
    feature_count: int  # 14
    feature_names: List[str]

@app.get("/config", response_model=ConfigResponse)
async def get_config() -> ConfigResponse:
    """Retorna configuración actual del sistema."""
    pass

# ============================================================================
# 4. POST /batch - Análisis de logs históricos (mismo que /detect)
# ============================================================================

@app.post("/batch", response_model=DetectionResponse)
async def analyze_batch(request: DetectionRequest) -> DetectionResponse:
    """Alias para /detect. Mismo comportamiento."""
    return await detect_anomalies(request)

# ============================================================================
# 5. POST /train - Entrenar modelos (sin implementation en Phase 1)
# ============================================================================

class TrainRequest(BaseModel):
    """Request para entrenar."""
    data_path: str = Field(...)
    epochs: int = Field(default=50, ge=1, le=200)
    batch_size: int = Field(default=32, ge=1, le=256)
    validation_split: float = Field(default=0.2, ge=0.1, le=0.5)

class TrainResponse(BaseModel):
    """Response de training."""
    status: str  # "training" | "completed" | "error"
    message: str
    model_version: str
    metrics: Optional[Dict[str, float]] = None

@app.post("/train", response_model=TrainResponse)
async def train_models(request: TrainRequest) -> TrainResponse:
    """
    Entrena los modelos ML.
    
    NOTA: Phase 1 solo soporta mockeo.
    En Phase 2, integrar con train.py.
    """
    return TrainResponse(
        status="not_implemented",
        message="Training disponible solo en Phase 2+",
        model_version="1.0.0"
    )

# ============================================================================
# 6. GET /metrics - Métricas de evaluación
# ============================================================================

class MetricsResponse(BaseModel):
    """Métricas del sistema."""
    true_positive_rate: Optional[float] = None
    false_positive_rate: Optional[float] = None
    precision: Optional[float] = None
    recall: Optional[float] = None
    f1_score: Optional[float] = None
    auc_pr: Optional[float] = None
    message: str = "Métricas disponibles solo después de entrenamiento"

@app.get("/metrics", response_model=MetricsResponse)
async def get_metrics() -> MetricsResponse:
    """Retorna métricas de evaluación."""
    pass

# ============================================================================
# 7. GET /logs - Auditoría y logs de detecciones
# ============================================================================

class AuditLogEntry(BaseModel):
    """Entry de log de auditoría."""
    timestamp: str
    event_id: str
    decision: str  # IGNORE | ALERT | BLOCK
    risk_score: float
    fired_detectors: List[str]
    username: str
    source_ip: str

class LogsResponse(BaseModel):
    """Response de /logs."""
    total_events: int
    alerts: int
    blocks: int
    recent_logs: List[AuditLogEntry]

@app.get("/logs", response_model=LogsResponse)
async def get_audit_logs(
    limit: int = Query(default=100, ge=1, le=1000),
    severity: str = Query(default="all", regex="^(all|alert|block)$")
) -> LogsResponse:
    """Retorna logs de auditoría recientemente."""
    pass

# ============================================================================
# Error Handling
# ============================================================================

@app.exception_handler(ValidationError)
async def validation_exception_handler(request, exc):
    """Maneja errores de validación Pydantic."""
    return JSONResponse(
        status_code=422,
        content={"detail": str(exc)},
    )

@app.exception_handler(Exception)
async def general_exception_handler(request, exc):
    """Maneja excepciones no esperadas."""
    logger.error(f"Unexpected error: {exc}", exc_info=True)
    return JSONResponse(
        status_code=500,
        content={"detail": "Internal server error"},
    )
```

### 4.2 Integración con Componentes

```python
# En api.py: Inicializar componentes globales

from preprocessing import AuthenticationFeatureEngineer, InputValidator
from models import AnomalyDetectionEnsemble
from hybrid_rules import HybridDecisionLayer

# Inicializar en startup
@app.on_event("startup")
async def startup_event():
    app.state.engineer = AuthenticationFeatureEngineer()
    app.state.ensemble = AnomalyDetectionEnsemble(mock_mode=True)
    app.state.hybrid = HybridDecisionLayer()
    app.state.audit_log = []  # Lista de decisiones recientes
    logger.info("API initialized successfully")

@app.on_event("shutdown")
async def shutdown_event():
    logger.info("API shutting down")
```

### 4.3 Implementación de /detect

```python
@app.post("/detect", response_model=DetectionResponse)
async def detect_anomalies(request: DetectionRequest) -> DetectionResponse:
    """
    Pipeline completo de detección.
    
    1. Validar inputs
    2. Engineer features
    3. Predict con ML
    4. Evaluar detectores
    5. Hybrid decision
    6. Retornar respuesta
    """
    try:
        # 1. Validar
        validator = InputValidator()
        validated_events = []
        for event in request.events:
            try:
                validated = validator.validate_event(event.dict())
                validated_events.append(validated)
            except ValidationError as e:
                raise HTTPException(status_code=422, detail=str(e))
        
        # 2. Features
        features_df = app.state.engineer.engineer_features(
            validated_events,
            fit=False
        )
        
        # 3. ML scores
        ml_scores, components = app.state.ensemble.predict(
            features_df.values,
            return_components=True
        )
        
        # 4-5. Hybrid decisions
        results = []
        max_score = 0
        max_action = "IGNORE"
        
        for idx, (event_dict, ml_score) in enumerate(
            zip(validated_events, ml_scores)
        ):
            event = pd.Series(event_dict)
            
            # Computar contexto
            context = compute_detection_context(
                pd.DataFrame(validated_events),
                idx
            )
            
            # Decision
            prediction, explanation = app.state.hybrid.make_decision(
                ml_score, event, context
            )
            
            # Construir resultado
            result = DetectionResult(
                threat_detected=prediction == 1,
                risk_score=explanation['final_score'],
                recommended_action=map_score_to_action(
                    explanation['final_score']
                ),
                confidence=abs(explanation['final_score'] - 0.5) * 2,
                summary=explanation['decision_reasoning'],
                fired_rules=explanation['rule_details']['fired_detectors'],
                component_scores=(
                    ComponentScores(**components[idx])
                    if request.include_component_scores
                    else None
                )
            )
            results.append(result)
            
            # Track max
            if explanation['final_score'] > max_score:
                max_score = explanation['final_score']
                max_action = result.recommended_action
            
            # Audit log
            app.state.audit_log.append({
                'timestamp': event_dict['timestamp'],
                'event_id': event_dict['request_id'],
                'decision': result.recommended_action,
                'risk_score': result.risk_score,
                'fired_detectors': result.fired_rules,
                'username': event_dict['username'],
                'source_ip': event_dict['source_ip']
            })
        
        # 6. Retornar
        return DetectionResponse(
            threat_detected=max_score > 0.3,
            risk_score=max_score,
            recommended_action=max_action,
            confidence=abs(max_score - 0.5) * 2,
            summary=f"Analyzed {len(validated_events)} events, "
                   f"detected {sum(r.threat_detected for r in results)} anomalies",
            records_analyzed=len(validated_events),
            anomalous_records=sum(r.threat_detected for r in results),
            analysis_window_start=validated_events[0]['timestamp'],
            analysis_window_end=validated_events[-1]['timestamp'],
            model_version="1.0.0",
            results=results
        )
        
    except Exception as e:
        logger.error(f"Detection error: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))

def map_score_to_action(score: float) -> str:
    """Mapea score a acción según TECHNICAL_SPECIFICATION."""
    if score < 0.3:
        return "IGNORE"
    elif score <= 0.7:
        return "ALERT"
    else:
        return "BLOCK"

def compute_detection_context(df: pd.DataFrame, idx: int) -> Dict:
    """
    Computa contexto para evento en índice idx.
    Similar a DetectionContext.get_context_for_event().
    """
    pass
```

### 4.4 Checklist API

- [ ] Todos los 7 endpoints implementados
- [ ] Pydantic models para validación
- [ ] Input validation con mensajes claros
- [ ] Response models con tipos correctos
- [ ] Error handling
- [ ] Audit logging
- [ ] CORS headers (si es necesario)
- [ ] OpenAPI docs en /docs
- [ ] Tests de cada endpoint

---

## Etapa 5: Preparación para Testing

### Objetivo
Prepare arquitectura para recibir datos sin problemas cuando estén disponibles.

### 5.1 Estructura de Datos de Testing

Crear fixtures que simulen datos reales:

```python
# tests/data_fixtures.py

@pytest.fixture
def sample_auth_logs():
    """
    Genera 1000 eventos de ejemplo para testing.
    Incluye mezcla de eventos normales + anomalías.
    """
    np.random.seed(42)
    events = []
    
    # 900 eventos normales
    for i in range(900):
        events.append({
            'timestamp': (
                pd.Timestamp('2026-04-23') + 
                pd.Timedelta(seconds=i)
            ).isoformat() + 'Z',
            'source_ip': '203.0.113.' + str(np.random.randint(1, 100)),
            'username': f'user{np.random.randint(1, 50)}@example.com',
            'login_result': 'success',
            'http_method': 'POST',
            'path': '/oauth/token',
            'status_code': 200,
            'user_agent': 'Mozilla/5.0...',
            'session_id': f'sess_{i}',
            'request_id': f'req_{i}'
        })
    
    # 100 eventos anómalos (brute-force)
    for i in range(100):
        events.append({
            'timestamp': (
                pd.Timestamp('2026-04-24') + 
                pd.Timedelta(seconds=i)
            ).isoformat() + 'Z',
            'source_ip': '203.0.113.200',  # Same IP
            'username': f'target@example.com',
            'login_result': 'failure',
            'http_method': 'POST',
            'path': '/oauth/token',
            'status_code': 401,
            'user_agent': 'curl/7.64.1',
            'session_id': f'sess_bf_{i}',
            'request_id': f'req_bf_{i}'
        })
    
    return sorted(events, key=lambda e: e['timestamp'])

@pytest.fixture
def sample_features(sample_auth_logs):
    """Transforma logs → 14 features."""
    engineer = AuthenticationFeatureEngineer()
    return engineer.engineer_features(sample_auth_logs)

@pytest.fixture
def sample_labels(sample_auth_logs):
    """Labels para evaluación: 0=normal, 1=anomaly."""
    labels = [0] * 900 + [1] * 100
    return np.array(labels)
```

### 5.2 Mock Data Generators

```python
# tests/mock_generators.py

class MockDataGenerator:
    """Genera datos sintéticos para testing."""
    
    @staticmethod
    def generate_brute_force_attack(
        n_attempts: int = 20,
        source_ip: str = "203.0.113.200",
        target_username: str = "victim@example.com"
    ) -> List[dict]:
        """
        Genera eventos de brute-force attack.
        
        Características:
        - Mismo IP, mismo user
        - Todos failures
        - Rápidos (1 por segundo)
        """
        events = []
        base_time = pd.Timestamp('2026-04-23T10:00:00Z')
        for i in range(n_attempts):
            events.append({
                'timestamp': (base_time + pd.Timedelta(seconds=i)).isoformat() + 'Z',
                'source_ip': source_ip,
                'username': target_username,
                'login_result': 'failure',
                'http_method': 'POST',
                'path': '/oauth/token',
                'status_code': 401,
                'user_agent': 'curl/7.64.1',
                'session_id': f'sess_bf_{i}',
                'request_id': f'req_bf_{i}'
            })
        return events
    
    @staticmethod
    def generate_enumeration_attack(
        n_usernames: int = 30,
        source_ip: str = "203.0.113.200"
    ) -> List[dict]:
        """Genera eventos de account enumeration."""
        events = []
        base_time = pd.Timestamp('2026-04-23T10:00:00Z')
        for i in range(n_usernames):
            events.append({
                'timestamp': (base_time + pd.Timedelta(seconds=i)).isoformat() + 'Z',
                'source_ip': source_ip,
                'username': f'user{i}@example.com',  # Usernames variados
                'login_result': 'failure',
                'http_method': 'POST',
                'path': '/oauth/token',
                'status_code': 401,
                'user_agent': 'Mozilla/5.0...',
                'session_id': f'sess_enum_{i}',
                'request_id': f'req_enum_{i}'
            })
        return events
    
    @staticmethod
    def generate_normal_activity(
        n_users: int = 10,
        n_attempts_per_user: int = 5
    ) -> List[dict]:
        """Genera eventos normales."""
        events = []
        base_time = pd.Timestamp('2026-04-23T09:00:00Z')
        idx = 0
        for user in range(n_users):
            for attempt in range(n_attempts_per_user):
                events.append({
                    'timestamp': (base_time + pd.Timedelta(minutes=idx)).isoformat() + 'Z',
                    'source_ip': f"203.0.113.{10 + user}",
                    'username': f'user{user}@example.com',
                    'login_result': 'success',
                    'http_method': 'POST',
                    'path': '/oauth/token',
                    'status_code': 200,
                    'user_agent': 'Mozilla/5.0...',
                    'session_id': f'sess_{user}_{attempt}',
                    'request_id': f'req_{user}_{attempt}'
                })
                idx += 1
        return events
```

### 5.3 Integration Tests sin Datos Reales

```python
# tests/test_integration.py

def test_full_pipeline_with_mock_data():
    """Test del pipeline completo usando mock data."""
    
    # 1. Generar datos de prueba
    generator = MockDataGenerator()
    normal = generator.generate_normal_activity(n_users=5, n_attempts_per_user=10)
    brute_force = generator.generate_brute_force_attack(n_attempts=20)
    events = normal + brute_force
    events = sorted(events, key=lambda e: e['timestamp'])
    
    # 2. Feature engineering
    engineer = AuthenticationFeatureEngineer()
    features = engineer.engineer_features(events)
    
    assert features.shape == (len(events), 14)
    assert all(0 <= features.values.flat) and all(features.values.flat <= 1)
    
    # 3. ML predictions (mock)
    ensemble = AnomalyDetectionEnsemble(mock_mode=True)
    ml_scores = ensemble.predict(features.values)
    
    assert len(ml_scores) == len(events)
    assert all(0 <= s <= 1 for s in ml_scores)
    
    # 4. Hybrid decisions
    hybrid = HybridDecisionLayer()
    decisions = []
    for idx, (event_dict, ml_score) in enumerate(zip(events, ml_scores)):
        event = pd.Series(event_dict)
        context = compute_detection_context(pd.DataFrame(events), idx)
        pred, expl = hybrid.make_decision(ml_score, event, context)
        decisions.append(pred)
    
    # 5. Validaciones
    anomaly_count = sum(decisions)
    assert anomaly_count > 0, "Should detect at least 1 anomaly"
    
    # Brute-force debe ser detectado
    bf_indices = list(range(len(normal), len(normal) + len(brute_force)))
    bf_anomalies = sum(decisions[i] for i in bf_indices)
    assert bf_anomalies > 0, "Should detect brute-force"

def test_api_detect_endpoint():
    """Test del endpoint /detect con mock data."""
    client = TestClient(app)
    
    # Preparar request
    events = MockDataGenerator.generate_normal_activity(n_users=3)
    events += MockDataGenerator.generate_brute_force_attack(n_attempts=10)
    
    request_data = {
        "events": events,
        "include_component_scores": True
    }
    
    # Llamar API
    response = client.post("/detect", json=request_data)
    
    # Validar response
    assert response.status_code == 200
    data = response.json()
    
    assert 'threat_detected' in data
    assert 'risk_score' in data
    assert 'recommended_action' in data
    assert 'results' in data
    assert len(data['results']) == len(events)
    
    # Debe detectar amenaza
    assert data['threat_detected'] == True
    assert data['recommended_action'] in ['IGNORE', 'ALERT', 'BLOCK']
```

### 5.4 Checklist de Testing Preparation

- [ ] Fixtures de mock data creadas
- [ ] MockDataGenerator con 3 tipos de ataques
- [ ] Integration test sin datos reales pasa
- [ ] API tests con /detect endpoint
- [ ] Error handling tests
- [ ] Performance tests (latency < 100ms por evento)
- [ ] Logs de auditoría generados correctamente

---

## Checklist de Finalización

### Fase 1 - MVP (5 Detectores)

**Componentes completados**:
- [x] hybrid_rules.py - Detector framework (HECHO)
- [x] train.py - Temporal split (HECHO)
- [ ] preprocessing.py - Feature engineering (ETAPA 1)
- [ ] models.py - Mock ML ensemble (ETAPA 3)
- [ ] api.py - 7 REST endpoints (ETAPA 4)
- [ ] tests/ - Unit + integration tests (ETAPA 5)

**Quality Gates**:
- [ ] Todos los módulos type-checked (mypy)
- [ ] 80%+ code coverage (pytest --cov)
- [ ] Todos los endpoints retornan Pydantic models
- [ ] Error handling en todos los paths
- [ ] Logging estructurado en todos los módulos
- [ ] Documentación OpenAPI en /docs

**Performance Targets** (sin datos reales, expectativas):
- [ ] Feature engineering: <50ms por evento
- [ ] API /detect: <100ms por batch de 100 eventos
- [ ] Memory usage: <500MB

**Documentation**:
- [ ] README.md actualizado
- [ ] Ejemplo de uso en example_usage.py
- [ ] Docstrings en todas las clases/métodos
- [ ] API docs automáticos en /docs

---

## Resumen

Este plan cubre la implementación completa de **Fase 1 MVP** sin requerir datos reales:

1. **Etapa 1**: Feature engineering (14 features, 6 categorías)
2. **Etapa 2**: 5 detectores heurísticos Phase 1 (ya parcialmente hecho)
3. **Etapa 3**: Integración híbrida ML + rules
4. **Etapa 4**: 7 endpoints REST (FastAPI)
5. **Etapa 5**: Testing con mock data

Cuando los datos estén disponibles, solo será necesario:
- Ejecutar `train.py` para entrenar ML models
- Reemplazar mock_mode=True por modelos reales
- Ejecutar test suite contra datos reales

**Tiempo estimado sin datos**: 3-4 semanas  
**Tiempo de entrenamiento cuando lleguen datos**: 1-2 semanas adicionales

