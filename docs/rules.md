# Motor lingüístico

El catálogo contiene 65 reglas. Siete son comunes, 27 propias del español y 31
del inglés, incluidas cuatro observaciones regionales. Las 12 categorías cubren
verbosidad, redundancia, vaguedad, tono inflado, nominalización, ritmo, paralelismo,
cohesión, léxico, formato, puntuación y voz. El código valida los catálogos al
arrancar y compila los patrones y matchers registrados. Los ejemplos positivos
y negativos se prueban desde los propios catálogos.

- Los hallazgos indican categoría, severidad, certeza editorial, evidencia,
  justificación y estrategia. Los patrones que dependen del contexto se sugieren.
- Las correcciones automáticas quitan el espacio antes de una coma o corrigen un
  espaciado doble o triple dentro de prosa inequívoca. Las zonas opacas, la
  indentación, las tablas, las citas y la sintaxis quedan fuera de ese mecanismo.
- Las observaciones de ortografía regional en inglés requieren variante explícita,
  intensidad suficiente y perfil editorial `blog` o `business`. La detección
  automática emite `es` o `en` sin atribuirles una región. Se abstiene en fragmentos
  cortos o ambiguos y separa prosa bilingüe cuando hay evidencia por segmento.
- `technical`, `academic` y `legal` limitan la intensidad. `email`, `business`,
  `blog`, `conversational`, `marketing` y `neutral` adaptan registro, tratamiento,
  longitud y categorías. El modo de longitud explícito prevalece sobre la
  preferencia general de género. Ninguna regla deduce autoría.

## Estadísticas

Las palabras son secuencias de letras Unicode y sus marcas. Los apóstrofos
y guiones entre letras mantienen la palabra unida. El recuento usa prosa
editable y excluye números y otras zonas protegidas. La segmentación conserva
decimales y abreviaturas frecuentes como `Sr.`, `p. ej.` y `e.g.`. Los bloques o
líneas en blanco delimitan párrafos. Los intervalos de longitud de frase son
1–10, 11–20, 21–35 y más de 35 palabras. Los trigramas repetidos se cuentan
dentro de cada frase, con un máximo de diez en la respuesta. Los conectores
proceden del repertorio fijo del idioma. La diversidad TTR divide las formas
normalizadas únicas entre las palabras editables. La densidad de hallazgos
divide el total detectado por las palabras y multiplica por 100.

## Legibilidad

Usamos `P` palabras editables, `F` frases y `S` sílabas estimadas.

| Índice | Idioma | Fórmula |
| --- | --- | --- |
| Flesch Reading Ease | Inglés | `206.835 − 1.015(P/F) − 84.6(S/P)` |
| Flesch–Kincaid Grade Level | Inglés | `0.39(P/F) + 11.8(S/P) − 15.59` |
| Fernández-Huerta | Español | `206.84 − 1.02(P/F) − 60(S/P)` |

Las sílabas inglesas se aproximan con grupos vocálicos, excepciones comunes
y sufijos. Las españolas se aproximan con hiatos, diptongos y la u muda.
Con menos de 50 palabras editables, idioma no resuelto o cobertura silábica
insuficiente se devuelve `null` con un motivo. La longitud del texto y el grado
de jerga influyen en las estimaciones. Compara los índices dentro de la misma
escala y método.

Referencias metodológicas. [Flesch, 1948](https://doi.org/10.1037/h0057532) ·
[Kincaid y otros, 1975](https://eric.ed.gov/?id=ED108134) · Fernández Huerta,
«Medidas sencillas de lecturabilidad», Consigna 214, 1959, pp. 29–32.
