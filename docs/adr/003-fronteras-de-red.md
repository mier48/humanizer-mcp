# 003 · Autorización y salida de datos

La ejecución local carece de llamadas de red. Streamable HTTP exige
autenticación para una dirección de escucha no loopback. El modo privado usa
bearer estático con comparación constante. El modo público verifica JWT de un
IdP OAuth y publica los metadatos MCP del recurso. TLS se termina en el proxy
configurado por el operador. Los límites de tamaño y las comprobaciones Host y
Origin se aplican antes de analizar texto editorial.

El modo proveedor exige opt-in y una llamada explícita. El adaptador utiliza la
Responses API con un destino fijo y resultado estructurado sin herramientas.
Solo recibe prosa editable y parámetros editoriales.
[Autorización MCP](https://py.sdk.modelcontextprotocol.io/run/authorization/)
[Responses API](https://developers.openai.com/api/reference/resources/responses/methods/create)
