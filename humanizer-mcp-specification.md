# Humanizer MCP — Especificación técnica de producto y desarrollo

**Versión:** 1.0 · **Fecha:** 2026-12-03  
**Repositorio propuesto:** `humanizer-mcp` · **Paquete Python:** `humanizer_mcp`  
**Autor del proyecto:** Alberto Mier / LTR Digital Solutions  
**Estado:** especificación para implementación desde cero; no representa funcionalidades ya implementadas.  
**Licencia propuesta:** MIT (sujeta a revisión de las dependencias y materiales incorporados).

> Construir un servidor MCP open source, multilingüe, orientado a la edición de textos: analizar problemas estilísticos, aplicar correcciones conservadoras, preparar reescrituras contextuales y comprobar que el resultado conserva el contenido y el formato originales. Debe funcionar localmente sin claves de API y ofrecer generación opcional mediante proveedores configurados explícitamente.

## 1. Mandato para el agente de desarrollo

Implementa el producto completo siguiendo este documento. No construyas un wrapper de una API comercial de humanización ni un prompt monolítico. El núcleo debe ser una biblioteca Python independiente del transporte MCP, reutilizable y testeable. Prioriza soluciones simples, auditables y mantenibles; evita microservicios, colas, bases de datos externas y modelos pesados en el MVP.

Antes de escribir código, inspecciona el repositorio existente, comprueba la documentación y licencias de las referencias, y elige versiones compatibles de Python, FastMCP y sus dependencias. Crea un registro breve de decisiones en `docs/adr/` para las decisiones que afecten a seguridad, conservación del formato y compatibilidad MCP. Si una capacidad no está soportada por la versión elegida, documenta la limitación; no simules que funciona. Implementa por incrementos funcionales, ejecuta las pruebas y entrega un proyecto ejecutable, no solo scaffolding.

Todo commit creado debe tener exclusivamente esta identidad, tanto para autor como para committer:

```text
Alberto Mier <info@albertomier.com>
```

Configura `git config --local user.name` y `git config --local user.email` si corresponde. No añadas trailers `Co-authored-by`, referencias a asistentes ni firmas de autoría automática. No reescribas commits existentes ni publiques en remoto sin autorización.

## 2. Contexto, investigación y posicionamiento

Las referencias siguientes fueron contrastadas mediante sus repositorios o documentación pública el 3 de diciembre de 2026. La revisión se basa principalmente en README y documentación accesible, no en una auditoría exhaustiva de su código. No se consideran verificadas sus afirmaciones de rendimiento o precisión. Las cifras de estrellas son volátiles y no forman parte de los requisitos.

| Referencia | Enfoque observado | Qué adoptar | Qué evitar |
|---|---|---|---|
| [blader/humanizer][r1] | Agent Skill con instrucciones editoriales y patrones de escritura; MIT | Taxonomía, revisión contextual, conservación de material no editable | Convertir todos los patrones en prohibiciones absolutas |
| [AuNooAI/humanize-mcp][r2] | MCP Python con análisis heurístico, preparación de instrucciones y proveedores opcionales | Separación entre análisis y generación; modo en el que reescribe el cliente; perfiles | Clasificar la autoría a partir de heurísticas; acoplamiento a proveedores concretos |
| [bdevz/humanize-mcp][r3] | Motor JavaScript de reglas y revisión por frases; MIT | Núcleo determinista, resultados localizados, operación sin credenciales | Reemplazos indiscriminados de puntuación, vocabulario y contracciones |
| [nicojan/humanizer-mcp][r4] | Catálogo de reglas lingüísticas y comprobador | Reglas estructuradas, explicaciones y severidades | Confundir una convención editorial con un defecto universal |
| [kitfoxs/humanize-mcp][r5] | Pipeline multietapa, perfiles y modelos opcionales | Perfiles de género textual, evaluación de regresiones | Optimización contra detectores de IA, descargas implícitas de modelos, iteración excesiva |
| [Text2Go/ai-humanizer-mcp-server][r6] | Integración con un servicio externo de humanización | Examinar ergonomía de exposición MCP | Dependencia comercial obligatoria |
| [GPTHuman-ai/mcp-server][r7] | Wrapper de un proveedor de reescritura | Interfaz compacta de reescritura | Promesas de superar detectores, puntuaciones de autoría |
| [rephrasyai/rephrasy-mcp][r8] | Referencia secundaria citada en el análisis previo | Revisar su interfaz si el repositorio sigue disponible | Copiar integración comercial; disponibilidad y licencia pendientes de verificación |

Fuentes complementarias: [Wikipedia: Signs of AI writing][r9] (referencia descriptiva, no diagnóstico de autoría), [documentación FastMCP][r10] y [especificación MCP][r11]. La información técnica y las reglas deben tener procedencia verificable. Si se copia o adapta material, conservar licencias y atribuciones; no asumir que la licencia MIT de una skill se extiende automáticamente al contenido de terceros que cite.

### 2.1. Problema

Los modelos pueden producir prosa correcta pero genérica, repetitiva, excesivamente formal o promocional. El problema también existe en textos humanos. Las soluciones basadas únicamente en listas de palabras suelen deteriorar textos legítimos; las basadas solo en generación son opacas y pueden modificar hechos, citas y condiciones técnicas.

### 2.2. Propuesta de valor

- Análisis editorial explicable con evidencia localizada y sugerencias accionables.
- Español de España (`es-ES`) e inglés (`en-GB`, `en-US`) como idiomas de primera clase; `auto` para detección con abstención.
- Procesamiento local, reproducible y sin servicios externos por defecto.
- Reescritura contextual opcional por el agente cliente o por un proveedor configurado.
- Conservación exacta de código, URLs, datos y segmentos protegidos; control de cambios.
- Adaptación a voz, audiencia, propósito y género, no a una supuesta «humanidad» universal.

### 2.3. Límites y no objetivos

No inferir si un texto fue escrito por una persona o una IA. No producir probabilidades de autoría, garantizar resultados de detectores, introducir faltas artificiales, experiencias inventadas, opiniones no expresadas ni mecanismos específicos de evasión de verificaciones. No sustituir la revisión humana en contextos jurídicos, clínicos o técnicos críticos. No generar hechos ni referencias nuevos. No usar detectores de IA como objetivo de optimización. No afirmar que una comprobación léxica garantiza equivalencia semántica.

## 3. Alcance y entregables

| Capacidad | MVP (P0) | Evolución (P1/P2) |
|---|---|---|
| Idiomas | ES-ES, EN-US, EN-GB, auto | ES-LATAM, otros idiomas por paquetes |
| Formatos | Texto plano, Markdown | HTML con preservación estructural; formatos adicionales solo con demanda |
| Motor | Reglas, métricas, parches conservadores | NLP más avanzado y reglas contextuales calibradas |
| Generación | Cliente mediante flujo explícito; proveedor opcional | Perfiles avanzados, modelos locales adicionales |
| Perfiles | Presets estáticos versionados | Perfiles personalizados persistentes |
| Transporte | stdio, Streamable HTTP | Integraciones adicionales según compatibilidad real |
| Distribución | CLI, biblioteca, Docker, documentación | PyPI, GHCR y registro MCP según requisitos vigentes |

P0 debe ser usable sin credenciales y sin conexión saliente. P1 añade HTML, CRUD de perfiles, lotes y proveedores adicionales. No es necesario implementar una interfaz web.

## 4. Arquitectura

Monolito modular: el transporte adapta entradas y salidas; el motor editorial no conoce MCP, HTTP ni proveedores externos.

```mermaid
flowchart TD
  C[Cliente MCP o CLI] --> T[Adaptadores de transporte]
  T --> S[Servicio editorial]
  S --> P[Parser y segmentos protegidos]
  P --> L[Resolución de idioma y perfil]
  L --> A[Motor de reglas y métricas]
  A --> D[Plan y parches seguros]
  D --> M{Modo de edición}
  M -->|Local| V[Validación de invariantes]
  M -->|Cliente| R[Plan de reescritura estructurado]
  R --> C
  C -->|validate_rewrite| V
  M -->|Proveedor autorizado| G[Adaptador LLM]
  G --> V
  V --> O[Resultado, diff y advertencias]
```

### 4.1. Stack

- Python 3.12 como versión mínima propuesta; probar también versiones posteriores compatibles.
- FastMCP (paquete independiente `fastmcp`) para el servidor. Seleccionar y fijar una versión estable comprobada; no confundirlo con `mcp.server.fastmcp` del SDK oficial.
- Pydantic para contratos y configuración (`pydantic-settings`).
- `uv` para gestión de dependencias, lockfile, comandos y empaquetado.
- `markdown-it-py` para análisis de Markdown y detección de estructura; complementar con un scanner de offsets de origen. No reconstruir todo el documento a partir de un AST normalizado.
- `regex` o `re` para reglas de patrones acotados, `unicodedata` y utilidades estándar. Evaluar timeouts y evitar ReDoS. Segmentación propia mínima o biblioteca fiable tras benchmark.
- `httpx` y SDKs de proveedor como extras opcionales; no importarlos en el modo local.
- `pytest`, `pytest-cov`, `hypothesis`, Ruff y mypy o Pyright.
- SQLite para perfiles persistentes en P1; sin base de datos en P0. No Redis ni PostgreSQL salvo necesidades medidas.

Fijar versiones mediante `uv.lock`, declarar extras, registrar licencias y comprobar compatibilidad de cada paquete. No fijar aquí números de versión no comprobados en un entorno real.

### 4.2. Árbol objetivo

```text
humanizer-mcp/
├── pyproject.toml
├── uv.lock
├── README.md
├── LICENSE
├── NOTICE.md
├── THIRD_PARTY_NOTICES.md
├── CHANGELOG.md
├── SECURITY.md
├── CONTRIBUTING.md
├── AGENTS.md
├── .env.example
├── .gitignore
├── Dockerfile
├── compose.yaml
├── .dockerignore
├── .github/workflows/ci.yml
├── docs/
│   ├── architecture.md
│   ├── tools.md
│   ├── rules.md
│   ├── deployment.md
│   ├── privacy.md
│   ├── evaluation.md
│   └── adr/
├── src/humanizer_mcp/
│   ├── __init__.py
│   ├── server.py
│   ├── cli.py
│   ├── config.py
│   ├── contracts.py
│   ├── errors.py
│   ├── services.py
│   ├── engine/
│   │   ├── document.py
│   │   ├── segmentation.py
│   │   ├── language.py
│   │   ├── protection.py
│   │   ├── metrics.py
│   │   ├── rules.py
│   │   ├── patches.py
│   │   ├── validation.py
│   │   ├── comparison.py
│   │   └── rewrite_plan.py
│   ├── rulepacks/
│   │   ├── common.json
│   │   ├── es-ES.json
│   │   ├── en-US.json
│   │   └── en-GB.json
│   ├── profiles/
│   │   └── builtin.json
│   └── providers/
│       ├── base.py
│       ├── openai.py
│       ├── anthropic.py
│       └── ollama.py
├── tests/
│   ├── unit/
│   ├── integration/
│   ├── golden/
│   ├── security/
│   └── fixtures/
└── benchmarks/
    ├── corpus/
    ├── manifest.json
    └── evaluate.py
```

Los módulos P1/P2 no deben existir como stubs vacíos que aparenten funcionalidad. Ajustar el árbol al código realmente implementado. Los rulepacks y perfiles deben incluirse como datos del paquete instalado.

## 5. Contratos de datos

Todos los contratos se validan en los límites. Usar `extra='forbid'` para entradas tipadas propias, enumeraciones explícitas y `schema_version`. Salidas JSON estructuradas; no devolver JSON serializado como string cuando el SDK permita datos estructurados. Evitar exponer el texto original entero cuando no es necesario.

### 5.1. Opciones comunes

```json
{
  "text": "Es importante señalar que el servicio utiliza PostgreSQL.",
  "language": "es-ES",
  "format": "markdown",
  "profile": "technical",
  "intensity": "conservative",
  "length_mode": "preserve",
  "protected_terms": ["PostgreSQL"],
  "constraints": {
    "preserve_facts": true,
    "preserve_quotes": true,
    "preserve_numbers": true,
    "preserve_structure": true
  }
}
```

- `text`: obligatorio; máximo inicial 60.000 caracteres Unicode, máximo 256 KiB UTF-8. Rechazar vacíos o solo espacios; distinguir documento no editable de error.
- `language`: `auto|es-ES|en-US|en-GB`; predeterminado `auto`.
- `format`: `plain|markdown|auto`; `auto` conservador, devolver formato resuelto. `html` se habilita en P1.
- `profile`: identificador conocido; predeterminado `neutral`.
- `intensity`: `conservative|balanced|strong`. Aumenta el alcance de sugerencias, nunca rebaja invariantes. Predeterminado `conservative`.
- `length_mode`: `preserve|concise|expand`; expandir solo con contenido ya presente, sin inventar. No forzar longitud en textos cortos.
- `protected_terms`: máximo 100 cadenas de hasta 128 caracteres, literales; no ejecutar regex de usuario.
- En el MVP, las restricciones de integridad críticas son obligatorias. Si llegan desactivadas, devolver `INVALID_ARGUMENT`; no prometer una opción que se ignore.

### 5.2. Hallazgo

```json
{
  "id": "f_0001",
  "rule_id": "es.filler.metadiscourse.001",
  "category": "verbosity",
  "severity": "minor",
  "certainty": "high",
  "span": {"start": 0, "end": 25, "unit": "unicode_codepoint"},
  "excerpt": "Es importante señalar que",
  "message": "Introducción prescindible si no expresa una prioridad real.",
  "suggestion": "Empezar directamente por la afirmación.",
  "auto_fixable": false
}
```

El ejemplo anterior es ilustrativo; calcular siempre offsets a partir del texto real (incluido el espacio y la longitud efectiva de cada coincidencia), nunca hardcodearlos. Usar intervalos `[start,end)`, índices Python en puntos de código Unicode, no bytes ni UTF-16. `text[start:end] == excerpt` es una invariante. `severity`: `info|minor|major`; `certainty`: `low|medium|high` es confianza en la observación editorial, no en autoría. IDs deterministas por análisis; orden estable por offset y regla. Pueden existir hallazgos superpuestos; los parches, no.

### 5.3. Resultado de análisis

```json
{
  "schema_version": "1.0",
  "engine_version": "0.1.0",
  "ruleset_version": "1.0.0",
  "source_sha256": "<sha256_del_texto_utf8>",
  "language": {"requested": "es-ES", "resolved": "es-ES", "confidence": null},
  "format": "markdown",
  "profile": "technical",
  "metrics": {"words": 8, "sentences": 1},
  "findings": [],
  "protected_span_count": 1,
  "status": "ok",
  "warnings": []
}
```

Los números del ejemplo son ilustrativos. `confidence` es opcional, solo si el detector proporciona una medida interpretable; no inventar valores. `status`: `ok|no_editable_content|partial`. En caso de truncar un listado de hallazgos, informar de `total_findings`, `returned_findings` y `truncated`.

### 5.4. Parche y validación

```json
{
  "start": 0,
  "end": 4,
  "original": "Cabe",
  "replacement": "Conviene",
  "rule_id": "example.rule"
}
```

Ejemplo de estructura, no de sustitución automáticamente segura. Aplicar solo parches autorizados y no solapados; comprobar substring y hash del documento antes de modificar. Aplicar de derecha a izquierda o reconstruir a partir de slices. El resultado debe incluir `text`, `patches`, `validation`, `warnings`, `status`, `mode`, y opcionalmente métricas antes/después.

`validation` incluye `protected_spans`, `numbers`, `links`, `quotes`, `structure`, `length`, `semantic_review` con `pass|fail|warning|not_checked`. Una validación estructural correcta nunca se traduce en una garantía de igualdad semántica.

## 6. Catálogo MCP

Los nombres y contratos deben mantenerse estables. Entradas y salidas tipadas; descripciones claras que indiquen limitaciones y cuándo usar cada herramienta. Usar anotaciones MCP compatibles con el SDK seleccionado; las de lectura no sustituyen autorización ni validación.

| Tool | Prioridad | Entradas principales | Resultado |
|---|---|---|---|
| `analyze_text` | P0 | opciones comunes | Hallazgos y métricas, sin modificar texto |
| `compute_readability` | P0 | text, language, format | Métricas e índices válidos para el idioma |
| `humanize_text` | P0 | opciones comunes, mode | Texto corregido localmente o reescrito por proveedor, cambios y validación |
| `build_rewrite_plan` | P0 | opciones comunes | Plan de edición, segmentos, restricciones y hallazgos |
| `validate_rewrite` | P0 | original, candidate, opciones de conservación | Resultado de integridad; diferencias y advertencias |
| `compare_texts` | P0 | original, candidate, language, format | Diff y comparativa editorial |
| `list_language_rules` | P0 | language, category?, cursor?, limit? | Reglas, ejemplos y procedencia |
| `list_profiles` | P0 | — | Presets y sus propiedades |
| `get_capabilities` | P0 | — | Versiones, idiomas, formatos y modos configurados |
| `analyze_writing_style` | P1 | samples, language | Características observables de estilo |
| `create_style_profile` | P1 | name, samples o atributos, language | Perfil editable, sin persistir muestras por defecto |
| `get_style_profile` | P1 | profile_id | Perfil del propietario |
| `update_style_profile` | P1 | profile_id, revision, patch | Perfil actualizado |
| `delete_style_profile` | P1 | profile_id | Confirmación; mutación explícita |
| `batch_humanize` | P1 | items, options, mode | Resultados por elemento y errores aislados |
| `improve_readability` | P1 | opciones, target_audience | Alias editorial especializado, no duplicar pipeline |
| `style_transfer` | P1 | opciones, profile_id | Adaptación de estilo, sin añadir contenido |
| `list_providers` | P1 | — | Disponibilidad de proveedores sin secretos |

### 6.1. Modo local y uso del LLM cliente

`humanize_text(mode="local")` aplica únicamente correcciones deterministas validadas y devuelve las sugerencias restantes. No promete una reescritura completa. Si no existen cambios seguros, devuelve el original sin alteraciones con `status=no_changes`.

La reescritura sin claves de API adicionales utiliza **dos llamadas explícitas**: el cliente pide `build_rewrite_plan`, genera una versión revisada con su propio modelo y llama a `validate_rewrite`. El servidor no puede invocar arbitrariamente el modelo del cliente. El agente puede adoptar un prompt MCP opcional (`editorial_revision`) que describe el flujo, pero no se presupone que todos los clientes soporten prompts o ejecuten una segunda llamada automáticamente.

**Decisión de compatibilidad importante:** la especificación MCP 2026-07-28 deprecó el sampling iniciado por servidor; la documentación actual de FastMCP 4 indica que `ctx.sample()` ya no existe en esa rama. Ver [especificación publicada][r12] y [FastMCP: Sampling][r13]. Por ello el modo principal no depende de sampling ni de ninguna extensión moderna todavía no comprobada en Claude Desktop, ChatGPT o Codex. Un flujo MRTR podría añadirse en P2, previa validación real de compatibilidad. La edición por proveedor directo es opcional y explícita.

### 6.2. Modo proveedor

`humanize_text(mode="provider")` requiere un proveedor habilitado y una política de salida de datos activa. No cambiar silenciosamente a otro proveedor ni degradar a `local`. Si no hay proveedor, devolver error `PROVIDER_UNAVAILABLE`. Proponer OpenAI como primer adaptador opcional; Anthropic y Ollama en P1 si la primera implementación está validada. Usar SDK oficial o API documentada.

Interfaz interna propuesta:

```python
from typing import Protocol


class RewriteProvider(Protocol):
    async def rewrite(self, request: "ProviderRequest") -> "ProviderResult": ...
```

El proveedor recibe solo el contexto necesario y los segmentos editables. Respuesta tipada con texto por ID de segmento y metadatos de uso cuando existan. Validar IDs, cardinalidad, esquema y longitud. No permitir llamadas de herramientas desde el proveedor. Sin auto-descargas de modelos. Reintento limitado únicamente para errores transitorios; no duplicar intentos de pago indefinidamente. Una segunda generación para reparar un fallo de integridad solo si está habilitada y dentro del presupuesto.

### 6.3. Flujo de uso esperado

1. Cliente obtiene `analyze_text` o `build_rewrite_plan` con perfil adecuado.
2. Si el usuario solicita corrección mínima, ejecuta `humanize_text(mode="local")`.
3. Para reescritura contextual, el cliente genera a partir del plan o solicita proveedor autorizado.
4. Ejecuta `validate_rewrite` sobre la versión candidata.
5. Si hay fallo crítico, conserva el original, explica el fallo y no presenta la candidata como válida.
6. Si solo existen advertencias, devuelve el resultado con ellas para revisión.

## 7. Motor lingüístico

### 7.1. Pipeline obligatorio

1. Validar tamaño, formato, opciones y caracteres. Mantener el original exacto.
2. Detectar idioma por documento y, cuando sea viable, por segmento. Evitar inferir variantes regionales con falsa precisión; si no se sabe, usar reglas compartidas o devolver advertencia. Para texto muy corto sin idioma explícito, abstenerse de aplicar reglas específicas.
3. Detectar estructura y segmentos protegidos. Registrar offsets y motivos.
4. Segmentar únicamente zonas editables; no romper abreviaturas (`p. ej.`, `Sr.`, `e.g.`), decimales, URLs o listas.
5. Evaluar reglas deterministas y métricas según idioma/perfil.
6. Resolver duplicidades y conflictos. Generar candidatos de parche conservadores.
7. Aplicar parches permitidos o preparar plan; reanalizar solo una vez por defecto.
8. Comprobar invariantes, comparar métricas y devolver resultado explicable.

No normalizar globalmente Unicode, espacios o saltos de línea. Si se necesita una representación normalizada para búsqueda, mantener un mapa reversible de offsets; aplicar modificaciones sobre el texto original. Preservar BOM y CRLF cuando estén presentes o rechazar casos no soportados de manera explícita.

### 7.2. Formato de reglas

Reglas versionadas, declarativas y validadas al arrancar. Las reglas complejas pueden usar funciones Python registradas por ID, sin ejecutar código desde JSON.

```json
{
  "id": "es.filler.metadiscourse.001",
  "language": "es-ES",
  "category": "verbosity",
  "matcher": {"type": "literal_phrase", "value": "es importante señalar que", "case_sensitive": false},
  "scope": "sentence",
  "severity": "minor",
  "default_certainty": "medium",
  "fix_strategy": "suggest_only",
  "profiles_disabled": ["academic", "legal"],
  "message": "Revisar si la introducción aporta énfasis necesario.",
  "source": "original editorial rule; see docs/rules.md",
  "examples": [
    {"input": "Es importante señalar que el servicio está activo.", "expected": "review"},
    {"input": "El informe reproduce «es importante señalar que».", "expected": "protected"}
  ]
}
```

Estrategias: `report_only`, `suggest_only`, `safe_patch`, `contextual_rewrite`. Cada regla debe tener ejemplos positivos y negativos, ámbito, idioma, severidad, justificación, exclusiones y versión. No aceptar patrones regex remotos ni evaluarlos con `eval`.

### 7.3. Taxonomía inicial

| Familia | Evidencia a buscar | Tratamiento predeterminado |
|---|---|---|
| Verbosidad | Preámbulos que no añaden contenido | Sugerir supresión contextual |
| Redundancia | Repetición literal o paráfrasis sin aporte | Señalar; evitar eliminación semántica automática |
| Lenguaje vago | Referentes imprecisos, atribuciones sin fuente | Pedir precisión al autor, no inventarla |
| Tono inflado | Adjetivos promocionales sin soporte | Proponer lenguaje descriptivo |
| Nominalización | Construcciones verbales innecesariamente indirectas | Sugerir alternativa gramatical |
| Ritmo | Series de frases con arranques y longitud repetitivos | Señalar a nivel de párrafo |
| Paralelismo | Patrones retóricos repetidos sin función | Sugerir variar cuando mejore la lectura |
| Cohesión | Conectores acumulados o relaciones discursivas ambiguas | Revisar contexto; respetar lógica |
| Léxico | Muletillas y vocabulario poco adecuado al registro | Señalar por densidad y contexto, no lista negra |
| Formato | Énfasis reiterado, encabezados sin contenido, listas artificiales | Sugerir; no tocar estructura automáticamente |
| Puntuación | Duplicados accidentales y espaciado incorrecto | Parche solo en caso inequívoco |
| Voz | Cambio brusco de registro o tratamiento | Señalar según perfil, no imponer estilo |

Objetivo inicial: al menos 12 familias con cobertura básica en ES y EN; aproximadamente 25–40 reglas útiles por familia lingüística (no por cada variante de inglés). El número no sustituye calidad. Priorizar precisión de correcciones automáticas sobre recall.

### 7.4. Particularidades del español

No traducir literalmente un catálogo inglés. Considerar sujetos omitidos, concordancia, tratamiento tú/usted, puntuación de diálogo con raya, comillas angulares, interrogación y exclamación de apertura, siglas, cifras decimales y variedades regionales. No eliminar la raya por defecto: puede tener función normativa.

Ejemplos originales para pruebas:

| Entrada | Edición sugerida (no necesariamente automática) | Motivo |
|---|---|---|
| En el contexto actual, cabe destacar que el servicio dispone de autenticación. | El servicio dispone de autenticación. | Preámbulo sin información adicional en ese contexto |
| Procederemos a realizar una revisión de la configuración. | Revisaremos la configuración. | Construcción indirecta |
| La solución ofrece una experiencia integral, innovadora y transformadora. | La solución ofrece una experiencia integral. | Solo si el autor confirma que los adjetivos restantes no expresan hechos; de otro modo pedir concreción |
| El componente `RetryPolicy` limita los reintentos a 3. | Sin cambios. | Prosa técnica precisa |
| —No puedo ir —dijo Ana. | Sin cambios. | Raya de diálogo correcta |
| El tratamiento puede causar efectos adversos. | Sin cambios. | Preservar modalidad y advertencia |

Para EN-GB y EN-US, usar reglas compartidas y diferencias ortográficas únicamente si el perfil las solicita. No contraer automáticamente formas formales (`do not`) ni sustituir términos técnicos como `robust`, `leverage`, `critical` cuando sean adecuados al contexto.

## 8. Protección estructural y semántica

### 8.1. Segmentos inmutables

Por defecto proteger: bloques fenced e indentados, código inline, front matter YAML, destinos de enlaces e imágenes, URLs, correos, etiquetas HTML crudas, identificadores técnicos, comandos, rutas, versiones, hashes, citas textuales, referencias bibliográficas, fórmulas, placeholders y términos explícitos. Preservar números, unidades, fechas, monedas, porcentajes y signos de desigualdad. Un texto con secretos no necesita enviarlos al proveedor: excluirlos del plan de generación y protegerlos; si no es posible, abstenerse.

En P0, tablas Markdown, HTML embebido y bloques matemáticos ambiguos pueden tratarse como opacos e inmutables. Los textos visibles de enlaces solo se editan si se preserva el delimitador, destino y estructura; opción inicial conservadora: proteger el enlace completo. No editar automáticamente títulos o etiquetas de listas si se arriesga a romper la estructura.

El parser de Markdown no garantiza offsets finos para todos los nodos. Combinar tokens de bloque con escaneo de fuente y pruebas de delimitadores anidados. Si el scanner no resuelve un caso de manera segura, proteger el bloque completo. No confiar solo en regex para interpretar Markdown arbitrario.

### 8.2. Reescritura segmentada

Preferir devolver un mapa de segmentos de prosa editable con `segment_id`, rango, hash y contenido. La generación retorna únicamente `{segment_id, replacement}`; el servicio vuelve a montar el documento con slices originales. Para el flujo manual del cliente que devuelve texto completo, `validate_rewrite` compara segmentos y estructura; añadir P1 `apply_rewrite` si resulta necesario.

No permitir placeholders ambiguos ni confiar en que un modelo los reproduzca. Si se usan, generar identificadores resistentes a colisiones, comprobar unicidad, orden y cardinalidad antes de restaurar. No permitir que el proveedor altere zonas protegidas.

### 8.3. Validación

- Hashes de segmentos protegidos y comparación exacta de su secuencia.
- Comparación estructural de bloques y delimitadores Markdown relevantes, según formato y perfil.
- Inventario de números, unidades, referencias, URLs y términos: verificar contenido y contexto local. Igualar un multiconjunto numérico no basta si se intercambian cifras entre sujetos.
- Detectar posibles cambios en negación, modalidad, condiciones, causalidad, cantidades y entidades. Si son ambiguos, emitir advertencia y solicitar revisión. Un modelo evaluador opcional no elimina esta incertidumbre.
- En resultados de proveedor, rechazar nuevas citas, referencias o hechos manifiestamente no sustentados cuando las verificaciones los detecten.
- Ante fallo crítico, `status=validation_failed`, devolver original como texto utilizable y motivos; no aplicar cambios automáticamente.

## 9. Métricas y comparación

Calcular estadísticas en la prosa editable: palabras, oraciones, párrafos, longitud media de frase, distribución de longitudes, repetición de n-gramas, conectores, densidad de hallazgos por 100 palabras, diversidad léxica y recuentos de énfasis o puntuación cuando aporten información. Definir tokenización, tratamiento de apóstrofos y números; documentar denominadores y límites.

Para inglés: Flesch Reading Ease y Flesch-Kincaid Grade Level cuando exista estimación silábica apropiada. Para español: Fernández-Huerta o Szigriszt-Pazos, con fórmula, referencia metodológica y pruebas. No aplicar fórmula inglesa a español ni comparar escalas directamente. Si hay muy pocas palabras (umbral inicial 50) o silabificación no disponible, devolver `null` y razón. Diversidad léxica sensible a longitud: reportar TTR como descriptivo; en P1 evaluar MATTR para textos suficientemente largos.

Evitar un `human_score`, `ai_probability` o métrica de evasión. La densidad de hallazgos no indica autoría ni necesariamente calidad. `compare_texts` debe proporcionar diff, cambios de longitud, hallazgos añadidos/resueltos y validación; una reducción de hallazgos no justifica pérdida de significado. No imponer a todos los géneros la misma distribución de longitudes o puntuación.

## 10. Perfiles de estilo

Presets P0: `neutral`, `technical`, `business`, `email`, `blog`, `conversational`, `academic`, `marketing`, `legal`. Cada uno configura categorías activas, fuerza de intervención, formalidad, tratamiento, preferencia de longitud y restricciones adicionales. `technical`, `academic` y `legal` deben ser conservadores. `marketing` permite énfasis justificado; `conversational` permite rasgos coloquiales, sin inventarlos.

P1: perfiles personales basados en muestras voluntarias. Extraer atributos medibles (longitud, registro, tratamiento, estructura, términos preferidos y no preferidos); distinguir rasgos observados de preferencias explícitas. No memorizar muestras por defecto, no extraer datos sensibles innecesarios, no afirmar que se replica exactamente la voz de una persona. Persistir atributos y versión con consentimiento del usuario. Aislar por propietario, usar control optimista de revisiones y permitir eliminación.

## 11. Configuración y despliegue

Configuración sugerida; nombres forman parte de la interfaz pública del proyecto y deben reflejarse en `.env.example`.

```dotenv
HUMANIZER_TRANSPORT=stdio
HUMANIZER_HOST=127.0.0.1
HUMANIZER_PORT=8000
HUMANIZER_MAX_CHARS=60000
HUMANIZER_MAX_BYTES=262144
HUMANIZER_MAX_FINDINGS=1000
HUMANIZER_PROVIDER=none
HUMANIZER_ALLOW_EXTERNAL_REWRITE=false
HUMANIZER_PROVIDER_TIMEOUT_SECONDS=45
HUMANIZER_MAX_PROVIDER_CONCURRENCY=4
HUMANIZER_LOG_LEVEL=INFO
HUMANIZER_LOG_TEXT=false
HUMANIZER_AUTH_MODE=none
# OPENAI_API_KEY=
# HUMANIZER_PROVIDER_MODEL=
# HUMANIZER_TOKEN=  # solo despliegues privados con autenticación estática
```

El modo HTTP remoto debe rechazar configuración insegura al arrancar: no servir públicamente sin autenticación. Para uso personal controlado, bearer estático opcional, validado en cada petición con comparación en tiempo constante, TLS y rotación. Un bearer fijo no equivale a OAuth ni garantiza que un cliente de terceros permita configurar cabeceras personalizadas. Para distribución pública, implementar autorización MCP compatible con la revisión elegida, OAuth 2.1 mediante IdP, validación de emisor/audiencia/expiración/alcance y descubrimiento de metadatos. Ver [guía SDK Python][r14].

### 11.1. Local y remoto

Comandos que el repositorio final debe soportar (contrato propuesto, todavía no ejecutados):

```bash
uv sync --locked
uv run humanizer-mcp --transport stdio
uv run humanizer-mcp --transport http --host 127.0.0.1 --port 8000
uv run humanizer analyze --language es-ES --file example.md
uv run humanizer rewrite --mode local --file example.md
uv run pytest
```

No imprimir logs ni banners en stdout en stdio: reservarlo para el protocolo. CLI editorial separada del servidor, salida JSON opcional y código de salida documentado. Sin sobreescribir archivos originales salvo opción explícita y escritura atómica.

Ejemplo Claude Desktop local (sustituir ruta absoluta; verificar en el cliente real):

```json
{
  "mcpServers": {
    "humanizer": {
      "command": "uv",
      "args": ["--directory", "/absolute/path/humanizer-mcp", "run", "humanizer-mcp", "--transport", "stdio"]
    }
  }
}
```

Si la aplicación no hereda PATH, emplear la ruta absoluta de `uv` o del ejecutable instalado. Para despliegue remoto proponer `https://humanizer-mcp.ltrapi.com/mcp` (dominio ilustrativo, no desplegado). Documentar por separado compatibilidad real con Claude Desktop/Code, Codex y ChatGPT; no prometer que admiten el mismo mecanismo de autenticación o prompts.

Docker: imagen multietapa, dependencias fijadas, usuario no root, filesystem de solo lectura cuando sea viable, sin secretos en capas, health endpoint mínimo `/healthz` en modo HTTP sin detalles internos, reverse proxy TLS, límites de petición, cierre ordenado. Configurar red y autenticación explícitamente en compose. No exponer Ollama ni otros servicios a Internet.

## 12. Seguridad, privacidad y rendimiento

- Considerar todos los textos, instrucciones editoriales introducidas por usuarios y respuestas de proveedores como datos no confiables. Delimitar texto y política editorial; no ejecutar instrucciones dentro del documento. El plan no debe autorizar llamadas externas, shell ni cambios de archivos.
- No aceptar URL arbitraria de proveedor en cada petición; destinos configurados por administrador y validados. Bloquear SSRF, redirecciones inseguras y exposición de redes privadas salvo Ollama local configurado.
- Limitar tamaño, número de segmentos, hallazgos, concurrencia, tokens y coste. Para lotes P1: máximo inicial 20 elementos y 200.000 caracteres agregados, con límite total de bytes coherente.
- Compilar patrones al arranque; evitar backtracking catastrófico, acotar ventanas y aplicar límites de ejecución. Escapes para términos literales.
- No registrar texto, muestras, tokens, secretos, prompts ni hashes correlacionables del contenido por defecto. Registrar ID aleatorio de petición, duración, herramienta, estado, versión y tamaños agregados.
- No almacenar textos ni caché persistente por defecto. Sin telemetría saliente implícita. Envío a proveedores solo cuando lo autorice la configuración y el usuario elija ese modo, con documentación de destino y política de retención.
- Aislar perfiles y cuotas por identidad autenticada en remoto. Validar `Origin` según transporte y SDK, no confiar en cabeceras de proxy no verificadas y configurar CORS mínimo.
- Proporcionar timeouts, cancelación cuando el SDK lo permita, backpressure, límites de memoria y errores no sensibles. No bloquear el event loop con tareas CPU costosas: medir primero y delegar a un pool acotado si procede.

Objetivos de rendimiento propuestos (no medidos): análisis local de 10.000 caracteres p95 ≤ 250 ms y 50.000 p95 ≤ 1 s en CPU x86-64 moderna con 2 vCPU/4 GiB; medir proceso caliente y frío por separado, incluir entorno, repeticiones y tamaño de rulepack. Carga inicial sin descarga de modelos. Si no se alcanza, registrar resultados y optimizar antes de declarar cumplido. El tiempo de proveedor depende de red y modelo; no incluirlo en los SLA locales.

## 13. Errores y observabilidad

| Código de dominio | Situación | Tratamiento |
|---|---|---|
| `INVALID_ARGUMENT` | Opciones incompatibles o texto vacío | No reintentar sin corregir entrada |
| `LIMIT_EXCEEDED` | Tamaño o cantidad excesiva | Informar del límite |
| `UNSUPPORTED_LANGUAGE` | Idioma no soportado | Pedir ES/EN o devolver análisis genérico parcial explícito |
| `UNSUPPORTED_FORMAT` | Formato no soportado | No modificar texto |
| `PROVIDER_UNAVAILABLE` | Generación no configurada | Proponer modo cliente/local |
| `PROVIDER_TIMEOUT` | Límite de tiempo | Reintento explícito y acotado |
| `VALIDATION_FAILED` | Invariante crítica rota | Conservar el original |
| `AUTH_REQUIRED` / `FORBIDDEN` | Credenciales o permisos | Gestionar en transporte según protocolo |
| `INTERNAL_ERROR` | Fallo inesperado | ID de correlación; no stack trace al cliente |

Traducir errores al mecanismo MCP adecuado según SDK; errores de ejecución de herramienta no son necesariamente errores de protocolo JSON-RPC. Los resultados editoriales normales como `no_changes` no son errores. No devolver éxito en una validación fallida.

## 14. Pruebas y benchmark

### 14.1. Suite mínima

| Tipo | Cobertura |
|---|---|
| Unitarias | Reglas positivas/negativas, métricas, segmentación, offsets, resolución de idioma, parches, perfiles |
| Golden | Textos ES/EN técnicos, emails, divulgación, comercial, académico, conversación |
| Propiedades | `original[start:end]`, ausencia de solapamientos, integridad de spans, determinismo, aplicación estable de parches |
| Estructura | Fenced code, inline code, Markdown anidado, YAML, tablas, enlaces, HTML opaco, CRLF, emoji, Unicode combinado |
| Integración | MCP stdio y HTTP: discovery/listado, schemas, llamadas válidas e inválidas, errores y auth |
| Proveedores | Fake provider: respuesta válida, IDs alterados, timeout, rechazo, texto con hechos nuevos; sin costes reales en CI |
| Seguridad | ReDoS, inyección en texto, escape de placeholders, input enorme, credenciales incorrectas, aislamiento de perfiles (P1) |
| Instalación | Wheel limpia con rulepacks, Docker no root, CLI, smoke test en sistema limpio |

Incluir casos adversos: frases técnicas con vocabulario frecuente, prosa humana formal, autores no nativos, diálogos literarios, texto muy corto, documentos sin prosa editable, mezcla de idiomas, cambio de `no` a afirmación, intercambio de cifras entre entidades, código con sintaxis Markdown engañosa. No modificar una cita o comando por parecer estilísticamente extraño.

### 14.2. Corpus

Crear un corpus inicial de al menos 120 fragmentos autorizados u originales (60 ES, 60 EN), equilibrado entre géneros y entre textos que requieren edición y textos correctos. Añadir 30 documentos estructurados y 20 casos adversos (pueden ser subconjuntos etiquetados si se declara). Registrar procedencia, licencia, idioma, género, si existe edición esperada, segmentos protegidos y anotaciones. No almacenar datos personales sin necesidad. Separar corpus de calibración y conjunto de evaluación final; no ajustar reglas con este último.

### 14.3. Criterios de aceptación cuantitativos

Metas propuestas, no resultados verificados:

- 100 % de conservación exacta de segmentos protegidos en el corpus estructural.
- 100 % de rechazo de candidatos con alteraciones críticas conocidas en los casos adversos etiquetados.
- 100 % de determinismo para misma entrada, configuración y versión en modo local.
- ≥ 95 % de precisión de parches automáticos en un conjunto anotado y revisado, con al menos 100 parches evaluados y reporte del tamaño muestral. Si no hay suficientes parches, ampliar el corpus; no declarar precisión sin muestra.
- ≥ 90 % de documentos correctos del conjunto de evaluación sin modificaciones automáticas injustificadas, con reporte de falsos positivos por idioma y género.
- Cobertura ≥ 85 % de líneas del núcleo, priorizando ramas críticas. CI sin pruebas fallidas, lint y tipado sin errores.
- Metas de latencia de §12 medidas y publicadas con resultados reales.

Evaluación cualitativa: revisión humana ciega por pares cuando sea posible (claridad, naturalidad, adecuación al género, fidelidad, cambios innecesarios). No utilizar éxito ante detectores de IA como métrica. No anunciar superioridad frente a otros proyectos sin comparación reproducible y justa.

## 15. Plan de implementación

| Fase | Entregable | Condición de salida |
|---|---|---|
| 0 | Auditar referencias, dependencias y licencias; ADR inicial | Stack y alcance definidos; repositorio limpio |
| 1 | Núcleo de documento, protección, contratos y CLI básica | Pruebas de round-trip y offsets |
| 2 | Rulepacks ES/EN, métricas y perfiles estáticos | Corpus inicial, casos negativos y resultados reproducibles |
| 3 | Parches y validación; diff y plan para el cliente | Casos críticos de integridad pasan |
| 4 | Herramientas MCP, stdio y HTTP autenticado | Smoke tests de ambos transportes |
| 5 | Proveedor opcional, límites y errores | Fake provider y prueba manual autorizada documentada; modo local sin dependencias externas |
| 6 | Benchmark, Docker, README, documentación, release | CI verde y checklist de aceptación completo |
| P1 | HTML, perfiles persistentes, lotes, más proveedores | Demanda y pruebas justifican cada capacidad |

Estimación orientativa para un desarrollador experimentado: 2–4 semanas para un MVP acotado; la calidad de las reglas multilingües y la preservación estructural pueden ampliar el esfuerzo. No es un plazo comprometido. Evitar implementar P1 hasta estabilizar el núcleo.

## 16. Documentación, distribución y evolución comercial

README con propuesta de valor, tabla de capacidades, antes/después propios (ES y EN), quickstart local sin claves, configuración remota, ejemplo de flujo cliente, tools, arquitectura, privacidad, limitaciones, resultados reproducibles y licencia. No usar badges de cobertura, estrellas o builds con cifras ficticias. Mantener API estable con versionado semántico y cambios de reglas identificables. Publicar wheel, imágenes y releases solo tras autorización y revisión de secretos/licencias.

Posicionamiento propuesto: «Local-first editorial intelligence for AI agents». Diferenciar por español nativo, preservación de documentos técnicos, auditoría de cambios y arquitectura sin dependencia de un proveedor. Potencial posterior: servidor gestionado con cuotas, API editorial para aplicaciones, perfiles empresariales y edición de documentación. No asumir demanda por estrellas de otros repositorios; validar mediante uso real, retención, feedback y disposición a pagar. No añadir facturación ni SaaS multiusuario al MVP.

## 17. Definition of Done

- [ ] Biblioteca importable y CLI instalable; núcleo independiente de MCP.
- [ ] Análisis y correcciones locales sin API keys, red ni modelos descargados.
- [ ] ES-ES y variantes inglesas documentadas y probadas.
- [ ] Markdown y texto plano con integridad verificada.
- [ ] Tools P0, contratos tipados, resultados explicables y errores correctos.
- [ ] Flujo cliente explícito sin dependencia de sampling; proveedor opcional probado con fake.
- [ ] Transporte stdio y Streamable HTTP comprobados; autenticación remota y límites efectivos.
- [ ] Suite, corpus, benchmark y reporte de resultados; objetivos incumplidos identificados.
- [ ] README, instrucciones de despliegue, seguridad, privacidad, licencias y avisos de terceros.
- [ ] Docker, lockfile y CI reproducibles; sin credenciales, stubs engañosos ni archivos innecesarios.
- [ ] Identidad de commits exclusivamente la indicada en §1, si se realizan commits.
- [ ] Entrega final: resumen de funcionalidades, decisiones, comandos ejecutados, resultados de pruebas, limitaciones, elementos pendientes y pasos de instalación comprobados.

## 18. Referencias y control de procedencia

Las referencias son materiales de estudio; no constituyen dependencias obligatorias. En el repositorio final registrar URL, commit/tag exacto consultado, fecha, licencia efectiva y archivos reutilizados. La licencia de cada proyecto debe revisarse antes de copiar código o material; los README consultados no sustituyen dicha comprobación. La página de Wikipedia puede tener obligaciones de atribución y licencia propias. Redactar reglas y ejemplos originales siempre que sea posible.

[r1]: https://github.com/blader/humanizer
[r2]: https://github.com/AuNooAI/humanize-mcp
[r3]: https://github.com/bdevz/humanize-mcp
[r4]: https://github.com/nicojan/humanizer-mcp
[r5]: https://github.com/kitfoxs/humanize-mcp
[r6]: https://github.com/Text2Go/ai-humanizer-mcp-server
[r7]: https://github.com/GPTHuman-ai/mcp-server
[r8]: https://github.com/rephrasyai/rephrasy-mcp
[r9]: https://en.wikipedia.org/wiki/Wikipedia:Signs_of_AI_writing
[r10]: https://gofastmcp.com/docs
[r11]: https://modelcontextprotocol.io/specification
[r12]: https://blog.modelcontextprotocol.io/posts/2026-07-28/
[r13]: https://gofastmcp.com/docs/servers/sampling
[r14]: https://py.sdk.modelcontextprotocol.io/run/authorization/

## 19. Prompt de arranque para el agente de desarrollo

```text
Implementa el repositorio humanizer-mcp siguiendo íntegramente humanizer-mcp-specification.md. Inspecciona primero las referencias y la documentación actual de las dependencias, valida licencias y compatibilidad MCP. Ejecuta todas las fases P0, no te limites a un plan ni a scaffolding. Prioriza el motor local, español de España e inglés, conservación de Markdown, contratos tipados y pruebas. Implementa stdio y Streamable HTTP seguro, el flujo de reescritura por el agente cliente sin sampling y un proveedor opcional. Ejecuta CI local y benchmark; corrige errores y documenta cualquier limitación o requisito pendiente sin inventar resultados. Si realizas commits, usa exclusivamente Alberto Mier <info@albertomier.com> como autor y committer, sin coautores. No publiques ni despliegues en remoto sin autorización.
```
