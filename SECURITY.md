# Seguridad

Comunica fallos de seguridad de la serie 0.1.x de forma privada. Incluye la versión,
la configuración relevante con valores sensibles eliminados y un caso sintético
mínimo para reproducir el problema. [Contacto](mailto:info@albertomier.com)

La instalación predeterminada usa stdio y procesamiento local. Los despliegues
HTTP fuera de loopback exigen autenticación y un origen HTTPS configurado.
Termina TLS en el proxy y mantén privado el puerto del proceso. Usa el modo
OAuth con un IdP para clientes públicos. Consulta docs/deployment.md y
docs/privacy.md para los controles y sus límites.
