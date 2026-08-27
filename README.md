# Signalis

Un exportador de métricas basado en el modelo push para monitoreo de sistemas y aplicaciones, construido como proyecto didáctico para entender sistemas de recolección de métricas.

## Descripción General

Signalis es un sistema de recolección y exportación de métricas que sigue un **modelo push** (a diferencia del modelo pull de Prometheus). Recolecta métricas del sistema (CPU, memoria) y métricas de aplicaciones (requests HTTP, latencia) y las envía a un servidor central vía gRPC.

### Características Principales

- **Recolección de Métricas del Sistema**: Uso de CPU y estadísticas de memoria desde `/proc`
- **Métricas de Aplicaciones**: Métricas HTTP vía IPC (Inter-Process Communication)
- **Transporte gRPC**: Comunicación eficiente basada en protocol buffers
- **Formato Compatible con Prometheus**: Métricas formateadas similar al formato de exposición de Prometheus
- **Patrón de Collectors Extensible**: Fácil de añadir nuevos recolectores de métricas

## Arquitectura

```
┌──────────────┐      Unix Socket       ┌──────────────┐
│  FastAPI App │───────────────────────▶│   Signalis   │
│  (synapsis)  │   Métricas Pickled     │   Exporter   │
└──────────────┘                        │              │
                                        │  Collectors: │
                                        │  - CPU       │
                                        │  - Memory    │
                                        │  - API (IPC) │
                                        └──────┬───────┘
                                               │ gRPC
                                               │ (cada 5s)
                                        ┌──────▼───────┐
                                        │   Signalis   │
                                        │    Server    │
                                        └──────┬───────┘
                                               │
                                               ▼
                                        ┌──────────────┐
                                        │    Message   │
                                        │    Broker    │
                                        │ (Kafka/RMQ)  │
                                        └──────┬───────┘
                                               │
                                    ┌──────────┼──────────┐
                                    ▼          ▼          ▼
                                 Worker    Worker    Worker
                              (procesar  métricas)
```

### Modelo Push vs Pull

A diferencia de Prometheus (que hace scraping de métricas desde los exportadores), Signalis envía activamente las métricas al servidor. Esta es una **implementación didáctica** para entender ambos enfoques.

### Manejo de Backpressure

El diseño planificado incluye un message broker entre el servidor gRPC y los workers de procesamiento para:
- **Desacoplamiento**: Server y workers son independientes
- **Resiliencia**: Las métricas no se pierden si un worker falla
- **Escalabilidad**: Se pueden añadir workers bajo demanda
- **Buffering**: Absorbe picos de tráfico sin saturar el servidor
- **Procesamiento asíncrono**: Los workers procesan métricas a su propio ritmo

## Estructura del Proyecto

```
signalis/
├── src/
│   ├── main.py                 # Loop principal del exporter
│   ├── collector.py            # Registry de collectors y formateo de métricas
│   ├── cpu_collector.py        # Métricas de CPU desde /proc/stat
│   ├── memory_collector.py     # Métricas de memoria desde /proc/meminfo
│   ├── api_collector.py        # Métricas HTTP vía servidor IPC
│   └── generated/              # Código gRPC generado
├── proto/
│   └── metrics.proto           # Definiciones de protocol buffers
└── requirements.txt
```

## Componentes

### Collectors

#### CPUCollector
Recolecta el uso total de CPU leyendo `/proc/stat` y calculando el delta entre tiempo idle y activo.

**Métricas:**
- `cpu_total_usage`: Ratio de uso de CPU (0.0 a 1.0)

#### MemoryCollector
Recolecta estadísticas de uso de memoria desde `/proc/meminfo`.

**Métricas:**
- `memory_usage_ratio`: Ratio de uso de memoria (0.0 a 1.0)

#### ApiCollector
Recibe métricas HTTP desde aplicaciones instrumentadas vía Unix Domain Socket IPC.

**Métricas:**
- `http_requests_total{status="200"}`: Contador de requests HTTP por status code
- `http_request_duration_seconds{le="0.5"}`: Histograma de duración de requests

**Detalles IPC:**
- Ruta del socket: `/tmp/uds_socket.sock`
- Protocolo: Diccionarios Python serializados con pickle
- Servidor async ejecutándose en thread separado

### Registry de Collectors

El decorador `@register_collector` registra automáticamente los collectors. Todos los collectors registrados se ejecutan en cada ciclo de recolección.

### Formato de Métricas

Las métricas se formatean en el formato de exposición de Prometheus:
```
cpu_total_usage{env="development"} 0.42
memory_usage_ratio{env="development"} 0.68
http_requests_total{env="development",handler="login",status="200"} 150
```

## Repositorios Relacionados

Este proyecto es parte de un sistema de tres componentes:

- **signalis** (este repo): Exportador de métricas
- **synapsis**: SDK Python para instrumentar aplicaciones FastAPI
- **signalis-server**: Servidor gRPC en Node.js/TypeScript que recibe métricas

## Estado Actual

⚠️ **Trabajo en Progreso** - Este proyecto está incompleto y fue pausado temporalmente.

### Implementado
- ✅ Patrón de collectors con registry
- ✅ Collectors de CPU y Memory
- ✅ API collector con servidor IPC
- ✅ Cliente gRPC para enviar métricas
- ✅ Formateo de métricas estilo Prometheus

### Por Implementar (Core)
- ❌ Message broker (Kafka/RabbitMQ) para backpressure handling
- ❌ Workers para procesamiento asíncrono de métricas
- ❌ Manejo robusto de errores y reintentos
- ❌ Tests

### Nice to Have
- Buffering y batching de métricas para reducir overhead de red
- Soporte de archivos de configuración (YAML/TOML)
- Autenticación/autorización para el servidor gRPC
- Configuración de despliegue en contenedores (Docker)
- Métricas adicionales (disk I/O, network, procesos)

## Detalles Técnicos

Ver [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) para documentación técnica detallada incluyendo:
- Flujo del sistema y ciclo de vida
- Detalles del protocolo gRPC
- Protocolo de comunicación IPC
- Decisiones de diseño y tradeoffs
- Arquitectura del message broker y workers

## Licencia

Este es un proyecto personal de aprendizaje.
