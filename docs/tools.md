# Herramientas MCP

Las entradas son objetos planos con campos tipados y propiedades adicionales
prohibidas. Las salidas usan `structuredContent` y llevan `schema_version="1.0"`.
Los offsets son puntos de código Unicode en rangos semiabiertos `[start, end)`.

| Herramienta | Entradas | Salida |
| --- | --- | --- |
| `analyze_text` | Opciones editoriales comunes | Hallazgos, métricas, idioma y formato resueltos, y SHA-256 de origen |
| `compute_readability` | `text`, `language`, `format` | Estadísticas e índices aproximados |
| `humanize_text` | Opciones comunes y `mode` | Texto utilizable, parches, validación, hallazgos restantes y métricas |
| `build_rewrite_plan` | Opciones comunes | Rangos editables, hashes, política, protecciones y hallazgos |
| `validate_rewrite` | `original`, `candidate` y opciones de conservación | Comprobaciones, problemas y advertencias |
| `compare_texts` | Las mismas entradas que la validación | Diff con offsets, variación de longitud, hallazgos resueltos y añadidos |
| `list_language_rules` | `language`, `category?`, `cursor?`, `limit?` | Página y siguiente cursor para el mismo filtro |
| `list_profiles` | Objeto vacío | Nueve presets versionados |
| `get_capabilities` | Objeto vacío | Versiones, modos activos, límites, idiomas y formatos |

## Opciones editoriales

`text` es obligatorio y se limita a 60.000 puntos de código y 256 KiB UTF-8.
`language` admite `auto`, `es-ES`, `en-GB` y `en-US`.
`format` admite `auto`, `plain` y `markdown`. El perfil predeterminado es `neutral`,
la intensidad `conservative` y la longitud `preserve`. Las opciones adicionales
de intensidad son `balanced` y `strong`. El perfil limita la intensidad efectiva.
`length_mode` también admite `concise` y `expand`. El contexto aportado por la fuente
limita toda expansión. Hasta 100 términos protegidos de 128 puntos de código cada
uno se buscan como literales exactos. Las cuatro restricciones de integridad
aceptan `true` y son obligatorias.

~~~json
{
  "text": "El componente `RetryPolicy` limita  los reintentos a 3.",
  "language": "es-ES",
  "format": "markdown",
  "profile": "technical",
  "mode": "local",
  "protected_terms": ["RetryPolicy"],
  "constraints": {"preserve_facts": true, "preserve_numbers": true}
}
~~~

## Resultados

Cuando se alcanzan límites editoriales se devuelve estado `partial`, recuento
de hallazgos y aviso de truncación. Un plan truncado autoriza únicamente sus
rangos enumerados. El cliente conserva el resto del original. El prompt opcional
`editorial_revision` describe las llamadas ordinarias del flujo y puede copiarse
como instrucción editorial cuando un cliente carece de interfaz de prompts.

`validation_failed` se entrega como error de ejecución MCP con los detalles
estructurados de las comprobaciones. En una corrección local o por proveedor
también incluye el texto original utilizable y una lista vacía de parches.
`no_changes` y `no_editable_content` son resultados normales. Un diff grande puede
devolver una sustitución de rango más amplia y extractos acotados, marcados con
`diff_truncated`. `compare_texts` distingue `findings_truncated` de la truncación
del propio diff.

Los fallos de entrada o ejecución llevan `error.code` y `request_id`.
`INVALID_ARGUMENT`, `LIMIT_EXCEEDED`, `UNSUPPORTED_LANGUAGE` y
`UNSUPPORTED_FORMAT` requieren ajustar la solicitud. Los errores
`PROVIDER_UNAVAILABLE`, `PROVIDER_TIMEOUT` y `PROVIDER_ERROR` describen el fallo
del adaptador sin divulgar la respuesta externa. `INTERNAL_ERROR` usa un ID
aleatorio para correlación. La autenticación HTTP usa 401/403 y un desafío
Bearer. Los frames stdio fuera del límite cierran la sesión con un código local
y diagnóstico en stderr.
