# Arquitectura

`EditorialService` orquesta opciones tipadas, documentos, reglas, parches y
validación. El paquete `engine` trabaja con texto y estructuras Python. CLI, MCP
y generación externa adaptan la misma interfaz.

~~~mermaid
flowchart TD
  C[CLI o cliente MCP] --> S[Servicio editorial]
  S --> D[Documento con offsets y protecciones]
  D --> L[Segmentación y resolución de idioma]
  L --> A[Reglas y métricas]
  A --> P[Parches locales]
  A --> R[Plan para el agente cliente]
  A --> E[Proveedor optativo]
  R --> C
  P --> V[Validación de integridad]
  E --> V
  C --> V
  V --> O[Resultado estructurado]
~~~

El parser usa mapas de líneas de Markdown-it-py. Un escáner enlaza los delimitadores
inline con la fuente. Las construcciones ambiguas se protegen como bloques completos.
Las reglas examinan una vista con las zonas protegidas ocultas que mantiene los
offsets. El montaje aplica cambios con slices del original y comprueba el SHA-256,
las subcadenas y la ausencia de solapamiento. BOM, CRLF y caracteres combinados
conservan su representación original.

Las capas de salida entregan JSON tipado con esquema 1.0, hallazgos en orden de fuente
y versiones de motor y reglas. Las llamadas CPU de MCP se procesan en un pool
acotado. Streamable HTTP usa sesiones sin estado para evitar dependencia de afinidad
entre réplicas. Las cuotas en memoria se aplican por proceso. El proveedor opcional
tiene un límite de concurrencia independiente.

Las decisiones de protocolo, protección y autenticación están registradas en
[ADR 001](adr/001-protocolo-y-nucleo.md), [ADR 002](adr/002-offsets-e-integridad.md)
y [ADR 003](adr/003-fronteras-de-red.md).
