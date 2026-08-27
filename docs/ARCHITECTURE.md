# Arquitectura Técnica - Signalis

Este documento describe en detalle el diseño técnico del sistema de métricas Signalis.

## Índice

- [Visión General del Sistema](#visión-general-del-sistema)
- [Flujo de Datos](#flujo-de-datos)
- [Protocolo gRPC](#protocolo-grpc)
- [Comunicación IPC](#comunicación-ipc)
- [Patrón de Collectors](#patrón-de-collectors)

---

## Visión General del Sistema

Signalis implementa un sistema de monitoreo de métricas basado en el **modelo push**, donde los exportadores envían activamente métricas a un servidor central, a diferencia del modelo pull de Prometheus.

### Componentes Principales

1. **Signalis Exporter** (este proyecto): Recolecta y envía métricas
2. **Synapsis SDK**: Instrumenta aplicaciones FastAPI
3. **Signalis Server**: Recibe métricas vía gRPC

---

## Flujo de Datos

### 1. Recolección de Métricas

```
┌─────────────────────────────────────────────────────┐
│                 Signalis Exporter                   │
│                                                     │
│  ┌──────────────┐  ┌──────────────┐  ┌───────────┐ │
│  │ CPUCollector │  │MemCollector  │  │APICollect.│ │
│  └──────┬───────┘  └──────┬───────┘  └─────┬─────┘ │
│         │                 │                 │       │
│         │ collect()       │ collect()       │ collect()
│         │                 │                 │       │
│         └─────────┬───────┴─────────────────┘       │
│                   │                                 │
│            ┌──────▼────────┐                        │
│            │ Main Loop     │                        │
│            │ (every 5s)    │                        │
│            └──────┬────────┘                        │
│                   │                                 │
│                   │ wrap_metric()                   │
│                   │ format_metric()                 │
│                   ▼                                 │
│            ┌──────────────┐                         │
│            │ gRPC Client  │                         │
│            └──────┬───────┘                         │
└────────────────────┼──────────────────────────────┘
                     │
                     │ send_snapshot()
                     ▼
              ┌──────────────┐
              │ gRPC Server  │
              │ (Node.js)    │
              └──────────────┘
```

### 2. Ciclo de Vida

1. **Inicialización**:
   - Se registran los collectors vía decorador `@register_collector`
   - Se inicia el servidor IPC de ApiCollector (thread separado)
   - Se establece conexión gRPC con el servidor

2. **Loop Principal** (cada 5 segundos):
   ```python
   while True:
       time.sleep(5)
       # 1. Recolectar de todos los collectors
       for collector in collectors_registered:
           raw_metrics = collector.collect()
       
       # 2. Envolver en protobuf
       for raw_metric in raw_metrics:
           metric = wrap_metric(raw_metric)
           snapshot.metrics.append(metric)
       
       # 3. Enviar vía gRPC
       stub.send_snapshot(snapshot)
   ```

3. **Recolección IPC** (continua):
   - ApiCollector escucha en `/tmp/uds_socket.sock`
   - Aplicaciones instrumentadas envían métricas cada 2 segundos
   - Métricas se almacenan en `_stats` hasta próximo `collect()`

---

## Protocolo gRPC

### Definición Protocol Buffer

```protobuf
service ExporterService {
  rpc send_snapshot (Snapshot) returns (google.protobuf.Empty);
}

message Snapshot {
  repeated Metric metrics = 1;
  google.protobuf.Timestamp timestamp = 2;
}

message Metric {
  string name = 1;
  map<string, string> labels = 2;
  double value = 3;
}
```

### Características

- **Unidireccional**: Solo envío desde exporter a servidor
- **Stateless**: Cada snapshot es independiente
- **Sin autenticación**: Conexión insegura (desarrollo)
- **Puerto**: `50051` (default)

### Ejemplo de Snapshot

```json
{
  "metrics": [
    {
      "name": "cpu_total_usage",
      "labels": {"env": "development"},
      "value": 0.42
    },
    {
      "name": "http_requests_total",
      "labels": {"env": "development", "handler": "login", "status": "200"},
      "value": 150
    }
  ],
  "timestamp": "2024-08-27T17:00:00Z"
}
```

---

## Comunicación IPC

### Protocolo Unix Domain Socket

**Ubicación**: `/tmp/uds_socket.sock`

**Formato**: Diccionarios Python serializados con `pickle`

### Payload Structure

```python
{
    "source": "login",  # Identificador del handler/endpoint
    "metrics": {
        "http_requests_total": {
            200: 150,
            404: 5,
            500: 2
        },
        "http_request_duration_seconds": {
            0.005: 10,
            0.01: 45,
            0.025: 80,
            # ... buckets de histograma
            float("inf"): 150  # Total acumulado
        }
    }
}
```

### Flujo IPC

```
┌──────────────────┐                  ┌──────────────────┐
│  FastAPI App     │                  │   ApiCollector   │
│  (con synapsis)  │                  │   IPC Server     │
└────────┬─────────┘                  └────────┬─────────┘
         │                                     │
         │ 1. Middleware captura request      │
         │    - Mide latencia                  │
         │    - Cuenta por status code         │
         │                                     │
         │ 2. Cada 2s: pickle payload          │
         ├─────────────────────────────────────▶
         │    sendall(pickled_data)            │
         │                                     │
         │                                     │ 3. Deserializa
         │                                     │    y almacena en _stats
         │                                     │
         │                                     │ 4. En próximo collect()
         │                                     │    descompone métricas
```

### Consideraciones de Seguridad

⚠️ **Pickle es inseguro** para datos no confiables. En este proyecto:
- Solo para comunicación local (mismo host)
- Entre procesos controlados
- **No usar en producción sin autenticación**

Alternativas seguras: JSON, MessagePack, Protobuf

---

## Patrón de Collectors

### Diseño del Registry

El sistema usa un **patrón de registro** basado en decoradores para descubrimiento automático de collectors.

```python
collectors_registered = []  # Lista global

def register_collector(collector):
    """Decorador que instancia y registra el collector."""
    collectors_registered.append(collector())
    return collector
```

### Interfaz de Collector

Cada collector debe implementar:

```python
class MyCollector:
    def __init__(self):
        """Inicialización opcional."""
        pass
    
    def collect(self) -> list:
        """Retorna lista de diccionarios de métricas.
        
        Returns:
            [
                {
                    "name": "metric_name",
                    "value": 0.75,
                    "labels": {"key": "value"}
                }
            ]
        """
        pass
```

### Ventajas del Patrón

1. **Desacoplamiento**: Cada collector es independiente
2. **Extensibilidad**: Agregar collector = crear clase + decorador
3. **Testabilidad**: Cada collector se puede probar aisladamente
4. **Lazy initialization**: Se instancian al importar el módulo

### Agregar Nuevo Collector

```python
# src/disk_collector.py
from collector import register_collector

@register_collector
class DiskCollector:
    def collect(self):
        # Leer /proc/diskstats
        return [{"name": "disk_usage", "value": 0.65, "labels": {}}]

# src/main.py
import disk_collector  # Auto-registro
```
