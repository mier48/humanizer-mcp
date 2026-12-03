# Evaluación de Humanizer MCP 0.1.0

Mediciones del 3 de diciembre de 2026. El corpus original consta de 200
documentos MIT. Contiene 144 pasajes de prosa, 30 documentos estructurados y
26 mutaciones adversariales independientes. Los pasajes se equilibran por
idioma, género y presencia de errores. De los 144 pasajes, 48 forman el
conjunto de calibración y 96 el de evaluación. El manifiesto y las anotaciones
se conservan en benchmarks.

| Medida en la evaluación | Resultado | Meta de la especificación |
| --- | ---: | ---: |
| Preservación exacta de documentos estructurados | 30/30 | 100 % |
| Rechazo de mutaciones críticas etiquetadas | 26/26 | 100 % |
| Resultados deterministas en repetición | 152/152 | 100 % |
| Precisión de los parches aplicados | 144/144 · 100 % | ≥ 95 % con al menos 100 parches |
| Parches anotados recuperados | 144/144 · 100 % | Descriptiva |
| Documentos correctos sin modificación automática | 48/48 · 100 % | ≥ 90 % |
| Cobertura de líneas del motor | 940/988 · 95,14 % | ≥ 85 % |

Hubo cero falsos positivos en cada grupo de idioma y género, con cuatro
documentos correctos por grupo. La precisión mide fallos controlados de
espaciado sobre pasajes propios. La revisión editorial ciega por pares queda
pendiente. Los resultados abarcan el corpus evaluado.

## Latencia local

Análisis de Markdown en español e inglés con 30 ejecuciones en caliente y 8
procesos nuevos por idioma y tamaño. El arranque en frío incluye imports y
carga de reglas. Los tiempos se expresan en milisegundos.

| Entorno | Idioma | Puntos de código | p95 caliente | p95 frío |
| --- | --- | ---: | ---: | ---: |
| macOS 27.2.1 / ARM64, Python 3.12.12 | ES-ES | 10.000 | 12,729 | 304,027 |
| macOS 27.2.1 / ARM64, Python 3.12.12 | ES-ES | 50.000 | 66,072 | 360,514 |
| macOS 27.2.1 / ARM64, Python 3.12.12 | EN-GB | 10.000 | 13,018 | 308,490 |
| macOS 27.2.1 / ARM64, Python 3.12.12 | EN-GB | 50.000 | 66,515 | 349,593 |
| Linux/AMD64 emulado, 2 vCPU y 4 GiB, Python 3.12.16 | ES-ES | 10.000 | 25,836 | 690,489 |
| Linux/AMD64 emulado, 2 vCPU y 4 GiB, Python 3.12.16 | ES-ES | 50.000 | 113,417 | 770,967 |
| Linux/AMD64 emulado, 2 vCPU y 4 GiB, Python 3.12.16 | EN-GB | 10.000 | 22,887 | 719,479 |
| Linux/AMD64 emulado, 2 vCPU y 4 GiB, Python 3.12.16 | EN-GB | 50.000 | 117,504 | 812,687 |

Los p95 en caliente quedaron por debajo de las referencias de 250 ms para
10.000 puntos de código y 1 s para 50.000 en ambos entornos. El proceso frío
de 10.000 superó 250 ms en ambos. La validación en CPU x86-64 física queda
pendiente. La emulación AMD64 se ejecutó sobre el mismo equipo ARM64.

## Comprobaciones de entrega

- 193 pruebas superadas en cada uno de Python 3.12.12, 3.13.14 y 3.14.0.
  Ruff, mypy y la comprobación del lockfile terminaron sin errores.
- Pruebas reales por stdio y Streamable HTTP en las revisiones 2025-11-25
  y 2026-07-28. Autenticación bearer, límites de cuerpo y rechazos de Host
  y Origin verificados. Los JWT RS256 y los metadatos OAuth se probaron con
  claves de prueba y un JWKS simulado.
- La rueda se instaló en un entorno limpio con dependencias del lockfile y
  se importaron sus reglas y perfiles.
- Se construyeron y ejecutaron imágenes Linux ARM64 y AMD64. Ambas atendieron
  llamadas autenticadas como UID/GID 10001, con filesystem de solo lectura y
  apagado por SIGTERM con código 0. La CLI local también se ejecutó con
  `--network none`. Compose superó la validación de configuración.
- `pip-audit` no detectó vulnerabilidades conocidas en los requisitos de
  ejecución exportados con el extra OpenAI en la fecha de evaluación.
- El adaptador OpenAI se comprobó con respuestas simuladas, incluidos rechazo,
  timeout, redirección, formato inválido y fallo de integridad. La verificación
  con una cuenta real y el inicio de sesión interactivo con un IdP elegido son
  comprobaciones de un despliegue autorizado.

## Reproducción

~~~bash
uv sync --locked --extra openai
uv run --locked --extra openai ruff check .
uv run --locked --extra openai ruff format --check .
uv run --locked --extra openai mypy
uv run --locked --extra openai pytest --cov=humanizer_mcp --cov-report=term-missing
uv run --locked python benchmarks/evaluate.py --runs 30 --cold-runs 8 --output latency.json
uv build --no-sources
docker build --tag humanizer-mcp:local .
~~~
