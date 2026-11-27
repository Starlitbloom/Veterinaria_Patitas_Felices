# Boceto de diseño del dashboard (estructura implementada en `dashboard.py`)

```
┌ Barra lateral ─────┐ ┌ Observabilidad del agente · Patitas Felices ──────────────────────────┐
│ Run (selector)     │ │ KPIs: éxito | latencia p50 | p95 | % error | % alerta | tokens       │
│ Categorías (filtro)│ ├───────────────────────────────────────────────────────────────────────┤
└────────────────────┘ │ [Calidad] [Consistencia] [Latencia y recursos] [Errores y trazas] [Seg.] │
                       │  Calidad: barras éxito por categoría · tabla herramientas/RAG · juez  │
                       │  Consistencia: tabla por caso + barras (acuerdo, similitud)           │
                       │  Latencia: histograma · p50/p95 por categoría · tiempo por nodo/tool  │
                       │  Errores: barras por tipo · explorador de trazas con detalle          │
                       │  Seguridad: bloqueos, filtros, PII, ablación con/sin capas            │
                       └───────────────────────────────────────────────────────────────────────┘
```
Reemplaza o complementa este archivo con el boceto a mano/Figma del equipo si lo tienen.
