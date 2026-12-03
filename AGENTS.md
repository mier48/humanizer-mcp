# Desarrollo de Humanizer MCP

- Consulta humanizer-mcp-specification.md para el alcance P0.
- Usa Python 3.12+, uv y el lockfile. Ejecuta las comprobaciones de CONTRIBUTING.md.
- Conserva offsets Unicode y emplea slices del original. Cualquier nuevo parche
  automático necesita casos positivos, negativos y de conservación.
- Usa textos originales o autorizados en los fixtures. Mantén separados el corpus
  de calibración y el conjunto final de evaluación.
- Mantén el modo local sin dependencias de red. Usa respuestas simuladas en pruebas de proveedores.
- Usa exclusivamente Alberto Mier <info@albertomier.com> para autor y committer
  de cada commit nuevo. No añadas coautores al historial.
