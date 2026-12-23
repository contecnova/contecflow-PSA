# 22 · Integraciones y API (UAT-API)

Alcance: claves de API (`nxpm_`, cabecera `X-API-Key` o `Authorization: Bearer`), portal de desarrolladores y OAuth, webhooks salientes y entrantes, servidor MCP, SCIM, conectores, ticket a PR, webhooks de git y correo entrante. Los pasos con `curl` usan `http://localhost:8080/api/v1`; `<clave>` es una clave `nxpm_` y `<tok>` un token de acceso. Referencias: `docs/integraciones/` (MCP.md, TICKET_A_PR.md, WEBHOOKS_ENTRANTES.md).

| Pantalla | Casos |
|---|---|
| Claves de API | UAT-API-001 a 006 |
| Portal de desarrolladores y OAuth | UAT-API-007 a 014 |
| Alcances y rutas prohibidas para credenciales | UAT-API-015 a 019 |
| Webhooks salientes | UAT-API-020 a 026 |
| Webhooks entrantes | UAT-API-027 a 034 |
| Servidor MCP | UAT-API-035 a 044 |
| SCIM | UAT-API-045 a 054 |
| Conectores y mercado | UAT-API-055 a 060 |
| Ticket a PR | UAT-API-061 a 070 |
| Webhooks de git | UAT-API-071 a 074 |
| Correo entrante | UAT-API-075 a 080 |

## Claves de API

### UAT-API-001 · Crear una clave de API
- **Ruta:** /settings (claves de API) · **Rol:** admin · **Tipo:** funcional
- **Precondición:** ninguna.
- **Pasos:**
  1. Abrir las claves de API y pulsar crear.
  2. Elegir nombre y alcance de lectura.
- **Esperado:**
  - La clave completa se muestra una sola vez; después solo se ve un prefijo.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-API-002 · Usar la clave en lectura
- **Ruta:** `GET /projects` · **Rol:** clave de lectura · **Tipo:** funcional
- **Precondición:** UAT-API-001 hecho.
- **Pasos:**
  1. `curl -i -H "X-API-Key: <clave>" http://localhost:8080/api/v1/projects`.
  2. Repetir con `Authorization: Bearer <clave>`.
- **Esperado:**
  - Ambos devuelven 200 con los proyectos de la empresa de la clave.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-API-003 · Clave de lectura no escribe
- **Ruta:** `POST /projects` · **Rol:** clave de lectura · **Tipo:** seguridad
- **Precondición:** UAT-API-001 hecho.
- **Pasos:**
  1. `curl -i -X POST -H "X-API-Key: <clave>" -H "Content-Type: application/json" -d '{"name":"x"}' .../projects`.
- **Esperado:**
  - 403 por alcance insuficiente; no se crea nada.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-API-004 · Clave de escritura
- **Ruta:** `POST /projects` · **Rol:** clave de escritura · **Tipo:** funcional
- **Precondición:** clave con alcance de escritura.
- **Pasos:**
  1. Repetir el POST válido de UAT-API-003.
- **Esperado:**
  - Se crea el proyecto (201) y en auditoría consta como acción hecha por la clave, no por una persona anónima.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-API-005 · Clave revocada o inexistente
- **Ruta:** `GET /projects` · **Rol:** clave · **Tipo:** negativo
- **Precondición:** clave creada.
- **Pasos:**
  1. Revocar la clave desde la pantalla.
  2. Repetir la llamada; luego probar con `nxpm_inventada`.
- **Esperado:**
  - Ambas devuelven 401.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-API-006 · Crear claves sin permiso
- **Ruta:** `POST /bookings/api-keys` · **Rol:** employee (`luis.vega`) · **Tipo:** seguridad
- **Precondición:** ninguna.
- **Pasos:**
  1. Intentar crear una clave con su sesión.
- **Esperado:**
  - 403 y consta el intento; ninguna clave nueva.
- **Resultado:** ☐ OK ☐ KO — notas:

## Portal de desarrolladores y OAuth

### UAT-API-007 · Crear una aplicación
- **Ruta:** /developer · **Rol:** pm (`ana.torres@example.com`) · **Tipo:** funcional
- **Precondición:** ninguna.
- **Pasos:**
  1. Crear una aplicación con nombre y alcances válidos.
- **Esperado:**
  - Se muestra el identificador de cliente (prefijo `nxpm_`) y el secreto una sola vez.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-API-008 · Obtener un token (client_credentials)
- **Ruta:** `POST /developer/token` · **Rol:** aplicación · **Tipo:** funcional
- **Precondición:** UAT-API-007 hecho.
- **Pasos:**
  1. `curl -i -X POST .../developer/token -d grant_type=client_credentials -d client_id=<id> -d client_secret=<secreto>`.
- **Esperado:**
  - 200 con token de acceso, tipo bearer, caducidad y alcances concedidos.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-API-009 · Secreto incorrecto
- **Ruta:** `POST /developer/token` · **Rol:** aplicación · **Tipo:** negativo
- **Precondición:** aplicación creada.
- **Pasos:**
  1. Pedir token con secreto erróneo.
- **Esperado:**
  - 401 con credenciales de OAuth no válidas.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-API-010 · Concesión no soportada y alcance no permitido
- **Ruta:** `POST /developer/token` · **Rol:** aplicación · **Tipo:** negativo
- **Precondición:** aplicación creada con ciertos alcances.
- **Pasos:**
  1. Pedir `grant_type=password`.
  2. Pedir un alcance que la aplicación no tiene.
- **Esperado:**
  - 400 en ambos casos, con motivo distinto (concesión no soportada; alcance no permitido).
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-API-011 · Alcances no válidos al crear
- **Ruta:** /developer · **Rol:** pm · **Tipo:** negativo
- **Precondición:** ninguna.
- **Pasos:**
  1. Crear una aplicación con un alcance inexistente.
- **Esperado:**
  - 422 indicando alcances no válidos.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-API-012 · Rotar el secreto
- **Ruta:** /developer · **Rol:** pm · **Tipo:** auditoría
- **Precondición:** aplicación creada.
- **Pasos:**
  1. Rotar el secreto y copiar el nuevo.
  2. Pedir token con el secreto antiguo y con el nuevo.
  3. Consultar la auditoría.
- **Esperado:**
  - El antiguo da 401, el nuevo 200; la rotación consta en auditoría.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-API-013 · Revocar token y consultar userinfo
- **Ruta:** `POST /developer/token/revoke`, `GET /developer/userinfo` · **Rol:** aplicación · **Tipo:** funcional
- **Precondición:** token válido.
- **Pasos:**
  1. `GET /developer/userinfo` con el token.
  2. Revocar con `POST /developer/token/revoke` y Bearer.
  3. Repetir userinfo.
- **Esperado:**
  - Primero 200; tras revocar, 401. Revocar sin Bearer devuelve 401.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-API-014 · Límite y permiso de aplicaciones
- **Ruta:** /developer · **Rol:** pm y employee (`luis.vega`) · **Tipo:** seguridad
- **Precondición:** ninguna.
- **Pasos:**
  1. Con pm crear aplicaciones hasta superar las 10.
  2. Con employee abrir `/developer`.
- **Esperado:**
  - La undécima se rechaza; el employee no tiene acceso (403).
- **Resultado:** ☐ OK ☐ KO — notas:

## Alcances y rutas prohibidas para credenciales

### UAT-API-015 · Credenciales no entran en autenticación
- **Ruta:** `/auth/*` · **Rol:** clave de API · **Tipo:** seguridad
- **Precondición:** clave válida.
- **Pasos:**
  1. Llamar a `POST /auth/login` o rutas de `/auth/` con la clave.
- **Esperado:**
  - Rechazo (403) en todas salvo la consulta `GET /auth/me`.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-API-016 · Credenciales no gestionan claves, SSO ni contraseña
- **Ruta:** varias · **Rol:** clave de API · **Tipo:** seguridad
- **Precondición:** clave con escritura.
- **Pasos:**
  1. Probar `POST /bookings/api-keys`, `/developer/apps`, `/enterprise/sso`, `/users/me/password`.
- **Esperado:**
  - 403 en todas.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-API-017 · Credenciales no usan ticket a PR
- **Ruta:** `/ticket-pr/*` · **Rol:** clave de API · **Tipo:** seguridad
- **Precondición:** clave válida.
- **Pasos:**
  1. Llamar a cualquier ruta de ticket a PR.
- **Esperado:**
  - 403.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-API-018 · Alcances por área (OAuth)
- **Ruta:** `/projects`, `/timesheets` · **Rol:** token OAuth · **Tipo:** funcional
- **Precondición:** token con alcance solo de proyectos.
- **Pasos:**
  1. Llamar a un recurso de proyectos y a uno de horas.
- **Esperado:**
  - Proyectos 200; horas 403 por alcance.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-API-019 · Las claves heredan los permisos del usuario
- **Ruta:** `GET /finance/...` · **Rol:** clave de un employee · **Tipo:** seguridad
- **Precondición:** clave a nombre de `luis.vega`.
- **Pasos:**
  1. Pedir un recurso de finanzas.
- **Esperado:**
  - 403 igual que con su sesión.
- **Resultado:** ☐ OK ☐ KO — notas:

## Webhooks salientes

### UAT-API-020 · Crear un webhook saliente
- **Ruta:** /settings (webhooks) · **Rol:** admin · **Tipo:** funcional
- **Precondición:** receptor de pruebas (por ejemplo un servicio de captura local).
- **Pasos:**
  1. Crear un webhook con URL, evento y secreto.
- **Esperado:**
  - Aparece activo; el secreto no se vuelve a mostrar.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-API-021 · Envío y firma
- **Ruta:** receptor · **Rol:** admin · **Tipo:** funcional
- **Precondición:** UAT-API-020 hecho.
- **Pasos:**
  1. Provocar el evento (por ejemplo crear un ticket).
  2. Revisar la petición recibida.
- **Esperado:**
  - Llega un POST con el contenido del evento y una firma verificable con el secreto.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-API-022 · Reintentos ante fallo
- **Ruta:** receptor · **Rol:** admin · **Tipo:** negativo
- **Precondición:** receptor que devuelve 500.
- **Pasos:**
  1. Provocar el evento.
  2. Observar los reintentos y el registro de entregas.
- **Esperado:**
  - Se reintenta 3 veces con esperas crecientes (60, 300 y 1800 segundos) y luego se marca como fallida.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-API-023 · URL no válida
- **Ruta:** /settings (webhooks) · **Rol:** admin · **Tipo:** negativo
- **Precondición:** ninguna.
- **Pasos:**
  1. Crear un webhook con una URL mal formada o hacia una red interna no permitida.
- **Esperado:**
  - Se rechaza con mensaje claro.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-API-024 · Desactivar y eliminar
- **Ruta:** /settings (webhooks) · **Rol:** admin · **Tipo:** funcional
- **Precondición:** webhook activo.
- **Pasos:**
  1. Desactivar y provocar el evento.
  2. Eliminarlo.
- **Esperado:**
  - Desactivado no envía; eliminado desaparece de la lista.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-API-025 · Permiso de webhooks
- **Ruta:** /settings (webhooks) · **Rol:** employee (`luis.vega`) · **Tipo:** seguridad
- **Precondición:** ninguna.
- **Pasos:**
  1. Abrir la pantalla y llamar a la API de webhooks.
- **Esperado:**
  - Sin acceso (403).
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-API-026 · Auditoría de webhooks salientes
- **Ruta:** /grc > Registro de auditoría · **Rol:** admin · **Tipo:** auditoría
- **Precondición:** UAT-API-020 y 024 hechos.
- **Pasos:**
  1. Buscar los eventos.
- **Esperado:**
  - Constan alta, cambio de estado y baja con autor y hora.
- **Resultado:** ☐ OK ☐ KO — notas:

## Webhooks entrantes

### UAT-API-027 · Disparador con firma correcta
- **Ruta:** `POST /webhooks/fire/{slug}` · **Rol:** sistema externo · **Tipo:** funcional
- **Precondición:** disparador creado con su secreto.
- **Pasos:**
  1. Calcular la firma HMAC-SHA256 del cuerpo y enviarla en `X-Contecflow-Signature: sha256=…`.
- **Esperado:**
  - 200 y se ejecuta la automatización asociada; consta WEBHOOK_RECEIVED en auditoría.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-API-028 · Firma incorrecta o ausente
- **Ruta:** `POST /webhooks/fire/{slug}` · **Rol:** sistema externo · **Tipo:** seguridad
- **Precondición:** UAT-API-027.
- **Pasos:**
  1. Enviar con firma errónea y luego sin firma.
- **Esperado:**
  - Rechazo en ambos casos y consta WEBHOOK_REJECTED; no se ejecuta nada.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-API-029 · Disparador inexistente
- **Ruta:** `POST /webhooks/fire/inventado` · **Rol:** sistema externo · **Tipo:** negativo
- **Precondición:** ninguna.
- **Pasos:**
  1. Enviar a un identificador que no existe.
- **Esperado:**
  - 404 sin revelar otras empresas.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-API-030 · Reintento de entradas fallidas
- **Ruta:** Auditoría · **Rol:** admin · **Tipo:** auditoría
- **Precondición:** una entrada que falle al procesarse.
- **Pasos:**
  1. Provocar el fallo y esperar la tarea de reintento por minutos (ver UAT-FON).
- **Esperado:**
  - Se reintenta y, tras agotarse, consta WEBHOOK_GAVE_UP; los fallos constan como WEBHOOK_FAILED.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-API-031 · Stripe, Jira, Slack, WhatsApp y SMS
- **Ruta:** rutas de entrada de cada servicio · **Rol:** sistema externo · **Tipo:** seguridad
- **Precondición:** secretos configurados (si no hay servicio real, usar el emulador y anotarlo).
- **Pasos:**
  1. Enviar cada tipo de evento con firma válida e inválida.
- **Esperado:**
  - Con firma válida se procesa; con inválida se rechaza y se audita.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-API-032 · Firma electrónica (DocuSign y Adobe)
- **Ruta:** `/esign/webhooks/docusign`, `/esign/webhooks/adobe` · **Rol:** sistema externo · **Tipo:** funcional
- **Precondición:** sobre enviado.
- **Pasos:**
  1. Enviar el evento de sobre firmado.
- **Esperado:**
  - El sobre pasa a firmado y consta en auditoría.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-API-033 · Aislamiento entre empresas
- **Ruta:** webhooks entrantes · **Rol:** sistema externo · **Tipo:** seguridad
- **Precondición:** dos empresas con disparadores.
- **Pasos:**
  1. Usar la firma de una empresa contra el disparador de otra.
- **Esperado:**
  - Rechazo; nada se ejecuta.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-API-034 · Datos personales en el registro
- **Ruta:** Auditoría · **Rol:** admin · **Tipo:** seguridad
- **Precondición:** UAT-API-027 hecho.
- **Pasos:**
  1. Abrir el registro de la entrada.
- **Esperado:**
  - No se guardan cabeceras de firma ni secretos.
- **Resultado:** ☐ OK ☐ KO — notas:

## Servidor MCP

### UAT-API-035 · Estado del servidor MCP
- **Ruta:** /settings (MCP) · **Rol:** admin · **Tipo:** funcional
- **Precondición:** ninguna.
- **Pasos:**
  1. Abrir la pantalla de MCP.
  2. Activar el servidor.
- **Esperado:**
  - Se ve el estado, la URL del servidor y la lista de herramientas disponibles.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-API-036 · Crear una credencial MCP de lectura
- **Ruta:** /settings (MCP) · **Rol:** admin · **Tipo:** funcional
- **Precondición:** servidor activo.
- **Pasos:**
  1. Crear credencial con alcance `mcp:read`.
- **Esperado:**
  - La clave se enseña una sola vez.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-API-037 · Listar herramientas
- **Ruta:** `POST /mcp` · **Rol:** credencial MCP · **Tipo:** funcional
- **Precondición:** UAT-API-036 hecho.
- **Pasos:**
  1. `curl -X POST .../mcp -H "Authorization: Bearer <clave>" -H "Content-Type: application/json" -H "Accept: application/json, text/event-stream" -d '{"jsonrpc":"2.0","id":1,"method":"tools/list"}'`.
- **Esperado:**
  - 200 con la lista de herramientas.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-API-038 · Llamar a una herramienta de lectura
- **Ruta:** `POST /mcp` · **Rol:** credencial `mcp:read` · **Tipo:** funcional
- **Precondición:** UAT-API-036 hecho.
- **Pasos:**
  1. Enviar `tools/call` con una herramienta de consulta.
- **Esperado:**
  - Devuelve datos solo de la empresa de la credencial y con los permisos del usuario dueño.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-API-039 · Credencial de lectura no escribe
- **Ruta:** `POST /mcp` · **Rol:** credencial `mcp:read` · **Tipo:** seguridad
- **Precondición:** UAT-API-036 hecho.
- **Pasos:**
  1. Llamar a una herramienta que modifica datos.
- **Esperado:**
  - Rechazo por alcance; nada cambia.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-API-040 · Credencial de escritura
- **Ruta:** `POST /mcp` · **Rol:** credencial `mcp:write` · **Tipo:** auditoría
- **Precondición:** credencial `mcp:write`.
- **Pasos:**
  1. Llamar a una herramienta de escritura.
  2. Revisar la auditoría.
- **Esperado:**
  - El cambio se hace y consta quién lo pidió por MCP.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-API-041 · Las credenciales MCP solo sirven en MCP
- **Ruta:** `GET /projects` · **Rol:** credencial MCP · **Tipo:** seguridad
- **Precondición:** UAT-API-036 hecho.
- **Pasos:**
  1. Usarla contra otra ruta de la API.
- **Esperado:**
  - 403.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-API-042 · GET y DELETE sobre /mcp
- **Ruta:** `/mcp` · **Rol:** credencial MCP · **Tipo:** negativo
- **Precondición:** ninguna.
- **Pasos:**
  1. Enviar GET y DELETE.
- **Esperado:**
  - 405 en ambos.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-API-043 · Servidor desactivado y credencial revocada
- **Ruta:** `/mcp` · **Rol:** admin · **Tipo:** negativo
- **Precondición:** credencial válida.
- **Pasos:**
  1. Desactivar el servidor y llamar.
  2. Reactivar, revocar la credencial y llamar.
- **Esperado:**
  - La primera llamada se rechaza por estar desactivado; la segunda con 401.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-API-044 · Permiso de MCP
- **Ruta:** /settings (MCP) · **Rol:** employee (`luis.vega`) · **Tipo:** seguridad
- **Precondición:** ninguna.
- **Pasos:**
  1. Intentar cambiar el estado del servidor.
- **Esperado:**
  - Cualquier rol puede usar MCP con su credencial, pero solo el administrador cambia el estado (403 al resto).
- **Resultado:** ☐ OK ☐ KO — notas:

## SCIM

### UAT-API-045 · Configuración del servicio
- **Ruta:** `GET /scim/v2/{empresa}/ServiceProviderConfig` · **Rol:** token SCIM · **Tipo:** funcional
- **Precondición:** token SCIM de la empresa (UAT-PLA-023).
- **Pasos:**
  1. `curl -H "Authorization: Bearer <scim>" .../scim/v2/<empresa>/ServiceProviderConfig`.
  2. Repetir con ResourceTypes y Schemas.
- **Esperado:**
  - 200 en los tres; el Bulk declara un máximo de 100 operaciones.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-API-046 · Crear un usuario por SCIM
- **Ruta:** `POST /scim/v2/{empresa}/Users` · **Rol:** token SCIM · **Tipo:** funcional
- **Precondición:** token válido.
- **Pasos:**
  1. Crear un usuario con userName, nombre y email.
- **Esperado:**
  - 201 y el usuario aparece en Configuración > Usuarios.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-API-047 · Leer, modificar y desactivar
- **Ruta:** `/Users` · **Rol:** token SCIM · **Tipo:** funcional
- **Precondición:** UAT-API-046 hecho.
- **Pasos:**
  1. GET del usuario, PUT con otro nombre, PATCH `active=false`, DELETE.
- **Esperado:**
  - Cada acción responde correctamente; el desactivado no puede entrar.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-API-048 · Usuario duplicado
- **Ruta:** `POST /Users` · **Rol:** token SCIM · **Tipo:** negativo
- **Precondición:** usuario existente.
- **Pasos:**
  1. Crear otro con el mismo userName.
- **Esperado:**
  - 409 por duplicado y no se crea.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-API-049 · Grupos
- **Ruta:** `/Groups` · **Rol:** token SCIM · **Tipo:** funcional
- **Precondición:** token válido.
- **Pasos:**
  1. Listar y crear un grupo.
- **Esperado:**
  - Respuestas SCIM válidas y los grupos reflejados según la correspondencia con roles.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-API-050 · Operaciones en bloque
- **Ruta:** `POST /Bulk` · **Rol:** token SCIM · **Tipo:** funcional
- **Precondición:** token válido.
- **Pasos:**
  1. Enviar 3 operaciones de alta.
  2. Enviar 101 operaciones.
- **Esperado:**
  - Las 3 se procesan; con 101 se rechaza por superar el máximo.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-API-051 · Sin token o token incorrecto
- **Ruta:** `/scim/v2/{empresa}/Users` · **Rol:** anónimo · **Tipo:** seguridad
- **Precondición:** ninguna.
- **Pasos:**
  1. Llamar sin token y con token inventado.
- **Esperado:**
  - 401 en ambos.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-API-052 · Token de otra empresa
- **Ruta:** `/scim/v2/{empresa}/Users` · **Rol:** token SCIM · **Tipo:** seguridad
- **Precondición:** token de la empresa A.
- **Pasos:**
  1. Usarlo sobre la ruta de la empresa B.
- **Esperado:**
  - 403 sin datos de B.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-API-053 · Auditoría de SCIM
- **Ruta:** /grc > Registro de auditoría · **Rol:** admin · **Tipo:** auditoría
- **Precondición:** UAT-API-046 y 047 hechos.
- **Pasos:**
  1. Buscar los eventos.
- **Esperado:**
  - Cada alta, cambio y baja consta como hecha por SCIM.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-API-054 · SSO de empresa
- **Ruta:** /settings (SSO) · **Rol:** admin · **Tipo:** funcional
- **Precondición:** proveedor de identidad de pruebas (si no hay, anotar como no ejecutable).
- **Pasos:**
  1. Configurar el proveedor y entrar con SSO.
  2. Con employee abrir la configuración.
- **Esperado:**
  - El acceso por SSO funciona; el employee no ve la configuración.
- **Resultado:** ☐ OK ☐ KO — notas:

## Conectores y mercado

### UAT-API-055 · Ver el mercado de conectores
- **Ruta:** /settings (integraciones) > Mercado de conectores · **Rol:** admin · **Tipo:** funcional
- **Precondición:** ninguna.
- **Pasos:**
  1. Abrir el mercado.
- **Esperado:**
  - Lista de conectores con estado (instalado o no).
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-API-056 · Instalar y configurar
- **Ruta:** mercado de conectores · **Rol:** admin · **Tipo:** funcional
- **Precondición:** conector disponible y datos de conexión de pruebas.
- **Pasos:**
  1. Instalar, rellenar la configuración y guardar.
- **Esperado:**
  - Pasa a instalado; los secretos no se vuelven a mostrar en claro.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-API-057 · Probar conexión
- **Ruta:** mercado de conectores · **Rol:** admin · **Tipo:** funcional
- **Precondición:** UAT-API-056 hecho.
- **Pasos:**
  1. Pulsar la prueba de conexión con datos correctos y luego incorrectos.
- **Esperado:**
  - Con correctos, éxito; con incorrectos, mensaje de error legible sin datos técnicos.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-API-058 · Sincronizar datos
- **Ruta:** mercado de conectores · **Rol:** admin · **Tipo:** funcional
- **Precondición:** conector instalado.
- **Pasos:**
  1. Lanzar la sincronización y esperar.
- **Esperado:**
  - Se muestra el resultado (registros traídos) y la fecha de la última sincronización.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-API-059 · Desinstalar
- **Ruta:** mercado de conectores · **Rol:** admin · **Tipo:** auditoría
- **Precondición:** conector instalado.
- **Pasos:**
  1. Desinstalar y revisar la auditoría.
- **Esperado:**
  - Deja de sincronizar y consta la baja.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-API-060 · Permiso sobre conectores
- **Ruta:** mercado de conectores · **Rol:** employee (`luis.vega`) · **Tipo:** seguridad
- **Precondición:** ninguna.
- **Pasos:**
  1. Intentar instalar un conector.
- **Esperado:**
  - Sin acceso (403).
- **Resultado:** ☐ OK ☐ KO — notas:

## Ticket a PR

### UAT-API-061 · Configurar ticket a PR
- **Ruta:** /settings/ticket-a-pr · **Rol:** admin · **Tipo:** funcional
- **Precondición:** repositorio de pruebas (si no hay, anotar).
- **Pasos:**
  1. Configurar repositorio y modelo (de los del catálogo) y guardar.
  2. Lanzar la prueba de configuración.
- **Esperado:**
  - La configuración queda guardada y la prueba informa del resultado.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-API-062 · Lanzar desde un ticket
- **Ruta:** ticket · **Rol:** pm (`ana.torres@example.com`) · **Tipo:** funcional
- **Precondición:** configuración correcta.
- **Pasos:**
  1. En un ticket pulsar la acción de ticket a PR y escribir una instrucción.
- **Esperado:**
  - Nace una ejecución y pasa por «planificando».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-API-063 · Aprobar el plan
- **Ruta:** ticket a PR · **Rol:** pm · **Tipo:** funcional
- **Precondición:** ejecución con plan listo.
- **Pasos:**
  1. Revisar el plan y aprobarlo.
- **Esperado:**
  - Pasa a construcción y luego a esperar el CAB.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-API-064 · Rechazar el plan
- **Ruta:** ticket a PR · **Rol:** pm · **Tipo:** negativo
- **Precondición:** plan pendiente.
- **Pasos:**
  1. Rechazarlo con motivo.
- **Esperado:**
  - La ejecución termina sin PR y queda el motivo.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-API-065 · Cancelar una ejecución
- **Ruta:** ticket a PR · **Rol:** pm · **Tipo:** funcional
- **Precondición:** ejecución en curso.
- **Pasos:**
  1. Cancelarla.
- **Esperado:**
  - Estado cancelado y no sigue gastando.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-API-066 · Aprobación del CAB y fusión
- **Ruta:** ticket a PR · **Rol:** pm · **Tipo:** funcional
- **Precondición:** ejecución esperando el CAB.
- **Pasos:**
  1. Aprobar el CAB y sincronizar.
- **Esperado:**
  - Pasa a aprobada por el CAB y, tras fusionar el PR, a fusionada.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-API-067 · Costes
- **Ruta:** ticket a PR · **Rol:** admin · **Tipo:** funcional
- **Precondición:** ejecuciones realizadas.
- **Pasos:**
  1. Abrir los costes.
- **Esperado:**
  - Costes por ejecución y total del periodo en la moneda de la empresa.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-API-068 · Sin configuración o sin IA
- **Ruta:** ticket a PR · **Rol:** pm · **Tipo:** negativo
- **Precondición:** sin repositorio o sin proveedor de IA.
- **Pasos:**
  1. Intentar lanzar una ejecución.
- **Esperado:**
  - Se rechaza con mensaje claro indicando qué falta; no queda una ejecución a medias.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-API-069 · Permisos de ticket a PR
- **Ruta:** ticket a PR · **Rol:** employee (`luis.vega`) · **Tipo:** seguridad
- **Precondición:** ninguna.
- **Pasos:**
  1. Intentar lanzar, aprobar plan y abrir la configuración.
- **Esperado:**
  - Cada acción se deniega según su permiso (ver, lanzar, aprobar plan, configurar).
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-API-070 · Auditoría de ticket a PR
- **Ruta:** /grc > Registro de auditoría · **Rol:** admin · **Tipo:** auditoría
- **Precondición:** UAT-API-062 a 066 hechos.
- **Pasos:**
  1. Buscar las acciones.
- **Esperado:**
  - Constan lanzamiento, aprobación del plan, cancelación y fusión con autor y hora.
- **Resultado:** ☐ OK ☐ KO — notas:

## Webhooks de git

### UAT-API-071 · Recibir un evento de GitHub
- **Ruta:** `POST /git/webhooks/github` · **Rol:** sistema externo · **Tipo:** funcional
- **Precondición:** secreto configurado.
- **Pasos:**
  1. Enviar un evento de pull request con firma válida.
- **Esperado:**
  - 200 y el PR queda enlazado a su ticket; se ve en la lista de PR.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-API-072 · Recibir un evento de GitLab
- **Ruta:** `POST /git/webhooks/gitlab` · **Rol:** sistema externo · **Tipo:** funcional
- **Precondición:** secreto configurado.
- **Pasos:**
  1. Enviar un evento con el token correcto.
- **Esperado:**
  - 200 y se registra el evento.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-API-073 · Firma inválida de git
- **Ruta:** webhooks de git · **Rol:** sistema externo · **Tipo:** seguridad
- **Precondición:** ninguna.
- **Pasos:**
  1. Enviar con firma o token errónos.
- **Esperado:**
  - Rechazo y registro del rechazo; nada se enlaza.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-API-074 · Sugerencia de rama
- **Ruta:** ticket · **Rol:** employee · **Tipo:** funcional
- **Precondición:** ticket con repositorio.
- **Pasos:**
  1. Pedir la sugerencia de nombre de rama.
- **Esperado:**
  - Nombre derivado del código del ticket, sin identificadores técnicos.
- **Resultado:** ☐ OK ☐ KO — notas:

## Correo entrante

### UAT-API-075 · Crear un ticket por correo
- **Ruta:** `POST /sd/inbound-email` · **Rol:** sistema de correo · **Tipo:** funcional
- **Precondición:** secreto de correo configurado.
- **Pasos:**
  1. Enviar con `X-Contecflow-Email-Secret` y un cuerpo con remitente, asunto y texto.
- **Esperado:**
  - 201 con el número del ticket creado; el ticket aparece en el service desk con el remitente.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-API-076 · Sin secreto configurado
- **Ruta:** `POST /sd/inbound-email` · **Rol:** sistema de correo · **Tipo:** seguridad
- **Precondición:** empresa sin secreto.
- **Pasos:**
  1. Enviar la petición.
- **Esperado:**
  - 403 indicando que el secreto no está configurado.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-API-077 · Secreto incorrecto
- **Ruta:** `POST /sd/inbound-email` · **Rol:** sistema de correo · **Tipo:** seguridad
- **Precondición:** secreto configurado.
- **Pasos:**
  1. Enviar con secreto erróneo.
- **Esperado:**
  - 403 por firma no válida; no se crea ticket.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-API-078 · Respuesta a un ticket existente
- **Ruta:** `POST /sd/inbound-email` · **Rol:** sistema de correo · **Tipo:** funcional
- **Precondición:** ticket existente con su referencia.
- **Pasos:**
  1. Enviar un correo con la referencia del ticket en el asunto.
- **Esperado:**
  - Se añade como comentario al ticket y no se crea uno nuevo.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-API-079 · Respuestas automáticas y duplicados
- **Ruta:** `POST /sd/inbound-email` · **Rol:** sistema de correo · **Tipo:** negativo
- **Precondición:** UAT-API-075 hecho.
- **Pasos:**
  1. Enviar un correo marcado como respuesta automática.
  2. Reenviar el mismo con el mismo identificador de mensaje.
- **Esperado:**
  - La respuesta automática se ignora y el duplicado no crea otro ticket.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-API-080 · Auditoría del correo entrante
- **Ruta:** /grc > Registro de auditoría · **Rol:** admin · **Tipo:** auditoría
- **Precondición:** UAT-API-075 hecho.
- **Pasos:**
  1. Buscar el evento.
- **Esperado:**
  - Consta el ticket creado por correo con la hora; no se guarda el secreto.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-API-081 · Webhook con un evento que no existe
- **Ruta:** Ajustes → Integraciones → Webhooks (y `POST/PATCH /api/v1/enterprise/webhooks`) · **Rol:** admin · **Tipo:** negativo
- **Precondición:** sesión admin.
- **Pasos:**
  1. Abrir la lista de eventos al crear un webhook.
  2. Por API, crear un webhook con el evento `invoice.approved` y editar otro para suscribirlo a `project.closed`.
- **Esperado:**
  - La lista trae los eventos que de verdad se emiten (entre ellos `task.updated`, `ticket.updated`, los de cartera, riesgo, aprobación y conversación del portal) y ya no `project.closed`, `task.status_changed`, `sprint.started`, `sprint.closed`, `timesheet.submitted` ni `timesheet.approved`.
  - Las dos llamadas dan 422 «El evento «…» no existe: elige uno de la lista» (`webhook_evento_no_valido`); `*` sigue valiendo para todos.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-API-082 · El mercado no ofrece conectores sin código (PENDIENTE 133)
- **Ruta:** Ajustes → Integraciones → Mercado (y `GET /api/v1/integrations/marketplace`, `GET /api/v1/sd/connectors/marketplace`) · **Rol:** admin · **Tipo:** negativo
- **Precondición:** sesión admin; base sembrada antes del 22-12-2026 (tiene las filas de HubSpot, Zendesk y ServiceNow).
- **Pasos:**
  1. Abrir el mercado de conectores y la lista del Service Desk.
  2. Por API, instalar `hubspot` (o `zendesk`, `servicenow`).
  3. Por API, `POST /api/v1/m365/teams/webhooks/incoming`.
- **Esperado:**
  - Ni HubSpot, ni Zendesk, ni ServiceNow aparecen en ninguna de las dos listas.
  - La instalación responde 404 (conector no encontrado).
  - La ruta del antiguo bot de Teams ya no existe (404); el bot de Teams sigue en `/integrations/teams/commands`.
- **Resultado:** ☐ OK ☐ KO — notas:
