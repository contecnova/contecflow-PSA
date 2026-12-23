# UAT 19 · Configuración

**Alcance.** Pantalla Configuración (`/settings`) y todas sus secciones `/settings/:seccion`, tal como las lista el catálogo de ajustes: un panel lateral con buscador y doce grupos (Empresa y marca, Personas y jornada, Proyectos y trabajo, Service desk, Finanzas, Aprobaciones y políticas, IA e idiomas, Integraciones, Seguridad y GRC, Portal de clientes, Alertas y métricas, Sistema). Cada sección declara la capacidad que la abre; quien no la tiene no ve la sección en el panel y, si escribe la dirección, recibe acceso denegado. En este fichero hay un bloque por sección con su caso funcional, su caso negativo o de acceso denegado y, si cambia datos, la comprobación de auditoría. Las secciones de IA (Proveedores de IA, Gobierno de IA, Asignación por IA) tienen sus casos de detalle en [18_ia_y_automatizacion.md](18_ia_y_automatizacion.md); las de integraciones con llamadas de API (claves, OAuth, webhooks, MCP, SCIM, ticket→PR, git) los tienen en [22_integraciones_y_api.md](22_integraciones_y_api.md); Empresas de la plataforma y Actualizaciones, en [21_plataforma_superadmin.md](21_plataforma_superadmin.md); formularios públicos y Traducciones del portal, además, en [20_portales_externos.md](20_portales_externos.md).

Convenciones: «auditoría» = Configuración → Seguridad y GRC → «GRC y segregación de funciones» → pestaña «Registro de auditoría» (o la pestaña «Auditoría» de «Empresa: SSO, webhooks y OAuth»); se comprueba que hay una entrada con la acción, el usuario y la hora. Usuarios: `admin` (dirección y superadmin), `ana.torres@example.com` (pm), `rrhh@example.com` (hr), `luis.vega` (employee). Capacidad por defecto de la mayoría de secciones: dirección (admin).

| Sección | Casos |
|---|---|
| Pantalla Configuración: panel, buscador, grupos, rutas antiguas | UAT-CFG-001 a UAT-CFG-006 |
| Puesta en marcha, General, Marca, Sedes, Departamentos y áreas, Numeración | UAT-CFG-007 a UAT-CFG-024, UAT-CFG-300 a UAT-CFG-302 |
| Empresas de la plataforma, Documentos, Almacenamiento | UAT-CFG-025 a UAT-CFG-032 |
| Usuarios | UAT-CFG-033 a UAT-CFG-041, UAT-CFG-303 a UAT-CFG-306 |
| Roles y permisos (roles personalizados, módulos), capacidades | UAT-CFG-042 a UAT-CFG-049 |
| Menú por defecto, Ausencias, Vacaciones, Horas extra, Mi cuaderno | UAT-CFG-050 a UAT-CFG-059 |
| Proyectos y trabajo (Catálogos, Plantillas, Tipos de tarea, Flujos de estado, Campos personalizados, Permisos de proyecto, Entrada a la cartera) | UAT-CFG-060 a UAT-CFG-072 |
| Service desk (Service desk, Calendarios de SLA, Diseñador de flujos, Agente autónomo, Autorresolución, Agente de voz, Cambios estándar, PIR, Software y vulnerabilidades) | UAT-CFG-073 a UAT-CFG-084 |
| Finanzas (Tarifas, Cierre de periodos, Divisas, Estructura de coste, Proveedores, Clientes internos) | UAT-CFG-085 a UAT-CFG-096 |
| Aprobaciones y políticas (Flujos de aprobación, Políticas y reglas, Flujos de demanda) | UAT-CFG-097 a UAT-CFG-102 |
| IA e idiomas (Proveedores de IA, Gobierno de IA, Idiomas, Traducción, Asignación por IA, Asistente de reuniones) | UAT-CFG-103 a UAT-CFG-112, UAT-CFG-294 y UAT-CFG-295 |
| Integraciones (Credenciales, Firma electrónica, Fuentes de licencias, Microsoft 365, Informes de Microsoft 365, Git, Jira, Empresa: SSO/webhooks/OAuth, Registro de webhooks, Portal de desarrolladores, MCP, Ticket→PR, Importar datos) | UAT-CFG-113 a UAT-CFG-137 |
| Seguridad y GRC (Seguridad de cuentas, Recertificación, Verificación en dos pasos, GRC y SoD, auditoría HMAC, RGPD, retención, bloqueo legal, Certificaciones, Elevación temporal, Clasificación, Cifrado, Administración del chat) | UAT-CFG-138 a UAT-CFG-180, UAT-CFG-307 |
| Portal de clientes (Formularios públicos, Traducciones del portal, Chat del portal) | UAT-CFG-181 a UAT-CFG-186 |
| Alertas y métricas (Alertas, Métricas) | UAT-CFG-187 a UAT-CFG-190 |
| Sistema (Config. dinámica, Nivel de log, Estado del sistema, Actualizaciones) | UAT-CFG-191 a UAT-CFG-199 |
| Todo se abre, se edita y se enlaza | UAT-CFG-200 a UAT-CFG-206 |

## Pantalla Configuración

### UAT-CFG-001 · Panel lateral agrupado y buscador
- **Ruta:** `/settings` · **Rol:** admin · **Tipo:** funcional
- **Precondición:** sesión `admin`.
- **Pasos:**
  1. Abrir «Configuración» desde el menú lateral.
  2. Comprobar el subtítulo «Toda la configuración en un solo sitio, agrupada por área» y los doce grupos del panel.
  3. En «Buscar un ajuste…» escribir «numeración».
  4. Borrar y escribir «zzzz».
- **Esperado:**
  - Con «numeración» solo queda la sección «Numeración» (la búsqueda mira título, descripción y grupo, sin distinguir tildes).
  - Con «zzzz» se lee «Ningún ajuste coincide con la búsqueda.».
  - Ninguna sección muestra identificadores ni claves técnicas.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CFG-002 · Navegar entre secciones por enlace directo
- **Ruta:** `/settings/general` y `/settings/numbering` · **Rol:** admin · **Tipo:** funcional
- **Precondición:** sesión `admin`.
- **Pasos:**
  1. Pulsar «General»; comprobar que la dirección cambia a `/settings/general` y la sección queda resaltada.
  2. Pulsar «Numeración»; recargar la página con F5.
- **Esperado:**
  - Cada sección abre su contenido con su título y descripción; al recargar se mantiene la sección abierta.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CFG-003 · Sección inexistente
- **Ruta:** `/settings/no-existe` · **Rol:** admin · **Tipo:** negativo
- **Precondición:** sesión `admin`.
- **Pasos:**
  1. Escribir `/settings/no-existe` en la barra de direcciones.
- **Esperado:**
  - La pantalla no se rompe: muestra la primera sección disponible o un estado vacío en castellano; no aparece ninguna traza.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CFG-004 · Rutas antiguas redirigen a su sección
- **Ruta:** `/rate-cards`, `/user-costs`, `/organizations`, `/ai-hub`, `/governance`, `/grc`, `/mfa`, `/enterprise`, `/webhook-log`, `/developer`, `/m365`, `/jira-integration`, `/import`, `/custom-fields`, `/issue-types`, `/project-templates`, `/project-permissions`, `/sla-calendars`, `/public-forms` · **Rol:** admin · **Tipo:** funcional
- **Precondición:** sesión `admin` (superadmin para `/organizations`).
- **Pasos:**
  1. Escribir cada ruta antigua en la barra de direcciones.
- **Esperado:**
  - Cada una redirige a la sección correspondiente de `/settings/…` (Tarifas, Estructura de coste, Empresas de la plataforma, Proveedores de IA, Gobierno de IA, GRC, Mi verificación en dos pasos, Empresa: SSO webhooks y OAuth, Registro de webhooks, Portal de desarrolladores, Microsoft 365, Jira, Importar datos, Campos personalizados, Tipos de tarea, Plantillas de proyecto, Permisos de proyecto, Calendarios de SLA y Formularios públicos).
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CFG-005 · Secciones visibles según el rol
- **Ruta:** `/settings` · **Rol:** pm (ana.torres), hr (rrhh), employee (luis.vega) · **Tipo:** seguridad
- **Precondición:** sesiones de los tres usuarios.
- **Pasos:**
  1. Con `ana.torres` abrir Configuración y anotar los grupos y secciones visibles.
  2. Repetir con `rrhh@example.com` y con `luis.vega`.
  3. Con `luis.vega`, escribir `/settings/general` en la barra de direcciones.
- **Esperado:**
  - `ana.torres` ve solo secciones de proyectos, cartera, tarifas y las que su capacidad abre (no ve General, Marca, Usuarios, Seguridad de cuentas, Proveedores de IA…).
  - `rrhh@example.com` ve Departamentos, Usuarios, Ausencias, Vacaciones, Horas extra y Asignación por IA, pero no las de administración de empresa.
  - `luis.vega` no ve secciones de administración (o no ve el menú Configuración) y la ruta directa muestra acceso denegado.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CFG-006 · Pantalla de Configuración en tres idiomas y móvil
- **Ruta:** `/settings` · **Rol:** admin · **Tipo:** i18n
- **Precondición:** sesión `admin`.
- **Pasos:**
  1. Cambiar el idioma a inglés y a chino y abrir Configuración.
  2. Reducir la ventana a ancho de móvil.
- **Esperado:**
  - Grupos, títulos y descripciones están traducidos; no aparecen claves sin traducir.
  - En móvil el panel lateral se convierte en un selector desplegable agrupado.
- **Resultado:** ☐ OK ☐ KO — notas:

## Empresa y marca

### UAT-CFG-007 · Puesta en marcha: lista de lo que falta
- **Ruta:** `/settings/setup` · **Rol:** admin · **Tipo:** funcional
- **Precondición:** instalación limpia sin proveedor de IA, sin buzón y sin SLA.
- **Pasos:**
  1. Abrir «Puesta en marcha».
  2. Leer los elementos pendientes (proveedor de IA, buzón, usuarios, SLA, marca) y pulsar el enlace de uno.
- **Esperado:**
  - Cada pendiente enlaza a la sección donde se resuelve (la verificación en dos pasos, a «Seguridad de cuentas»); solo el correo de salida va sin enlace, porque se configura en la instalación. Los ya resueltos aparecen marcados como hechos. Ningún texto cita variables ni siglas técnicas.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CFG-008 · Puesta en marcha: acceso denegado
- **Ruta:** `/settings/setup` · **Rol:** pm (ana.torres) · **Tipo:** seguridad
- **Precondición:** sesión `ana.torres`.
- **Pasos:**
  1. Escribir `/settings/setup` en la barra de direcciones.
- **Esperado:**
  - Acceso denegado; no se ve ninguna lista de pendientes.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CFG-009 · General: moneda, zona horaria, idioma y jornada
- **Ruta:** `/settings/general` · **Rol:** admin · **Tipo:** auditoría
- **Precondición:** sesión `admin`.
- **Pasos:**
  1. Abrir «General».
  2. Cambiar la zona horaria y las «Horas/día» y pulsar guardar.
  3. Recargar y comprobar los valores.
  4. Abrir la auditoría.
- **Esperado:**
  - Aviso «Configuración guardada» y los valores persisten tras recargar.
  - Las fechas de la aplicación se muestran ya con la nueva zona.
  - La auditoría tiene la entrada del cambio con el valor anterior y el nuevo.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CFG-010 · General: valores fuera de rango
- **Ruta:** `/settings/general` · **Rol:** admin · **Tipo:** negativo
- **Precondición:** sesión `admin`.
- **Pasos:**
  1. Escribir «30» en «Horas/día» y guardar.
  2. Escribir «-1» en «Días laborables/semana».
- **Esperado:**
  - Se rechazan con un mensaje de validación en castellano y no se guarda ninguno.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CFG-011 · General: acceso denegado
- **Ruta:** `/settings/general` · **Rol:** hr (rrhh) · **Tipo:** seguridad
- **Precondición:** sesión `rrhh@example.com`.
- **Pasos:**
  1. Abrir la ruta por dirección.
- **Esperado:**
  - Acceso denegado; la empresa no cambia.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CFG-012 · Marca: nombre y colores de los documentos
- **Ruta:** `/settings/branding` · **Rol:** admin · **Tipo:** auditoría
- **Precondición:** sesión `admin`.
- **Pasos:**
  1. Abrir «Marca».
  2. Cambiar el nombre y elegir un color.
  3. Guardar.
  4. Generar una factura en PDF (Facturación).
  5. Mirar la auditoría.
- **Esperado:**
  - El nombre y los colores nuevos se ven en el PDF. El logotipo tiene sus casos propios (UAT-CFG-300 a UAT-CFG-302).
  - Hay una entrada de auditoría del cambio.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CFG-013 · Marca: color no válido
- **Ruta:** `/settings/branding` · **Rol:** admin · **Tipo:** negativo
- **Precondición:** sesión `admin`.
- **Pasos:**
  1. Escribir un color que no lo es y guardar.
- **Esperado:**
  - No se guarda o se avisa con un mensaje legible; los documentos siguen saliendo con el color anterior.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CFG-300 · Marca: subir, cambiar y quitar el logotipo (PENDIENTE 96)
- **Ruta:** `/settings/branding` · **Rol:** admin · **Tipo:** auditoría · i18n
- **Precondición:** sesión `admin`; un logotipo en PNG (fondo transparente) y otro en JPEG, de menos de 1 MB.
- **Pasos:**
  1. Abrir «Marca»: sin logotipo sale «Sin logotipo» y el texto de ayuda con los tipos admitidos y el tamaño máximo.
  2. Pulsar «Subir logotipo» y elegir el PNG.
  3. Mirar la cabecera de la aplicación (arriba a la izquierda), plegando y desplegando el menú lateral.
  4. Generar una factura en PDF (Facturación) y un informe en PDF (Informes).
  5. Pulsar «Cambiar logotipo» y elegir el JPEG; recargar la página.
  6. Pulsar «Quitar logotipo» y confirmar.
  7. Mirar la auditoría. Repetir los pasos 1-2 en en y zh.
- **Esperado:**
  - Paso 2: «Logotipo guardado»; se ve la vista previa sin deformar. Paso 3: el logotipo sustituye al icono de la cabecera, sin fondo de color y sin deformar, también con el menú plegado.
  - Paso 4: el logotipo sale arriba a la izquierda en la factura y en el informe, encima del nombre de la empresa.
  - Paso 5: sale el nuevo en la sección, en la cabecera y en los PDF (no el anterior, aunque estuviera en la caché del navegador).
  - Paso 6: «Logotipo quitado»; la cabecera vuelve al icono de siempre y los PDF salen como antes, sin logotipo.
  - Paso 7: entradas de auditoría «Actualizar» y «Eliminar» sobre la marca con el nombre «logotipo»; la de subir con el tipo, el tamaño y la huella del fichero. Ninguna pantalla enseña rutas del almacén ni identificadores. Textos traducidos en en y zh.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CFG-301 · Marca: el logotipo en el portal de clientes y solo de su empresa
- **Ruta:** `/settings/branding` y `/portal` · **Rol:** admin y un cliente del portal · **Tipo:** funcional · seguridad
- **Precondición:** logotipo subido (UAT-CFG-300); un cliente del portal de la empresa cuya empresa cliente no tiene logotipo propio; otra empresa de la plataforma con su propio logotipo.
- **Pasos:**
  1. Entrar en `/portal` con el cliente.
  2. Con la sesión del administrador de la otra empresa, abrir en el navegador la dirección del logotipo de la primera (copiada de la vista previa de «Marca»).
- **Esperado:**
  - Paso 1: el portal enseña el logotipo de la empresa proveedora en su cabecera (nunca el de la otra empresa).
  - Paso 2: «No se encuentra» (404): una empresa no ve el logotipo de otra.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CFG-302 · Marca: logotipo no válido o demasiado grande, y sin permiso
- **Ruta:** `/settings/branding` · **Rol:** admin y `luis.vega` (employee) · **Tipo:** negativo · i18n
- **Precondición:** un fichero SVG, un GIF, un PNG de más de 1 MB y un fichero de texto renombrado a `.png`.
- **Pasos:**
  1. Subir cada uno de los cuatro, en es, en y zh.
  2. Entrar con `luis.vega` e ir a `/settings/branding`.
- **Esperado:**
  - Paso 1: el SVG, el GIF y el texto renombrado: «Tipo de archivo no permitido» (o «Extensión no permitida»); el grande: «El archivo supera el tamaño máximo permitido (1 MB)». Mensajes traducidos; el logotipo que hubiera no cambia.
  - Paso 2: acceso denegado; no puede subir ni quitar el logotipo.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CFG-014 · Sedes: alta con país, ciudad y zona horaria
- **Ruta:** `/settings/offices` · **Rol:** admin · **Tipo:** auditoría
- **Precondición:** sesión `admin`.
- **Pasos:**
  1. Abrir «Sedes» (si está vacía: «Añade la primera sede para tu organización»).
  2. Crear una sede «Sevilla» con país, ciudad y zona horaria.
  3. Editarla y luego eliminarla.
- **Esperado:**
  - La sede aparece en la lista con su ciudad y zona; sus cambios y su baja constan en la auditoría.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CFG-015 · Sedes: sin nombre
- **Ruta:** `/settings/offices` · **Rol:** admin · **Tipo:** negativo
- **Precondición:** formulario de sede abierto.
- **Pasos:**
  1. Dejar el nombre vacío y guardar.
- **Esperado:**
  - Mensaje de campo obligatorio; no se crea.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CFG-016 · Departamentos y áreas presupuestarias
- **Ruta:** `/settings/depts` · **Rol:** hr (rrhh) · **Tipo:** auditoría
- **Precondición:** sesión `rrhh@example.com` (capacidad de configuración de personas).
- **Pasos:**
  1. Abrir «Departamentos y áreas».
  2. Crear un departamento «Calidad».
  3. En «Áreas» crear un área, escribir su nombre y asignarle el departamento («Área del departamento»).
  4. Comprobar «Sin departamentos: asígnaselos abajo» en un área vacía.
- **Esperado:**
  - El departamento y el área aparecen y se pueden elegir en Usuarios.
  - Las altas constan en la auditoría.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CFG-017 · Departamentos: acceso denegado a un empleado
- **Ruta:** `/settings/depts` · **Rol:** employee (luis.vega) · **Tipo:** seguridad
- **Precondición:** sesión `luis.vega`.
- **Pasos:**
  1. Abrir la ruta por dirección.
- **Esperado:**
  - Acceso denegado.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CFG-018 · Numeración: prefijos y separador
- **Ruta:** `/settings/numbering` · **Rol:** admin · **Tipo:** auditoría
- **Precondición:** sesión `admin`.
- **Pasos:**
  1. Abrir «Numeración» («Prefijos y contadores automáticos»).
  2. En «Ticket» cambiar el «Prefijo» y el «Separador»; guardar.
  3. Crear un ticket nuevo.
  4. Revisar la auditoría.
- **Esperado:**
  - El ticket nuevo sale con el prefijo y separador elegidos, y el contador sube; los anteriores no cambian.
  - Hay una entrada de auditoría del cambio de numeración.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CFG-019 · Numeración: resetear el contador
- **Ruta:** `/settings/numbering` · **Rol:** admin · **Tipo:** negativo
- **Precondición:** contador de «Tarea» mayor que 0.
- **Pasos:**
  1. Pulsar «Resetear» en «Tarea».
  2. Pulsar «Cancelar» en la confirmación «¿Resetear el contador de Tarea a 0?».
  3. Repetir y confirmar.
  4. Crear una tarea.
- **Esperado:**
  - Cancelar no cambia nada. Al confirmar, «Contador: 0» y la tarea siguiente recibe el primer número; no se admite duplicar códigos ya existentes (si choca se muestra un error legible).
  - Queda auditado.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CFG-020 · Numeración: prefijo con caracteres no válidos
- **Ruta:** `/settings/numbering` · **Rol:** admin · **Tipo:** negativo
- **Precondición:** sesión `admin`.
- **Pasos:**
  1. Escribir en «Prefijo» un valor de 40 caracteres con espacios y barras.
  2. Guardar.
- **Esperado:**
  - Se rechaza con mensaje de validación; el prefijo anterior se conserva.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CFG-021 · Numeración: acceso denegado
- **Ruta:** `/settings/numbering` · **Rol:** pm (ana.torres) · **Tipo:** seguridad
- **Precondición:** sesión `ana.torres`.
- **Pasos:**
  1. Abrir la ruta por dirección.
- **Esperado:**
  - Acceso denegado.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CFG-022 · El nombre y los colores de la marca no cambian el portal de clientes
- **Ruta:** `/settings/branding` y `/portal` · **Rol:** admin · **Tipo:** funcional
- **Precondición:** marca cambiada en UAT-CFG-012, sin logotipo subido.
- **Pasos:**
  1. Abrir `/portal` en una ventana privada.
- **Esperado:**
  - El portal no cambia de aspecto por el nombre ni por los colores: esos solo actúan en los documentos que se generan (facturas, propuestas, informes). El logotipo sí sale en el portal (UAT-CFG-301).
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CFG-023 · Departamentos: eliminar con personas asignadas
- **Ruta:** `/settings/depts` · **Rol:** hr (rrhh) · **Tipo:** negativo
- **Precondición:** departamento con personas.
- **Pasos:**
  1. Intentar eliminar un departamento con personas asignadas.
- **Esperado:**
  - Se impide o avisa de que hay personas asignadas; no se pierde ninguna asignación en silencio.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CFG-024 · Sedes: acceso denegado
- **Ruta:** `/settings/offices` · **Rol:** hr (rrhh) · **Tipo:** seguridad
- **Precondición:** sesión `rrhh@example.com`.
- **Pasos:**
  1. Abrir la ruta por dirección.
- **Esperado:**
  - Acceso denegado (solo dirección administra la empresa).
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CFG-025 · Empresas de la plataforma (acceso)
- **Ruta:** `/settings/organizations` · **Rol:** admin (superadmin) y pm (ana.torres) · **Tipo:** seguridad
- **Precondición:** sesiones de ambos.
- **Pasos:**
  1. Con `admin` abrir «Empresas de la plataforma».
  2. Con `ana.torres` abrir la ruta por dirección.
- **Esperado:**
  - `admin` ve la lista de empresas (casos de detalle en [21_plataforma_superadmin.md](21_plataforma_superadmin.md)); `ana.torres` recibe acceso denegado.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CFG-026 · Documentos: tipos documentales con retención
- **Ruta:** `/settings/documentos` · **Rol:** admin · **Tipo:** auditoría
- **Precondición:** sesión `admin` (capacidad de gestionar documentos).
- **Pasos:**
  1. Abrir «Documentos».
  2. Crear un tipo documental «Contrato de prueba» con meses de retención y revisión periódica.
  3. Fijarlo como tipo por defecto de una carpeta.
  4. Revisar la auditoría.
- **Esperado:**
  - El tipo aparece y se ofrece al subir documentos a esa carpeta.
  - El cambio consta en la auditoría.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CFG-027 · Documentos: tipo sin nombre o retención negativa
- **Ruta:** `/settings/documentos` · **Rol:** admin · **Tipo:** negativo
- **Precondición:** formulario de tipo abierto.
- **Pasos:**
  1. Guardar sin nombre; luego con retención -5.
- **Esperado:**
  - Ambos rechazos con mensaje legible; nada se guarda.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CFG-028 · Documentos: acceso denegado
- **Ruta:** `/settings/documentos` · **Rol:** employee (luis.vega) · **Tipo:** seguridad
- **Precondición:** sesión `luis.vega`.
- **Pasos:**
  1. Abrir la ruta por dirección.
- **Esperado:**
  - Acceso denegado.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CFG-029 · Almacenamiento: destino de la plataforma y aviso de almacenamiento local
- **Ruta:** `/settings/almacenamiento` · **Rol:** admin · **Tipo:** funcional
- **Precondición:** sesión `admin`; instalación local sin S3.
- **Pasos:**
  1. Abrir «Almacenamiento».
  2. Leer el modo actual («plataforma») y el aviso sobre almacenamiento local si lo hay.
- **Esperado:**
  - Se indica dónde se guardan los ficheros de la empresa; sin datos secretos a la vista.
  - En local se ve el espacio usado; justo tras arrancar, con muchos ficheros, puede decir «Midiendo el espacio usado…» (nunca un cero) y al volver a abrir sale la cifra. Subir un documento mientras tanto no espera.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CFG-030 · Almacenamiento: destino propio y prueba de conexión
- **Ruta:** `/settings/almacenamiento` · **Rol:** admin · **Tipo:** auditoría
- **Precondición:** un servidor S3 de pruebas en Docker (por ejemplo MinIO local) con su cubo.
- **Pasos:**
  1. Elegir destino propio, escribir dirección, cubo y credenciales, activar el cifrado en reposo.
  2. Pulsar la prueba de conexión.
  3. Guardar y revisar la auditoría.
- **Esperado:**
  - La prueba informa de resultado correcto o del motivo del fallo en castellano; las credenciales se guardan cifradas y no se muestran después.
  - El cambio de destino consta en la auditoría.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CFG-031 · Almacenamiento: credenciales erróneas
- **Ruta:** `/settings/almacenamiento` · **Rol:** admin · **Tipo:** negativo
- **Precondición:** formulario con una clave de acceso equivocada.
- **Pasos:**
  1. Pulsar la prueba de conexión.
- **Esperado:**
  - Mensaje de fallo de acceso legible; el destino anterior se mantiene hasta que la prueba sea correcta.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CFG-032 · Almacenamiento: migrar ficheros entre destinos y acceso denegado
- **Ruta:** `/settings/almacenamiento` · **Rol:** admin y pm (ana.torres) · **Tipo:** seguridad
- **Precondición:** destino propio probado; documentos ya subidos.
- **Pasos:**
  1. Con `admin` lanzar la migración de los ficheros y vigilar el progreso.
  2. Abrir un documento antiguo y descargarlo.
  3. Con `ana.torres` abrir la ruta por dirección.
- **Esperado:**
  - El progreso avanza hasta terminar y los documentos siguen abriéndose; el bloqueo legal impide mover lo bloqueado.
  - `ana.torres` recibe acceso denegado.
- **Resultado:** ☐ OK ☐ KO — notas:

## Personas y jornada

### UAT-CFG-033 · Usuarios: lista, filtros y búsqueda
- **Ruta:** `/settings/users` · **Rol:** hr (rrhh) · **Tipo:** funcional
- **Precondición:** sesión `rrhh@example.com`.
- **Pasos:**
  1. Abrir «Usuarios».
  2. Buscar por nombre o alias, filtrar por rol y por organización, y pulsar «Limpiar filtros».
- **Esperado:**
  - La lista muestra nombre, usuario, rol (con su etiqueta en castellano: Dirección, Project Manager, Team Lead, RRHH, Empleado, Externo), departamento y estado; los filtros acotan y se limpian.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CFG-034 · Usuarios: crear un usuario
- **Ruta:** `/settings/users` · **Rol:** admin · **Tipo:** auditoría
- **Precondición:** sesión `admin`.
- **Pasos:**
  1. Pulsar el botón de nuevo usuario («Nuevo usuario»).
  2. Rellenar «Nombre completo», «Usuario», «Email», «Rol» = Empleado, «Departamento», «Cargo», «Horas semanales», «Tarifa/hora» y la contraseña inicial (obligatoria).
  3. Pulsar «Crear».
  4. Revisar la auditoría.
- **Esperado:**
  - Sin contraseña inicial no se puede crear. El usuario aparece en la lista y entra con esa contraseña; la aplicación no la genera ni la envía por correo.
  - Queda una entrada de auditoría con el alta.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CFG-035 · Usuarios: validaciones del formulario
- **Ruta:** `/settings/users` · **Rol:** admin · **Tipo:** negativo
- **Precondición:** formulario «Nuevo usuario» abierto.
- **Pasos:**
  1. Pulsar «Crear» con todo vacío.
  2. Escribir un email sin arroba, «Horas semanales» = 200 y una tarifa negativa.
  3. Repetir con el usuario o email de uno existente.
- **Esperado:**
  - Mensajes: «El usuario es obligatorio», «El email es obligatorio» / «Email inválido», «El nombre completo es obligatorio», «Selecciona un rol», «Máximo 168h/semana», «No puede ser negativo».
  - Un duplicado se rechaza con mensaje legible; no se crea nada.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CFG-036 · Usuarios: editar rol, departamento y tarifa
- **Ruta:** `/settings/users` · **Rol:** admin · **Tipo:** auditoría
- **Precondición:** usuario de pruebas.
- **Pasos:**
  1. Pulsar «Editar» en el usuario, cambiar «Rol» a Project Manager y la tarifa; guardar.
  2. Iniciar sesión con ese usuario en una ventana privada y comprobar el menú.
  3. Revisar la auditoría.
- **Esperado:**
  - El menú del usuario refleja su rol nuevo y su acceso cambia.
  - La auditoría registra rol anterior, rol nuevo, quién y cuándo.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CFG-037 · Usuarios: desactivar y reactivar
- **Ruta:** `/settings/users` · **Rol:** admin · **Tipo:** auditoría
- **Precondición:** usuario de pruebas con sesión abierta en otra ventana.
- **Pasos:**
  1. Pulsar «Desactivar» en el usuario.
  2. En la otra ventana, pulsar cualquier opción.
  3. Pulsar «Activar» / reactivar y confirmar el aviso de licencias y equipos (no se reasignan solos).
- **Esperado:**
  - Tras desactivar, la sesión del usuario deja de funcionar y no puede entrar; el estado es «Inactivo».
  - Al reactivar vuelve a entrar.
  - Ambos cambios constan en la auditoría.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CFG-038 · Usuarios: eliminar permanentemente
- **Ruta:** `/settings/users` · **Rol:** admin · **Tipo:** negativo
- **Precondición:** usuario de pruebas sin datos y otro con tareas e imputaciones.
- **Pasos:**
  1. Pulsar «Eliminar permanentemente» en el usuario sin datos y confirmar «¿Eliminar permanentemente a "…"? Esta acción no se puede deshacer.».
  2. Intentar lo mismo con el que tiene historial.
- **Esperado:**
  - El primero desaparece (queda auditado). El segundo se rechaza o se recomienda desactivar porque tiene datos vinculados; nunca queda un dato huérfano con identificador visible.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CFG-039 · Usuarios: un admin no puede quitarse a sí mismo
- **Ruta:** `/settings/users` · **Rol:** admin · **Tipo:** seguridad
- **Precondición:** `admin` es el único administrador.
- **Pasos:**
  1. Intentar desactivar o cambiar el rol de la propia cuenta `admin`.
- **Esperado:**
  - Se impide con un mensaje legible: la empresa no puede quedarse sin administrador.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CFG-040 · Usuarios: acceso para pm y empleado
- **Ruta:** `/settings/users` · **Rol:** pm (ana.torres), employee (luis.vega) · **Tipo:** seguridad
- **Precondición:** sesiones de ambos.
- **Pasos:**
  1. Abrir la ruta por dirección con cada uno.
- **Esperado:**
  - Acceso denegado en ambos; con `rrhh@example.com` sí se abre (capacidad de configuración de personas).
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CFG-041 · Usuarios: rol personalizado asignado a una persona
- **Ruta:** `/settings/users` · **Rol:** admin · **Tipo:** funcional
- **Precondición:** un rol personalizado creado (UAT-CFG-044).
- **Pasos:**
  1. Editar a `luis.vega` y en «Rol personalizado (cierra módulos)» elegir el rol; guardar.
  2. Entrar como `luis.vega` y mirar el menú.
- **Esperado:**
  - Los módulos cerrados por el rol personalizado desaparecen del menú y sus rutas dan acceso denegado.
  - Elegir «Ninguno — el de su rol base» lo restablece.
- **Resultado:** ☐ OK ☐ KO — notas:

## Roles y permisos

### UAT-CFG-042 · Ver los roles de sistema
- **Ruta:** `/settings/roles` · **Rol:** admin · **Tipo:** funcional
- **Precondición:** sesión `admin`.
- **Pasos:**
  1. Abrir «Roles y permisos» («Cierra módulos por rol…»).
- **Esperado:**
  - Se listan los roles de sistema con la etiqueta «Sistema» y los módulos que abren (con nombres como «Proyectos», «Imputaciones», «Contratos»); los de sistema no tienen botón de eliminar.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CFG-043 · Cerrar un módulo a un rol de sistema
- **Ruta:** `/settings/roles` · **Rol:** admin · **Tipo:** auditoría
- **Precondición:** `luis.vega` (employee) tiene acceso a «Gastos».
- **Pasos:**
  1. Pulsar «Editar» en el rol Empleado y desactivar el módulo «Gastos»; guardar.
  2. Entrar como `luis.vega` y abrir `/expenses`.
  3. Revisar la auditoría y reactivar el módulo.
- **Esperado:**
  - «Gastos» desaparece del menú de `luis.vega` y la ruta directa da acceso denegado.
  - El cambio consta en la auditoría; al reactivar vuelve el acceso.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CFG-044 · Crear un rol personalizado
- **Ruta:** `/settings/roles` · **Rol:** admin · **Tipo:** auditoría
- **Precondición:** sesión `admin`.
- **Pasos:**
  1. Pulsar «Crear rol personalizado» (o «Nuevo rol»).
  2. Escribir nombre, descripción y «Color»; con «Desactivar todos» / «Activar todos» dejar solo unos módulos activos.
  3. Guardar.
- **Esperado:**
  - El rol aparece en la lista sin la etiqueta «Sistema» y se ofrece en la ficha de usuario.
  - Queda auditado.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CFG-045 · Rol personalizado: nombre repetido o vacío
- **Ruta:** `/settings/roles` · **Rol:** admin · **Tipo:** negativo
- **Precondición:** formulario de rol abierto.
- **Pasos:**
  1. Guardar con nombre vacío.
  2. Usar el nombre de un rol existente.
- **Esperado:**
  - Ambos casos se rechazan con mensaje legible.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CFG-046 · Eliminar un rol personalizado en uso
- **Ruta:** `/settings/roles` · **Rol:** admin · **Tipo:** negativo
- **Precondición:** rol asignado a una persona.
- **Pasos:**
  1. Pulsar eliminar el rol y confirmar.
  2. Revisar la ficha de la persona.
- **Esperado:**
  - El rol se elimina o se impide con aviso; la persona vuelve a «Ninguno — el de su rol base» y recupera los módulos de su rol base; queda auditado.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CFG-047 · Un rol personalizado nunca amplía permisos
- **Ruta:** `/settings/roles` · **Rol:** admin · **Tipo:** seguridad
- **Precondición:** rol personalizado con todos los módulos activos asignado a `luis.vega` (employee).
- **Pasos:**
  1. Entrar como `luis.vega` y abrir `/settings/general` y `/nexus-agent`.
- **Esperado:**
  - Sigue sin acceso: el rol personalizado solo cierra módulos, nunca concede capacidades de administración.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CFG-048 · Capacidades: matriz de permisos por rol
- **Ruta:** `/settings/grc` (pestaña «Matriz de permisos») · **Rol:** admin · **Tipo:** funcional
- **Precondición:** sesión `admin`.
- **Pasos:**
  1. Abrir «GRC y segregación de funciones» → «Matriz de permisos».
  2. Usar «Filtrar módulos…» y revisar las columnas (Ver, Crear, Editar, Eliminar, Aprobar, Exportar, Admin) por rol.
  3. Cambiar un permiso de un rol y guardar.
- **Esperado:**
  - La matriz muestra por rol y módulo lo permitido; el cambio se guarda, tiene efecto en el siguiente acceso del rol y consta en la auditoría.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CFG-049 · Explicar acceso: por qué alguien puede o no hacer algo
- **Ruta:** `/settings/grc` (pestaña «Explicar acceso») · **Rol:** admin · **Tipo:** funcional
- **Precondición:** `luis.vega` sin permiso de exportación de un proyecto.
- **Pasos:**
  1. Abrir «Explicar acceso», elegir a `luis.vega` y escribir «proyecto» en el buscador; elegir el permiso por su nombre.
  2. Elegir un proyecto (opcional) y pulsar «Explicar» (deshabilitado hasta elegir persona y permiso).
  3. Cambiar el idioma a inglés y a chino y repetir.
- **Esperado:**
  - Se muestra el resultado (permitido o no) con el motivo (por ejemplo «no puede exportar datos del proyecto»), sin identificadores, métodos ni rutas técnicas.
  - Los nombres de los permisos y los motivos salen en el idioma elegido (PENDIENTE 84).
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CFG-050 · Menú por defecto: ocultar una pestaña a un rol
- **Ruta:** `/settings/menu-por-defecto` · **Rol:** admin · **Tipo:** auditoría
- **Precondición:** sesión `admin`.
- **Pasos:**
  1. Abrir «Menú por defecto».
  2. Elegir el rol Empleado, cambiar el orden de una categoría y ocultar una pestaña; guardar.
  3. Entrar como `luis.vega`.
  4. Revisar la auditoría.
- **Esperado:**
  - El menú de `luis.vega` refleja el orden y la pestaña oculta (sigue accesible por dirección si tiene permiso).
  - El cambio está auditado.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CFG-051 · Menú por defecto: acceso denegado
- **Ruta:** `/settings/menu-por-defecto` · **Rol:** pm (ana.torres) · **Tipo:** seguridad
- **Precondición:** sesión `ana.torres`.
- **Pasos:**
  1. Abrir la ruta por dirección.
- **Esperado:**
  - Acceso denegado.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CFG-052 · Ausencias: tipos y turnos
- **Ruta:** `/settings/ausencias` · **Rol:** hr (rrhh) · **Tipo:** auditoría
- **Precondición:** sesión `rrhh@example.com` (capacidad de configurar ausencias).
- **Pasos:**
  1. Abrir «Ausencias».
  2. Crear un tipo de ausencia «Permiso de prueba», con o sin documento obligatorio.
  3. Solicitar una ausencia de ese tipo como `luis.vega`.
  4. Revisar la auditoría.
- **Esperado:**
  - El tipo se ofrece a `luis.vega` y aplica su regla de documento.
  - El alta del tipo consta en la auditoría.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CFG-053 · Ausencias: tipo sin nombre y acceso denegado
- **Ruta:** `/settings/ausencias` · **Rol:** hr (rrhh), employee (luis.vega) · **Tipo:** negativo
- **Precondición:** sesiones de ambos.
- **Pasos:**
  1. Con RRHH guardar un tipo sin nombre.
  2. Con `luis.vega` abrir la ruta por dirección.
- **Esperado:**
  - El tipo sin nombre se rechaza; `luis.vega` recibe acceso denegado.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CFG-054 · Vacaciones: días por persona y máximo asignable
- **Ruta:** `/settings/vacations` · **Rol:** hr (rrhh) y admin · **Tipo:** auditoría
- **Precondición:** sesiones de ambos.
- **Pasos:**
  1. Abrir «Vacaciones» («Vacaciones y permisos»), elegir el año y la persona.
  2. Cambiar los días asignados («Días asignados de …») y guardar.
  3. Con `admin` cambiar el máximo asignable; con RRHH intentarlo.
- **Esperado:**
  - Los saldos «Asignados», «Pendientes» y «Disponibles» se recalculan.
  - Solo dirección edita el máximo asignable; RRHH ve el campo bloqueado o recibe rechazo.
  - Los cambios constan en la auditoría.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CFG-055 · Vacaciones: valor negativo
- **Ruta:** `/settings/vacations` · **Rol:** hr · **Tipo:** negativo
- **Precondición:** sección abierta.
- **Pasos:**
  1. Escribir -3 días y guardar.
- **Esperado:**
  - Rechazo con mensaje de validación.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CFG-056 · Horas extra: activar y compensación
- **Ruta:** `/settings/horas-extra` · **Rol:** hr (rrhh) · **Tipo:** auditoría
- **Precondición:** sesión `rrhh@example.com` (capacidad de configurar horas extra).
- **Pasos:**
  1. Abrir «Horas extra».
  2. Activar el módulo, elegir compensación y control al imputar; guardar.
  3. Imputar horas fuera de horario como `luis.vega`.
- **Esperado:**
  - El control al imputar se aplica según lo elegido (aviso o petición de horas extra).
  - El cambio consta en la auditoría.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CFG-057 · Horas extra: acceso denegado
- **Ruta:** `/settings/horas-extra` · **Rol:** employee (luis.vega) · **Tipo:** seguridad
- **Precondición:** sesión `luis.vega`.
- **Pasos:**
  1. Abrir la ruta por dirección.
- **Esperado:**
  - Acceso denegado.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CFG-058 · Mi cuaderno: ajustes de empresa
- **Ruta:** `/settings/cuaderno` · **Rol:** admin · **Tipo:** auditoría
- **Precondición:** sesión `admin` (capacidad de configurar el cuaderno).
- **Pasos:**
  1. Abrir «Mi cuaderno».
  2. Cambiar los días de papelera, etiquetas por defecto, activar o apagar la IA y la voz; guardar.
  3. En el cuaderno de `luis.vega` comprobar que se aplican.
- **Esperado:**
  - Los ajustes se reflejan en el cuaderno y quedan auditados.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CFG-059 · Mi cuaderno: acceso excepcional exige motivo
- **Ruta:** `/settings/cuaderno` · **Rol:** admin · **Tipo:** negativo
- **Precondición:** un cuaderno de otra persona.
- **Pasos:**
  1. Intentar el acceso excepcional a un cuaderno sin escribir justificación.
  2. Repetir con justificación y con un bloqueo legal o solicitud RGPD de referencia.
- **Esperado:**
  - Sin justificación se rechaza; con ella se permite, produce una exportación y queda en la auditoría con el motivo.
- **Resultado:** ☐ OK ☐ KO — notas:

## Proyectos y trabajo

### UAT-CFG-060 · Catálogos: tipos de proyecto, sectores y categorías de gasto
- **Ruta:** `/settings/catalogos` · **Rol:** pm (ana.torres) · **Tipo:** auditoría
- **Precondición:** sesión `ana.torres` (capacidad de configurar proyectos).
- **Pasos:**
  1. Abrir «Catálogos».
  2. En «Tipos de proyecto» añadir «Consultoría de prueba».
  3. Crear un proyecto nuevo y abrir el desplegable de tipo.
  4. Revisar la auditoría.
- **Esperado:**
  - El tipo nuevo aparece en el desplegable del proyecto y en los filtros.
  - El alta consta en la auditoría.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CFG-061 · Catálogos: valor repetido o en uso
- **Ruta:** `/settings/catalogos` · **Rol:** pm · **Tipo:** negativo
- **Precondición:** tipo de proyecto «Consultoría de prueba» usado por un proyecto.
- **Pasos:**
  1. Añadir otra vez el mismo nombre.
  2. Intentar eliminar el tipo en uso.
- **Esperado:**
  - El duplicado se rechaza; el valor en uso no se borra (se indica cuántos proyectos lo usan o se desactiva) y nada queda con un nombre técnico a la vista.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CFG-062 · Plantillas de proyecto: fases, tareas, riesgos y entregables
- **Ruta:** `/settings/project-templates` · **Rol:** pm (ana.torres) · **Tipo:** auditoría
- **Precondición:** sesión `ana.torres`.
- **Pasos:**
  1. Abrir «Plantillas de proyecto» y pulsar «Crear plantilla».
  2. Escribir «Nombre *», «Tipo», «Semanas» y «Horas».
  3. Con «Añadir fase» y «Añadir tarea» definir una fase con una tarea (competencia incluida), con «Añadir riesgo» (probabilidad e impacto) y «Añadir entregable» (formato y semana).
  4. Pulsar «Crear».
  5. Crear un proyecto desde la plantilla.
- **Esperado:**
  - La plantilla aparece con «Fases (1)», «Riesgos (1)» y «Entregables (1)».
  - El proyecto nuevo trae sus fases, tareas, riesgos y entregables.
  - Queda auditada.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CFG-063 · Plantilla sin nombre
- **Ruta:** `/settings/project-templates` · **Rol:** pm · **Tipo:** negativo
- **Precondición:** formulario de plantilla abierto.
- **Pasos:**
  1. Pulsar «Crear» con el nombre vacío.
- **Esperado:**
  - Mensaje «El nombre es obligatorio»; no se crea.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CFG-064 · Tipos de tarea
- **Ruta:** `/settings/issue-types` · **Rol:** pm · **Tipo:** auditoría
- **Precondición:** sesión `ana.torres`.
- **Pasos:**
  1. Abrir «Tipos de tarea», crear «Mejora de prueba» con un campo propio. Desplegar «Avanzado» y ver que el valor interno ya está escrito.
  2. Crear una tarea de ese tipo en un proyecto.
  3. Revisar la auditoría.
- **Esperado:**
  - El tipo se ofrece al crear tareas y muestra su campo; el alta está auditada. La pantalla habla siempre de «tipos de tarea» y la lista no enseña valores internos.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CFG-065 · Flujos de estado de las tareas
- **Ruta:** `/settings/project-workflows` · **Rol:** pm · **Tipo:** auditoría
- **Precondición:** sesión `ana.torres`.
- **Pasos:**
  1. Abrir «Flujos de estado», elegir un proyecto y añadir un estado «Revisión cliente» con su transición desde «En curso».
  2. En una tarea del proyecto mover el estado.
- **Esperado:**
  - El estado nuevo está disponible solo con las transiciones definidas; las no permitidas no se ofrecen.
  - El cambio consta en la auditoría.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CFG-066 · Flujo de estado: borrar un estado en uso
- **Ruta:** `/settings/project-workflows` · **Rol:** pm · **Tipo:** negativo
- **Precondición:** estado «Revisión cliente» con tareas en ese estado.
- **Pasos:**
  1. Intentar eliminarlo.
- **Esperado:**
  - Se impide o se pide mover antes las tareas; ninguna tarea queda sin estado.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CFG-067 · Campos personalizados (por proyecto y por entidad)
- **Ruta:** `/settings/custom-fields` · **Rol:** pm · **Tipo:** auditoría
- **Precondición:** sesión `ana.torres`.
- **Pasos:**
  1. Abrir «Campos personalizados» y crear un campo de tipo «Selector» con opciones para las tareas de un proyecto.
  2. Crear un campo global para una entidad (por ejemplo Cliente) de tipo «Fecha».
  3. Abrir una tarea y un cliente.
- **Esperado:**
  - Los campos salen en las fichas correspondientes con su tipo (Texto, Número, Fecha, Selector, Sí/No, URL) y su obligatoriedad.
  - Guardar una tarea con un campo obligatorio vacío se rechaza con «Falta el campo obligatorio: <nombre del campo>» (PENDIENTE 94; antes se guardaba vacío).
  - Las altas constan en la auditoría.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CFG-068 · Campo personalizado con clave repetida
- **Ruta:** `/settings/custom-fields` · **Rol:** pm · **Tipo:** negativo
- **Precondición:** campo ya creado.
- **Pasos:**
  1. Crear otro con el mismo nombre y entidad (la clave sale sola del nombre).
- **Esperado:**
  - Se rechaza con mensaje legible y se despliega «Avanzado» con el error; la clave interna no se ve ni en la lista ni en las fichas.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CFG-069 · Permisos de proyecto: conceder y revocar acceso
- **Ruta:** `/settings/project-permissions` · **Rol:** pm (ana.torres) · **Tipo:** auditoría
- **Precondición:** proyecto de la demo del que `luis.vega` no es miembro.
- **Pasos:**
  1. Abrir «Permisos de proyecto», elegir el proyecto.
  2. Pulsar «Añadir acceso al proyecto», elegir a `luis.vega`, nivel «Visor» y «Conceder acceso».
  3. Entrar como `luis.vega` y abrir el proyecto.
  4. Volver y pulsar «Revocar» (confirmando «¿Revocar el acceso de …?»).
- **Esperado:**
  - Con «Visor» ve tareas y avance sin datos financieros; tras revocar, deja de verlo.
  - Cada cambio de nivel («Sin acceso», «Visor», «Miembro», «Gestor», «Propietario») consta en la auditoría.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CFG-070 · Permisos de proyecto: bloquear explícitamente
- **Ruta:** `/settings/project-permissions` · **Rol:** pm · **Tipo:** seguridad
- **Precondición:** `luis.vega` es miembro del proyecto.
- **Pasos:**
  1. Fijar su nivel en «Sin acceso».
  2. Entrar como `luis.vega` y buscar el proyecto y sus tareas.
- **Esperado:**
  - El proyecto no aparece ni por búsqueda ni por dirección directa («Bloqueado explícitamente: no puede ver el proyecto»).
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CFG-071 · Entrada a la cartera: criterios y puntuación mínima
- **Ruta:** `/settings/cartera` · **Rol:** pm (ana.torres) · **Tipo:** auditoría
- **Precondición:** sesión `ana.torres` (capacidad de gestionar la entrada a la cartera).
- **Pasos:**
  1. Abrir «Entrada a la cartera», cambiar el peso de un criterio y la puntuación mínima de una fase (stage-gate); guardar.
  2. Evaluar una propuesta en `/portfolio/intake`.
- **Esperado:**
  - La puntuación de la propuesta usa los pesos nuevos y la fase exige el mínimo fijado.
  - El cambio consta en la auditoría.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CFG-072 · Secciones de proyectos: acceso denegado a empleado y RRHH
- **Ruta:** `/settings/catalogos`, `/settings/project-templates`, `/settings/issue-types`, `/settings/project-workflows`, `/settings/custom-fields`, `/settings/project-permissions`, `/settings/cartera` · **Rol:** employee (luis.vega), hr (rrhh) · **Tipo:** seguridad
- **Precondición:** sesiones de ambos.
- **Pasos:**
  1. Con cada uno, escribir cada ruta por dirección.
- **Esperado:**
  - Las siete dan acceso denegado (solo dirección y PM las abren); ninguna muestra datos.
- **Resultado:** ☐ OK ☐ KO — notas:

## Service desk

### UAT-CFG-073 · Service desk: catálogo, SLA, canales y respuestas rápidas
- **Ruta:** `/settings/sd` · **Rol:** admin · **Tipo:** auditoría
- **Precondición:** sesión `admin`.
- **Pasos:**
  1. Abrir «Service desk» y recorrer sus pestañas (catálogo, SLA, reglas SLA/OLA, ciclos de vida, canales, grupos, enrutado, escalado y avisos, despliegue canario, respuestas rápidas).
  2. Crear una respuesta rápida y cambiar un tiempo de SLA de prioridad alta; guardar.
  3. Crear un ticket de prioridad alta.
- **Esperado:**
  - El ticket calcula su SLA con el valor nuevo y la respuesta rápida está disponible en el ticket.
  - Los cambios constan en la auditoría.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CFG-074 · Service desk: valores fuera de rango y permisos
- **Ruta:** `/settings/sd` · **Rol:** admin, team_lead, employee (luis.vega) · **Tipo:** negativo
- **Precondición:** sesiones de los tres.
- **Pasos:**
  1. Con `admin` poner un tiempo de SLA negativo y guardar.
  2. Con un `team_lead` crear una respuesta rápida (permitida) e intentar cambiar un SLA.
  3. Con `luis.vega` abrir la ruta.
- **Esperado:**
  - El valor negativo se rechaza con mensaje legible.
  - El responsable de equipo solo gestiona respuestas rápidas; los SLA le dan acceso denegado.
  - `luis.vega` no accede.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CFG-075 · Calendarios de SLA
- **Ruta:** `/settings/sla-calendars` · **Rol:** pm (ana.torres) · **Tipo:** auditoría
- **Precondición:** sesión `ana.torres` (capacidad de diseñar flujos y calendarios SLA).
- **Pasos:**
  1. Abrir «Calendarios de SLA» y pulsar «Nuevo calendario».
  2. Marcar «Días laborables», añadir un festivo («Nombre del festivo») y guardar.
  3. Asignarlo a una política de SLA y comprobar un ticket creado en festivo.
- **Esperado:**
  - El tiempo de SLA no corre en festivos ni fin de semana excluidos; sin calendarios: «Sin calendarios SLA».
  - Consta en la auditoría.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CFG-076 · Diseñador de flujos del service desk
- **Ruta:** `/settings/sd-workflows` (abre `/sd/workflow-designer`) · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** sesión `ana.torres`.
- **Pasos:**
  1. Abrir la sección y pulsar «Abrir».
  2. Crear un flujo con un paso de espera y publicarlo.
  3. Entrar con `luis.vega` y probar la ruta del diseñador.
- **Esperado:**
  - El editor gráfico se abre a pantalla completa y el flujo queda guardado y auditado.
  - `luis.vega` recibe acceso denegado.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CFG-077 · Agente autónomo: encendido, modo sugerir o ejecutar
- **Ruta:** `/settings/sd-agente` · **Rol:** admin · **Tipo:** auditoría
- **Precondición:** sesión `admin`; proveedor de IA activo.
- **Pasos:**
  1. Abrir «Agente autónomo», encenderlo en modo «sugerir» y guardar.
  2. Crear un ticket nuevo y esperar al barrido del agente (cada 5 minutos).
  3. Cambiar a modo «ejecutar».
- **Esperado:**
  - En modo sugerir el ticket recibe solo una propuesta; en ejecutar, el agente actúa y deja su rastro.
  - Sin proveedor de IA, el agente se salta el ticket sin error visible.
  - Los cambios constan en la auditoría.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CFG-078 · Autorresolución: umbrales
- **Ruta:** `/settings/sd-autorresolucion` · **Rol:** admin · **Tipo:** negativo
- **Precondición:** sesión `admin`.
- **Pasos:**
  1. Cambiar los umbrales de resolver y sugerir y la ventana de validación; guardar.
  2. Poner el umbral de resolver por debajo del de sugerir y guardar.
- **Esperado:**
  - Los valores coherentes se guardan y auditan; la incoherencia o un valor fuera de 0-1 se rechaza con mensaje.
  - `rrhh@example.com` y `ana.torres` reciben acceso denegado.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CFG-079 · Agente de voz: saludo, idioma y menú de teclas
- **Ruta:** `/settings/sd-voz` · **Rol:** admin · **Tipo:** auditoría
- **Precondición:** sesión `admin`.
- **Pasos:**
  1. Abrir «Agente de voz», cambiar el saludo, el idioma y el silencio máximo, y una tecla del menú (DTMF); guardar.
- **Esperado:**
  - Los valores se guardan y auditan; un silencio máximo negativo se rechaza.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CFG-080 · Cambios estándar: catálogo preaprobado
- **Ruta:** `/settings/sd-cambios-estandar` · **Rol:** team_lead o pm · **Tipo:** funcional
- **Precondición:** sesión de un responsable (capacidad de gestionar el service desk).
- **Pasos:**
  1. Abrir «Cambios estándar» y crear un modelo con procedimiento, riesgo máximo y alcance.
  2. Abrir un cambio ITSM nuevo y elegir el modelo.
- **Esperado:**
  - El modelo se ofrece y el cambio se marca como preaprobado; un riesgo superior al máximo del modelo obliga al CAB.
  - Alta auditada; `luis.vega` recibe acceso denegado.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CFG-081 · PIR: plazos, obligatoriedad y plantillas
- **Ruta:** `/settings/pir` · **Rol:** admin · **Tipo:** auditoría
- **Precondición:** sesión `admin`.
- **Pasos:**
  1. Abrir «Revisión posterior a la implantación (PIR)», cambiar el plazo, la obligatoriedad por tipo y la segregación; guardar.
  2. Cerrar un cambio y comprobar su PIR.
- **Esperado:**
  - El PIR se programa con el plazo nuevo y aplica la segregación elegida.
  - Cambio auditado; `ana.torres` recibe acceso denegado (solo dirección administra el PIR).
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CFG-082 · Software y vulnerabilidades: fuentes y plazos
- **Ruta:** `/settings/cmdb-software` · **Rol:** admin · **Tipo:** auditoría
- **Precondición:** sesión `admin`; sin salida a internet en la prueba.
- **Pasos:**
  1. Abrir «Software y vulnerabilidades», activar una fuente de avisos (por ejemplo NVD), cambiar un plazo de remediación; guardar.
  2. Pulsar la prueba de la fuente.
- **Esperado:**
  - El plazo nuevo se aplica a los hallazgos; sin conexión la prueba muestra un fallo legible, no una traza.
  - Cambios auditados; solo dirección accede.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CFG-083 · Service desk avanzado: acceso denegado por rol
- **Ruta:** `/settings/sd-agente`, `/settings/sd-autorresolucion`, `/settings/sd-voz`, `/settings/pir`, `/settings/cmdb-software` · **Rol:** pm (ana.torres) · **Tipo:** seguridad
- **Precondición:** sesión `ana.torres`.
- **Pasos:**
  1. Escribir cada ruta por dirección.
- **Esperado:**
  - Las cinco dan acceso denegado (solo dirección); `sla-calendars` y `sd-workflows` sí las abre un PM.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CFG-084 · Service desk: una configuración no afecta a otra empresa
- **Ruta:** `/settings/sd` · **Rol:** admin · **Tipo:** seguridad
- **Precondición:** dos empresas en la instalación (ver [21_plataforma_superadmin.md](21_plataforma_superadmin.md)).
- **Pasos:**
  1. Cambiar un SLA en la empresa A.
  2. Entrar en la empresa B como su administrador y mirar el mismo SLA.
- **Esperado:**
  - La empresa B conserva su valor; ningún dato de A es visible en B.
- **Resultado:** ☐ OK ☐ KO — notas:

## Finanzas

### UAT-CFG-085 · Tarifas: tabla de tarifas y excepciones
- **Ruta:** `/settings/rates` · **Rol:** pm (ana.torres) · **Tipo:** auditoría
- **Precondición:** sesión `ana.torres` (capacidad de configurar tarifas).
- **Pasos:**
  1. Abrir «Tarifas» y pulsar «Crear tabla».
  2. Fijar etiqueta, vigencia y tarifa de coste y de venta; añadir una excepción.
  3. Guardar y revisar la rentabilidad de un proyecto.
- **Esperado:**
  - La tabla aparece y se aplica desde su vigencia; el alta consta en la auditoría.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CFG-086 · Tarifas: vigencias solapadas y acceso denegado
- **Ruta:** `/settings/rates` · **Rol:** pm, employee (luis.vega) · **Tipo:** negativo
- **Precondición:** tabla con vigencia activa.
- **Pasos:**
  1. Crear otra con vigencia solapada y misma etiqueta.
  2. Con `luis.vega` abrir la ruta.
- **Esperado:**
  - El solapamiento se avisa o se rechaza; `luis.vega` recibe acceso denegado.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CFG-087 · Cierre de periodos: cerrar un mes
- **Ruta:** `/settings/cierre-de-periodos` · **Rol:** admin · **Tipo:** auditoría
- **Precondición:** un mes anterior con imputaciones, gastos y facturas.
- **Pasos:**
  1. Abrir «Cierre de periodos» y cerrar ese mes.
  2. Como `luis.vega`, intentar imputar horas en una fecha de ese mes.
- **Esperado:**
  - El mes figura cerrado y la imputación se rechaza con el motivo; el cierre consta en la auditoría.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CFG-088 · Cierre de periodos: reapertura con aprobación de otra persona
- **Ruta:** `/settings/cierre-de-periodos` · **Rol:** pm (ana.torres) y admin · **Tipo:** seguridad
- **Precondición:** mes cerrado.
- **Pasos:**
  1. Con `ana.torres` pedir la reapertura con motivo.
  2. Con la misma `ana.torres` intentar aprobarla.
  3. Con `admin` aprobarla.
- **Esperado:**
  - Quien pide no puede aprobar su propia petición; al aprobar otra persona el mes se reabre y todo consta en la auditoría (la petición sin decidir caduca sola con la anotación `EXPIRE`).
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CFG-089 · Cierre de periodos: acceso denegado
- **Ruta:** `/settings/cierre-de-periodos` · **Rol:** employee (luis.vega) · **Tipo:** seguridad
- **Precondición:** sesión `luis.vega`.
- **Pasos:**
  1. Abrir la ruta por dirección.
- **Esperado:**
  - Acceso denegado.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CFG-090 · Divisas: actualizar tipos del BCE
- **Ruta:** `/settings/divisas` · **Rol:** admin · **Tipo:** funcional
- **Precondición:** sesión `admin`.
- **Pasos:**
  1. Abrir «Divisas», leer la «última actualización».
  2. Pulsar actualizar ahora y luego cargar el histórico.
  3. Repetir sin conexión a internet.
- **Esperado:**
  - Con conexión, la fecha se actualiza y el histórico se carga; sin ella, aviso legible y se conservan los tipos anteriores.
  - Queda auditado.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CFG-091 · Divisas: acceso denegado
- **Ruta:** `/settings/divisas` · **Rol:** pm (ana.torres) · **Tipo:** seguridad
- **Precondición:** sesión `ana.torres`.
- **Pasos:**
  1. Abrir la ruta por dirección.
- **Esperado:**
  - Acceso denegado.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CFG-092 · Estructura de coste por persona y por país
- **Ruta:** `/settings/user-costs` · **Rol:** hr (rrhh) · **Tipo:** auditoría
- **Precondición:** sesión `rrhh@example.com` (capacidad de costes).
- **Pasos:**
  1. Abrir «Estructura de coste», cambiar el coste de una persona y un valor por país; guardar.
  2. Mirar la rentabilidad del proyecto de esa persona.
- **Esperado:**
  - La rentabilidad usa el coste nuevo desde su fecha; consta en la auditoría con quien lo cambió (dato sensible: solo admin y RRHH lo ven).
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CFG-093 · Estructura de coste: acceso denegado
- **Ruta:** `/settings/user-costs` · **Rol:** pm (ana.torres), employee (luis.vega) · **Tipo:** seguridad
- **Precondición:** sesiones de ambos.
- **Pasos:**
  1. Abrir la ruta con cada uno.
- **Esperado:**
  - Acceso denegado para ambos.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CFG-094 · Proveedores: plantillas, tipos de servicio y umbrales
- **Ruta:** `/settings/proveedores` · **Rol:** pm (ana.torres) · **Tipo:** auditoría
- **Precondición:** sesión `ana.torres`.
- **Pasos:**
  1. Abrir «Proveedores», crear una plantilla de contrato, un tipo de servicio gestionado y una unidad de cobro; cambiar un umbral; guardar.
- **Esperado:**
  - Los elementos aparecen al crear contratos de proveedor; cambios auditados; `luis.vega` recibe acceso denegado.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CFG-095 · Clientes internos: servicios compartidos y reparto
- **Ruta:** `/settings/clientes-internos` · **Rol:** admin · **Tipo:** auditoría
- **Precondición:** sesión `admin` (capacidad de cargos internos).
- **Pasos:**
  1. Abrir «Clientes internos», crear un servicio compartido con un criterio de reparto; guardar.
- **Esperado:**
  - El servicio aparece con su criterio de reparto.
  - Auditado; `ana.torres` recibe acceso denegado.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CFG-096 · Finanzas: los importes no muestran identificadores
- **Ruta:** `/settings/rates`, `/settings/user-costs`, `/settings/divisas` · **Rol:** admin · **Tipo:** funcional
- **Precondición:** sesión `admin`.
- **Pasos:**
  1. Recorrer las tres secciones.
- **Esperado:**
  - Personas, países, monedas y proyectos aparecen por nombre o código legible; nunca por un UUID.
- **Resultado:** ☐ OK ☐ KO — notas:

## Aprobaciones y políticas

### UAT-CFG-097 · Flujos de aprobación: diseñar un flujo
- **Ruta:** `/settings/approval-workflows` · **Rol:** admin · **Tipo:** auditoría
- **Precondición:** sesión `admin`.
- **Pasos:**
  1. Abrir «Flujos de aprobación», elegir la entidad «Gastos» y crear un flujo de dos pasos con aprobadores distintos.
  2. Enviar un gasto como `luis.vega`.
- **Esperado:**
  - El gasto recorre los dos pasos; el flujo y su alta constan en la auditoría y como proceso en BPM.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CFG-098 · Flujo de aprobación sin aprobador
- **Ruta:** `/settings/approval-workflows` · **Rol:** admin · **Tipo:** negativo
- **Precondición:** formulario de flujo abierto.
- **Pasos:**
  1. Guardar un paso sin aprobador.
  2. Con `ana.torres` abrir la sección por dirección.
- **Esperado:**
  - Se rechaza con mensaje legible; `ana.torres` recibe acceso denegado a esta sección.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CFG-099 · Políticas y reglas: crear y simular
- **Ruta:** `/settings/policies` · **Rol:** admin · **Tipo:** auditoría
- **Precondición:** sesión `admin`.
- **Pasos:**
  1. Abrir «Políticas y reglas», elegir el dominio «gastos» y crear una regla (por ejemplo, justificante obligatorio por encima de un importe).
  2. Usar el simulador con una entidad existente.
- **Esperado:**
  - El simulador muestra qué entidades afectaría la regla; la regla activa se aplica al crear un gasto.
  - El alta consta en la auditoría.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CFG-100 · Políticas: regla con condición inválida
- **Ruta:** `/settings/policies` · **Rol:** admin · **Tipo:** negativo
- **Precondición:** formulario de regla abierto.
- **Pasos:**
  1. Guardar una regla con un importe no numérico.
  2. Con `ana.torres` abrir la sección por dirección.
- **Esperado:**
  - Mensaje de validación y no se crea; `ana.torres` recibe acceso denegado.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CFG-101 · Flujos de demanda: tipos y fases
- **Ruta:** `/settings/demanda` · **Rol:** admin · **Tipo:** auditoría
- **Precondición:** sesión `admin`.
- **Pasos:**
  1. Abrir «Flujos de demanda», crear un tipo de solicitud con un flujo por fases (responsables, plazos, avisos y comité).
  2. Crear una solicitud de ese tipo en Demanda.
- **Esperado:**
  - La solicitud recorre las fases con los responsables y plazos definidos; el alta consta en la auditoría.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CFG-102 · Flujos de demanda: acceso denegado
- **Ruta:** `/settings/demanda` · **Rol:** pm (ana.torres) · **Tipo:** seguridad
- **Precondición:** sesión `ana.torres`.
- **Pasos:**
  1. Abrir la ruta por dirección.
- **Esperado:**
  - Acceso denegado (solo dirección configura la demanda).
- **Resultado:** ☐ OK ☐ KO — notas:

## IA e idiomas

### UAT-CFG-103 · Proveedores de IA y Gobierno de IA desde Configuración
- **Ruta:** `/settings/ai-hub` y `/settings/ai-governance` · **Rol:** admin · **Tipo:** funcional
- **Precondición:** sesión `admin`.
- **Pasos:**
  1. Abrir las dos secciones del grupo «IA e idiomas».
- **Esperado:**
  - Se abren con sus pestañas y datos; el detalle está en UAT-IA-001 a UAT-IA-018.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CFG-104 · Idiomas: palabras propias en la aplicación y en el portal
- **Ruta:** `/settings/idiomas` · **Rol:** admin · **Tipo:** auditoría
- **Precondición:** sesión `admin`.
- **Pasos:**
  1. Abrir «Idiomas».
  2. En la pestaña de la aplicación, elegir un idioma, buscar un texto, cambiarlo y guardar.
  3. Hacer lo mismo en la pestaña del portal y abrir el portal de clientes en ese idioma.
  4. Quitar los dos cambios.
- **Esperado:**
  - Se ve el texto propio en cada sitio y, al quitarlo, vuelve el original. Los idiomas de la aplicación interna no se pueden desactivar; los del portal, sí (UAT-CFG-294).
  - Los cambios constan en la auditoría.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CFG-105 · Idiomas: cambiar el mío y acceso denegado
- **Ruta:** `/settings/idiomas` · **Rol:** admin · **Tipo:** negativo
- **Precondición:** sesión `admin`.
- **Pasos:**
  1. Cambiar el idioma propio a inglés y volver a castellano.
  2. Con `ana.torres` abrir la sección por dirección.
- **Esperado:**
  - Cambia solo para quien lo toca, en ese navegador; `ana.torres` recibe acceso denegado a la sección.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CFG-294 · Idiomas del portal: activos y por defecto (PENDIENTE 97)
- **Ruta:** `/settings/idiomas` > Portal · **Rol:** admin · **Tipo:** funcional · auditoría · i18n
- **Precondición:** sesión `admin`; de fábrica, los 8 idiomas del portal activos.
- **Pasos:**
  1. Abrir «Idiomas», pestaña del portal: arriba, «Idiomas que ofrece el portal».
  2. Desmarcar alemán, italiano, polaco y chino; elegir francés como idioma por defecto y pulsar «Guardar idiomas».
  3. Desmarcar el idioma por defecto (francés).
  4. Volver a dejar los 8 marcados y el idioma por defecto que había; guardar. Repetir los pasos 1-2 en en y zh.
- **Esperado:**
  - Paso 2: «Idiomas del portal guardados»; al recargar siguen así. El idioma por defecto solo deja elegir entre los marcados.
  - Paso 3: el idioma por defecto pasa solo al primero marcado; sin ninguno marcado sale «Deja al menos un idioma activo.» y no se puede guardar.
  - Los idiomas de la aplicación interna (español, inglés, chino) no cambian en ningún momento.
  - En la auditoría consta cada cambio (`portal_idiomas`) con lo de antes y lo de después, quién y cuándo.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CFG-295 · Idiomas del portal: reglas del servidor y acceso denegado
- **Ruta:** `PUT /api/v1/settings/portal-languages` · **Rol:** admin, pm · **Tipo:** negativo · seguridad
- **Precondición:** sesión `admin` y sesión `ana.torres` (pm).
- **Pasos:**
  1. Con `admin`, enviar `idiomas_activos: []`; después `["es","fr"]` con `idioma_por_defecto: "de"`; después `["es","ja"]`.
  2. Con `ana.torres`, abrir `GET /api/v1/settings/portal-languages`.
- **Esperado:**
  - Paso 1: 422 con código `portal_idiomas_sin_activos`, `portal_idioma_por_defecto_inactivo` y `portal_idioma_no_admitido`; nada cambia.
  - Paso 2: acceso denegado (403).
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CFG-106 · Traducción en tiempo real: ajustes y prueba
- **Ruta:** `/settings/traduccion` · **Rol:** admin · **Tipo:** funcional
- **Precondición:** proveedor de IA activo.
- **Pasos:**
  1. Abrir «Traducción», activar la traducción entre operador y cliente, añadir un término al glosario y usar la prueba.
- **Esperado:**
  - La prueba devuelve el texto traducido respetando el glosario; queda auditado el cambio de ajustes.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CFG-107 · Traducción sin proveedor de IA
- **Ruta:** `/settings/traduccion` · **Rol:** admin · **Tipo:** negativo
- **Precondición:** empresa sin proveedor de IA.
- **Pasos:**
  1. Pulsar la prueba de traducción.
- **Esperado:**
  - Aviso legible de que no hay proveedor configurado; ninguna traza.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CFG-108 · Asignación por IA: configuración desde Ajustes
- **Ruta:** `/settings/ia-asignacion` · **Rol:** hr (rrhh) · **Tipo:** auditoría
- **Precondición:** sesión `rrhh@example.com` (capacidad de configurar la asignación).
- **Pasos:**
  1. Abrir «Asignación por IA» en Configuración, cambiar el modo del motor y un umbral; guardar.
  2. Con `ana.torres` abrir la sección por dirección.
- **Esperado:**
  - El cambio se refleja en `/semantic-engine` (UAT-IA-040) y consta en la auditoría; `ana.torres` recibe acceso denegado.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CFG-109 · Asistente de reuniones: consentimiento y retención
- **Ruta:** `/settings/reuniones` · **Rol:** admin · **Tipo:** auditoría
- **Precondición:** sesión `admin` (capacidad de configurar reuniones).
- **Pasos:**
  1. Abrir «Asistente de reuniones», activar el aviso y consentimiento de grabación y fijar días de retención de audio y transcripción; guardar.
- **Esperado:**
  - Los valores se aplican a las reuniones nuevas; la retención respeta el bloqueo legal; cambio auditado.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CFG-110 · Asistente de reuniones: retención inválida y acceso denegado
- **Ruta:** `/settings/reuniones` · **Rol:** admin, pm (ana.torres) · **Tipo:** negativo
- **Precondición:** sesiones de ambos.
- **Pasos:**
  1. Con `admin` escribir retención 0 o negativa y guardar.
  2. Con `ana.torres` abrir la ruta.
- **Esperado:**
  - El valor se rechaza con mensaje; `ana.torres` recibe acceso denegado.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CFG-111 · Idioma por defecto de la empresa
- **Ruta:** `/settings/general` · **Rol:** admin · **Tipo:** i18n
- **Precondición:** sesión `admin`.
- **Pasos:**
  1. Cambiar el idioma por defecto a inglés y crear un usuario nuevo.
  2. Iniciar sesión con él.
- **Esperado:**
  - El usuario nuevo entra en inglés; los ya existentes conservan su idioma; consta en la auditoría.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CFG-112 · Secciones de IA: acceso denegado a quien no administra
- **Ruta:** `/settings/ai-hub`, `/settings/ai-governance`, `/settings/idiomas`, `/settings/traduccion`, `/settings/reuniones` · **Rol:** employee (luis.vega) · **Tipo:** seguridad
- **Precondición:** sesión `luis.vega`.
- **Pasos:**
  1. Abrir cada ruta por dirección.
- **Esperado:**
  - Las cinco dan acceso denegado; ninguna muestra claves ni costes.
- **Resultado:** ☐ OK ☐ KO — notas:

## Integraciones

### UAT-CFG-113 · Credenciales de integraciones: guardar y no mostrar
- **Ruta:** `/settings/integrations` · **Rol:** admin · **Tipo:** auditoría
- **Precondición:** sesión `admin`.
- **Pasos:**
  1. Abrir «Credenciales de integraciones», escribir una clave de prueba en un proveedor y guardar.
  2. Recargar la sección.
- **Esperado:**
  - La clave no se vuelve a mostrar (aparece como configurada); el cambio consta en la auditoría sin el valor.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CFG-114 · Credenciales de integraciones: acceso denegado
- **Ruta:** `/settings/integrations` · **Rol:** pm (ana.torres) · **Tipo:** seguridad
- **Precondición:** sesión `ana.torres`.
- **Pasos:**
  1. Abrir la ruta por dirección.
- **Esperado:**
  - Acceso denegado.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CFG-115 · Firma electrónica: proveedor y credenciales
- **Ruta:** `/settings/esign` · **Rol:** admin · **Tipo:** auditoría
- **Precondición:** sesión `admin`.
- **Pasos:**
  1. Abrir «Firma electrónica», elegir proveedor (DocuSign o Adobe Sign) y rellenar sus credenciales de prueba; guardar.
- **Esperado:**
  - La configuración queda guardada sin mostrar secretos y auditada; en `/esign` se puede crear una solicitud con ese proveedor.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CFG-116 · Firma electrónica sin credenciales
- **Ruta:** `/settings/esign` y `/esign` · **Rol:** admin · **Tipo:** negativo
- **Precondición:** sin credenciales guardadas.
- **Pasos:**
  1. Crear una solicitud de firma en `/esign`.
  2. Abrir en el mensaje el enlace a Configuración.
- **Esperado:**
  - Aviso «Configura las credenciales en Ajustes → Firma electrónica»; no se envía nada.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CFG-117 · Fuentes de uso de licencias
- **Ruta:** `/settings/alm-fuentes` · **Rol:** admin · **Tipo:** funcional
- **Precondición:** sesión `admin`.
- **Pasos:**
  1. Abrir «Fuentes de uso de licencias», crear una fuente con credenciales de prueba, pulsar la prueba y sincronizar.
  2. Con `ana.torres` abrir la sección por dirección.
- **Esperado:**
  - La prueba informa del resultado legible; el mapeo de usuarios se muestra por nombre; cambios auditados; `ana.torres` recibe acceso denegado.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CFG-118 · Microsoft 365: Teams y calendario
- **Ruta:** `/settings/m365` · **Rol:** admin · **Tipo:** negativo
- **Precondición:** sin credenciales de Microsoft (entorno Docker sin cuentas).
- **Pasos:**
  1. Abrir «Microsoft 365».
  2. Pulsar la prueba de conexión.
- **Esperado:**
  - Se explica que faltan variables de la instalación o credenciales, con texto legible; la aplicación sigue funcionando.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CFG-119 · Informes de Microsoft 365: credenciales de Graph
- **Ruta:** `/settings/m365-informes` · **Rol:** admin · **Tipo:** auditoría
- **Precondición:** sesión `admin`.
- **Pasos:**
  1. Abrir la sección, escribir inquilino, id de cliente y secreto de prueba; guardar.
- **Esperado:**
  - El secreto no se vuelve a mostrar; el cambio consta en la auditoría; con credenciales inválidas la prueba muestra un fallo legible.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CFG-120 · Git: webhooks, secreto y enlace de ramas
- **Ruta:** `/settings/git` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** sesión `ana.torres` (capacidad de gobierno de proyectos).
- **Pasos:**
  1. Abrir «Git» y copiar las direcciones de webhook de GitHub y GitLab de la empresa.
  2. Comprobar si cada una tiene secreto.
- **Esperado:**
  - Se muestran las direcciones con el código de la empresa (no un identificador) y si tienen secreto; la sección es de solo lectura. Las llamadas se prueban en UAT-API.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CFG-121 · Git: acceso denegado
- **Ruta:** `/settings/git` · **Rol:** employee (luis.vega) · **Tipo:** seguridad
- **Precondición:** sesión `luis.vega`.
- **Pasos:**
  1. Abrir la ruta por dirección.
- **Esperado:**
  - Acceso denegado.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CFG-122 · Jira: conexión y sincronización
- **Ruta:** `/settings/jira` · **Rol:** admin · **Tipo:** negativo
- **Precondición:** sin cuenta de Jira.
- **Pasos:**
  1. Abrir «Jira», rellenar una dirección inexistente y pulsar la prueba.
  2. Con `ana.torres` abrir la sección por dirección.
- **Esperado:**
  - Error de conexión legible; no se guarda una conexión inválida como activa. `ana.torres` recibe acceso denegado.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CFG-123 · Empresa: SSO, webhooks y OAuth — webhooks entrantes
- **Ruta:** `/settings/enterprise` (pestaña «Webhooks») · **Rol:** admin · **Tipo:** auditoría
- **Precondición:** sesión `admin`.
- **Pasos:**
  1. Abrir la sección y la pestaña «Webhooks».
  2. Pulsar «Nuevo webhook», escribir «Nombre» y «Slug (URL)», elegir un «Flujo de trabajo» y «Crear».
  3. Copiar la «URL:» mostrada y abrir «Registro» del webhook.
- **Esperado:**
  - El webhook aparece con su URL y «N disparos»; el alta consta en la auditoría; sin webhooks: «Sin webhooks».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CFG-124 · Webhook con slug repetido y baja
- **Ruta:** `/settings/enterprise` (pestaña «Webhooks») · **Rol:** admin · **Tipo:** negativo
- **Precondición:** webhook ya creado.
- **Pasos:**
  1. Crear otro con el mismo slug.
  2. Eliminar el webhook («¿Eliminar este webhook?»).
- **Esperado:**
  - El duplicado se rechaza; la baja desaparece de la lista y su URL deja de responder; auditado.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CFG-125 · RGPD: solicitud de privacidad y plazos
- **Ruta:** `/settings/enterprise` (pestaña «RGPD») · **Rol:** admin · **Tipo:** auditoría
- **Precondición:** sesión `admin`.
- **Pasos:**
  1. Pulsar «Nueva solicitud», elegir «Acceso (Art. 15)», un usuario y «Notas»; crear.
  2. Pulsar «Procesar» y confirmar.
  3. Pulsar «Descargar copia».
  4. Crear otra de «Derecho al olvido (Art. 17)» y rechazarla con «Motivo del rechazo».
- **Esperado:**
  - La solicitud pasa de «Pendiente» a «En curso» o «Completada» y la copia descargada contiene los datos de la persona.
  - El rechazo pide motivo, que se comunica al interesado; todo consta en la auditoría.
  - La pestaña recuerda el plazo máximo de 30 días (art. 12 RGPD).
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CFG-126 · RGPD: supresión y limitación del tratamiento
- **Ruta:** `/settings/enterprise` (pestaña «RGPD») · **Rol:** admin · **Tipo:** negativo
- **Precondición:** persona de pruebas sin bloqueo legal; otra con bloqueo legal (UAT-CFG-171).
- **Pasos:**
  1. Procesar «Derecho al olvido» de la primera y leer el aviso de confirmación.
  2. Intentarlo con la persona bajo bloqueo legal.
  3. Crear una «Limitación del tratamiento (art. 18)» y levantarla con «Levantar limitación» y «Motivo».
- **Esperado:**
  - La supresión pide confirmación (los datos se borran y no se recuperan) y la persona queda como «Persona ya eliminada»; la bloqueada no se borra y se explica por qué.
  - La limitación aparece en «Limitaciones del tratamiento vigentes» y su levantamiento pide motivo.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CFG-127 · Correo: plantillas e historial de envíos
- **Ruta:** `/settings/enterprise` (pestaña «Correo») · **Rol:** admin · **Tipo:** funcional
- **Precondición:** SMTP sin configurar (Docker local).
- **Pasos:**
  1. Pulsar «Nueva plantilla», rellenar nombre, categoría, asunto y «HTML del cuerpo»; crear.
  2. Pulsar «Enviar correo», elegir la plantilla, un destinatario y «Enviar».
  3. Mirar «Historial de envíos».
- **Esperado:**
  - El envío figura como «Simulado (SMTP sin configurar)» sin error; con SMTP real, «Enviado» o «Fallido» con motivo.
  - Sin historial: «Sin historial de envíos».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CFG-128 · Integraciones nativas y mercado de conectores
- **Ruta:** `/settings/enterprise` (pestañas «Integraciones» y «Mercado de conectores») · **Rol:** admin · **Tipo:** funcional
- **Precondición:** sin credenciales externas.
- **Pasos:**
  1. En «Integraciones» configurar Slack con una URL de webhook de prueba; pulsar «Probar» y «Sincronizar».
  2. En «Mercado de conectores» instalar un conector, «Configurar», «Probar» y «Sincronizar».
  3. Desinstalar y confirmar.
- **Esperado:**
  - Sin red, «Probar» da «Error de conexión» legible; con un doble local la prueba confirma «Conexión verificada».
  - Desinstalar pide confirmación y avisa de que se borran credenciales y datos traídos salvo bloqueo legal; los secretos nunca se muestran.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CFG-129 · SSO: añadir proveedor OIDC
- **Ruta:** `/settings/enterprise` (pestaña «SSO») · **Rol:** admin · **Tipo:** auditoría
- **Precondición:** un proveedor OIDC de pruebas (por ejemplo un Keycloak local en Docker).
- **Pasos:**
  1. Pulsar «Añadir proveedor», elegir «OIDC Genérico», rellenar «Client ID *», «Client Secret *» y «Discovery URL».
  2. Elegir «Quién entra con este proveedor» y «Rol para usuarios nuevos».
  3. «Guardar SSO» y pulsar «Verificar configuración».
  4. Cerrar sesión y comprobar el botón de acceso del proveedor.
- **Esperado:**
  - «Configuración válida»; el botón de SSO aparece en la pantalla de inicio de sesión y el alta consta en la auditoría.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CFG-130 · SSO: configuración incompleta y dominios
- **Ruta:** `/settings/enterprise` (pestaña «SSO») · **Rol:** admin · **Tipo:** negativo
- **Precondición:** proveedor creado.
- **Pasos:**
  1. Dejar «Client Secret *» vacío en uno nuevo y guardar.
  2. Poner «Dominios permitidos» = `otra.com` y entrar con un usuario de otro dominio.
- **Esperado:**
  - «Configuración incompleta» y no se activa; el usuario de dominio no permitido es rechazado con un mensaje legible.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CFG-131 · Claves de API: crear, usar y revocar
- **Ruta:** `/settings/enterprise` (pestaña «Claves de API») · **Rol:** admin · **Tipo:** auditoría
- **Precondición:** sesión `admin`.
- **Pasos:**
  1. Pulsar «Nueva clave de API», escribir «Nombre de la clave» y «Límite por hora»; crear.
  2. Copiar la clave mostrada («Cópiala ahora — no se mostrará de nuevo»).
  3. Cerrar el aviso y recargar.
  4. Pulsar «Revocar» y confirmar.
- **Esperado:**
  - La clave se muestra una sola vez y luego «Nunca usado» o su último uso; tras revocar deja de valer (ver UAT-API-001 a UAT-API-006); creación y revocación constan en la auditoría.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CFG-132 · Auditoría de empresa: cadena de integridad y exportación firmada
- **Ruta:** `/settings/enterprise` (pestaña «Auditoría») · **Rol:** admin · **Tipo:** auditoría
- **Precondición:** al menos 20 entradas de auditoría en la empresa.
- **Pasos:**
  1. Abrir «Auditoría»; leer «Registro de auditoría (últimos 30)» y los eventos de recuperación de contraseña.
  2. En «Cadena de integridad» pulsar «Verificar».
  3. Pulsar «Exportar firmado» y guardar el fichero.
  4. Pulsar «Comparar con una exportación…» y elegir ese mismo fichero.
- **Esperado:**
  - «Cadena íntegra» con «N entradas comprobadas» y la «última» entrada.
  - Al comparar: «La última entrada de esa exportación (#N) sigue en la cadena.».
  - Se lee la explicación «Cada entrada va encadenada con la anterior y firmada: un cambio, un borrado o una entrada inventada se detecta.».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CFG-133 · Registro de webhooks salientes
- **Ruta:** `/settings/webhook-log` · **Rol:** admin · **Tipo:** funcional
- **Precondición:** un webhook saliente que haya disparado llamadas.
- **Pasos:**
  1. Abrir «Registro de webhooks», filtrar por webhook, evento y resultado («Solo fallidas»).
  2. Abrir el detalle de una llamada.
  3. Si hay suspendidos, pulsar «Reactivar».
- **Esperado:**
  - KPI «Webhooks configurados», «Llamadas totales», «Exitosas» y «Fallidas»; el detalle muestra «Estado HTTP», «Duración», «Contenido enviado» y «Respuesta».
  - Un webhook suspendido tras «N fallos seguidos» se reactiva y queda auditado; sin llamadas: «Los webhooks configurados aún no han disparado llamadas».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CFG-134 · Portal de desarrolladores: crear una aplicación
- **Ruta:** `/settings/developer` · **Rol:** pm (ana.torres) · **Tipo:** auditoría
- **Precondición:** sesión `ana.torres` (capacidad de desarrollo).
- **Pasos:**
  1. Abrir «Portal de desarrolladores» y registrar una aplicación con nombre, alcances y URL de redirección.
  2. Copiar el secreto mostrado y recargar.
  3. Pulsar rotar secreto.
- **Esperado:**
  - El secreto se muestra una vez; al rotar se genera otro y el anterior deja de valer; ambos eventos constan en la auditoría. `luis.vega` recibe acceso denegado. Casos de API en UAT-API-007 a UAT-API-014.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CFG-135 · Agentes de código (MCP): estado y credenciales
- **Ruta:** `/settings/mcp` · **Rol:** admin y employee (luis.vega) · **Tipo:** funcional
- **Precondición:** servidor MCP apagado para la empresa.
- **Pasos:**
  1. Con `admin` abrir «Agentes de código (MCP)» y encender el servidor.
  2. Con `luis.vega` abrir la sección y generar una credencial propia.
  3. Con `luis.vega` intentar encender o apagar el servidor.
- **Esperado:**
  - `admin` enciende; `luis.vega` ve cómo conectar y genera su credencial (se muestra una sola vez); no puede cambiar el estado de la empresa.
  - Todo consta en la auditoría. Detalle en UAT-API.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CFG-136 · Del ticket al PR: configuración y prueba
- **Ruta:** `/settings/ticket-a-pr` · **Rol:** admin · **Tipo:** funcional
- **Precondición:** sesión `admin`; sin Docker de aislamiento ni credenciales Git.
- **Pasos:**
  1. Abrir «Del ticket al PR», revisar módulo, motor y modelo, credenciales Git, repositorios por proyecto, seguridad y límites.
  2. Pulsar la prueba de conexión.
  3. Con `ana.torres` abrir la sección por dirección.
- **Esperado:**
  - La prueba lista qué falla (Docker, imágenes, credencial Git, modelo) con textos legibles; los secretos solo se escriben y nunca se leen; los cambios constan en la auditoría. `ana.torres` recibe acceso denegado (solo dirección configura).
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CFG-137 · Importar datos: lanzador desde Excel e historial
- **Ruta:** `/settings/import` · **Rol:** pm (ana.torres); employee (luis.vega) · **Tipo:** funcional
- **Precondición:** alguna importación ya confirmada y otra rechazada por errores. PENDIENTE 99 (la importación CSV antigua está retirada).
- **Pasos:**
  1. Con `ana.torres` abrir «Importar datos».
  2. Pulsar «Importar» en «Proyectos y tareas»; descargar la plantilla y cerrar el asistente.
  3. Bajar al historial y abrir el detalle de la importación rechazada.
  4. Con `luis.vega` abrir la sección por dirección y llamar a `GET /api/v1/billing-reports/import/jobs`.
- **Esperado:**
  - La tabla lista los seis tipos (clientes y contactos, personas, proyectos y tareas, activos, imputaciones de horas, gastos) con su descripción; solo tienen botón los que la persona puede dar de alta a mano. El asistente es el mismo de cada pantalla (Excel, vista previa, todo o nada).
  - El historial muestra tipo, fecha, quién, estado, filas, altas por tipo, repetidas y errores; nunca nombres de fichero ni identificadores. El detalle de la rechazada da fila, columna y motivo en el idioma de la persona.
  - `luis.vega` recibe acceso denegado en la página y 403 en el historial (sus horas y gastos los importa con el botón «Importar» de `/time` y `/expenses`, UAT-MIT-266 y UAT-MIT-267).
  - Las rutas antiguas `/billing-reports/import/template|validate|execute` responden 404/405.
- **Resultado:** ☐ OK ☐ KO — notas:

## Seguridad y GRC

### UAT-CFG-138 · Seguridad de cuentas: ver la política con valores recomendados
- **Ruta:** `/settings/seguridad-cuentas` · **Rol:** admin · **Tipo:** funcional
- **Precondición:** sesión `admin`.
- **Pasos:**
  1. Abrir «Seguridad de cuentas» y la pestaña «Política».
  2. Recorrer los bloques «Contraseñas», «Bloqueo por intentos», «Segundo factor (MFA)», «Sesiones», «Acceso» y «Gobierno».
- **Esperado:**
  - Cada ajuste muestra «Recomendado: valor · fuente» (NIST, ISO 27001, CIS); si el acceso de recuperación del superadministrador está encendido se ve el aviso correspondiente.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CFG-139 · Política de contraseñas: cambiar y aplicar
- **Ruta:** `/settings/seguridad-cuentas` · **Rol:** admin · **Tipo:** auditoría
- **Precondición:** sesión `admin`; usuario de pruebas.
- **Pasos:**
  1. Subir «Longitud mínima» a 14, escribir el «Motivo (queda en la auditoría)» y pulsar «Guardar N cambios».
  2. Con el usuario de pruebas, cambiar su contraseña por una de 10 caracteres.
- **Esperado:**
  - Aviso «Política guardada» (o «Pendiente de la aprobación de otro administrador» si la separación de funciones está activa).
  - El cambio de 10 caracteres se rechaza con la regla «Entre 14 y N caracteres».
  - La auditoría guarda el motivo y los valores.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CFG-140 · Política: valores incoherentes
- **Ruta:** `/settings/seguridad-cuentas` · **Rol:** admin · **Tipo:** negativo
- **Precondición:** sección abierta.
- **Pasos:**
  1. Poner «Longitud mínima» mayor que «Longitud máxima» y guardar.
  2. Guardar sin cambios.
- **Esperado:**
  - El primero se rechaza («No se pudo guardar la política» con el motivo); el segundo muestra «No había cambios».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CFG-141 · Bloqueo por intentos fallidos
- **Ruta:** `/settings/seguridad-cuentas` · **Rol:** admin · **Tipo:** seguridad
- **Precondición:** umbral de intentos fijado en 3 y usuario de pruebas.
- **Pasos:**
  1. Fallar el inicio de sesión del usuario tres veces.
  2. Intentar con la contraseña correcta.
  3. En la pestaña «Usuarios» comprobar «Bloqueada N min» y pulsar «Desbloquear».
- **Esperado:**
  - Con la cuenta bloqueada ni la contraseña correcta entra; el mensaje no revela si el usuario existe.
  - Al desbloquear entra. El desbloqueo consta en la auditoría.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CFG-142 · MFA obligatorio con periodo de gracia
- **Ruta:** `/settings/seguridad-cuentas` · **Rol:** admin · **Tipo:** seguridad
- **Precondición:** usuario de pruebas sin MFA.
- **Pasos:**
  1. Activar MFA obligatorio para su rol con periodo de gracia de 1 día.
  2. Entrar con el usuario y ver la banda «Tu empresa exige un segundo factor: configúralo antes del …».
  3. Pasar la gracia (cambiando la fecha en la política) y volver a entrar.
- **Esperado:**
  - En gracia puede trabajar con la banda; vencida, solo puede configurar el MFA («Tu empresa exige un segundo factor y el periodo de gracia ha terminado»).
  - En la pestaña «Usuarios» se ve «Sin MFA, gracia hasta …» o «Sin MFA (gracia vencida)».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CFG-143 · Sesiones: límites y cierre
- **Ruta:** `/settings/seguridad-cuentas` (pestaña «Sesiones») · **Rol:** admin · **Tipo:** funcional
- **Precondición:** usuario de pruebas con sesión en dos navegadores.
- **Pasos:**
  1. Abrir la pestaña «Sesiones» y ver «Dispositivo», «Método», «Inicio» y «Última actividad».
  2. Pulsar «Cerrar» en una sesión.
  3. En el navegador afectado, pulsar cualquier opción.
- **Esperado:**
  - La sesión cerrada deja de funcionar en su siguiente petición y desaparece de la lista; consta en la auditoría.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CFG-144 · Acceso: restricción por IP que no deja fuera a quien la fija
- **Ruta:** `/settings/seguridad-cuentas` · **Rol:** admin · **Tipo:** negativo
- **Precondición:** sesión `admin`.
- **Pasos:**
  1. En «Acceso» escribir una lista de IP que no incluya la tuya y guardar.
- **Esperado:**
  - Se rechaza con un aviso de que tu IP debe quedar dentro de la lista; el superadministrador de plataforma queda fuera de la restricción (vía de recuperación).
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CFG-145 · Aprobaciones de seguridad con segundo administrador
- **Ruta:** `/settings/seguridad-cuentas` (pestaña «Aprobaciones») · **Rol:** admin (dos administradores) · **Tipo:** seguridad
- **Precondición:** separación de funciones activa y dos administradores (crear un segundo en UAT-CFG-034).
- **Pasos:**
  1. Con `admin` cambiar una política: queda «Pendiente».
  2. Con el mismo `admin`, intentar aprobarlo.
  3. Con el segundo administrador pulsar «Aprobar» con «Comentario».
- **Esperado:**
  - El primero no puede aprobar lo suyo; el segundo sí y el cambio pasa a «Aplicada»; caduca a los 7 días si nadie decide («Caducada»). Todo consta en la auditoría.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CFG-146 · Usuarios: forzar cambio de contraseña a una persona y a todos
- **Ruta:** `/settings/seguridad-cuentas` (pestaña «Usuarios») · **Rol:** admin · **Tipo:** auditoría
- **Precondición:** usuario de pruebas.
- **Pasos:**
  1. Pulsar «Forzar cambio» en el usuario y entrar con él.
  2. Pulsar «Forzar el cambio a todos» y confirmar.
- **Esperado:**
  - El usuario ve «Cambia tu contraseña» al entrar; el masivo avisa «N usuarios tendrán que cambiar la contraseña» y excluye a quien lo lanza; consta en la auditoría.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CFG-147 · Contraseña temporal
- **Ruta:** `/settings/seguridad-cuentas` (pestaña «Usuarios») · **Rol:** admin · **Tipo:** seguridad
- **Precondición:** usuario de pruebas.
- **Pasos:**
  1. Pulsar «Contraseña temporal», confirmar y copiar la clave mostrada.
  2. Pulsar «Entendido» y recargar.
  3. Entrar con la temporal.
- **Esperado:**
  - La clave se muestra solo esta vez con su fecha de caducidad; al entrar obliga a cambiarla y las sesiones anteriores se cierran.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CFG-148 · Restablecer el MFA de una persona
- **Ruta:** `/settings/seguridad-cuentas` (pestaña «Usuarios») · **Rol:** admin · **Tipo:** auditoría
- **Precondición:** usuario con TOTP activado.
- **Pasos:**
  1. Pulsar «Restablecer MFA» y confirmar.
- **Esperado:**
  - Se borran TOTP, passkeys, códigos y dispositivos y se cierran sus sesiones; con separación de funciones queda como petición pendiente de otro administrador; consta en la auditoría.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CFG-149 · Forzar restablecimiento con enlace por correo
- **Ruta:** `/settings/seguridad-cuentas` (pestaña «Usuarios») · **Rol:** admin · **Tipo:** funcional
- **Precondición:** usuario con correo.
- **Pasos:**
  1. Pulsar «Forzar restablecimiento» y confirmar.
- **Esperado:**
  - Mensaje «Restablecimiento forzado: sesiones cerradas y enlace enviado.»; si no tiene correo o está inactivo, «… no se ha enviado enlace (sin correo o cuenta inactiva).».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CFG-150 · Dispositivos de confianza
- **Ruta:** `/profile` y `/settings/mfa` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** MFA activado y «recordar dispositivo» marcado.
- **Pasos:**
  1. Cerrar sesión y volver a entrar desde el mismo navegador.
  2. En «Dispositivos de confianza» pulsar «Olvidar este dispositivo».
- **Esperado:**
  - En el dispositivo de confianza no se pide el código hasta la fecha indicada; al olvidarlo se vuelve a pedir.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CFG-151 · Seguridad de cuentas: acceso denegado
- **Ruta:** `/settings/seguridad-cuentas` · **Rol:** pm (ana.torres), hr (rrhh), employee (luis.vega) · **Tipo:** seguridad
- **Precondición:** tres sesiones.
- **Pasos:**
  1. Abrir la ruta por dirección con cada uno.
- **Esperado:**
  - Acceso denegado en los tres.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CFG-152 · Recertificación: abrir una campaña
- **Ruta:** `/settings/seguridad-cuentas` (pestaña «Recertificación») · **Rol:** admin · **Tipo:** auditoría
- **Precondición:** sesión `admin`.
- **Pasos:**
  1. Pulsar «Abrir campaña» en «Nueva campaña de recertificación».
- **Esperado:**
  - Se fotografía el acceso de cada usuario activo asignado a su responsable (o a `admin`); la campaña sale «Abierta» con «Pendientes» y «Vence»; consta en la auditoría.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CFG-153 · Recertificación: decidir como responsable
- **Ruta:** `/settings/recertificacion` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** campaña abierta con accesos de su equipo.
- **Pasos:**
  1. Abrir «Recertificación de accesos» y elegir un acceso.
  2. Intentar decidir «Revocar» sin justificación.
  3. Escribir la «Justificación (evidencia)» y decidir.
- **Esperado:**
  - Sin justificación se rechaza; con ella la decisión («Mantener», «Revocar» o «Modificar») se guarda y descuenta de «Pendientes». Sin accesos: «No tienes accesos pendientes de revisar.».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CFG-154 · Recertificación: cerrar campaña y revocar
- **Ruta:** `/settings/seguridad-cuentas` (pestaña «Recertificación») · **Rol:** admin · **Tipo:** auditoría
- **Precondición:** campaña con una decisión «Revocar» y accesos sin decidir.
- **Pasos:**
  1. Pulsar «Cerrar campaña» y leer «Quedan N accesos sin decidir…».
  2. Pulsar «Cerrar y revocar».
- **Esperado:**
  - Aviso «Campaña cerrada (N cuentas desactivadas)»; la cuenta marcada «Revocar» queda inactiva; «Cancelar» no cierra; todo auditado.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CFG-155 · Recertificación: acceso denegado a empleados
- **Ruta:** `/settings/recertificacion` · **Rol:** employee (luis.vega) · **Tipo:** seguridad
- **Precondición:** sesión `luis.vega`.
- **Pasos:**
  1. Abrir la ruta por dirección.
- **Esperado:**
  - Acceso denegado (solo responsables y dirección revisan accesos); un `team_lead` y `rrhh@example.com` sí entran.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CFG-156 · Mi verificación en dos pasos: activar TOTP
- **Ruta:** `/settings/mfa` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** `luis.vega` sin MFA y una app de autenticación (o generador de código de pruebas).
- **Pasos:**
  1. Abrir «Mi verificación en dos pasos».
  2. Escanear el QR e introducir el código.
  3. Guardar los códigos de recuperación.
  4. Cerrar sesión y volver a entrar.
- **Esperado:**
  - Se activa «Protege tu cuenta con autenticación TOTP»; al entrar pide el código; los códigos de recuperación se muestran una sola vez.
  - Queda en la auditoría.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CFG-157 · MFA con código incorrecto
- **Ruta:** `/settings/mfa` · **Rol:** employee (luis.vega) · **Tipo:** negativo
- **Precondición:** MFA en activación.
- **Pasos:**
  1. Escribir un código de seis dígitos erróneo.
- **Esperado:**
  - Mensaje de código incorrecto; MFA no se activa; tras varios fallos seguidos se limita el ritmo con un aviso legible.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CFG-158 · SoD: crear una regla de segregación de funciones
- **Ruta:** `/settings/grc` (pestaña «Segregación SoD») · **Rol:** admin · **Tipo:** auditoría
- **Precondición:** sesión `admin`.
- **Pasos:**
  1. Abrir la pestaña y crear una regla que prohíba a la misma persona crear y aprobar gastos.
  2. Desactivarla («Desactivar regla SoD») y reactivarla.
  3. Retirarla («Retirar regla SoD») confirmando «¿Retirar esta regla SoD? Deja de evaluarse y queda en el historial.».
- **Esperado:**
  - La regla se evalúa mientras está activa, aparece «Inactiva» al desactivarla y se conserva en el historial al retirarla; todo auditado.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CFG-159 · SoD: violaciones detectadas y resolución
- **Ruta:** `/settings/grc` (pestaña «Violaciones») · **Rol:** admin · **Tipo:** funcional
- **Precondición:** una persona con dos permisos en conflicto según una regla.
- **Pasos:**
  1. Abrir «Violaciones», filtrar «Pendientes» y refrescar.
  2. Pulsar «Resolver», escribir la «Nota de resolución (opcional)» y confirmar.
- **Esperado:**
  - La violación sale con «Usuario», «Contexto» y «Detectada»; tras resolver pasa a «Resuelta por …» con su nota; sin pendientes: «Sin violaciones pendientes».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CFG-160 · Flujos de mitigación
- **Ruta:** `/settings/grc` (pestaña «Flujos de mitigación») · **Rol:** admin · **Tipo:** funcional
- **Precondición:** sesión `admin`.
- **Pasos:**
  1. Abrir la pestaña y revisar los flujos de aprobación que mitigan riesgos SoD (pasos y estado Activo/Inactivo).
- **Esperado:**
  - Cada flujo muestra sus pasos; un riesgo con flujo activo figura como «Mitigado».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CFG-161 · Registro de auditoría GRC
- **Ruta:** `/settings/grc` (pestaña «Registro de auditoría») · **Rol:** admin · **Tipo:** auditoría
- **Precondición:** haber hecho varios cambios de configuración.
- **Pasos:**
  1. Abrir la pestaña, filtrar por severidad («Info», «Aviso», «Crítico») y refrescar.
- **Esperado:**
  - Cada evento muestra actor, acción, severidad e IP; es de solo lectura (no hay editar ni borrar); sin eventos: «Los eventos de seguridad aparecerán aquí conforme se produzcan».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CFG-162 · Cadena HMAC: la verificación detecta una alteración
- **Ruta:** `/settings/enterprise` (pestaña «Auditoría») · **Rol:** admin · **Tipo:** seguridad
- **Precondición:** copia de pruebas con acceso a la base en Docker local (solo en el entorno de pruebas).
- **Pasos:**
  1. Pulsar «Verificar» y comprobar «Cadena íntegra».
  2. En la copia de pruebas, alterar a mano el texto de una entrada antigua de auditoría.
  3. Pulsar «Verificar» de nuevo.
- **Esperado:**
  - Tras la alteración: «Cadena rota (N)» con la razón «la entrada se ha modificado» (o «no enlaza con la anterior» / «falta una entrada antes de esta»).
  - Si la causa es una clave rotada sin la anterior: «firmada con una clave que ya no se conoce».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CFG-163 · Exportación firmada y comparación detecta borrados
- **Ruta:** `/settings/enterprise` (pestaña «Auditoría») · **Rol:** admin · **Tipo:** seguridad
- **Precondición:** exportación firmada guardada (UAT-CFG-132) y copia de pruebas.
- **Pasos:**
  1. En la copia de pruebas borrar las últimas entradas de auditoría.
  2. Pulsar «Comparar con una exportación…» y elegir la exportación guardada.
  3. Repetir con un fichero cualquiera que no es una exportación.
- **Esperado:**
  - Con el borrado: «La última entrada de esa exportación (#N) ya no está o ha cambiado: se han borrado o alterado entradas.».
  - Con el fichero ajeno: «El fichero no es una exportación de la cadena (no trae «head»).».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CFG-164 · Verificación diaria de la cadena y su punto de control
- **Ruta:** `/settings/grc` (pestaña «Informe de cumplimiento») · **Rol:** admin · **Tipo:** funcional
- **Precondición:** trabajo de fondo de verificación (ver [23_trabajos_de_fondo.md](23_trabajos_de_fondo.md)) ejecutado al menos una vez.
- **Pasos:**
  1. Abrir el informe y localizar el control «Registro de auditoría inmutable en la base».
- **Esperado:**
  - El control indica si la cadena se verificó entera («Cadena entera verificada ahora») o desde el último punto de control («Desde el último punto de control») y su estado (cumple/revisar).
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CFG-165 · Informe de cumplimiento: medir, descargar firmado e imprimir
- **Ruta:** `/settings/grc` (pestaña «Informe de cumplimiento») · **Rol:** admin · **Tipo:** funcional
- **Precondición:** sesión `admin`.
- **Pasos:**
  1. Pulsar «Volver a medir».
  2. Revisar la tabla (Estado, Control, Medido, Marcos): MFA según la política, contraseñas caducadas, cuentas bloqueadas, cuentas con privilegios elevados, límites de sesión, restricciones de acceso, revisión periódica de accesos y acceso de recuperación del superadmin.
  3. Pulsar «Descargar firmado» y «Imprimir».
- **Esperado:**
  - Cada control muestra «cumple», «revisar», «contexto» o «no medible» con su valor medido y sus marcos.
  - El fichero firmado se descarga con la hora de la medición («Medido el …»).
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CFG-166 · Marcos y evidencias: registrar una evidencia
- **Ruta:** `/settings/grc` (pestaña «Marcos y evidencias») · **Rol:** admin · **Tipo:** auditoría
- **Precondición:** sesión `admin`.
- **Pasos:**
  1. Pulsar «Registrar evidencia», elegir «Control», «Tipo de evidencia» (Política, Captura, Informe), «Título» y «Ubicación del artefacto (URI)».
  2. Guardar.
- **Esperado:**
  - Aviso «Evidencia registrada» y aparece bajo su control; consta en la auditoría. Sin evidencias: «Sin evidencias registradas en este marco».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CFG-167 · Evidencia con SHA-256 inválido
- **Ruta:** `/settings/grc` (pestaña «Marcos y evidencias») · **Rol:** admin · **Tipo:** negativo
- **Precondición:** formulario de evidencia abierto.
- **Pasos:**
  1. Escribir «abc» en «SHA-256 del fichero (opcional)» y guardar.
- **Esperado:**
  - «El SHA-256 debe tener 64 caracteres hexadecimales»; no se guarda.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CFG-168 · Retención: vista previa antes de activar
- **Ruta:** `/settings/grc` (pestaña «Retención») · **Rol:** admin · **Tipo:** funcional
- **Precondición:** datos antiguos de un tipo (por ejemplo «Notificaciones» o «Envíos de formularios públicos»).
- **Pasos:**
  1. Abrir «Retención por tipo de registro».
  2. En una fila escribir un número de días y pulsar «Calcular».
- **Esperado:**
  - Se lee «Borraría X de Y vencidos (Z bloqueados)»; aún no se ha borrado nada. Los tipos se ven con nombres en castellano («Tickets cerrados», «Registro de uso de IA», «Respuestas NPS de clientes»…), nunca con el nombre de la tabla.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CFG-169 · Retención: activar y aplicar ahora
- **Ruta:** `/settings/grc` (pestaña «Retención») · **Rol:** admin · **Tipo:** auditoría
- **Precondición:** vista previa del caso anterior.
- **Pasos:**
  1. Pulsar «Guardar y activar» y comprobar el estado «Activa».
  2. Pulsar «Aplicar ahora».
  3. Pulsar «Apagar».
- **Esperado:**
  - Aviso «Retención aplicada: N registros borrados» y «Última pasada: N borrados, fecha»; los registros bloqueados siguen; al apagar el estado es «Apagada».
  - Activación, aplicación y apagado constan en la auditoría (el registro de auditoría en sí no se borra nunca).
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CFG-170 · Retención: mínimo de días
- **Ruta:** `/settings/grc` (pestaña «Retención») · **Rol:** admin · **Tipo:** negativo
- **Precondición:** pestaña abierta.
- **Pasos:**
  1. Escribir 0 días (o menos del mínimo indicado) y pulsar «Guardar y activar».
- **Esperado:**
  - Se rechaza indicando el mínimo permitido; la política anterior no cambia.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CFG-171 · Bloqueo legal: crear un bloqueo
- **Ruta:** `/settings/grc` (pestaña «Retención», bloque «Bloqueo legal») · **Rol:** admin · **Tipo:** auditoría
- **Precondición:** cliente de la demo con tickets cerrados.
- **Pasos:**
  1. Escribir «Referencia del caso», elegir el tipo («Todos los tipos» o uno), el «Campo» y el «Valor» del cliente, y pulsar «Bloquear».
- **Esperado:**
  - El bloqueo aparece como «Activo» con su caso; consta en la auditoría con el usuario.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CFG-172 · Bloqueo legal: impide borrar y retener
- **Ruta:** `/settings/grc` y `/settings/users` · **Rol:** admin · **Tipo:** seguridad
- **Precondición:** bloqueo activo sobre un cliente (caso anterior) y una retención activa con vista previa.
- **Pasos:**
  1. Calcular la retención del tipo afectado y comprobar «(Z bloqueados)».
  2. Intentar borrar a mano un registro bloqueado.
  3. Procesar una supresión RGPD sobre datos bloqueados.
- **Esperado:**
  - La retención no borra lo bloqueado; el borrado manual se rechaza con un mensaje legible (409); la supresión RGPD sobre lo bloqueado se rechaza explicando el motivo.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CFG-173 · Bloqueo legal: levantar
- **Ruta:** `/settings/grc` (pestaña «Retención») · **Rol:** admin · **Tipo:** auditoría
- **Precondición:** bloqueo activo.
- **Pasos:**
  1. Pulsar «Levantar» y confirmar.
  2. Repetir la retención sobre ese tipo.
- **Esperado:**
  - El bloqueo pasa a «Levantado» y deja de proteger; sin bloqueos: «Sin bloqueos legales»; el levantamiento consta en la auditoría.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CFG-174 · GRC: acceso denegado por rol
- **Ruta:** `/settings/grc` · **Rol:** pm (ana.torres), hr (rrhh), employee (luis.vega) · **Tipo:** seguridad
- **Precondición:** tres sesiones.
- **Pasos:**
  1. Abrir la ruta por dirección con cada uno.
- **Esperado:**
  - Acceso denegado en los tres; ningún dato de auditoría ni de retención visible.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CFG-175 · Certificaciones: avisos, caducidad y acceso de auditores
- **Ruta:** `/settings/certificaciones` · **Rol:** admin · **Tipo:** auditoría
- **Precondición:** sesión `admin`.
- **Pasos:**
  1. Abrir «Certificaciones», cambiar los días de aviso de vencimiento, la caducidad de evidencias y la duración del acceso temporal de auditores; guardar.
  2. Con `ana.torres` abrir la sección por dirección.
- **Esperado:**
  - Los valores se aplican al trabajo diario de vencimientos; valores negativos se rechazan; consta en la auditoría; `ana.torres` recibe acceso denegado a la configuración.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CFG-176 · Elevación temporal: pedir
- **Ruta:** `/settings/elevaciones` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** sesión `luis.vega`.
- **Pasos:**
  1. Abrir «Elevación temporal», elegir una capacidad, duración y «Motivo»; pedir.
  2. Pedir otra sin motivo.
- **Esperado:**
  - La primera queda pendiente de aprobación; sin motivo se rechaza. Quien pide ve solo sus peticiones.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CFG-177 · Elevación temporal: aprobar con separación de funciones y caducidad
- **Ruta:** `/settings/elevaciones` · **Rol:** admin y employee (luis.vega) · **Tipo:** seguridad
- **Precondición:** petición pendiente de `luis.vega`.
- **Pasos:**
  1. Con `admin` aprobar la petición.
  2. Con `luis.vega` usar la capacidad concedida.
  3. Esperar a que venza la ventana (o acortarla) y volver a usarla.
  4. Con `admin` pedir una elevación propia e intentar aprobarla él mismo.
- **Esperado:**
  - Mientras dura, `luis.vega` tiene el permiso; al caducar lo pierde solo y queda «Caducada»; nadie aprueba su propia elevación; todo consta en la auditoría (incluida la caducidad).
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CFG-178 · Clasificación de la información
- **Ruta:** `/settings/clasificacion` · **Rol:** admin · **Tipo:** auditoría
- **Precondición:** sesión `admin`.
- **Pasos:**
  1. Abrir «Clasificación de la información», renombrar un nivel, cambiar su color y bloquear su exportación; guardar.
  2. Subir un documento con ese nivel y tratar de exportarlo.
  3. Con `ana.torres` abrir la sección por dirección.
- **Esperado:**
  - El nivel nuevo se ve con su nombre y color; la exportación queda bloqueada con aviso legible; cambios auditados; `ana.torres` recibe acceso denegado.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CFG-179 · Cifrado en reposo: clave, rotación e informe
- **Ruta:** `/settings/cifrado` · **Rol:** admin · **Tipo:** auditoría
- **Precondición:** sesión `admin`; KMS local.
- **Pasos:**
  1. Abrir «Cifrado en reposo», elegir KMS local, rotar la clave y lanzar el recifrado.
  2. Descargar el informe firmado.
  3. Abrir un documento cifrado anterior.
- **Esperado:**
  - La rotación y el recifrado terminan sin perder acceso a los ficheros; el informe se descarga firmado; consta en la auditoría. Con un KMS de AWS, Azure o Google Cloud sin credenciales, error legible (sin parar la aplicación).
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CFG-180 · Administración del chat: retención, bloqueo legal, exportación y acceso denegado
- **Ruta:** `/settings/chat-admin` · **Rol:** admin y pm (ana.torres) · **Tipo:** seguridad
- **Precondición:** conversaciones de chat existentes.
- **Pasos:**
  1. Con `admin` abrir «Administración del chat» y cambiar la retención.
  2. En «Bloqueo legal», crear un caso añadiendo dos personas y un canal por su nombre, y quitar uno con su aspa.
  3. En «Webhooks», crear uno eligiendo el canal donde publica.
  4. En «Exportación legal», elegir personas, escribir un término y exportar.
  5. Con `ana.torres` abrir la ruta.
- **Esperado:**
  - En ningún sitio se pide ni se enseña un identificador. La retención respeta el bloqueo legal; la búsqueda y exportación quedan auditadas con el usuario y el motivo; `ana.torres` recibe acceso denegado.
- **Resultado:** ☐ OK ☐ KO — notas:

## Portal de clientes

### UAT-CFG-181 · Formularios públicos: crear y copiar enlace
- **Ruta:** `/settings/public-forms` · **Rol:** pm (ana.torres) · **Tipo:** auditoría
- **Precondición:** sesión `ana.torres` (capacidad de formularios públicos).
- **Pasos:**
  1. Abrir «Formularios públicos» y pulsar «Nuevo formulario».
  2. Escribir «Nombre», «Qué crea» = Ticket, «Prioridad por defecto» y «Mensaje de confirmación»; «Crear formulario».
  3. Pulsar «Copiar enlace» y «Copiar código para tu web».
- **Esperado:**
  - Avisos «Formulario creado», «Enlace copiado» y «Código del widget copiado»; consta en la auditoría. El uso del enlace se prueba en [20_portales_externos.md](20_portales_externos.md).
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CFG-182 · Formularios públicos: tarea sin proyecto destino y eliminar
- **Ruta:** `/settings/public-forms` · **Rol:** pm · **Tipo:** negativo
- **Precondición:** formulario de nuevo registro.
- **Pasos:**
  1. Elegir «Qué crea» = Tarea sin «Proyecto destino» y guardar.
  2. Eliminar un formulario y confirmar.
- **Esperado:**
  - Se exige proyecto destino; al eliminar se lee «El enlace público dejará de funcionar» y tras confirmar la dirección pública responde «Formulario no disponible».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CFG-183 · Formularios públicos: acceso denegado
- **Ruta:** `/settings/public-forms` · **Rol:** employee (luis.vega) · **Tipo:** seguridad
- **Precondición:** sesión `luis.vega`.
- **Pasos:**
  1. Abrir la ruta por dirección.
- **Esperado:**
  - Acceso denegado.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CFG-184 · Traducciones del portal: revisar el contenido traducido
- **Ruta:** `/settings/portal-translations` · **Rol:** admin · **Tipo:** auditoría
- **Precondición:** contenido del portal traducido automáticamente.
- **Pasos:**
  1. Abrir «Traducciones del portal», elegir un idioma y corregir una traducción; guardar.
  2. Abrir el portal en ese idioma.
  3. Con `ana.torres` abrir la sección por dirección.
- **Esperado:**
  - El portal muestra la corrección; el cambio consta en la auditoría; `ana.torres` recibe acceso denegado.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CFG-185 · Chat del portal: llamadas, adjuntos y plazos
- **Ruta:** `/settings/portal-chat` · **Rol:** admin · **Tipo:** auditoría
- **Precondición:** sesión `admin`.
- **Pasos:**
  1. Abrir «Chat del portal», desactivar las videollamadas, limitar los tipos y tamaño de adjuntos y fijar el plazo para editar o borrar mensajes; guardar.
  2. Probar en el portal con `pedro.garcia@acme.example.com`.
- **Esperado:**
  - El portal respeta cada ajuste (no ofrece videollamada, rechaza el adjunto grande); cambios auditados.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CFG-186 · Chat del portal: valores fuera de rango
- **Ruta:** `/settings/portal-chat` · **Rol:** admin · **Tipo:** negativo
- **Precondición:** sección abierta.
- **Pasos:**
  1. Escribir un tamaño de adjunto superior al máximo global de la plataforma y guardar.
- **Esperado:**
  - Se rechaza o se recorta al tope global indicándolo; nunca se guarda un valor mayor que el máximo.
- **Resultado:** ☐ OK ☐ KO — notas:

## Alertas y métricas

### UAT-CFG-187 · Alertas: umbrales, destinatarios y reglas propias
- **Ruta:** `/settings/alert-config` · **Rol:** admin · **Tipo:** auditoría
- **Precondición:** sesión `admin`.
- **Pasos:**
  1. Abrir «Alertas» y cambiar un umbral y quién recibe la notificación («Notificar a»: Admin, PM, RRHH, Empleado, Correo).
  2. En «Reglas personalizadas» crear una regla con nombre, métrica, condición, «Severidad» (Informativa, Aviso, Crítica) y «Minutos de espera entre avisos»; «Crear alerta».
- **Esperado:**
  - Los umbrales se guardan; la regla aparece activa y puede eliminarse con confirmación; cambios auditados.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CFG-188 · Alertas: regla sin nombre o sin métrica
- **Ruta:** `/settings/alert-config` · **Rol:** admin · **Tipo:** negativo
- **Precondición:** formulario de regla abierto.
- **Pasos:**
  1. Pulsar «Crear alerta» sin nombre ni métrica.
  2. Con `ana.torres` abrir la sección por dirección.
- **Esperado:**
  - «Nombre y métrica son obligatorios»; `ana.torres` recibe acceso denegado a la sección.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CFG-189 · Métricas propias para las alertas
- **Ruta:** `/settings/metrics` · **Rol:** admin · **Tipo:** auditoría
- **Precondición:** sesión `admin`.
- **Pasos:**
  1. Abrir «Métricas», crear «Ratio coste-ingreso» con operador «Divide» entre dos métricas del sistema; guardar.
  2. Usarla en una regla de alerta.
- **Esperado:**
  - La métrica aparece disponible para alertas y análisis; el alta consta en la auditoría.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CFG-190 · Métricas: operando incompleto y eliminar una en uso
- **Ruta:** `/settings/metrics` · **Rol:** admin · **Tipo:** negativo
- **Precondición:** métrica usada por una regla.
- **Pasos:**
  1. Guardar sin operando A ni métrica B.
  2. Eliminar la métrica en uso y leer la confirmación.
- **Esperado:**
  - Mensajes «Nombre y operando A son obligatorios» y «Selecciona la métrica B»; la baja avisa «Las reglas de alerta que la usen dejarán de funcionar»; queda auditado.
- **Resultado:** ☐ OK ☐ KO — notas:

## Sistema

### UAT-CFG-191 · Config. dinámica: cambiar un grupo sin reiniciar
- **Ruta:** `/settings/runtime-flags` · **Rol:** admin · **Tipo:** auditoría
- **Precondición:** sesión `admin`.
- **Pasos:**
  1. Abrir «Config. dinámica» y recorrer los grupos (SLA, Automatizaciones, Riesgo del proyecto, Proyectos y planificador, IA, Auditoría y cumplimiento, Semáforos, Motor analítico, Informes, Índice de documentos…).
  2. En «Automatizaciones» cambiar el intervalo del barrido y guardar el valor.
- **Esperado:**
  - El valor se aplica sin reiniciar y consta en la auditoría; cada ajuste muestra su etiqueta en castellano, nunca el nombre de la variable.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CFG-192 · Config. dinámica: ajuste de plataforma solo para el superadmin
- **Ruta:** `/settings/runtime-flags` · **Rol:** admin (superadmin) y un administrador de empresa que no sea superadmin · **Tipo:** seguridad
- **Precondición:** segunda empresa con su administrador (ver [21_plataforma_superadmin.md](21_plataforma_superadmin.md)).
- **Pasos:**
  1. En el grupo «Empresas» o «Observabilidad» localizar un ajuste con la nota «Solo superadmin».
  2. Con el administrador de empresa intentar cambiarlo.
  3. Repetirlo con `admin` (superadmin).
- **Esperado:**
  - Para el administrador de empresa el campo está deshabilitado y, si fuerza la llamada, recibe «Es un ajuste de la plataforma: sólo lo cambia el superadmin» (403).
  - El superadmin lo cambia y queda auditado.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CFG-193 · Config. dinámica: valor inválido y grupos con sección propia
- **Ruta:** `/settings/runtime-flags` · **Rol:** admin · **Tipo:** negativo
- **Precondición:** sección abierta.
- **Pasos:**
  1. Escribir texto en un ajuste numérico y guardar.
  2. Comprobar que el grupo de contraseñas no sale en la lista.
- **Esperado:**
  - El valor se rechaza con mensaje; las contraseñas se editan solo en «Seguridad de cuentas» (el servidor rechaza el grupo aquí indicando que se cambia en Configuración › Seguridad de cuentas).
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CFG-194 · Nivel de log del servidor y del navegador
- **Ruta:** `/settings/log-level` · **Rol:** admin · **Tipo:** funcional
- **Precondición:** sesión `admin`.
- **Pasos:**
  1. Abrir «Nivel de log», leer el «Nivel actual» del servidor y cambiarlo a DEBUG.
  2. Cambiar el nivel del navegador.
- **Esperado:**
  - Avisos de nivel cambiado en servidor y navegador; el cambio del servidor es en caliente; queda auditado. Volver a INFO al terminar.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CFG-195 · Nivel de log: acceso denegado
- **Ruta:** `/settings/log-level` · **Rol:** pm (ana.torres) · **Tipo:** seguridad
- **Precondición:** sesión `ana.torres`.
- **Pasos:**
  1. Abrir la ruta por dirección.
- **Esperado:**
  - Acceso denegado.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CFG-196 · Estado del sistema: aislamiento y crecimiento de la base
- **Ruta:** `/settings/system-state` · **Rol:** admin (superadmin) · **Tipo:** funcional
- **Precondición:** instalación con PostgreSQL.
- **Pasos:**
  1. Abrir «Estado del sistema».
  2. Leer el indicador de aislamiento de la base de datos (rol y tablas protegidas frente a las esperadas).
  3. Leer el recuadro de crecimiento de la base por tabla y su aviso de umbral.
- **Esperado:**
  - El aislamiento muestra todas las tablas protegidas; el crecimiento lista las tablas con nombre legible y marca las que superan el umbral con un aviso; el estado interno se presenta de solo lectura con la advertencia de que editarlo puede romper el módulo.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CFG-197 · Estado del sistema: crecimiento solo para superadmin
- **Ruta:** `/settings/system-state` · **Rol:** administrador de empresa no superadmin · **Tipo:** seguridad
- **Precondición:** administrador de una segunda empresa.
- **Pasos:**
  1. Abrir la sección.
- **Esperado:**
  - No ve el recuadro de crecimiento de la base (que cubre a todas las empresas); no se filtra ningún tamaño ni nombre de otra empresa.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CFG-198 · Actualizaciones: solo el superadmin
- **Ruta:** `/settings/actualizaciones` · **Rol:** admin (superadmin) y pm (ana.torres) · **Tipo:** seguridad
- **Precondición:** sesiones de ambos.
- **Pasos:**
  1. Con `admin` abrir «Actualizaciones» y leer «Versión instalada».
  2. Con `ana.torres` abrir la ruta.
- **Esperado:**
  - `admin` ve versión instalada, versiones publicadas y solicitudes; `ana.torres` recibe acceso denegado y no ve el aviso de versión nueva. Casos de detalle en UAT-PLA.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CFG-199 · Aviso de versión nueva en la cabecera
- **Ruta:** `/settings/actualizaciones` · **Rol:** admin (superadmin) · **Tipo:** funcional
- **Precondición:** origen de versiones de pruebas con una versión mayor publicada.
- **Pasos:**
  1. Pulsar «Consultar ahora».
  2. Mirar la banda superior de la aplicación.
- **Esperado:**
  - La banda dice «Hay una versión nueva de la plataforma (X); la instalada es la Y» con «Ver actualizaciones»; si está fuera de N-1, «Actualización obligatoria…».
- **Resultado:** ☐ OK ☐ KO — notas:

## Todo se abre, se edita y se enlaza

### UAT-CFG-200 · Estados, campos y criterios de cartera
- **Ruta:** `/settings/catalogos`, `/settings/custom-fields`, `/settings/cartera` · **Rol:** pm (ana.torres) · **Tipo:** auditoría
- **Precondición:** Un campo propio de tipo «Selector».
- **Pasos:**
  1. En «Estados de tarea» cambiar nombre, color y orden de un estado y abrir el tablero.
  2. Pulsar «Volver al original».
  3. En el campo añadir opciones y elegir «Valor por defecto».
  4. En la cartera pulsar «Editar criterio» y «Editar fase».
- **Esperado:**
  - El tablero enseña el nombre y el color nuevos. No hay botón de añadir estados y la pantalla dice por qué.
  - El campo se guarda sin error y sus opciones salen en la ficha.
  - Los cambios quedan en la auditoría.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CFG-201 · Tarifas: editar la tabla y excepciones por cliente o proyecto
- **Ruta:** `/settings/rates` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Una tabla de tarifas en uso.
- **Pasos:**
  1. Pulsar «Editar tabla», cambiar el nombre y la vigencia y guardar.
  2. Pulsar «Nueva excepción» para un cliente y otra para un proyecto.
  3. Quitar una y confirmar.
- **Esperado:**
  - Aparece «Tabla actualizada».
  - Las horas de ese cliente usan la excepción; el resto, la tabla.
  - Al quitarla se vuelve a aplicar la tabla.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CFG-202 · Coste de una persona: corregir y borrar una versión
- **Ruta:** `/settings/user-costs` · **Rol:** hr (rrhh) y admin · **Tipo:** seguridad
- **Precondición:** Una persona con tres versiones de coste y otra sin datos.
- **Pasos:**
  1. Pulsar la tarjeta de personas sin datos y quitar el filtro.
  2. Corregir el importe y el inicio de la segunda versión.
  3. Probar un inicio que pise otra versión.
  4. Borrar la tercera y confirmar.
  5. Con `admin`, buscar los cambios en la auditoría.
- **Esperado:**
  - Las fechas de la versión anterior se ajustan solas.
  - Si se solapan, no se guarda y dice por qué.
  - La auditoría dice quién, de quién y qué datos cambiaron, pero no los importes.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CFG-203 · Webhooks de la empresa: crear, probar, editar y borrar
- **Ruta:** `/settings/webhook-log` · **Rol:** admin · **Tipo:** auditoría
- **Precondición:** Un receptor de pruebas al que llamar.
- **Pasos:**
  1. Pulsar «Nuevo webhook»; rellenar dirección, eventos y «Secreto de firma»; guardar.
  2. Pulsar «Enviar una llamada de prueba».
  3. Editarlo sin escribir el secreto y volver a probar.
  4. Ponerlo en pausa y borrarlo.
- **Esperado:**
  - La prueba dice si llegó y cuánto tardó, o el motivo del fallo.
  - El secreto guardado se conserva y no se vuelve a enseñar.
  - En pausa no se llama. Borrado, dejan de enviarse avisos.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CFG-204 · Empresa: correo, webhooks entrantes, claves y registro
- **Ruta:** `/settings/enterprise` · **Rol:** admin · **Tipo:** auditoría
- **Precondición:** Una plantilla propia y otra de serie, un webhook entrante, una clave y más de 30 entradas de auditoría.
- **Pasos:**
  1. Editar y borrar la plantilla propia; abrir la de serie; leer un envío.
  2. En el webhook pulsar «Cambiar la dirección» y llamar a la dirección antigua y a la nueva.
  3. Crear una clave con «Límite por día», ámbitos y «Caduca el».
  4. Pasar de página en el registro y abrir una entrada.
- **Esperado:**
  - La de serie dice «Plantilla de serie: no se puede cambiar. Crea una propia si necesitas otro texto».
  - La dirección antigua deja de valer en el acto.
  - La clave caducada se rechaza.
  - La entrada enseña cada dato con su valor de antes y de después.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CFG-205 · Retención y webhooks del chat
- **Ruta:** `/settings/chat-admin` · **Rol:** admin · **Tipo:** auditoría
- **Precondición:** Un canal con mensajes antiguos y un caso de bloqueo legal abierto.
- **Pasos:**
  1. Crear una política de retención para un canal sin elegirlo, y después eligiéndolo.
  2. Editar los días, apagarla y borrarla.
  3. Editar un webhook y ponerlo en pausa.
  4. Abrir el caso de bloqueo legal.
- **Esperado:**
  - Sin canal no se guarda.
  - Con él, la limpieza borra lo antiguo de ese canal y de ningún otro, salvo lo bloqueado.
  - El caso enseña a quién y qué canales alcanza, y que no se modifica: se libera y se abre otro.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CFG-207 · Restos del manual (PENDIENTE 84)
- **Ruta:** `/settings/enterprise` (SSO), `/settings/automations`, `/settings/clasificacion`, `/training`, `/cmdb`, `/settings/idiomas` · **Rol:** admin · **Tipo:** funcional
- **Precondición:** Un proveedor SSO de Microsoft guardado con su inquilino y su secreto, y la aplicación con el permiso `GroupMember.Read.All`.
- **Pasos:**
  1. Abrir el proveedor SSO; en «Rol según el grupo», añadir un grupo y elegirlo de la lista; elegir el rol; guardar.
  2. Quitar el permiso en Entra (o usar un proveedor sin él) y volver a abrirlo.
  3. En una automatización de tareas, añadir la condición «estado» y elegir el valor.
  4. Crear un nivel de clasificación y una plantilla del cuaderno escribiendo solo el nombre.
  5. Inscribir a una persona en un curso dos veces.
  6. Dar de alta un CI con entorno «PRO».
  7. Importar un JSON de traducciones y adjuntar un fichero a una demanda y a un informe de proveedor.
- **Esperado:**
  - Los grupos se eligen por su nombre; el rol, por su nombre. Ningún identificador a la vista.
  - Sin permiso, un aviso dice qué falta y deja pegar el «Id. de objeto».
  - La condición ofrece los valores con su nombre en el idioma de la pantalla.
  - La clave se genera sola a partir del nombre.
  - La segunda inscripción se rechaza: «ya está inscrita en este curso y aún no lo ha terminado».
  - El CI sale como «Producción».
  - Todos los campos de fichero son el mismo botón, con el texto en el idioma de la aplicación y el nombre del fichero al lado; en varios ficheros, cada uno se puede quitar.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CFG-206 · Importación, formularios, seguridad y GRC: ver el detalle
- **Ruta:** `/settings/import`, `/settings/public-forms`, `/settings/seguridad-cuentas`, `/settings/grc` · **Rol:** admin · **Tipo:** funcional
- **Precondición:** Una importación con filas erróneas, un envío de un formulario, un cambio de permisos por aprobar y un conflicto de funciones.
- **Pasos:**
  1. Abrir la importación.
  2. Abrir el envío e ir a su ticket o tarea.
  3. Abrir el cambio de permisos antes de decidir.
  4. En el conflicto pulsar «Ver la regla»; en el registro, «Ver detalle».
  5. Abrir una evidencia de un control.
- **Esperado:**
  - Se ven las filas que fallaron con su columna y su motivo, hasta 50.
  - El envío enseña todas las respuestas.
  - El cambio enseña cada dato antes y después.
  - La evidencia se lee entera y no se modifica.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CFG-290 · Flujo de un webhook entrante: estado y reintentos por paso (PENDIENTE 90)
- **Ruta:** `/settings/enterprise` (Webhooks) · **Rol:** admin · **Tipo:** auditoría
- **Precondición:** Un webhook entrante que dispara un flujo de automatización con al menos dos pasos.
- **Pasos:**
  1. En la tarjeta del webhook pulsar el lápiz «Editar el flujo».
  2. Cambiar el nombre y el «Estado» a «Activo».
  3. En un paso poner 3 reintentos, 10 segundos y «Exponencial»; guardar.
  4. Probar 50 segundos de espera o 11 reintentos.
- **Esperado:**
  - El flujo se guarda; solo cambia la política del paso tocado.
  - Fuera de los topes (0–10 reintentos, 0–120 s) no deja guardar.
  - El registro de auditoría enseña el cambio del flujo y el del paso, con su valor de antes y de después.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CFG-291 · Incrustación de indicadores (PENDIENTE 90)
- **Ruta:** `/settings/bi-incrustacion` · **Rol:** admin (o quien tenga `bi.administrar`) · **Tipo:** seguridad
- **Precondición:** Un token de incrustación y un proveedor de identidad de pruebas con secreto compartido.
- **Pasos:**
  1. Añadir `https://intranet.acme.com` en «Otros sitios que pueden incrustarlos»; guardar.
  2. Probar `https://a.com; script-src *`.
  3. Activar «Entrada con SSO externo», añadir un emisor con su secreto y guardar; volver a entrar.
  4. Cambiar la firma del emisor dejando el secreto vacío y guardar.
- **Esperado:**
  - La página `/bi/embed/view` dice que puede incrustarla la intranet.
  - El valor con `;` se rechaza.
  - El secreto no se vuelve a enseñar («Guardado (no se muestra)») y vacío se conserva: el canje SSO sigue funcionando.
  - La auditoría guarda el cambio sin el secreto.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CFG-292 · Lista de flujos de automatización (PENDIENTE 90)
- **Ruta:** `/settings/enterprise` (Webhooks) · **Rol:** admin (o quien tenga `facturacion.gestionar`) · **Tipo:** auditoría
- **Precondición:** Dos flujos de automatización: uno que dispara un webhook entrante y otro sin ningún webhook.
- **Pasos:**
  1. Bajar hasta «Flujos de automatización».
  2. En el flujo sin webhook pulsar «Ejecutar ahora» y confirmar.
  3. Pulsar el reloj «Ver el historial de ejecuciones».
  4. Pulsar el lápiz y cambiar el estado; guardar.
  5. Pulsar la papelera del flujo sin webhook y confirmar.
  6. Entrar con un usuario sin `facturacion.gestionar`.
- **Esperado:**
  - Salen los dos flujos con su nombre, estado traducido, número de pasos, el nombre del webhook que lo dispara o «Sin webhook» y la última ejecución (o «Nunca»); ningún identificador.
  - Ejecutar avisa de cuántos se procesaron y la ejecución aparece en el historial con fechas en el formato de la app.
  - El flujo borrado desaparece de la lista.
  - El registro de auditoría enseña la ejecución y el borrado del flujo.
  - Sin la capacidad no aparece la sección.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CFG-293 · Políticas: importar un Excel dañado
- **Ruta:** `/settings/policies` (tablas de referencia → Importar) · **Rol:** admin · **Tipo:** negativo · i18n
- **Precondición:** una tabla de referencia creada; un fichero `.xlsx` dañado (p. ej. `tests/assets/corrupt_file.xlsx`).
- **Pasos:**
  1. Importar el fichero dañado en la tabla, en es, en y zh.
- **Esperado:**
  - Sale «No se puede leer el fichero: no es un Excel válido o está dañado» en cada idioma (422 `fichero_ilegible`), no un error interno; la tabla no cambia.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CFG-303 · Importar personas desde Excel
- **Ruta:** `/settings/users` (botón «Importar») · **Rol:** admin · **Tipo:** funcional
- **Precondición:** existe ana.torres. PENDIENTE 98.
- **Pasos:**
  1. Pulsar «Importar», «Descargar plantilla» y rellenar: fila 2 «jefa.nueva@…» (rol Jefe de proyecto); fila 3 «persona.nueva@…» con responsable «jefa.nueva@…» y departamento «Consultoría»; fila 4 el correo de ana.torres.
  2. Subirlo, revisar e importar.
- **Esperado:**
  - El aviso dice que el fichero lleva datos personales y no se guarda.
  - Revisión: filas 2 y 3 «Nueva», fila 4 «Ya existe» (no se cambia).
  - Resultado «Personas: 2». La persona de la fila 3 tiene a la de la fila 2 como responsable y su departamento.
  - Un responsable que no existe, o una persona que es su propia responsable, sale como error de su fila; un rol «Externo» no se admite (se da de alta desde su proveedor).
  - Auditoría: «CREATE» de cada persona con origen importación, el cambio de responsable y el «IMPORT» con el resumen.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CFG-304 · Importar personas: permisos y otra empresa
- **Ruta:** `/settings/users` · **Rol:** hr (rrhh); admin de otra empresa · **Tipo:** seguridad
- **Precondición:** dos empresas en la demo. PENDIENTE 98.
- **Pasos:**
  1. Con rrhh, buscar el botón «Importar» de personas y llamar a la API de plantilla, vista previa y confirmación.
  2. Con el admin de la otra empresa, importar una persona cuyo correo ya usa la primera empresa y otra con un responsable de la primera empresa.
- **Esperado:**
  - Paso 1: no hay botón; la API responde 403.
  - Paso 2: el responsable de la otra empresa sale «No hay ninguno con…» en la revisión; el correo ya usado sale al importar como «Email ya registrado» con su fila, sin decir de qué empresa es, y no se crea nadie.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CFG-305 · Alta o cambio de correo ya usado en otra empresa
- **Ruta:** `/settings/users` · **Rol:** admin · **Tipo:** seguridad
- **Precondición:** dos empresas en la demo; una persona de la segunda con correo conocido. PENDIENTE 99.
- **Pasos:**
  1. Con el admin de la primera empresa, dar de alta una persona con el correo (o el nombre de usuario) de la de la segunda.
  2. Cambiar el correo de una persona de la primera empresa a ese mismo correo.
  3. Dar de alta otra persona con un correo libre.
- **Esperado:**
  - Pasos 1 y 2: aviso «Email ya registrado» (o «El usuario ya existe»), sin decir de qué empresa ni de quién es; no se crea ni cambia nada. Nunca un error genérico.
  - Paso 3: el alta funciona (la pantalla sigue sirviendo tras el aviso).
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CFG-306 · «Eliminar» una persona desde «Más acciones»
- **Ruta:** `/settings/users` · **Rol:** admin · **Tipo:** usabilidad
- **Precondición:** una persona de prueba sin datos. PENDIENTE 152.
- **Pasos:**
  1. Mirar los botones de una fila: «Editar» y «Desactivar» (o «Activar»).
  2. Pulsar el botón «…» («Más acciones de «nombre»») de la fila y elegir «Eliminar».
- **Esperado:**
  - En la fila ya no hay un botón rojo «Eliminar»; está en el menú, en rojo.
  - Pide la misma confirmación de siempre («Eliminar permanentemente») y, al confirmar, la borra. Esc o pulsar fuera cierran el menú sin hacer nada.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CFG-307 · Marcos y evidencias: cuándo se midió el informe
- **Ruta:** `/settings/grc` (pestaña «Marcos y evidencias») · **Rol:** admin · **Tipo:** funcional
- **Precondición:** resúmenes precalculados en marcha (`RESUMENES_PRECALCULADOS_ACTIVO=true`, Redis arriba) y la tarea ya pasó una vez. PENDIENTE 159.
- **Pasos:**
  1. Abrir la pestaña y mirar encima de la tabla de controles.
  2. Cambiar de marco (SOC 2, ISO 27001).
  3. Con `RESUMENES_PRECALCULADOS_ACTIVO=false`, volver a abrirla.
- **Esperado:**
  - Encima de la tabla, discreto: «Calculado el … (hace N minutos)» en el idioma de la persona; al pasar el ratón explica que el informe se recalcula cada cierto tiempo.
  - Paso 3: no sale nada (el informe se mide al momento).
- **Resultado:** ☐ OK ☐ KO — notas:
