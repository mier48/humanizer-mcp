# Privacidad y límites de la validación

El motor local opera en memoria sin telemetría saliente ni almacenamiento
persistente. Los registros de herramienta contienen nombre, estado, versión,
duración, tamaño y un identificador aleatorio. El contenido, los hashes de
documento y las credenciales se excluyen de los registros.
`HUMANIZER_LOG_TEXT=true` se rechaza al leer la configuración.

## Revisión contextual y datos enviados

En el flujo de cliente, el plan contiene las porciones editables y metadatos de
integridad. El cliente aplica su propia política sobre los datos que comparte
con su modelo. La llamada de validación recibe ambas versiones para compararlas.
Cuando un usuario elige un proveedor en `humanize_text`, el servidor solo envía
los segmentos editables y la política editorial. Código, términos protegidos,
enlaces, citas, números y formatos de credenciales reconocidos se excluyen del
envío. Los patrones de secretos son heurísticos. Usa términos protegidos explícitos
para información confidencial que siga patrones propios.

OpenAI recibe los datos en `POST https://api.openai.com/v1/responses` con
`store=false`. Las políticas de retención y procesamiento de la cuenta del proveedor
siguen vigentes. La configuración requiere opt-in y el destino está fijado en el
adaptador. No se siguen redirecciones ni se permite a la respuesta invocar
herramientas o especificar destinos. [Controles de datos de OpenAI](https://developers.openai.com/api/docs/guides/your-data)

## Comprobaciones

Los hashes y los inventarios permiten verificar segmentos protegidos, citas,
enlaces, fechas, unidades y cantidades. Las comprobaciones revisan asociaciones
numéricas y señales de negación, modalidad, condiciones o atribución. Las
conclusiones sobre equivalencia semántica corresponden a la revisión humana.
`semantic_review="warning"` indica que hay que revisar cambios de significado.
`not_checked` se usa cuando se verifica identidad de texto o un cambio de espacios
sin cambios en las palabras. Las salidas estructuradas pueden contener
extractos del texto necesarios para explicar hallazgos o representar el diff.

HTTP comprueba los encabezados Host y Origin, acota peticiones antes de la
deserialización y desactiva confianza en cabeceras reenviadas. Las operaciones
editoriales tienen concurrencia limitada. Las cuotas son locales a cada réplica
y se identifican con el sujeto OAuth o con la identidad del bearer privado.
