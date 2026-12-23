# 20 · Portales y accesos externos (UAT-POR)

Alcance: todo lo que usan personas que no son operadores internos: portal de cliente (`/portal`, 8 idiomas), recuperación de contraseña del portal, vista pública de proyecto, auditor externo, portal del proveedor (`/supplier-portal`), subcontratistas, formularios públicos (`/intake/:token` y API `/forms/public/`), firma electrónica externa, encuestas NPS externas y restablecimiento de contraseña de operadores. Usuarios de la demo: `admin`, `ana.torres@example.com` (pm), `luis.vega` (employee), contactos de cliente como `pedro.garcia@acme.example.com`.

| Pantalla | Casos |
|---|---|
| Acceso al portal de cliente | UAT-POR-001 a 008 |
| Idiomas del portal | UAT-POR-009 a 012, UAT-POR-096 |
| Navegación y secciones del portal | UAT-POR-013 a 024, UAT-POR-094, UAT-POR-095 |
| Documentos y firma externa | UAT-POR-025 a 029 |
| Encuestas externas | UAT-POR-030 a 033 |
| Perfil y seguridad del portal | UAT-POR-034 a 038 |
| Recuperación de contraseña del portal | UAT-POR-039 a 044 |
| Alta de acceso al portal (operador) | UAT-POR-045 a 048 |
| Vista pública y auditor externo | UAT-POR-049 a 053 |
| Portal del proveedor | UAT-POR-054 a 063 |
| Subcontratistas | UAT-POR-064 a 068 |
| Formularios públicos | UAT-POR-069 a 078 |
| Restablecimiento de contraseña de operadores | UAT-POR-079 a 082 |
| Tickets resueltos en el portal | UAT-POR-083 a 084 |
| Ayuda del portal | UAT-POR-085 |
| Todo se abre, se edita y se enlaza | UAT-POR-086 a 088 |
| Asistente único del portal | UAT-POR-089 a 091 |

## Acceso al portal de cliente

### UAT-POR-001 · Entrar al portal con email y contraseña
- **Ruta:** /portal · **Rol:** contacto de cliente · **Tipo:** funcional
- **Precondición:** el contacto Pedro García tiene acceso al portal creado (UAT-POR-045).
- **Pasos:**
  1. Abrir `/portal` sin sesión.
  2. Escribir el email y la contraseña en «Email» y «Contraseña».
  3. Pulsar «Entrar».
- **Esperado:**
  - Se abre el portal con el menú: Inicio, Solicitudes, Mensajes, Documentos, Facturas, Mi perfil, etc.
  - Se ve el nombre de la empresa del cliente, nunca datos de otra empresa.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-POR-002 · Contraseña incorrecta
- **Ruta:** /portal · **Rol:** contacto de cliente · **Tipo:** negativo
- **Precondición:** ninguna.
- **Pasos:**
  1. Escribir un email válido y una contraseña errónea.
  2. Pulsar «Entrar».
- **Esperado:**
  - Aparece «Email o contraseña incorrectos».
  - No se abre el portal y el mensaje es el mismo si el email no existe.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-POR-003 · Campos vacíos en el acceso
- **Ruta:** /portal · **Rol:** contacto de cliente · **Tipo:** negativo
- **Precondición:** ninguna.
- **Pasos:**
  1. Dejar vacíos «Email» y «Contraseña».
  2. Pulsar «Entrar».
- **Esperado:**
  - No se entra; se pide completar los campos o se muestra el error de acceso.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-POR-004 · Cerrar sesión del portal
- **Ruta:** /portal · **Rol:** contacto de cliente · **Tipo:** funcional
- **Precondición:** sesión iniciada en el portal.
- **Pasos:**
  1. Pulsar «Cerrar sesión».
  2. Pulsar el botón Atrás del navegador.
- **Esperado:**
  - Se vuelve a la pantalla de acceso y Atrás no muestra datos del portal.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-POR-005 · Acceso con SSO del portal
- **Ruta:** /portal · **Rol:** contacto de cliente · **Tipo:** funcional
- **Precondición:** la empresa tiene un proveedor SSO configurado para el portal (Configuración > Portal). Si no lo hay, marcar KO por falta de entorno y anotarlo.
- **Pasos:**
  1. Abrir `/portal`.
  2. Pulsar el botón «Entrar con» seguido del nombre del proveedor.
- **Esperado:**
  - Se redirige al proveedor y, al volver, se entra al portal de ese contacto.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-POR-006 · Un operador no entra por el portal
- **Ruta:** /portal · **Rol:** employee (`luis.vega`) · **Tipo:** seguridad
- **Precondición:** ninguna.
- **Pasos:**
  1. En `/portal` escribir las credenciales de `luis.vega`.
  2. Pulsar «Entrar».
- **Esperado:**
  - Se muestra «Email o contraseña incorrectos»; las cuentas internas no sirven en el portal.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-POR-007 · Un contacto de cliente no entra en la aplicación interna
- **Ruta:** /login · **Rol:** contacto de cliente · **Tipo:** seguridad
- **Precondición:** ninguna.
- **Pasos:**
  1. Abrir la pantalla de acceso de operadores.
  2. Probar el email y contraseña del contacto del portal.
- **Esperado:**
  - El acceso se rechaza con error de credenciales.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-POR-008 · Contacto desactivado no entra
- **Ruta:** /portal · **Rol:** admin y contacto · **Tipo:** seguridad
- **Precondición:** contacto con acceso activo.
- **Pasos:**
  1. Como admin, desactivar el acceso del contacto (ficha del cliente).
  2. Intentar entrar al portal con ese contacto.
- **Esperado:**
  - No se puede entrar; un contacto ya dentro pierde la sesión en su siguiente acción.
- **Resultado:** ☐ OK ☐ KO — notas:

## Idiomas del portal

### UAT-POR-009 · Idioma por defecto del portal
- **Ruta:** /portal · **Rol:** contacto de cliente · **Tipo:** i18n
- **Precondición:** navegador en castellano.
- **Pasos:**
  1. Abrir `/portal`.
- **Esperado:**
  - Textos de acceso en castellano: «Portal de cliente», «Email», «Contraseña», «Entrar».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-POR-010 · Cambiar idioma desde Mi perfil
- **Ruta:** /portal > Mi perfil > Idioma · **Rol:** contacto de cliente · **Tipo:** i18n
- **Precondición:** sesión iniciada.
- **Pasos:**
  1. Abrir «Mi perfil» y la pestaña «Idioma».
  2. Elegir otro idioma.
- **Esperado:**
  - Aparece «Idioma actualizado» y todo el portal cambia de idioma al instante.
  - Al cerrar sesión y volver a entrar el idioma se conserva.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-POR-011 · Los 8 idiomas del portal
- **Ruta:** /portal > Mi perfil > Idioma · **Rol:** contacto de cliente · **Tipo:** i18n
- **Precondición:** sesión iniciada; la empresa ofrece los 8 idiomas (de fábrica; Configuración › Idiomas › Portal).
- **Pasos:**
  1. Elegir sucesivamente español, inglés, francés, alemán, portugués, italiano, polaco y chino.
  2. En cada uno revisar menú, Inicio y Solicitudes.
- **Esperado:**
  - Los ocho idiomas están disponibles y no quedan textos en blanco ni claves tipo `portal.xxx` visibles.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-POR-012 · Idioma en la pantalla de recuperación
- **Ruta:** /portal/reset-password · **Rol:** contacto de cliente · **Tipo:** i18n
- **Precondición:** enlace de restablecimiento con idioma indicado (UAT-POR-039).
- **Pasos:**
  1. Abrir el enlace recibido en un correo del portal.
- **Esperado:**
  - La pantalla «Elige una contraseña nueva» aparece en el idioma del enlace.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-POR-092 · Solo los idiomas que ofrece la empresa (PENDIENTE 97)
- **Ruta:** /portal > Mi perfil > Idioma · **Rol:** admin, contacto de cliente · **Tipo:** i18n · funcional
- **Precondición:** con `admin`, en Configuración › Idiomas › Portal, activos solo español y francés, por defecto francés (UAT-CFG-294).
- **Pasos:**
  1. Entrar en el portal con `pedro.garcia@acme.example.com` y abrir «Mi perfil» > «Idioma».
  2. Mirar el selector de idioma.
- **Esperado:**
  - El selector solo ofrece español y francés.
  - Sin idioma elegido, el portal sale en el del navegador si es español o francés y, si no, en francés.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-POR-093 · Idioma guardado que se desactiva
- **Ruta:** /portal · **Rol:** admin, contacto de cliente · **Tipo:** i18n · funcional
- **Precondición:** el contacto tiene elegido alemán en «Mi perfil» (con los 8 activos).
- **Pasos:**
  1. Con `admin`, dejar activos solo español y francés, por defecto francés.
  2. El contacto cierra sesión y vuelve a entrar.
  3. Con el portal en francés, pedir «¿Olvidaste tu contraseña?» y mirar el correo y su enlace.
  4. Con `admin`, volver a activar alemán; el contacto vuelve a entrar.
- **Esperado:**
  - Paso 2: el portal sale en francés (el de por defecto), no en alemán ni en el del navegador.
  - Paso 3: el correo y la pantalla del enlace salen en francés.
  - Paso 4: vuelve a salir en alemán (su elección se conservaba).
- **Resultado:** ☐ OK ☐ KO — notas:

## Navegación y secciones del portal

### UAT-POR-013 · Inicio del portal
- **Ruta:** /portal > Inicio · **Rol:** contacto de cliente · **Tipo:** funcional
- **Precondición:** el cliente tiene proyectos y solicitudes.
- **Pasos:**
  1. Abrir «Inicio».
- **Esperado:**
  - Resumen del cliente (proyectos, solicitudes abiertas) solo de su empresa; cada indicador abre su sección.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-POR-014 · Crear una solicitud desde el portal
- **Ruta:** /portal > Solicitudes · **Rol:** contacto de cliente · **Tipo:** funcional
- **Precondición:** sesión iniciada.
- **Pasos:**
  1. Abrir «Solicitudes» y crear una nueva con asunto y descripción.
  2. Guardar.
- **Esperado:**
  - La solicitud aparece en la lista del portal.
  - En la aplicación interna, el equipo la ve como ticket con ese cliente.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-POR-015 · Solicitud sin asunto
- **Ruta:** /portal > Solicitudes · **Rol:** contacto de cliente · **Tipo:** negativo
- **Precondición:** sesión iniciada.
- **Pasos:**
  1. Intentar guardar una solicitud sin asunto.
- **Esperado:**
  - Se bloquea con aviso de campo obligatorio y no se crea nada.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-POR-016 · Mensajes con el equipo
- **Ruta:** /portal > Mensajes · **Rol:** contacto de cliente · **Tipo:** funcional
- **Precondición:** sesión iniciada.
- **Pasos:**
  1. Abrir «Mensajes» y enviar un mensaje.
  2. Como `ana.torres@example.com` abrir el mismo hilo en la aplicación interna y responder.
  3. Volver al portal.
- **Esperado:**
  - El mensaje del cliente llega al equipo y la respuesta aparece en el portal.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-POR-017 · Hoja de ruta
- **Ruta:** /portal > Hoja de ruta · **Rol:** contacto de cliente · **Tipo:** funcional
- **Precondición:** proyecto con hitos visibles al cliente.
- **Pasos:**
  1. Abrir «Hoja de ruta».
- **Esperado:**
  - Se ven solo los hitos publicados al cliente, sin notas internas ni costes internos.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-POR-018 · Facturas
- **Ruta:** /portal > Facturas · **Rol:** contacto de cliente · **Tipo:** funcional
- **Precondición:** cliente con facturas emitidas.
- **Pasos:**
  1. Abrir «Facturas» y revisar las pestañas «Cobro», «Previsión» y «Revisión».
  2. Pulsar «PDF» en una factura.
  3. Comparar con las facturas de ese cliente en la aplicación interna.
- **Esperado:**
  - «Pendiente de pago», «Vencido» y «Pagado este año» coinciden con la aplicación interna; las vencidas dicen «Vencida hace N días».
  - El PDF se descarga.
  - Solo salen facturas emitidas de ese cliente: ni borradores ni facturas de otro.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-POR-019 · Pruebas de aceptación del cliente
- **Ruta:** /portal > Pruebas de aceptación · **Rol:** contacto de cliente · **Tipo:** funcional
- **Precondición:** sesión de pruebas de aceptación compartida con el cliente.
- **Pasos:**
  1. Abrir «Pruebas de aceptación».
  2. Marcar un caso como correcto y otro como fallido con comentario.
- **Esperado:**
  - El resultado se guarda y es visible para el equipo en la aplicación interna.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-POR-020 · Aprobaciones y votaciones
- **Ruta:** /portal > Aprobaciones y Votaciones · **Rol:** contacto de cliente · **Tipo:** funcional
- **Precondición:** hay una aprobación y una votación abiertas para el cliente.
- **Pasos:**
  1. Abrir «Aprobaciones», pulsar «Aprobar» en una pendiente, escribir nombre y cargo de quien firma, marcar «Firmo esta decisión…» y confirmar.
  2. Abrir «Votación de peticiones» y pulsar el voto de una petición; volver a pulsarlo.
  3. Mirar una petición ya hecha.
- **Esperado:**
  - La aprobación pasa de «Pendientes» a «Historial» con «firmada por» y su nombre.
  - El primer clic suma un voto y el segundo lo quita: nunca cuenta más de uno por persona.
  - En una petición hecha el botón de voto está deshabilitado.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-POR-021 · Base de conocimiento, Estadísticas y Estado del servicio
- **Ruta:** /portal · **Rol:** contacto de cliente · **Tipo:** funcional
- **Precondición:** artículos publicados al cliente.
- **Pasos:**
  1. Abrir «Base de conocimiento» y buscar un artículo.
  2. Abrir «Estadísticas».
  3. Abrir «Estado del servicio».
- **Esperado:**
  - Solo se muestran artículos publicados para clientes; las estadísticas y el estado son de su cuenta.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-POR-022 · Asistente del portal y Soporte
- **Ruta:** /portal > icono «Abrir el asistente» (barra superior), Soporte · **Rol:** contacto de cliente · **Tipo:** funcional
- **Precondición:** funciones activas para la empresa.
- **Pasos:**
  1. Pulsar el icono del asistente y preguntar «¿cuántas incidencias tuvimos este mes?».
  2. Abrir «Soporte» y mirar las pestañas.
  3. Pedir al asistente algo del catálogo y pulsar «Sí, pedirlo».
- **Esperado:**
  - La respuesta usa solo datos del cliente. En el menú no hay «Pregunta a tu cuenta» y no hay burbuja flotante.
  - Soporte tiene Mis tickets, Base de conocimiento, Comunicados y Chat en vivo (sin «Asistente»).
  - La solicitud genera su ticket, con su código en el asistente.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-POR-023 · Aislamiento entre empresas
- **Ruta:** /portal · **Rol:** contacto de cliente · **Tipo:** seguridad
- **Precondición:** dos contactos de empresas distintas.
- **Pasos:**
  1. Entrar con el primero y anotar el título de una solicitud suya.
  2. Entrar con el segundo.
  3. Buscar esa solicitud en «Solicitudes» y «Mensajes».
- **Esperado:**
  - El segundo contacto no ve nada de la primera empresa.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-POR-094 · Un usuario del portal no recibe proyectos de otra empresa (PENDIENTE 108)
- **Ruta:** API `POST /api/v1/portal/clients` y `PATCH /api/v1/portal/clients/{id}` · **Rol:** administrador · **Tipo:** seguridad
- **Precondición:** dos empresas con un proyecto cada una; anotar el código del proyecto de la segunda (la pantalla
  de alta solo ofrece los de la propia empresa, por eso se prueba con la API).
- **Pasos:**
  1. Con la sesión de la primera empresa, crear un usuario del portal con un proyecto propio y el de la segunda.
  2. Crear el usuario solo con el proyecto propio y editarlo añadiendo el de la segunda.
- **Esperado:**
  - El alta responde 400 «Proyecto no encontrado» y no crea el usuario.
  - La edición responde 404 «Proyecto no encontrado» y el usuario sigue solo con su proyecto.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-POR-024 · Sesión caducada en el portal
- **Ruta:** /portal · **Rol:** contacto de cliente · **Tipo:** negativo
- **Precondición:** sesión iniciada.
- **Pasos:**
  1. Esperar a que caduque la sesión o cerrarla desde otra pestaña.
  2. Pulsar cualquier sección.
- **Esperado:**
  - Se pide volver a entrar; no se muestran errores técnicos.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-POR-085 · La ayuda del portal
- **Ruta:** /portal, /portal/ayuda · **Rol:** cliente y anónimo · **Tipo:** funcional
- **Precondición:** Una persona con acceso al portal.
- **Pasos:**
  1. Sin entrar, pulsar «Ayuda» en la pantalla de entrada del portal.
  2. Entrar, abrir «Facturas» y pulsar «Ayuda».
  3. Cambiar el portal a alemán y volver a abrir la ayuda.
  4. Escribir en la dirección `/portal/ayuda/admin-seguridad`.
- **Esperado:**
  - Se abre en otra pestaña; desde «Facturas», la página de documentos y facturas. Solo hay páginas para el cliente.
  - En alemán, la ayuda sale en inglés y el botón «Volver al portal», en alemán.
  - La página interna dice que no existe.
- **Resultado:** ☐ OK ☐ KO — notas:

## Documentos y firma externa

### UAT-POR-025 · Ver y descargar documentos
- **Ruta:** /portal > Documentos · **Rol:** contacto de cliente · **Tipo:** funcional
- **Precondición:** documentos compartidos con el cliente.
- **Pasos:**
  1. Abrir «Documentos».
  2. Descargar uno.
- **Esperado:**
  - Solo se listan los compartidos con su empresa y la descarga funciona.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-POR-026 · Firmar un documento
- **Ruta:** /portal > Documentos > Documentos por firmar · **Rol:** contacto de cliente · **Tipo:** funcional
- **Precondición:** documento pendiente de firma del cliente y certificado de firma configurado (Configuración > Firma).
- **Pasos:**
  1. En «Documentos por firmar» pulsar «Firmar».
  2. En «Firmar documento» escribir «Cargo / Función».
  3. Leer «Firma con certificado PDF» y pulsar «Firmar».
- **Esperado:**
  - Mensaje de documento firmado y el documento pasa a «Firmado».
  - Se ofrece el PDF certificado y el certificado de firma para descargar.
  - En la aplicación interna el documento figura como firmado con fecha y firmante.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-POR-027 · Firmar dos veces
- **Ruta:** /portal > Documentos · **Rol:** contacto de cliente · **Tipo:** negativo
- **Precondición:** documento ya firmado.
- **Pasos:**
  1. Intentar firmar de nuevo (otra pestaña con la lista antigua).
- **Esperado:**
  - Se rechaza indicando que el documento ya está firmado; no se genera un segundo PDF.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-POR-028 · Firma sin certificado configurado
- **Ruta:** /portal > Documentos · **Rol:** contacto de cliente · **Tipo:** negativo
- **Precondición:** la empresa no tiene certificado de firma.
- **Pasos:**
  1. Intentar firmar un documento.
- **Esperado:**
  - Se informa de que no se puede firmar sin certificado; el documento sigue pendiente.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-POR-029 · Firma electrónica externa por sobre (proveedor de firma)
- **Ruta:** /esign · **Rol:** pm (`ana.torres@example.com`) · **Tipo:** auditoría
- **Precondición:** proveedor de firma configurado en Configuración > Firma (si no, anotar como no ejecutable).
- **Pasos:**
  1. Crear un sobre con un firmante externo y enviarlo.
  2. Marcar manualmente al firmante como firmado.
  3. Consultar la auditoría.
- **Esperado:**
  - El sobre pasa a firmado y la auditoría registra envío y firma con autor y fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

## Encuestas externas

### UAT-POR-030 · Responder una encuesta de satisfacción
- **Ruta:** /portal > Encuestas · **Rol:** contacto de cliente · **Tipo:** funcional
- **Precondición:** encuesta enviada al contacto.
- **Pasos:**
  1. Abrir «Encuestas» y la encuesta pendiente.
  2. En «Puntúa cada aspecto» dar notas y responder «¿Recomendarías el servicio?».
  3. Enviar.
- **Esperado:**
  - Aparece «Gracias por tu feedback» y la respuesta se refleja en el NPS interno del cliente.
  - Antes de contestar se lee que la respuesta no es anónima: se guarda con su nombre.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-POR-031 · Encuesta ya respondida
- **Ruta:** /portal > Encuestas · **Rol:** contacto de cliente · **Tipo:** negativo
- **Precondición:** encuesta ya contestada.
- **Pasos:**
  1. Abrir «Encuestas» y buscar la encuesta en «Respondidas».
  2. Enviar de nuevo la respuesta por la API (`POST /api/v1/portal/surveys/{id}/respond`).
- **Esperado:**
  - En pantalla solo se puede consultar lo respondido: no hay botón de enviar.
  - La API la rechaza por ya respondida y la respuesta original no cambia.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-POR-032 · Encuesta inexistente
- **Ruta:** /portal > Encuestas · **Rol:** contacto de cliente · **Tipo:** negativo
- **Precondición:** sesión de portal y el identificador de una encuesta de otro cliente.
- **Pasos:**
  1. Enviar por la API una respuesta a una encuesta que no existe y a otra de un cliente distinto.
- **Esperado:**
  - Las dos dan el mismo error, «encuesta no encontrada»: no se distingue la ajena de la inexistente.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-POR-033 · Resultados NPS en la aplicación interna
- **Ruta:** /nps · **Rol:** pm (`ana.torres@example.com`) · **Tipo:** auditoría
- **Precondición:** UAT-POR-030 hecho.
- **Pasos:**
  1. Abrir NPS y la ficha del cliente.
- **Esperado:**
  - La respuesta consta con puntuación y fecha, y mejora el resumen del cliente.
- **Resultado:** ☐ OK ☐ KO — notas:

## Perfil y seguridad del portal

### UAT-POR-034 · Editar el perfil
- **Ruta:** /portal > Mi perfil > Perfil · **Rol:** contacto de cliente · **Tipo:** funcional
- **Precondición:** sesión iniciada.
- **Pasos:**
  1. Cambiar el teléfono y guardar.
- **Esperado:**
  - El cambio se guarda y se ve al recargar.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-POR-035 · Apariencia
- **Ruta:** /portal > Mi perfil > Apariencia · **Rol:** contacto de cliente · **Tipo:** funcional
- **Precondición:** sesión iniciada.
- **Pasos:**
  1. Cambiar el tema (claro u oscuro).
- **Esperado:**
  - El tema cambia y se mantiene al recargar.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-POR-036 · Cambiar la contraseña
- **Ruta:** /portal > Mi perfil > Seguridad · **Rol:** contacto de cliente · **Tipo:** funcional
- **Precondición:** sesión iniciada.
- **Pasos:**
  1. Introducir contraseña actual y una nueva válida.
  2. Guardar, cerrar sesión y entrar con la nueva.
- **Esperado:**
  - La nueva contraseña funciona y la antigua ya no.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-POR-037 · Contraseña nueva que incumple las reglas
- **Ruta:** /portal > Mi perfil > Seguridad · **Rol:** contacto de cliente · **Tipo:** negativo
- **Precondición:** sesión iniciada.
- **Pasos:**
  1. Probar una contraseña demasiado corta o repetida de la anterior.
- **Esperado:**
  - Se muestran las reglas incumplidas y no se cambia.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-POR-038 · Cambio forzado de contraseña
- **Ruta:** /portal · **Rol:** admin y contacto · **Tipo:** seguridad
- **Precondición:** ficha del cliente con contacto con acceso.
- **Pasos:**
  1. Como admin, forzar el restablecimiento de contraseña del contacto.
  2. Intentar entrar con la contraseña antigua.
- **Esperado:**
  - Se exige establecer una nueva contraseña antes de usar el portal, y la acción queda en auditoría.
- **Resultado:** ☐ OK ☐ KO — notas:

## Recuperación de contraseña del portal

### UAT-POR-039 · Pedir el enlace
- **Ruta:** /portal · **Rol:** contacto de cliente · **Tipo:** funcional
- **Precondición:** correo de salida configurado (o buzón de pruebas).
- **Pasos:**
  1. Pulsar «¿Olvidaste tu contraseña?».
  2. Escribir el email y pulsar «Enviar enlace».
- **Esperado:**
  - Mensaje de envío y llega un correo con enlace.
  - Hay opción «Volver al acceso».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-POR-040 · Email inexistente al recuperar
- **Ruta:** /portal · **Rol:** anónimo · **Tipo:** seguridad
- **Precondición:** ninguna.
- **Pasos:**
  1. Pedir enlace con un email que no existe.
- **Esperado:**
  - Se muestra el mismo mensaje que con uno válido; no revela si la cuenta existe.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-POR-041 · Elegir contraseña nueva
- **Ruta:** /portal/reset-password · **Rol:** contacto de cliente · **Tipo:** funcional
- **Precondición:** enlace válido (UAT-POR-039).
- **Pasos:**
  1. Abrir el enlace.
  2. En «Elige una contraseña nueva» escribir una que cumpla las reglas mostradas.
  3. Pulsar «Guardar contraseña».
- **Esperado:**
  - Se confirma el cambio y se puede entrar con la nueva.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-POR-042 · Enlace usado o caducado
- **Ruta:** /portal/reset-password · **Rol:** contacto de cliente · **Tipo:** negativo
- **Precondición:** enlace ya usado.
- **Pasos:**
  1. Abrir de nuevo el mismo enlace y enviar.
- **Esperado:**
  - Mensaje «El enlace para restablecer la contraseña no es válido, ya se usó o ha caducado».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-POR-043 · Enlace incompleto
- **Ruta:** /portal/reset-password · **Rol:** anónimo · **Tipo:** negativo
- **Precondición:** ninguna.
- **Pasos:**
  1. Abrir `/portal/reset-password` sin parámetros.
- **Esperado:**
  - Aparece «El enlace está incompleto o ha caducado. Pide uno nuevo.».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-POR-044 · Mismo email en varias empresas
- **Ruta:** /portal · **Rol:** contacto de cliente · **Tipo:** funcional
- **Precondición:** el mismo email es contacto en dos empresas.
- **Pasos:**
  1. Pedir el enlace con ese email.
- **Esperado:**
  - Se muestra la nota de que se aplicará a todas las empresas donde exista; cada una conserva sus datos separados.
- **Resultado:** ☐ OK ☐ KO — notas:

## Alta de acceso al portal (operador)

### UAT-POR-045 · Dar acceso al portal a un contacto
- **Ruta:** ficha del cliente · **Rol:** admin · **Tipo:** funcional
- **Precondición:** cliente con un contacto sin acceso.
- **Pasos:**
  1. En el contacto pulsar «Dar acceso al portal».
  2. En «Contraseña inicial» dejar «Invitar por correo al titular para que elija su contraseña (recomendado)» y pulsar «Crear acceso».
  3. Abrir como el contacto el enlace del correo y elegir contraseña.
- **Esperado:**
  - Aparece «Acceso al portal creado» y al contacto le llega un enlace de un solo uso; nadie del equipo ve su contraseña. Tras elegirla puede entrar (UAT-POR-001).
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-POR-046 · Contraseña corta al crear el acceso
- **Ruta:** ficha del cliente · **Rol:** admin · **Tipo:** negativo
- **Precondición:** contacto sin acceso.
- **Pasos:**
  1. En «Contraseña inicial» elegir «Ponerla a mano», escribir una contraseña más corta que el mínimo de la empresa y pulsar «Crear acceso».
- **Esperado:**
  - Se rechaza junto al campo, diciendo cuántos caracteres pide la empresa, y no se crea el acceso.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-POR-047 · Permiso para dar acceso al portal
- **Ruta:** ficha del cliente · **Rol:** employee (`luis.vega`) · **Tipo:** seguridad
- **Precondición:** ninguna.
- **Pasos:**
  1. Abrir la ficha del cliente.
- **Esperado:**
  - No aparece la acción de dar acceso o, si se llama a la API, se devuelve 403.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-POR-048 · Auditoría de accesos al portal
- **Ruta:** /grc > Registro de auditoría · **Rol:** admin · **Tipo:** auditoría
- **Precondición:** UAT-POR-045 y UAT-POR-038 hechos.
- **Pasos:**
  1. Buscar los eventos recientes del cliente.
- **Esperado:**
  - Constan la creación del acceso y el restablecimiento forzado con autor y hora, sin guardar contraseñas.
- **Resultado:** ☐ OK ☐ KO — notas:

## Vista pública y auditor externo

### UAT-POR-049 · Vista pública de proyecto
- **Ruta:** /portal/view/:token · **Rol:** anónimo · **Tipo:** funcional
- **Precondición:** enlace de seguimiento creado en «Portal de clientes» (UAT-CLI-146).
- **Pasos:**
  1. Abrir el enlace en una ventana privada.
- **Esperado:**
  - Se ve el estado del proyecto en solo lectura, sin datos internos ni menú de la aplicación.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-POR-050 · Enlace público inválido o revocado
- **Ruta:** /portal/view/:token · **Rol:** anónimo · **Tipo:** negativo
- **Precondición:** enlace revocado.
- **Pasos:**
  1. Revocar el enlace desde el proyecto y abrirlo.
  2. Abrir un enlace con el token inventado.
- **Esperado:**
  - Las dos veces: «Enlace no válido» y «Este enlace ha expirado o no existe.», sin nombre ni código del proyecto.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-POR-051 · Acceso de auditor externo
- **Ruta:** /auditoria-externa/:token · **Rol:** auditor externo · **Tipo:** funcional
- **Precondición:** enlace de auditor generado desde Auditorías.
- **Pasos:**
  1. Abrir el enlace.
  2. Recorrer las evidencias disponibles.
- **Esperado:**
  - Solo lectura, limitado al alcance concedido, sin opciones de editar.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-POR-052 · Enlace de auditor caducado o manipulado
- **Ruta:** /auditor/:token · **Rol:** auditor externo · **Tipo:** seguridad
- **Precondición:** enlace caducado.
- **Pasos:**
  1. Abrir el enlace caducado y uno con el token alterado.
- **Esperado:**
  - En los dos: «Enlace no válido» y «El enlace ha caducado, se ha revocado o no existe. Pide uno nuevo a la empresa.», sin datos de la auditoría ni de la empresa.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-POR-053 · Auditoría de accesos del auditor
- **Ruta:** /grc > Registro de auditoría · **Rol:** admin · **Tipo:** auditoría
- **Precondición:** UAT-POR-051 hecho.
- **Pasos:**
  1. Buscar los accesos externos recientes.
- **Esperado:**
  - Consta cada acceso del auditor con fecha y recurso consultado.
- **Resultado:** ☐ OK ☐ KO — notas:

## Portal del proveedor

### UAT-POR-054 · Entrar al portal del proveedor
- **Ruta:** /supplier-portal · **Rol:** subcontractor con acceso de portal · **Tipo:** funcional
- **Precondición:** subcontratista dado de alta como contacto del portal del proveedor.
- **Pasos:**
  1. Iniciar sesión con ese usuario y abrir el portal del proveedor.
- **Esperado:**
  - Se ve la pantalla con paquetes de trabajo, servicios, informes, consumo y extractos de su proveedor.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-POR-055 · Paquetes de trabajo
- **Ruta:** /supplier-portal · **Rol:** subcontractor · **Tipo:** funcional
- **Precondición:** paquetes asignados al proveedor.
- **Pasos:**
  1. Abrir la pestaña «Paquetes de trabajo».
  2. Comparar con la pestaña «Paquetes de trabajo» de su ficha en `/subcontractors`.
- **Esperado:**
  - Cada paquete muestra su estado, su avance y, si los tiene, los criterios de aceptación; los aceptados dicen «aceptado el» con su fecha.
  - Son los mismos que en su ficha; ninguno de otro proveedor. Sin paquetes: «Sin paquetes de trabajo».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-POR-056 · Servicios y SLA
- **Ruta:** /supplier-portal · **Rol:** subcontractor · **Tipo:** funcional
- **Precondición:** servicios con SLA contratados.
- **Pasos:**
  1. Abrir la pestaña «Servicios».
  2. Pulsar «Ver SLA» en un servicio.
- **Esperado:**
  - El servicio muestra sus horas de respuesta y de resolución y el objetivo en %.
  - El SLA muestra «Resueltos», «Cumplimiento», «Respuesta en plazo» y «Resolución en plazo», con las mismas cifras que la ficha interna.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-POR-057 · Subir un informe
- **Ruta:** /supplier-portal · **Rol:** subcontractor · **Tipo:** funcional
- **Precondición:** contacto del portal de un proveedor activo, con al menos un paquete o un servicio abierto.
- **Pasos:**
  1. En la pestaña «Informes» pulsar «Subir informe o evidencia».
  2. Elegir el tipo y el paquete o servicio, escribir el resumen y adjuntar un fichero en «Evidencias (ficheros)».
  3. Pulsar «Enviar».
- **Esperado:**
  - Aparece «Enviado: tu responsable lo revisará» y el informe queda en la lista con su adjunto.
  - El responsable interno recibe un aviso y lo ve en la ficha del proveedor.
  - Con el proveedor suspendido se avisa «puedes consultar, pero no subir nada».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-POR-058 · Informe incompleto
- **Ruta:** /supplier-portal · **Rol:** subcontractor · **Tipo:** negativo
- **Precondición:** sesión iniciada.
- **Pasos:**
  1. Abrir «Subir informe o evidencia» y dejar el resumen vacío.
  2. Escribir el resumen y no elegir paquete ni servicio.
- **Esperado:**
  - En los dos casos «Enviar» está deshabilitado y no se crea ningún informe.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-POR-059 · Consumo y extractos
- **Ruta:** /supplier-portal · **Rol:** subcontractor · **Tipo:** funcional
- **Precondición:** consumo y extractos del proveedor.
- **Pasos:**
  1. Abrir la pestaña «Consumo» y mirar el periodo.
  2. Abrir la pestaña «Estados de cuenta».
- **Esperado:**
  - El consumo muestra por contrato cantidad, importe, créditos por SLA, bonus y esperado, en la moneda del contrato.
  - Cada estado muestra periodo, esperado, factura y diferencia, y los disputados su motivo.
  - Las cifras coinciden con su ficha interna; ninguna es de otro proveedor. La consulta queda en la auditoría.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-POR-060 · Subcontratista sin marca de portal
- **Ruta:** /supplier-portal · **Rol:** subcontractor sin acceso de portal · **Tipo:** seguridad
- **Precondición:** subcontratista no dado de alta como contacto del portal.
- **Pasos:**
  1. Abrir `/supplier-portal`.
- **Esperado:**
  - «No tienes acceso al portal del proveedor» y «Lo concede tu responsable en la empresa, en la ficha de tu proveedor.».
  - En la API, todas las rutas devuelven 403 salvo la consulta de estado (`/supplier-portal/me`), que indica que no está habilitado.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-POR-061 · Otros roles no entran al portal del proveedor
- **Ruta:** /supplier-portal · **Rol:** admin, pm y employee · **Tipo:** seguridad
- **Precondición:** ninguna.
- **Pasos:**
  1. Abrir `/supplier-portal` con cada rol.
- **Esperado:**
  - «Acceso denegado» en los tres: la pantalla solo es del rol subcontratista, aunque quien entra sea administrador.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-POR-062 · Aislamiento entre proveedores
- **Ruta:** /supplier-portal · **Rol:** subcontractor · **Tipo:** seguridad
- **Precondición:** dos proveedores con informes.
- **Pasos:**
  1. Entrar con el primero y anotar un informe, un paquete y un estado de cuenta.
  2. Entrar con el segundo y revisar las mismas pestañas.
  3. Con la sesión del segundo, pedir por la API el SLA de un servicio y el adjunto de un informe del primero.
- **Esperado:**
  - El segundo no ve nada de lo anotado.
  - La API responde que no existe, sin dar el nombre del otro proveedor.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-POR-063 · Auditoría del portal del proveedor
- **Ruta:** /grc > Registro de auditoría · **Rol:** admin · **Tipo:** auditoría
- **Precondición:** UAT-POR-057 hecho.
- **Pasos:**
  1. Filtrar por el usuario del proveedor y la fecha del envío.
- **Esperado:**
  - Constan la creación del informe, la de su adjunto y cada apertura del adjunto, con persona, proveedor, fecha y hora.
- **Resultado:** ☐ OK ☐ KO — notas:

## Subcontratistas

### UAT-POR-064 · Alta de un subcontratista
- **Ruta:** /subcontractors · **Rol:** admin · **Tipo:** funcional
- **Precondición:** ninguna.
- **Pasos:**
  1. Pulsar «Nuevo subcontratista», elegir «Persona (freelance)» y rellenar sus datos, el responsable interno y la fecha de fin de acceso.
  2. Guardar y anotar la contraseña temporal si aparece.
  3. Abrir su ficha.
- **Esperado:**
  - Aparece en la lista como «Activo», con código propio.
  - La contraseña temporal se enseña una sola vez.
  - La ficha muestra la persona con su fecha de fin de acceso.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-POR-065 · Menú limitado del subcontratista
- **Ruta:** / · **Rol:** subcontractor · **Tipo:** seguridad
- **Precondición:** subcontratista con sesión.
- **Pasos:**
  1. Entrar y revisar el menú.
  2. Escribir la ruta de una pantalla interna a mano (por ejemplo `/finance`).
- **Esperado:**
  - Solo ve lo permitido para su rol; las rutas internas están denegadas.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-POR-066 · Acceso caducado
- **Ruta:** / · **Rol:** subcontractor · **Tipo:** seguridad
- **Precondición:** subcontratista con caducidad pasada.
- **Pasos:**
  1. Intentar entrar tras la fecha de caducidad (o tras la tarea diaria de caducidad de externos, ver UAT-FON).
- **Esperado:**
  - Se rechaza el acceso y la sesión activa deja de valer.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-POR-067 · Desactivar subcontratista
- **Ruta:** /subcontractors · **Rol:** admin · **Tipo:** auditoría
- **Precondición:** subcontratista activo.
- **Pasos:**
  1. En la ficha del subcontratista, pestaña «Personas», pulsar desactivar en la persona y confirmar.
  2. Intentar entrar con su cuenta.
  3. Buscar el cambio en el registro de auditoría.
- **Esperado:**
  - La persona queda como «Inactivo» y no puede iniciar sesión.
  - Las horas y el coste que ya tenía no cambian.
  - La baja consta en la auditoría con quién y cuándo.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-POR-068 · Permiso de gestión de subcontratistas
- **Ruta:** /subcontractors · **Rol:** employee (`luis.vega`) · **Tipo:** seguridad
- **Precondición:** ninguna.
- **Pasos:**
  1. Abrir `/subcontractors`.
- **Esperado:**
  - «Acceso denegado»; «Subcontratistas» no está en su menú y no se carga ningún dato.
- **Resultado:** ☐ OK ☐ KO — notas:

## Formularios públicos

### UAT-POR-069 · Crear un formulario público
- **Ruta:** /settings/public-forms · **Rol:** admin · **Tipo:** funcional
- **Precondición:** ninguna.
- **Pasos:**
  1. Crear un formulario con nombre y campos y activarlo.
  2. Copiar el enlace público.
- **Esperado:**
  - El formulario aparece activo con su enlace.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-POR-070 · Enviar el formulario sin sesión
- **Ruta:** /intake/:token · **Rol:** anónimo · **Tipo:** funcional
- **Precondición:** UAT-POR-069 hecho.
- **Pasos:**
  1. Abrir el enlace en una ventana privada.
  2. Rellenar los campos y pulsar «Enviar solicitud».
- **Esperado:**
  - Aparece «Solicitud enviada» con una referencia y se crea el ticket correspondiente visible para el equipo.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-POR-071 · Campos obligatorios vacíos
- **Ruta:** /intake/:token · **Rol:** anónimo · **Tipo:** negativo
- **Precondición:** formulario activo con campos obligatorios.
- **Pasos:**
  1. Pulsar «Enviar solicitud» sin rellenar.
- **Esperado:**
  - Se marcan los campos obligatorios y no se envía nada.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-POR-072 · Formulario desactivado o inexistente
- **Ruta:** /intake/:token · **Rol:** anónimo · **Tipo:** negativo
- **Precondición:** formulario desactivado.
- **Pasos:**
  1. Desactivar el formulario y abrir su enlace.
  2. Abrir un enlace con un token inventado.
- **Esperado:**
  - Ambos muestran «Formulario no disponible».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-POR-073 · Fallo al enviar y reintento
- **Ruta:** /intake/:token · **Rol:** anónimo · **Tipo:** negativo
- **Precondición:** formulario activo.
- **Pasos:**
  1. Cortar la red y pulsar «Enviar solicitud».
  2. Restablecer la red y pulsar «Reintentar».
- **Esperado:**
  - Primero «No se pudo enviar la solicitud.»; después se envía correctamente y no queda duplicada.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-POR-074 · API pública del formulario
- **Ruta:** `http://localhost:8080/api/v1/forms/public/{token}` · **Rol:** anónimo · **Tipo:** funcional
- **Precondición:** token del formulario activo.
- **Pasos:**
  1. Ejecutar `curl http://localhost:8080/api/v1/forms/public/<token>`.
  2. Ejecutar `curl -X POST .../forms/public/<token>/submit` con los campos en JSON.
- **Esperado:**
  - El GET devuelve 200 con la definición del formulario; el POST devuelve 200 con ok verdadero, mensaje y referencia.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-POR-075 · API con token inexistente
- **Ruta:** `.../forms/public/{token}` · **Rol:** anónimo · **Tipo:** negativo
- **Precondición:** ninguna.
- **Pasos:**
  1. Ejecutar el GET con un token inventado.
- **Esperado:**
  - 404 con «Formulario no encontrado o inactivo».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-POR-076 · Límite de envíos por minuto
- **Ruta:** `.../forms/public/{token}/submit` · **Rol:** anónimo · **Tipo:** seguridad
- **Precondición:** formulario activo.
- **Pasos:**
  1. Lanzar 11 envíos seguidos en menos de un minuto desde la misma dirección.
- **Esperado:**
  - A partir del undécimo, 429 por exceso de peticiones.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-POR-077 · Permiso para gestionar formularios públicos
- **Ruta:** /settings/public-forms · **Rol:** employee (`luis.vega`) · **Tipo:** seguridad
- **Precondición:** ninguna.
- **Pasos:**
  1. Abrir la pantalla.
- **Esperado:**
  - «Acceso denegado»; «Formularios públicos» no está en su configuración.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-POR-078 · Auditoría del formulario público
- **Ruta:** /grc > Registro de auditoría · **Rol:** admin · **Tipo:** auditoría
- **Precondición:** UAT-POR-069 y 070 hechos.
- **Pasos:**
  1. Buscar la creación del formulario y el ticket generado.
- **Esperado:**
  - Consta la creación; el ticket muestra origen formulario público y no guarda más datos personales de los enviados.
- **Resultado:** ☐ OK ☐ KO — notas:

## Restablecimiento de contraseña de operadores

### UAT-POR-079 · Pedir restablecimiento desde el acceso interno
- **Ruta:** /login · **Rol:** employee · **Tipo:** funcional
- **Precondición:** correo de salida configurado.
- **Pasos:**
  1. Pulsar «¿Olvidaste tu contraseña?» y escribir el email.
- **Esperado:**
  - Mensaje «Si la cuenta existe, recibirás un email con instrucciones.».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-POR-080 · Establecer nueva contraseña
- **Ruta:** /reset-password · **Rol:** employee · **Tipo:** funcional
- **Precondición:** enlace recibido.
- **Pasos:**
  1. Abrir el enlace, escribir «Nueva contraseña» y pulsar «Actualizar contraseña».
- **Esperado:**
  - «Contraseña actualizada correctamente.» y se puede entrar con la nueva.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-POR-081 · Enlace inválido
- **Ruta:** /reset-password · **Rol:** anónimo · **Tipo:** negativo
- **Precondición:** ninguna.
- **Pasos:**
  1. Abrir `/reset-password` sin token o con uno inventado.
- **Esperado:**
  - «El enlace de restablecimiento es inválido o está incompleto.».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-POR-082 · Auditoría del restablecimiento
- **Ruta:** /grc > Registro de auditoría · **Rol:** admin · **Tipo:** auditoría
- **Precondición:** UAT-POR-080 hecho.
- **Pasos:**
  1. Buscar el evento.
- **Esperado:**
  - Consta el cambio de contraseña con usuario y hora, sin la contraseña.
- **Resultado:** ☐ OK ☐ KO — notas:

## Tickets resueltos en el portal

### UAT-POR-083 · Responder a un ticket resuelto lo reabre
- **Ruta:** /portal > Soporte · **Rol:** contacto de cliente · **Tipo:** funcional
- **Precondición:** un ticket suyo en «Resuelto»; en Ajustes, «Entrada — una respuesta reabre un ticket resuelto» activado.
- **Pasos:**
  1. Abrir el ticket, escribir en «Tu respuesta» que sigue fallando y enviar.
  2. Como agente, abrir el ticket y mirar su historial.
  3. Desactivar el ajuste, resolver otra vez y repetir el paso 1.
  4. Cortar la red, escribir otra respuesta y enviar.
- **Esperado:**
  - El ticket vuelve a «En progreso», igual que al contestar por correo; el cambio sale en el historial y en la auditoría.
  - Con el ajuste desactivado la respuesta se guarda y el ticket sigue resuelto.
  - Si el envío falla sale el aviso y el texto escrito sigue en el campo; solo se vacía al enviarse.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-POR-084 · Valorar un ticket resuelto
- **Ruta:** /portal > Soporte · **Rol:** contacto de cliente · **Tipo:** funcional
- **Precondición:** un ticket suyo en «Resuelto», sin cerrar.
- **Pasos:**
  1. Ver en la lista «Valora la atención recibida», abrir el ticket y pulsar una nota.
- **Esperado:**
  - Se agradece la valoración, la nota queda en el ticket y este pasa a «Cerrado». En un ticket abierto o reabierto no se pide valoración.
- **Resultado:** ☐ OK ☐ KO — notas:

## Todo se abre, se edita y se enlaza

### UAT-POR-086 · Leer antes de firmar y abrir cada elemento
- **Ruta:** /portal · **Rol:** contacto de cliente · **Tipo:** funcional
- **Precondición:** Una aprobación pendiente y otra firmada, hitos, entregables con y sin descripción, y una incidencia de pruebas.
- **Pasos:**
  1. Abrir la aprobación pendiente y leerla entera; abrir la firmada.
  2. En «Hoja de ruta» abrir un hito y un entregable.
  3. En «Pruebas de aceptación» mirar el estado de la incidencia.
  4. Abrir una petición propia y decidir desde ella.
- **Esperado:**
  - La solicitud dice quién la pidió; la firmada, además, quién la aprobó.
  - El entregable enseña fechas y descripción; sin ella, «El equipo no ha añadido una descripción». El hito enseña fechas, sin descripción.
  - La incidencia enseña su estado real.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-POR-087 · Nada interno ni ajeno a la vista
- **Ruta:** /portal · **Rol:** contacto de cliente · **Tipo:** seguridad
- **Precondición:** Un hito con una descripción interna e incidencias propias y de otra persona de la misma empresa.
- **Pasos:**
  1. Abrir el hito y mirar también la respuesta del servidor.
  2. En «Estado del servicio» pulsar una incidencia propia y buscar cómo abrir la de otra persona.
- **Esperado:**
  - La descripción del hito no llega al navegador.
  - La propia se abre en «Soporte»; la ajena sale en texto, sin enlace.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-POR-088 · El proveedor corrige o retira su informe
- **Ruta:** /supplier-portal · **Rol:** subcontractor · **Tipo:** negativo
- **Precondición:** Un informe enviado sin revisar, otro revisado.
- **Pasos:**
  1. Pulsar «Corregir» en el primero, cambiar el resumen y guardar.
  2. Pulsar «Retirar» y confirmar.
  3. Buscar los botones en el revisado.
- **Esperado:**
  - Aparece «Informe guardado» y el responsable ve el texto nuevo.
  - El retirado deja de verse para los dos.
  - El revisado no se cambia. Los dos movimientos quedan en la auditoría como hechos desde el portal.
- **Resultado:** ☐ OK ☐ KO — notas:

## Asistente único del portal

### UAT-POR-089 · Un solo asistente con datos, propuestas y valoración
- **Ruta:** /portal > icono «Abrir el asistente» · **Rol:** contacto de cliente · **Tipo:** funcional
- **Precondición:** Pedro García con proyectos asignados, tickets y permiso para pedir cambios.
- **Pasos:**
  1. Abrir el asistente desde la barra superior (también con el teclado: Tab hasta el icono, Intro; Esc lo cierra).
  2. Preguntar «¿cómo va el proyecto?» y luego «¿cómo va el ticket …?» con el número de uno suyo.
  3. Pedir algo nuevo («quiero un informe mensual de horas») y pulsar «No, gracias»; repetirlo y pulsar «Crear petición».
  4. Marcar 👍 en una respuesta.
  5. Ir a otra sección del portal y volver a abrir el asistente.
- **Esperado:**
  - Las respuestas traen fichas con códigos y títulos (INC-…, KB-…, FR-…); ningún identificador interno.
  - «¿Cómo va el proyecto?» enseña solo la ficha de sus proyectos (sin incidencias, valor ni facturas que no pidió);
    con IA, encima una frase corta que presenta las fichas, sin cifras inventadas (PENDIENTE 93).
  - «No, gracias» no crea nada; «Crear petición» crea la petición y enseña su código.
  - El 👍 queda marcado. La conversación sigue al cambiar de sección.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-POR-090 · Del asistente a una persona
- **Ruta:** /portal > asistente > «Hablar con una persona» · **Rol:** contacto de cliente · **Tipo:** funcional
- **Precondición:** chat en vivo activo y un operador en Service Desk → Bandeja de canales.
- **Pasos:**
  1. Hacer dos preguntas al asistente.
  2. Pulsar «Hablar con una persona».
- **Esperado:**
  - Se cierra el panel y se abre Soporte → Chat en vivo.
  - El primer mensaje del chat resume lo preguntado y el operador lo ve en la bandeja, pendiente de una persona.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-POR-091 · Sin permisos, sin IA y sin datos ajenos
- **Ruta:** /portal > asistente · **Rol:** contacto de cliente · **Tipo:** seguridad
- **Precondición:** un contacto sin «ver presupuesto» ni «pedir cambios»; la IA del portal sin proveedor configurado.
- **Pasos:**
  1. Preguntar «¿cuánto llevamos gastado?» y pedir algo nuevo.
  2. Con IA apagada en Gobierno de IA (módulo del portal), volver a preguntar.
  3. Revisar la auditoría de la empresa.
- **Esperado:**
  - No enseña gasto ni facturas y no propone peticiones; con la IA sin proveedor responde con fichas y avisa de que la IA no está disponible.
  - Con el módulo apagado, el asistente dice que está desactivado.
  - La auditoría tiene una entrada por pregunta y por valoración, sin el texto de la pregunta.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-POR-095 · «Primeros pasos» debajo de la cabecera del inicio
- **Ruta:** `/portal` (Inicio) · **Rol:** cliente del portal con la guía sin terminar · **Tipo:** usabilidad
- **Precondición:** un usuario del portal que no ha terminado la guía. PENDIENTE 152.
- **Pasos:**
  1. Entrar en el portal.
- **Esperado:**
  - Arriba, el saludo y el proyecto («Hola, …»); debajo, «Primeros pasos» con su avance y sus pasos; después, el resto del inicio.
  - Con la guía terminada no queda ningún hueco en blanco.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-POR-096 · El portal descarga solo el idioma que usa
- **Ruta:** `/portal` · **Rol:** cliente del portal · **Tipo:** rendimiento
- **Precondición:** navegador con la pestaña Red abierta y la caché vacía. PENDIENTE 131.
- **Pasos:**
  1. Entrar en el portal en castellano.
  2. Cambiar a francés desde el selector de idioma.
- **Esperado:**
  - Al entrar se descargan solo el diccionario del idioma activo y el castellano (antes los 8 juntos, 632 KB).
  - Al cambiar a francés se descarga el francés una vez y la pantalla cambia sin parpadeo ni textos con la clave técnica.
- **Resultado:** ☐ OK ☐ KO — notas:
