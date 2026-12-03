# 002 · Fuente original y edición segmentada

Markdown-it-py identifica bloques y sintaxis inline. El escáner identifica
rangos de origen y protege el bloque entero cuando los delimitadores resultan
ambiguos. Los parches se verifican contra el hash de origen y se aplican mediante
slices Unicode. La validación examina invariantes, asociaciones numéricas y
marcas léxicas de significado. Preservar el texto original permite entregar un
resultado utilizable si la candidata falla una comprobación crítica.
