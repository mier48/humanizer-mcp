# Contribuir

Usa Python 3.12, 3.13 o 3.14 y uv 0.12.0 para reproducir la matriz de CI.

~~~bash
uv sync --locked --extra openai
uv run --locked --extra openai ruff check .
uv run --locked --extra openai ruff format --check .
uv run --locked --extra openai mypy
uv run --locked --extra openai pytest --cov=humanizer_mcp --cov-report=term-missing
uv run --locked python benchmarks/evaluate.py --quality-only
uv build --no-sources
~~~

Una regla nueva requiere un ejemplo positivo y otro negativo, justificación,
versión y revisión con los perfiles afectados. Al proponer ediciones automáticas,
incluye ejemplos adversos de conservación. Trabaja con el conjunto de calibración
mientras ajustas decisiones editoriales. Reserva el conjunto final para evaluación.

Los commits nuevos usan Alberto Mier <info@albertomier.com> para autor y committer.
El historial existente conserva su autoría. Las publicaciones y despliegues
requieren autorización.
