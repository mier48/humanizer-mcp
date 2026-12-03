# Referencias y licencias

Consulta del 3 de diciembre de 2026. Se estudiaron interfaces, catálogos, pruebas
y licencias mediante sus repositorios públicos. Los patrones, ejemplos, corpus y
código de este proyecto son originales.

| Repositorio y revisión consultada | Licencia declarada | Decisión aplicada | Archivos reutilizados |
| --- | --- | --- | --- |
| [blader/humanizer](https://github.com/blader/humanizer/tree/a32f24407364c74c812b43c15926d638bee1e072) | MIT, archivo LICENSE | Orientar los hallazgos a la revisión contextual y al género del texto | Ninguno |
| [AuNooAI/humanize-mcp](https://github.com/AuNooAI/humanize-mcp/tree/fc1d4c39870874ef5e172e5d0bfa3aaba3839f89) | MIT, archivo LICENSE | Separar análisis determinista, plan para el cliente y generación | Ninguno |
| [bdevz/humanize-mcp](https://github.com/bdevz/humanize-mcp/tree/d5a967f0b266453523731fa4d8ccd556dabf1ef2) | MIT en package.json, sin archivo LICENSE en la revisión | Mantener correcciones auditables y locales | Ninguno |
| [nicojan/humanizer-mcp](https://github.com/nicojan/humanizer-mcp/tree/64573d002ccb23bbfe8747a2180b606f17deae23) | MIT, archivo LICENSE | Versionar reglas con evidencia localizada, severidad y ejemplos | Ninguno |
| [kitfoxs/humanize-mcp](https://github.com/kitfoxs/humanize-mcp/tree/fcb924ce331312495c7ebd6121a57ce452abdce6) | MIT, archivo LICENSE | Usar perfiles de género y comparar regresiones por grupo | Ninguno |
| [Text2Go/ai-humanizer-mcp-server](https://github.com/Text2Go/ai-humanizer-mcp-server/tree/08475f304f2541201463400acbdb1bb873e55c45) | MIT en LICENSE e ISC en package.json | Considerar la ergonomía de la herramienta y configuración de longitud | Ninguno |
| [GPTHuman-ai/mcp-server](https://github.com/GPTHuman-ai/mcp-server/tree/d547d0d5835519f99ab1b889134f7ea85b2b752b) | Apache-2.0, archivo LICENSE | Mostrar el coste de acoplar la herramienta a un servicio remoto | Ninguno |
| [rephrasyai/rephrasy-mcp](https://github.com/rephrasyai/rephrasy-mcp/tree/579032cd0d6f335f094fb318d5c61513bdc5466e) | MIT, archivo LICENSE | Separar configuración administrativa de los argumentos de herramienta | Ninguno |

Se consultó [Signs of AI writing de Wikipedia](https://en.wikipedia.org/wiki/Wikipedia:Signs_of_AI_writing)
como fuente descriptiva (CC BY-SA). No se reutiliza texto ni ejemplos de esa página.
Las fórmulas de legibilidad y sus referencias metodológicas figuran en docs/rules.md.

## Dependencias directas

| Distribución | Licencia declarada |
| --- | --- |
| FastMCP y fastmcp-slim | Apache-2.0 |
| mcp y mcp-types | MIT |
| Pydantic y pydantic-settings | MIT |
| markdown-it-py | MIT. Distribuye su aviso y el de markdown-it |
| regex | Apache-2.0 AND CNRI-Python |
| AnyIO | MIT |
| Starlette y Uvicorn | BSD-3-Clause |
| HTTPX, extra openai | BSD-3-Clause |

Las versiones y artefactos de dependencias transitivas y de desarrollo se
fijan en uv.lock. La rueda del proyecto incluye las reglas y perfiles propios.
Las dependencias se instalan como distribuciones independientes con sus
propios avisos y archivos de licencia. Hypothesis (MPL-2.0) se usa en pruebas.
