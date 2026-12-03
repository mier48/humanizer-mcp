# Humanizer MCP

Motor editorial local para analizar y revisar textos en español e inglés. Detecta
problemas de estilo con evidencia localizada, aplica correcciones tipográficas
conservadoras y comprueba la integridad de una reescritura. Incluye una biblioteca
Python, la CLI `humanizer` y el servidor `humanizer-mcp`.

| Capacidad | Alcance |
| --- | --- |
| Idiomas | Español de España, inglés de EE. UU. y del Reino Unido, y detección automática con abstención |
| Formatos | Texto plano y Markdown con protección de código, enlaces, citas, datos y delimitadores |
| Edición | Parches locales, plan de reescritura para el cliente y proveedor OpenAI opcional |
| Análisis | 65 reglas versionadas, 12 categorías, nueve perfiles y métricas de legibilidad |
| Integridad | Comparación de segmentos y estructura, inventarios numéricos, señales semánticas y diff |
| MCP | Nueve herramientas por stdio o Streamable HTTP, con autenticación para acceso remoto |

## Inicio rápido

Requiere Python 3.12 o posterior y uv. La instalación resuelve dependencias.
El procesamiento local funciona después sin claves, red ni descargas de modelos.

~~~bash
uv sync --locked
printf 'El equipo guarda  el mapa en la caja.\n' | uv run humanizer analyze --language es-ES
printf 'El equipo guarda  el mapa en la caja.\n' | uv run humanizer rewrite --language es-ES
uv run humanizer-mcp --transport stdio
~~~

| Idioma | Original | Resultado local |
| --- | --- | --- |
| ES-ES | `El equipo guarda  el mapa en la caja.` | `El equipo guarda el mapa en la caja.` |
| EN-GB | `The path stays open , even in winter.` | `The path stays open, even in winter.` |

La CLI lee de un archivo con `--file`, o de stdin. Usa `--json` para obtener
contratos estructurados. `rewrite --in-place` aplica una escritura atómica después
de validar el resultado. Los códigos de salida son `0` para resultados normales
(incluido `no_changes`), `2` para errores de entrada o ejecución y `3` para un
fallo de integridad. `humanizer --help` lista los subcomandos.

~~~python
from humanizer_mcp.contracts import HumanizeOptions
from humanizer_mcp.services import EditorialService

result = EditorialService().humanize_local(
    HumanizeOptions(text="El equipo guarda  el mapa en la caja.", language="es-ES")
)
print(result.text)
~~~

## Revisión contextual

1. Llama a `build_rewrite_plan` con el texto, idioma, perfil y términos protegidos.
2. El agente cliente reescribe los rangos editables. Conserva los demás caracteres
   del original y aplica los reemplazos de derecha a izquierda.
3. Llama a `validate_rewrite` con original y candidata y las mismas opciones.
   Si el resultado es `validation_failed`, conserva el original. Si hay advertencias,
   revisa las diferencias antes de usar la candidata.

El flujo funciona con llamadas ordinarias a herramientas MCP. Para una edición
determinista, usa `humanize_text` con `mode="local"`. Para autorizar un proveedor, consulta
la configuración de despliegue. Los cambios de hechos difíciles de observar requieren
revisión editorial incluso cuando las comprobaciones estructurales pasan. Los hallazgos
describen el texto y su estilo.

## Despliegue, pruebas y documentación

~~~bash
uv run humanizer-mcp --transport http --host 127.0.0.1 --port 8000
uv sync --locked --extra openai
uv run --locked --extra openai pytest
uv run --locked python benchmarks/evaluate.py --runs 20 --cold-runs 5
~~~

- Configuración de Claude Desktop, Claude Code, Codex y ChatGPT, Docker, OAuth y TLS. [Despliegue](docs/deployment.md)
- Contratos, errores y flujo con el agente cliente. [Herramientas](docs/tools.md)
- Reglas, método de legibilidad y perfiles. [Motor lingüístico](docs/rules.md)
- Separación entre biblioteca, transportes y proveedor. [Arquitectura](docs/architecture.md)
- Controles sobre datos, registros y salida a proveedores. [Privacidad](docs/privacy.md)
- Corpus, resultados medidos y alcance de la verificación. [Evaluación](docs/evaluation.md)
- Licencia del proyecto y procedencia de las referencias. [MIT](LICENSE) · [Avisos de terceros](THIRD_PARTY_NOTICES.md)
