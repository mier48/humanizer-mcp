# Despliegue

## Local

~~~bash
uv sync --locked
uv run humanizer-mcp --transport stdio
uv run humanizer-mcp --transport http --host 127.0.0.1 --port 8000
~~~

Con stdio, stdout se reserva para los frames MCP. Tras instalar las
dependencias, los clientes pueden ejecutar directamente `.venv/bin/humanizer-mcp`
mediante una ruta absoluta. En Windows, usa `.venv\Scripts\humanizer-mcp.exe`.

## Clientes

**Claude Desktop** permite configurar el servidor local con `mcpServers` en su
configuración. Usa la ruta absoluta de uv si la aplicación no hereda PATH.
[Guía MCP de servidores locales](https://modelcontextprotocol.io/docs/develop/connect-local-servers)

~~~json
{
  "mcpServers": {
    "humanizer": {
      "command": "/ruta/absoluta/uv",
      "args": ["--directory", "/ruta/absoluta/humanizer-mcp", "run", "--locked", "humanizer-mcp", "--transport", "stdio"]
    }
  }
}
~~~

**Claude Code** admite stdio y Streamable HTTP. Para un servidor remoto,
la opción `--transport http` registra su URL. Cuando se requiera OAuth, el
cliente debe poder completar el flujo del IdP. [Guía de Claude Code](https://code.claude.com/docs/en/mcp)

~~~bash
claude mcp add humanizer -- uv --directory /ruta/absoluta/humanizer-mcp run --locked humanizer-mcp --transport stdio
~~~

**Codex** permite configurar un comando local o la URL de un servidor
Streamable HTTP. El CLI también admite `--bearer-token-env-var` para un
endpoint privado. [Guía de Codex](https://learn.chatgpt.com/docs/extend/mcp?surface=cli)

~~~bash
codex mcp add humanizer -- uv --directory /ruta/absoluta/humanizer-mcp run --locked humanizer-mcp --transport stdio
~~~

**ChatGPT** usa un servidor remoto accesible mediante HTTPS para la conexión
documentada de un plugin MCP. Comprueba los permisos del espacio y la modalidad
de autenticación admitida en la superficie usada. [Guía de conexión a ChatGPT](https://developers.openai.com/plugins/deploy/connect-chatgpt)

Las pruebas de este repositorio verifican el protocolo con clientes SDK en las
revisiones 2025-11-25 y 2026-07-28. Las interfaces gráficas, el flujo interactivo
de autorización del IdP elegido y la exposición de prompts dependen del cliente.

## HTTP privado o público

La ruta MCP es `/mcp`. `GET /healthz` devuelve un estado operativo mínimo.
Fuera de loopback, el proceso exige autenticación y `HUMANIZER_PUBLIC_URL`
configurada con el origen HTTPS externo. El puerto backend permanece privado.
`https://humanizer-mcp.ltrapi.com/mcp` es la URL ilustrativa del proyecto.

| Ajuste | Uso |
| --- | --- |
| `HUMANIZER_AUTH_MODE=none` | Solo en una interfaz loopback |
| `HUMANIZER_AUTH_MODE=static` | Instalación privada con `HUMANIZER_TOKEN` aleatorio, mínimo 32 caracteres |
| `HUMANIZER_AUTH_MODE=oauth` | Recurso público protegido por un IdP OAuth 2.1, con JWT RS256 |
| `HUMANIZER_PUBLIC_URL` | Origen HTTPS sin ruta, por ejemplo `https://editor.example.org` |
| `HUMANIZER_ALLOWED_ORIGINS` | Lista JSON de orígenes HTTPS adicionales de confianza |
| `HUMANIZER_MAX_CHARS / MAX_BYTES / MAX_FINDINGS / MAX_SEGMENTS` | Límites por documento, hallazgos y plan |
| `HUMANIZER_MAX_CONCURRENT_REQUESTS` | Límite del pool de análisis |
| `HUMANIZER_HTTP_BODY_TIMEOUT_SECONDS` | Plazo máximo para recibir el cuerpo de una petición |

Para el modo estático, genera un valor largo con un gestor de secretos o
`openssl rand -hex 32`. Configura TLS y actualiza conjuntamente el servidor
y sus clientes cuando rotes el valor. La validación de tokens se hace en cada
petición con comparación de tiempo constante.

Para OAuth, fija `HUMANIZER_OAUTH_ISSUER` y `HUMANIZER_OAUTH_JWKS_URL`.
`HUMANIZER_OAUTH_REQUIRED_SCOPES` es una lista JSON que por defecto incluye
`humanizer:edit`. Configura el IdP para emitir tokens de acceso con audiencia
igual a `HUMANIZER_PUBLIC_URL` más `/mcp`. El servidor comprueba firma, emisor,
audiencia, expiración, sujeto y alcance. Publica el documento de recurso
protegido en `/.well-known/oauth-protected-resource/mcp` y lo anuncia en el
desafío Bearer. El IdP gestiona los clientes, PKCE y el intercambio de tokens.
[Autorización MCP](https://py.sdk.modelcontextprotocol.io/run/authorization/)
· [FastMCP y OAuth remoto](https://gofastmcp.com/docs/servers/auth/remote-oauth.md)

En ambos modos conserva el Host público en el proxy y usa una lista de orígenes
exacta. No se emiten cabeceras CORS por defecto. Los límites de tamaño y tasa
del proxy complementan las cuotas en memoria por réplica. La aplicación
ignora cabeceras reenviadas como fuente de identidad.

## Docker

La imagen multietapa copia el entorno fijado por `uv.lock` en una base con el
mismo digest. El proceso corre con UID/GID 10001, incluye `/healthz` y atiende
SIGTERM. Compose publica solo en loopback del host y configura filesystem de
solo lectura. Ajusta las variables al proxy antes de arrancar.

~~~bash
export HUMANIZER_PUBLIC_URL=https://editor.example.org
export HUMANIZER_TOKEN="$(openssl rand -hex 32)"
docker compose up --build -d
curl --fail http://127.0.0.1:8000/healthz
~~~

Para OAuth en Compose, fija `HUMANIZER_COMPOSE_AUTH_MODE=oauth` y las variables
del IdP. Un proxy TLS en el host, por ejemplo Caddy, puede enrutar al backend
loopback con este límite que admite el contrato HTTP completo.

~~~caddyfile
editor.example.org {
    request_body {
        max_size 2MB
    }
    reverse_proxy 127.0.0.1:8000
}
~~~

## Proveedor opcional

Configura el entorno con `uv sync --locked --extra openai`. Para una imagen,
usa `INSTALL_OPENAI=1` como argumento de build. Para activar la salida a OpenAI,
establece `HUMANIZER_PROVIDER=openai`, `HUMANIZER_ALLOW_EXTERNAL_REWRITE=true`,
`HUMANIZER_PROVIDER_MODEL` con un modelo que admita salidas estructuradas y
`OPENAI_API_KEY` mediante tu gestor de secretos. A continuación el cliente
selecciona `mode="provider"` de forma explícita. Si inicias el servidor con uv,
usa `uv run --locked --extra openai humanizer-mcp` para incluir el extra.

La API recibe un presupuesto de bytes, tokens y tiempo configurable en
`.env.example`. Hay, como máximo, un reintento tras una respuesta HTTP 429.
La suite verifica la integración mediante transporte simulado. Una prueba
manual sobre la cuenta elegida requiere autorización para enviar datos y
asumir el coste. Usa un fragmento sintético y valida el resultado al recibirlo.
