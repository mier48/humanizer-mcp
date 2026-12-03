# 001 · Protocolo y núcleo independiente

El servicio editorial es Python 3.12+ y usa Pydantic para los contratos.
FastMCP 4.2.6 conecta el servicio a stdio y Streamable HTTP. Esta rama admite
la revisión moderna 2026-07-28 y la negociación con clientes del protocolo
anterior. La revisión contextual del cliente consta de dos llamadas ordinarias
a herramientas. Esto conserva el flujo en clientes con capacidades diferentes.

Fuentes [FastMCP](https://pypi.org/project/fastmcp/4.2.6/),
[MCP 2026-07-28](https://modelcontextprotocol.io/specification/2026-07-28)
y [compatibilidad de sampling](https://gofastmcp.com/docs/servers/sampling.md).
