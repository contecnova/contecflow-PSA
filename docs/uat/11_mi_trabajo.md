# UAT · Mi trabajo (MIT)

Casos de aceptación del grupo «Mi trabajo» del menú lateral: panel de trabajo, bandeja, tareas, tiempo, reuniones, cuaderno, PIR, cuentas FDE, ausencias, horas extra, documentos, gastos, aprobaciones, equipos y licencias, portal del proveedor (visto desde un operador interno) y Mi departamento.

| Pantalla | Ruta | Casos |
|---|---|---|
| Mi panel de trabajo («Mi día») | `/work-dashboard` | UAT-MIT-001 a UAT-MIT-007 (7) |
| Bandeja de entrada | `/inbox` | UAT-MIT-008 a UAT-MIT-015 (8) |
| Tareas: tablero Kanban | `/tasks` | UAT-MIT-016 a UAT-MIT-025 (10) |
| Tareas: lista, orden, filtros y selección | `/tasks` | UAT-MIT-026 a UAT-MIT-031 (6) |
| Tareas: modo compacto (pantalla estrecha) | `/tasks` | UAT-MIT-032 a UAT-MIT-034 (3) |
| Tareas: otras vistas de trabajo (tabla, línea temporal, calendario, carga) | `/tasks` | UAT-MIT-035 a UAT-MIT-040 (6) |
| Tareas: crear, ver, editar y borrar | `/tasks` | UAT-MIT-041 a UAT-MIT-049 (9) |
| Tiempo: registrar horas | `/time` | UAT-MIT-050 a UAT-MIT-057 (8) |
| Tiempo: cronómetro | `/timer` | UAT-MIT-058 a UAT-MIT-064 (7) |
| Tiempo: semana y partes de horas (timesheets) | `/timesheets` | UAT-MIT-065 a UAT-MIT-073 (9) |
| Asistente de reuniones | `/meetings-ai` | UAT-MIT-074 a UAT-MIT-090 (17) |
| Mi cuaderno (notas tipo OneNote) | `/notebook` | UAT-MIT-091 a UAT-MIT-111 (21) |
| Revisiones PIR (post-implantación) | `/pir` | UAT-MIT-112 a UAT-MIT-124 (13) |
| Mis cuentas (FDE: ingenieros desplegados en cliente) | `/fde` | UAT-MIT-125 a UAT-MIT-142 (18) |
| Ausencias | `/absences` | UAT-MIT-143 a UAT-MIT-156 (14) |
| Horas extra | `/overtime` | UAT-MIT-157 a UAT-MIT-169 (13) |
| Documentos: explorador, carpetas y subida | `/documents` | UAT-MIT-170 a UAT-MIT-179 (10) |
| Documentos: ficha, vista previa y versiones | `/documents` | UAT-MIT-180 a UAT-MIT-199 (20) |
| Gastos y políticas de gasto | `/expenses` | UAT-MIT-200 a UAT-MIT-215, UAT-MIT-269 (17) |
| Aprobaciones (bandeja) | `/approvals` | UAT-MIT-216 a UAT-MIT-223 (8) |
| Mis equipos y licencias | `/my-equipment` | UAT-MIT-224 a UAT-MIT-232 (9) |
| Portal del proveedor (visto desde un operador interno) | `/supplier-portal` | UAT-MIT-233 a UAT-MIT-235 (3) |
| Mi departamento (portal de la unidad interna) | `/mi-departamento` | UAT-MIT-236 a UAT-MIT-246, UAT-MIT-252 (12) |
| Calendario y videollamada | `/calendar`, `/chat/call/:callId` | UAT-MIT-249 a UAT-MIT-251 (3) |
| Todo se abre, se edita y se enlaza | varias | UAT-MIT-257 a UAT-MIT-261 (5) |
| Importar mis horas y mis gastos desde Excel | `/time`, `/expenses` | UAT-MIT-266 a UAT-MIT-267 (2) |
| «Mi día» con las métricas de serie certificadas (PENDIENTE 102) | `/work-dashboard` | UAT-MIT-268 (1) |
| Listas largas por páginas y contadores en vivo (PENDIENTE 138, 139 y 154) | `/tasks`, `/absences`, barra superior | UAT-MIT-270 a UAT-MIT-273 (4) |

Total: 264 casos.

## Mi panel de trabajo («Mi día») (`/work-dashboard`)

### UAT-MIT-001 · Ver el resumen del día
- **Ruta:** `/work-dashboard` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Sesión como `luis.vega` con tareas asignadas, horas imputadas y alguna aprobación o gasto pendiente.
- **Pasos:**
  1. Abrir «Mi panel de trabajo» desde el menú Mi trabajo (o es la página de inicio al entrar).
  2. Leer el saludo («Buenos días», «Buenas tardes» o «Buenas noches» según la hora).
  3. Revisar las tarjetas «Tareas abiertas», «Tareas vencidas», «Horas esta semana», «Horas este mes», «Aprobaciones» y «Gastos pendientes».
- **Esperado:**
  - El saludo coincide con la hora local y las tarjetas muestran números coherentes con las pantallas Tareas, Tiempo, Aprobaciones y Gastos.
  - La tarjeta de horas muestra «Objetivo» de la semana y «Mes anterior» como comparación.
  - En ningún sitio se ve un UUID, un identificador interno ni un nombre técnico.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-002 · Atajos del panel
- **Ruta:** `/work-dashboard` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Panel abierto.
- **Pasos:**
  1. Pulsar «Nueva tarea», «Nuevo ticket», «Cronómetro» e «Imputar horas» (uno a uno, volviendo atrás cada vez).
  2. Pulsar «Ver tareas», «Revisar vencidas», «Ver hojas de horas», «Revisar» y «Ver gastos» de las tarjetas.
- **Esperado:**
  - Cada atajo abre la pantalla indicada (Tareas, Servicio de soporte, Tiempo en la pestaña correspondiente, Aprobaciones, Gastos).
  - Quien no puede abrir una pantalla (por ejemplo crear tareas) no ve ese atajo o llega a un aviso de permisos.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-003 · Medidores y tendencia mensual de horas
- **Ruta:** `/work-dashboard` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Persona con horas imputadas en los últimos meses.
- **Pasos:**
  1. Mirar los medidores «Horas semana / objetivo» y «Tareas completadas».
  2. Mirar «Tendencia de horas (mensual)».
- **Esperado:**
  - Los medidores indican «{horas}h de {objetivo}h de objetivo» y el ratio de resolución de tareas.
  - La tendencia dibuja un punto por mes; si el mes anterior es «Base baja» o no hay comparación se lee «Primer mes comparable».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-004 · Panel sin datos
- **Ruta:** `/work-dashboard` · **Rol:** employee (luis.vega) · **Tipo:** negativo
- **Precondición:** Persona nueva sin tareas, horas, gastos ni aprobaciones.
- **Pasos:**
  1. Abrir «Mi panel de trabajo».
- **Esperado:**
  - Se leen «No tienes tareas asignadas», «Sin datos de horas» con «Cuando imputes horas verás aquí su evolución mes a mes.», «Sin pendientes» y «Todo en orden / No hay elementos pendientes ahora mismo.»; no hay errores ni números «NaN».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-005 · Pendiente en mis notas y ausencias esperando aprobación
- **Ruta:** `/work-dashboard` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Casillas pendientes en Mi cuaderno y una ausencia pendiente.
- **Pasos:**
  1. Revisar el bloque «Pendiente en mis notas» y las líneas de resumen de actividad.
  2. Pulsar «Ver».
- **Esperado:**
  - Se ven las casillas del cuaderno pendientes y «ausencias esperando aprobación» con su número; «Ver» abre la pantalla correspondiente.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-006 · Error al cargar las métricas
- **Ruta:** `/work-dashboard` · **Rol:** employee (luis.vega) · **Tipo:** negativo
- **Precondición:** Cortar un momento la conexión con el servidor.
- **Pasos:**
  1. Abrir el panel.
- **Esperado:**
  - Se lee «No se pudieron cargar las métricas de tu panel» sin trazas técnicas y el resto de la pantalla sigue usable.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-007 · Panel en inglés y chino
- **Ruta:** `/work-dashboard` · **Rol:** employee (luis.vega) · **Tipo:** i18n
- **Precondición:** Idioma cambiado desde el perfil.
- **Pasos:**
  1. Abrir el panel en inglés y en chino.
- **Esperado:**
  - No quedan textos en español ni claves sin traducir.
- **Resultado:** ☐ OK ☐ KO — notas:

## Bandeja de entrada (`/inbox`)

### UAT-MIT-008 · Recorrer las pestañas de la bandeja
- **Ruta:** `/inbox` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Sesión como `luis.vega`.
- **Pasos:**
  1. Abrir «Bandeja de entrada».
  2. Pulsar sucesivamente «Notificaciones», «Menciones», «Aprobaciones», «Procesos», «Mi cuaderno» y «PIR».
- **Esperado:**
  - Cada pestaña muestra su contenido y la dirección guarda la pestaña elegida (al recargar vuelve a la misma).
  - Las pestañas muestran contadores cuando hay pendientes.
  - Las pestañas «Procesos», «Mi cuaderno» y «PIR» solo aparecen si el rol tiene acceso.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-009 · Notificaciones: filtros y marcar leídas
- **Ruta:** `/inbox` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Notificaciones leídas y sin leer.
- **Pasos:**
  1. En «Notificaciones» pulsar los filtros «Todas», «Sin leer» y «Leídas».
  2. Pulsar «Marcar todas como leídas».
  3. Abrir una notificación.
- **Esperado:**
  - Cada filtro muestra solo lo suyo; con el filtro vacío se lee «Sin notificaciones en este filtro».
  - Tras marcar aparece «Todas marcadas como leídas» y se lee «Todo al día — no tienes notificaciones sin leer».
  - Abrir una lleva a su elemento y la marca como leída.
  - Los contadores «Total hoy» / «Total recientes» y el indicador «Tiempo real activo» o «Desconectado» son coherentes.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-253 · Muchos avisos seguidos no frenan la pantalla
- **Ruta:** `/inbox` · **Rol:** employee (luis.vega) · **Tipo:** rendimiento
- **Precondición:** Otra persona asigna a Luis 20 tickets o tareas seguidos.
- **Pasos:**
  1. Dejar abierta la Bandeja de entrada mientras llegan los avisos.
  2. Navegar a otra pantalla y volver.
- **Esperado:**
  - El contador de la campana sube al llegar el primero y se pone al día en unos 10 segundos; la navegación no se frena.
  - Al acabar, el número de avisos sin leer es el correcto.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-010 · Menciones: responder, resolver y marcar leída
- **Ruta:** `/inbox` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Alguien (`ana.torres`) ha mencionado a Luis con @ en una tarea.
- **Pasos:**
  1. Abrir la pestaña «Menciones» → «🔔 Mis menciones».
  2. Activar «Solo no leídas».
  3. Pulsar «Marcar como leída», «Responder» (escribir en «Escribe una respuesta...») y «Resolver».
  4. Pulsar «Marcar todas como leídas».
- **Esperado:**
  - La mención nueva sale con la etiqueta «NUEVA» y el tiempo («hace 5m»).
  - Al responder aparece el comentario encadenado; al resolver se marca «Resuelto».
  - Sin menciones se lee «Sin menciones» y «Nadie te ha mencionado todavía»; con el filtro «No tienes @menciones sin leer».
  - Queda una entrada en la cadena de auditoría (Ajustes → Auditoría) con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-011 · Comentarios encadenados de una tarea o ticket
- **Ruta:** `/inbox` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Una tarea con código conocido de la demo.
- **Pasos:**
  1. En «Menciones» abrir «💬 Comentarios encadenados».
  2. Elegir «Tarea» en «Tipo», escribir su código en «ID de entidad» y comprobar la lista.
  3. Escribir un comentario («Escribe un comentario... (menciona con @correo)») y pulsar «Añadir comentario».
  4. Intentar eliminar un comentario que tiene respuestas.
- **Esperado:**
  - Se muestran los comentarios con «Comentarios — {título}» y el nuevo aparece al final.
  - Un código no válido avisa «Introduce un UUID o código de tarea válido (ej: TSK-0011)» (el texto pide un código de tarea como TSK-0011).
  - No se puede eliminar un comentario con respuestas («No se puede eliminar: tiene respuestas»).
  - Queda una entrada en la cadena de auditoría (Ajustes → Auditoría) con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-012 · Aprobaciones dentro de la bandeja
- **Ruta:** `/inbox` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Una solicitud de aprobación pendiente para `ana.torres`.
- **Pasos:**
  1. Abrir «Bandeja de entrada» → «Aprobaciones».
  2. Aprobar una solicitud.
- **Esperado:**
  - Se ve la misma lista que en Aprobaciones y la decisión se registra («Decisión registrada»).
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-013 · Pestaña «Procesos» (pasos de procesos asignados)
- **Ruta:** `/inbox` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Un paso de proceso BPM asignado a Luis.
- **Pasos:**
  1. Abrir «Bandeja de entrada» → «Procesos».
  2. Completar el paso.
- **Esperado:**
  - El paso aparece en la lista y al completarlo desaparece y el proceso avanza.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-248 · Ficha de un proceso desde la bandeja: qué es, sus pasos y completar
- **Ruta:** `/inbox` → «Procesos» · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Un paso de proceso BPM asignado a Luis en una instancia con algún paso ya hecho y pasos por delante (p. ej. un cierre de periodo `PERIOD_CLOSE-…`), y otra instancia en la que Luis no interviene.
- **Pasos:**
  1. Abrir «Bandeja de entrada» → «Procesos» y pulsar la fila del paso (no el botón).
  2. Revisar la ficha: cabecera, «Datos del proceso» y «Pasos».
  3. Pulsar «Completar» (o «Decidir») en la ficha y confirmar.
  4. Pulsar «Cerrar»; en `/bpm` → «Ejecución», intentar abrir la otra instancia.
- **Esperado:**
  - Se abre un panel lateral con el nombre del proceso, su código, su estado, quién lo inició y cuándo; los datos con nombres legibles (personas por su nombre, sí/no, fechas) y ningún identificador técnico.
  - La línea de tiempo muestra los pasos hechos (quién, cuándo y su resultado: aprobado o rechazado, salida elegida, datos aportados), el actual (a quién está asignado, plazo y «fuera de plazo» si vence) y los que quedan («Por hacer», con su responsable y «si procede» cuando dependen de una decisión).
  - Al completar, el paso pasa a hecho en la ficha, sale de la bandeja y el proceso avanza; el botón «Completar» de la fila sigue funcionando igual.
  - La instancia en la que Luis no interviene no aparece en su lista ni se puede abrir (no encontrada).
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-014 · Pestaña «Mi cuaderno» y pestaña «PIR»
- **Ruta:** `/inbox` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Casillas con aviso en el cuaderno; una PIR asignada.
- **Pasos:**
  1. Abrir «Mi cuaderno» y «PIR» dentro de la bandeja.
- **Esperado:**
  - Se listan las casillas pendientes y etiquetas del cuaderno y las revisiones PIR asignadas o por aprobar; sin pendientes se lee «No tienes PIR pendientes».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-015 · Pestaña de la dirección que no existe para el rol
- **Ruta:** `/inbox` · **Rol:** employee (luis.vega) · **Tipo:** seguridad
- **Precondición:** Sesión como `luis.vega`.
- **Pasos:**
  1. Escribir en la dirección `/inbox?tab=inexistente`.
- **Esperado:**
  - Se abre la pestaña «Notificaciones» por defecto, sin error.
- **Resultado:** ☐ OK ☐ KO — notas:

## Tareas: tablero Kanban (`/tasks`)

En pantallas anchas (más de 1024 px) el tablero tiene flechas ◀ ▶ a los lados para desplazar las columnas; en pantallas estrechas se usa el modo compacto (ver más abajo).

### UAT-MIT-016 · Ver el tablero por estados
- **Ruta:** `/tasks` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Tareas de la demo en varios estados.
- **Pasos:**
  1. Abrir «Tareas» (vista «Kanban» por defecto).
  2. Revisar las columnas «Pendiente», «Por hacer», «En progreso», «En revisión», «Bloqueada», «Hecha» y «Cancelada» (las que haya).
  3. Comprobar el número de tareas de cada una.
- **Esperado:**
  - Cada tarjeta muestra código, título, proyecto, persona, prioridad y horas.
  - Las tareas bloqueadas se marcan visualmente.
  - Si no hay ninguna tarea se lee «Sin tareas» y «Aquí aparecerán las tareas que te asignen».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-017 · Mover una tarjeta arrastrando
- **Ruta:** `/tasks` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Una tarea asignada a Luis en «Por hacer».
- **Pasos:**
  1. Arrastrar la tarjeta a «En progreso» y soltarla.
  2. Recargar la pantalla.
- **Esperado:**
  - La tarjeta cambia de columna al soltar y se mantiene tras recargar.
  - El cambio de estado queda en la pestaña «Historial» de la tarea y en la cadena de auditoría.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-018 · Mover una tarea cerrada pide motivo
- **Ruta:** `/tasks` · **Rol:** pm (ana.torres) · **Tipo:** negativo
- **Precondición:** Una tarea en estado «Hecha».
- **Pasos:**
  1. Arrastrar la tarea de «Hecha» a «En progreso».
  2. En «Mover tarea cerrada» dejar «Motivo» vacío y pulsar «Mover».
  3. Escribir un motivo y pulsar «Mover».
- **Esperado:**
  - Se lee «Vas a reabrir/mover una tarea desde «Hecha». Indica el motivo (queda registrado en el log).»
  - Sin motivo no se mueve; con motivo la tarea se reabre y el motivo sale en «Historial» («Motivo: …»).
  - Queda una entrada en la cadena de auditoría (Ajustes → Auditoría) con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-019 · Flechas para desplazar el tablero
- **Ruta:** `/tasks` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Ventana ancha en la que no caben todas las columnas.
- **Pasos:**
  1. Pulsar «Columnas siguientes» (▶) varias veces.
  2. Pulsar «Columnas anteriores» (◀).
- **Esperado:**
  - El tablero se desplaza suavemente, la flecha izquierda aparece solo cuando hay columnas a la izquierda y la derecha desaparece al llegar al final.
  - El tablero tiene el alto de la ventana y la barra de desplazamiento queda siempre a la vista.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-020 · Carriles por persona y por prioridad
- **Ruta:** `/tasks` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Tareas de varias personas.
- **Pasos:**
  1. Abrir el selector «Carriles» y elegir «Carriles por persona».
  2. Elegir «Carriles por prioridad».
  3. Elegir «Sin carriles».
- **Esperado:**
  - El tablero se divide en filas con el título del carril y el número de tareas («Ana Torres · 5»); sin asignar sale como «Sin asignar».
  - Con «Sin carriles» vuelve el tablero simple.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-021 · Filtrar el tablero por sprint
- **Ruta:** `/tasks` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Proyecto filtrado con sprints.
- **Pasos:**
  1. Elegir un proyecto en el filtro «Todos los proyectos».
  2. Abrir «Sprint» y elegir un sprint y después «Todos los sprints».
- **Esperado:**
  - El tablero solo muestra las tareas del sprint elegido.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-022 · Límite WIP de una columna
- **Ruta:** `/tasks` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Un proyecto filtrado; persona con permiso de configurar el tablero.
- **Pasos:**
  1. Pulsar el límite WIP de «En progreso» («Límite WIP de la columna»).
  2. Escribir 2 en «Máximo de tareas en esta columna (vacío: sin límite)» y aceptar.
  3. Arrastrar más tareas a esa columna.
  4. Volver a dejarlo vacío.
- **Esperado:**
  - La columna muestra «Límite WIP: 2» y se marca cuando se supera.
  - Con el campo vacío desaparece el límite.
  - El cambio queda en la cadena de auditoría.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-023 · Añadir tarea desde una columna
- **Ruta:** `/tasks` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Un proyecto filtrado.
- **Pasos:**
  1. Pulsar «Añadir tarea» en la columna «Por hacer».
  2. Escribir el título («Título de la tarea (Enter para crear)») y pulsar Intro.
- **Esperado:**
  - Se crea una tarea del proyecto filtrado en esa columna y aparece al instante.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-024 · Aviso de tablero recortado
- **Ruta:** `/tasks` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Más tareas de las que carga el tablero de una vez.
- **Pasos:**
  1. Abrir Tareas sin filtros.
- **Esperado:**
  - Se lee «Se muestran {n} de {total} tareas: afina los filtros para ver el resto.»
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-025 · Mover una tarea sin permiso de edición
- **Ruta:** `/tasks` · **Rol:** employee (marta.gil) · **Tipo:** seguridad
- **Precondición:** Tarea de otro proyecto al que Marta no pertenece.
- **Pasos:**
  1. Buscar la tarea y arrastrarla a otra columna.
- **Esperado:**
  - El servidor rechaza el cambio y se lee «Error al mover tarea»; la tarjeta vuelve a su sitio.
- **Resultado:** ☐ OK ☐ KO — notas:

## Tareas: lista, orden, filtros y selección (`/tasks`)

### UAT-MIT-026 · Cambiar a la vista Lista
- **Ruta:** `/tasks` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Tareas visibles.
- **Pasos:**
  1. Pulsar «Lista» en la barra de vistas.
  2. Ordenar pulsando las cabeceras «Tarea», «Proyecto», «Asignado», «Est. (h)», «Real (h)», «Estado» y «Prioridad» (dos veces cada una).
- **Esperado:**
  - Se ve una tabla con esas columnas; cada pulsación alterna orden ascendente y descendente.
  - La vista elegida se recuerda tras recargar.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-027 · Buscar y filtrar
- **Ruta:** `/tasks` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Tareas de varios proyectos y personas.
- **Pasos:**
  1. Escribir parte del título en «Buscar tareas...».
  2. Elegir un proyecto en «Todos los proyectos».
  3. Elegir una «Prioridad», un «Estado» y una persona en «Todos los asignados».
  4. Activar «Solo mis tareas», «Solo vencidas» y «Estado: abiertas».
  5. Pulsar «Limpiar filtros rápidos».
- **Esperado:**
  - Cada filtro reduce la lista; los filtros activos aparecen como chips que se pueden quitar uno a uno.
  - Los filtros viven en la dirección: al copiarla en otra pestaña se aplican los mismos.
  - Sin coincidencias se lee «Sin resultados» y «Ninguna tarea coincide con la búsqueda o los filtros».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-028 · Selección múltiple y acciones masivas
- **Ruta:** `/tasks` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Varias tareas en la lista.
- **Pasos:**
  1. Marcar varias casillas o «Seleccionar todos».
  2. En la barra «Acciones masivas» (se lee «{n} seleccionadas») elegir «Cambiar estado…», «Cambiar prioridad…» y «Cambiar responsable…».
  3. Pulsar «Aplicar a la selección».
  4. Cancelar con el botón de cancelar de la barra.
- **Esperado:**
  - Mientras aplica se lee «Aplicando…» y todas las tareas elegidas cambian.
  - Cada cambio queda en la cadena de auditoría.
  - Cancelar limpia la selección sin tocar nada.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-029 · Acciones masivas sin ningún campo
- **Ruta:** `/tasks` · **Rol:** pm (ana.torres) · **Tipo:** negativo
- **Precondición:** Tareas seleccionadas.
- **Pasos:**
  1. Pulsar «Aplicar a la selección» sin elegir estado, prioridad ni responsable.
- **Esperado:**
  - Aparece «Selecciona al menos un campo a actualizar» y no se cambia nada.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-030 · Exportar la lista
- **Ruta:** `/tasks` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Lista de tareas visible.
- **Pasos:**
  1. Usar el botón de exportación de la cabecera de la lista y abrir el fichero.
- **Esperado:**
  - El fichero tiene las columnas de la tabla y respeta los filtros aplicados; nunca contiene identificadores internos.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-031 · Estado vacío por filtros
- **Ruta:** `/tasks` · **Rol:** employee (luis.vega) · **Tipo:** negativo
- **Precondición:** Filtros sin coincidencias.
- **Pasos:**
  1. Escribir «zzzz» en «Buscar tareas...».
- **Esperado:**
  - Se lee «Sin resultados» con el texto de ayuda y los filtros pueden limpiarse.
- **Resultado:** ☐ OK ☐ KO — notas:

## Tareas: modo compacto (pantalla estrecha) (`/tasks`)

### UAT-MIT-032 · Kanban en pantalla estrecha
- **Ruta:** `/tasks` · **Rol:** employee (luis.vega) · **Tipo:** i18n
- **Precondición:** Ventana de 1024 px de ancho o menos (o un móvil).
- **Pasos:**
  1. Abrir «Tareas» en vista «Kanban».
- **Esperado:**
  - Las columnas se desplazan con el dedo o la barra; las flechas laterales no aparecen y nada se sale de la pantalla.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-033 · Lista en pantalla estrecha
- **Ruta:** `/tasks` · **Rol:** employee (luis.vega) · **Tipo:** i18n
- **Precondición:** Ventana de 1024 px de ancho o menos.
- **Pasos:**
  1. Pulsar «Lista».
- **Esperado:**
  - Las tareas se muestran como tarjetas (una por tarea) con proyecto, persona, estimación y estado en lugar de una tabla, y se pueden abrir y seleccionar igual.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-034 · Cabecera compacta
- **Ruta:** `/tasks` · **Rol:** employee (luis.vega) · **Tipo:** i18n
- **Precondición:** Ventana estrecha.
- **Pasos:**
  1. Mirar los botones de la cabecera y la barra de filtros.
- **Esperado:**
  - Los botones ocupan todo el ancho y los filtros se apilan sin solaparse.
- **Resultado:** ☐ OK ☐ KO — notas:

## Tareas: otras vistas de trabajo (tabla, línea temporal, calendario, carga) (`/tasks`)

### UAT-MIT-035 · Vista «Tabla» editable
- **Ruta:** `/tasks` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Un proyecto con tareas.
- **Pasos:**
  1. Pulsar «Tabla» en la barra de vistas.
  2. Abrir «Columnas» y ocultar o mostrar columnas.
  3. Cambiar un valor directamente en una celda.
- **Esperado:**
  - La tabla permite editar en la propia fila y los cambios se guardan.
  - Sin elegir proyecto sale por páginas de 200, con el total debajo, y sin el aviso «Mostrando 500 de…» (es del tablero y la lista).
  - Queda una entrada en la cadena de auditoría (Ajustes → Auditoría) con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-036 · Vista «Línea temporal»
- **Ruta:** `/tasks` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Tareas con fechas.
- **Pasos:**
  1. Pulsar «Línea temporal» y mirar las barras.
  2. Activar «Línea base» si existe.
- **Esperado:**
  - Cada tarea es una barra entre su inicio y su fin; las críticas se marcan («crítica»). Sin fechas se lee «Ninguna tarea tiene fechas de inicio y fin». Sin elegir proyecto sale por páginas de 200, de la más reciente a la más antigua y solo con las que tienen inicio y fin.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-037 · Vista «Calendario»
- **Ruta:** `/tasks` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Tareas con fechas límite.
- **Pasos:**
  1. Pulsar «Calendario» y moverse entre meses.
- **Esperado:**
  - Las tareas aparecen en su día límite; sin tareas se lee «No hay tareas».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-038 · Vista «Carga por persona»
- **Ruta:** `/tasks` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Varias personas con tareas.
- **Pasos:**
  1. Pulsar «Carga por persona».
  2. Cambiar «Ver la carga por» entre «Semanas» y «Horario».
- **Esperado:**
  - Cada persona muestra horas frente a su capacidad con «Carga correcta», «Por debajo de su jornada» o «Sobrecarga» y el detalle «{h} h de {c} h».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-039 · Vistas guardadas
- **Ruta:** `/tasks` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Filtros aplicados en una vista de trabajo.
- **Pasos:**
  1. Escribir un nombre en «Nombre de la vista» y pulsar «Guardar vista».
  2. Abrir «Vistas guardadas» y elegir la vista.
  3. Pulsar «Borrar» y confirmar «¿Borrar esta vista guardada?».
- **Esperado:**
  - Aparece «Vista guardada»; al elegirla se recuperan los filtros y las compartidas llevan la marca «compartida»; al borrarla desaparece de la lista.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-040 · Filtros por estado y persona en las vistas
- **Ruta:** `/tasks` · **Rol:** pm (ana.torres) · **Tipo:** negativo
- **Precondición:** Vista de trabajo abierta.
- **Pasos:**
  1. Elegir «Todos los estados» → un estado y «Todas las personas» → una persona que no tenga tareas.
- **Esperado:**
  - Se lee «Ninguna tarea cumple los filtros.»
- **Resultado:** ☐ OK ☐ KO — notas:

## Tareas: crear, ver, editar y borrar (`/tasks`)

### UAT-MIT-041 · Crear una tarea
- **Ruta:** `/tasks` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Sesión como `ana.torres`; al menos un proyecto.
- **Pasos:**
  1. Pulsar «Nueva tarea».
  2. Escribir «Título de la tarea», elegir el proyecto («Selecciona un proyecto»), prioridad, persona en «Asignado a», «Horas estimadas», «Fecha de inicio», «Fecha límite» y «Descripción».
  3. Pulsar «Crear tarea».
- **Esperado:**
  - Mientras crea el botón dice «Creando…».
  - La tarea aparece en el tablero con su código y el estado inicial.
  - La persona asignada recibe una notificación.
  - Queda una entrada en la cadena de auditoría (Ajustes → Auditoría) con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-042 · Validaciones al crear
- **Ruta:** `/tasks` · **Rol:** pm (ana.torres) · **Tipo:** negativo
- **Precondición:** Ventana «Nueva tarea» abierta.
- **Pasos:**
  1. Pulsar «Crear tarea» sin título.
  2. Escribir título y no elegir proyecto.
  3. Poner una fecha límite anterior a la de inicio.
- **Esperado:**
  - Se leen «El título es obligatorio» y «El proyecto es obligatorio»; con fechas incoherentes el servidor lo rechaza con un mensaje claro y no se crea la tarea.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-043 · Análisis de IA al crear
- **Ruta:** `/tasks` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** IA configurada.
- **Pasos:**
  1. En «Nueva tarea» escribir título y descripción y pulsar «Analizar con IA».
  2. Pulsar «Aplicar sugerencia» y luego repetir y pulsar «Descartar sugerencia».
- **Esperado:**
  - El «Análisis de IA» propone «Persona sugerida» y «Esfuerzo estimado»; al aplicar se rellenan los campos y al descartar no cambia nada.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-044 · Abrir la ficha de una tarea
- **Ruta:** `/tasks` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Una tarea de Luis.
- **Pasos:**
  1. Pulsar una tarjeta o fila.
  2. Recorrer las pestañas «Detalles», «Comentarios», «Documentos» e «Historial».
- **Esperado:**
  - Se ve la ficha con asignado, horas («{h}h est.» / «{h}h real»), fechas, etiquetas, campos personalizados y, si está externalizada, «Externalizada a {nombre}».
  - El historial lista cada cambio de estado o dice «Esta tarea aún no ha cambiado de estado.»
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-045 · Editar una tarea
- **Ruta:** `/tasks` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Ficha abierta.
- **Pasos:**
  1. Pulsar «Editar».
  2. Cambiar título, prioridad, tipo de incidencia, estimación, etiquetas separadas por comas y «Horas reales».
  3. Marcar la tarea como bloqueada e indicar «Motivo del bloqueo».
  4. Pulsar «Guardar cambios».
- **Esperado:**
  - Se guardan los cambios («Guardando...»); la tarea bloqueada se marca como «Bloqueada» con su motivo.
  - Queda una entrada en la cadena de auditoría (Ajustes → Auditoría) con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-046 · Comentar una tarea
- **Ruta:** `/tasks` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Ficha de una tarea abierta.
- **Pasos:**
  1. Abrir «Comentarios».
  2. Escribir en «Añadir comentario» mencionando a `@ana.torres@example.com`.
  3. Pulsar «Enviar comentario» (o Intro; Mayús+Intro añade una línea).
- **Esperado:**
  - El comentario aparece, Ana recibe una mención y sin comentarios se lee «Sin comentarios».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-047 · Eliminar una tarea
- **Ruta:** `/tasks` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Tarea sin imputaciones.
- **Pasos:**
  1. En la ficha pulsar «Eliminar» y confirmar «¿Eliminar esta tarea?».
- **Esperado:**
  - Mientras borra se lee «Eliminando…» y la tarea desaparece de todas las vistas.
  - Queda una entrada en la cadena de auditoría (Ajustes → Auditoría) con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-048 · El empleado no puede crear ni borrar tareas
- **Ruta:** `/tasks` · **Rol:** employee (luis.vega) · **Tipo:** seguridad
- **Precondición:** Sesión como `luis.vega`.
- **Pasos:**
  1. Abrir «Tareas» y buscar el botón «Nueva tarea».
  2. Abrir la ficha de una tarea y buscar «Eliminar».
- **Esperado:**
  - No aparece «Nueva tarea» ni «Auto-planificar»; la ficha no ofrece borrar. Si se fuerza la petición, el servidor responde 403.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-049 · Auto-planificar tareas sin fecha
- **Ruta:** `/tasks` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Tareas sin fechas en un proyecto.
- **Pasos:**
  1. Pulsar «Auto-planificar».
  2. Revisar las fechas sugeridas y aplicarlas.
- **Esperado:**
  - Se proponen fechas respetando dependencias y calendarios y, al aplicar, las tareas reciben sus fechas.
  - Queda una entrada en la cadena de auditoría (Ajustes → Auditoría) con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

## Tiempo: registrar horas (`/time`)

La pantalla «Tiempo» tiene tres pestañas: «Registrar», «Cronómetro» y «Semana». También se abren directamente `/imputar`, `/timer` y `/timesheets`.

### UAT-MIT-050 · Registrar horas en una tarea
- **Ruta:** `/time` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Luis es miembro de un proyecto activo con tareas.
- **Pasos:**
  1. Abrir «Tiempo» (pestaña «Registrar»).
  2. Elegir «Proyecto» y «Tarea», la «Fecha» y las «Horas» (botones rápidos o «Otra cantidad»).
  3. Escribir la «Descripción» y marcar «Horas facturables» si procede.
  4. Pulsar «Registrar horas».
- **Esperado:**
  - El botón muestra «Guardando...» y después «¡Guardado!».
  - La entrada aparece en «Entradas de hoy» y el «Total hoy» sube.
  - En «Esta semana» suben «Total» y «% carga» respecto a la «Capacidad».
  - Queda una entrada en la cadena de auditoría (Ajustes → Auditoría) con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-254 · Registrar horas sin tarea y con decimales
- **Ruta:** `/time` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Luis es miembro de un proyecto activo y hoy no ha imputado en él.
- **Pasos:**
  1. Elegir «Proyecto» y dejar «Tarea» sin elegir.
  2. Escribir 2,25 en «Otra cantidad», dejar «Horas facturables» como sale y pulsar «Registrar horas».
  3. Repetir lo mismo con el mismo proyecto y día.
- **Esperado:**
  - La primera vez se guarda y en «Entradas de hoy» sale con 2,25 h, sin redondear.
  - La segunda avisa de que ya existe una imputación y ofrece permitir el duplicado.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-255 · «Facturable» sigue al proyecto
- **Ruta:** `/time` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Luis está en un proyecto con cliente externo y en uno interno.
- **Pasos:**
  1. Elegir el proyecto de cliente y mirar «Horas facturables».
  2. Cambiar al proyecto interno.
  3. Iniciar y parar el cronómetro en el proyecto de cliente.
- **Esperado:**
  - Con el de cliente sale encendido; con el interno, apagado; en los dos se puede cambiar.
  - Al parar el cronómetro, «Marcar como facturable» sale marcado.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-051 · Horas fuera de rango
- **Ruta:** `/time` · **Rol:** employee (luis.vega) · **Tipo:** negativo
- **Precondición:** Formulario abierto.
- **Pasos:**
  1. Escribir -1 y 25 en «Otra cantidad».
- **Esperado:**
  - Se lee «Escribe un número de horas entre 0 y 24 (por ejemplo 2,25).» y no se guarda.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-052 · Imputación duplicada
- **Ruta:** `/time` · **Rol:** employee (luis.vega) · **Tipo:** negativo
- **Precondición:** Ya existe una imputación de Luis a esa tarea y fecha.
- **Pasos:**
  1. Registrar otra vez horas en la misma tarea y fecha.
  2. Marcar «Permitir imputación duplicada y avisar al manager para revisión.» y repetir.
- **Esperado:**
  - Primero se lee «Ya existe una imputación para esta tarea en esa fecha.»
  - Con la casilla marcada se guarda y el responsable recibe un aviso para revisarla.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-053 · Proyecto cerrado
- **Ruta:** `/time` · **Rol:** employee (luis.vega) · **Tipo:** negativo
- **Precondición:** Un proyecto cerrado o completado.
- **Pasos:**
  1. Intentar imputar a ese proyecto.
- **Esperado:**
  - El proyecto no se ofrece o el servidor rechaza la imputación indicando proyectos cerrados.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-054 · Editar y borrar una entrada del día
- **Ruta:** `/time` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Entrada creada hoy.
- **Pasos:**
  1. En «Entradas de hoy» pulsar «Editar entrada», cambiar «Horas» y «Descripción» y «Guardar».
  2. Pulsar «Eliminar entrada» y confirmar «¿Eliminar esta entrada?».
- **Esperado:**
  - Aparecen «Entrada actualizada» y «Entrada eliminada» y los totales se recalculan.
  - Queda una entrada en la cadena de auditoría (Ajustes → Auditoría) con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-055 · Anomalías en mis imputaciones
- **Ruta:** `/time` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Un día con muchas horas o un periodo sin imputar.
- **Pasos:**
  1. Pulsar «Ver anomalías detectadas en tus imputaciones».
  2. Abrir una anomalía y cerrar.
- **Esperado:**
  - Se listan días con muchas horas, periodos sin imputaciones y proyectos cerrados con su fecha; sin anomalías se lee «Sin anomalías detectadas.»
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-056 · Imputar sin conexión
- **Ruta:** `/time` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Desconectar la red del navegador.
- **Pasos:**
  1. Rellenar el formulario y pulsar «Guardar sin conexión».
  2. Volver a conectar.
- **Esperado:**
  - Se lee «Sin conexión — la imputación se sincronizará automáticamente»; al recuperar la red la entrada aparece en el servidor.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-057 · Aviso si el cronómetro está en marcha
- **Ruta:** `/time` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Cronómetro activo.
- **Pasos:**
  1. Abrir «Registrar».
  2. Pulsar «Ir al temporizador».
- **Esperado:**
  - Se ve el aviso «Temporizador en marcha» y el enlace abre la pestaña «Cronómetro».
- **Resultado:** ☐ OK ☐ KO — notas:

## Tiempo: cronómetro (`/timer`)

### UAT-MIT-058 · Iniciar, pausar, reanudar y detener
- **Ruta:** `/timer` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Sin sesión de cronómetro abierta.
- **Pasos:**
  1. Abrir la pestaña «Cronómetro» y pulsar «Nueva sesión» (o «Iniciar cronómetro»).
  2. Elegir el proyecto, y una tarea opcional; pulsar «Iniciar».
  3. Esperar y pulsar «Pausar», luego «Reanudar».
  4. Pulsar «Detener y guardar», revisar «Descripción del trabajo» y pulsar «Guardar y cerrar».
- **Esperado:**
  - Aparecen «Cronómetro iniciado», «Cronómetro pausado», «Cronómetro reanudado» y «Sesión guardada como imputación».
  - El tiempo transcurrido, el inicio y el «Pausado acumulado» son correctos y el estado cambia entre «Corriendo», «Pausado» y «Sin sesión».
  - Aparece una fila en «Historial de sesiones» y la imputación existe en «Registrar».
  - Queda una entrada en la cadena de auditoría (Ajustes → Auditoría) con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-059 · Iniciar sin proyecto
- **Ruta:** `/timer` · **Rol:** employee (luis.vega) · **Tipo:** negativo
- **Precondición:** Ventana de inicio abierta.
- **Pasos:**
  1. Pulsar «Iniciar» sin elegir proyecto.
- **Esperado:**
  - No se inicia y se indica que hay que seleccionar proyecto («Selecciona proyecto y tarea»).
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-060 · Cancelar el cronómetro
- **Ruta:** `/timer` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Sesión en marcha.
- **Pasos:**
  1. Pulsar «Cancelar cronómetro» y confirmar.
- **Esperado:**
  - Aparece «Cronómetro cancelado» y no se crea ninguna imputación.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-061 · Duplicado al guardar la sesión
- **Ruta:** `/timer` · **Rol:** employee (luis.vega) · **Tipo:** negativo
- **Precondición:** Ya hay una imputación de Luis a esa tarea y fecha.
- **Pasos:**
  1. Detener y guardar la sesión sobre esa tarea.
  2. Marcar «Permitir imputación duplicada y avisar al responsable para revisión si ya existe» y repetir.
- **Esperado:**
  - Primero el sistema avisa de que ya existe y propone elegir otra tarea; con la casilla se guarda y se avisa al responsable.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-062 · Cronómetro visible en cualquier pantalla
- **Ruta:** `/timer` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Sesión en marcha.
- **Pasos:**
  1. Navegar a «Tareas» y mirar la cabecera.
  2. Pulsar el indicador de cronómetro.
- **Esperado:**
  - La cabecera muestra «Cronómetro activo» con el detalle y el tiempo corriendo; al pulsar lleva a la pestaña del cronómetro.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-063 · Historial vacío
- **Ruta:** `/timer` · **Rol:** employee (luis.vega) · **Tipo:** negativo
- **Precondición:** Persona sin sesiones.
- **Pasos:**
  1. Abrir la pestaña «Cronómetro».
- **Esperado:**
  - Se leen «Sin sesión activa» y «No hay sesiones registradas todavía».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-064 · Cronómetro sin conexión
- **Ruta:** `/timer` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Red desconectada.
- **Pasos:**
  1. Intentar iniciar y detener una sesión.
- **Esperado:**
  - Se lee «Sin conexión — los registros de tiempo se guardarán automáticamente cuando recuperes conexión.»
- **Resultado:** ☐ OK ☐ KO — notas:

## Tiempo: semana y partes de horas (timesheets) (`/timesheets`)

### UAT-MIT-065 · Ver y enviar mi parte semanal
- **Ruta:** `/timesheets` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Luis tiene imputaciones esta semana.
- **Pasos:**
  1. Abrir la pestaña «Semana», pestaña «Mis hojas de horas».
  2. Pulsar «Ver líneas» de una semana y revisar la ventana «Semana {n}».
  3. Pulsar «Enviar».
- **Esperado:**
  - Se lee cada semana como «Semana del {desde} al {hasta}» con total y «Facturables».
  - El estado pasa a pendiente de aprobación y desaparece el botón «Enviar».
  - El responsable ve el parte en «Pendientes».
  - Queda una entrada en la cadena de auditoría (Ajustes → Auditoría) con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-066 · Filtrar mis hojas de horas
- **Ruta:** `/timesheets` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Varias semanas.
- **Pasos:**
  1. Escribir en «Buscar persona o semana...».
  2. Elegir «Estado: todos» → un estado y rellenar «Semana desde» y «Semana hasta».
  3. Pulsar «Limpiar».
- **Esperado:**
  - La lista se filtra; sin coincidencias se lee «No hay hojas de horas que coincidan con los filtros».
  - Sin partes se lee «Sin hojas de horas» y «Aún no has generado ninguna hoja de horas semanal».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-067 · Editar y eliminar una línea del parte
- **Ruta:** `/timesheets` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Parte en borrador con líneas.
- **Pasos:**
  1. Abrir «Ver líneas», pulsar «Editar imputación», cambiar «Horas» y guardar.
  2. Pulsar «Eliminar imputación» y confirmar.
- **Esperado:**
  - Los cambios se reflejan en el total; en un parte ya enviado o aprobado no se puede editar (aparece «Aprobado»).
  - Queda una entrada en la cadena de auditoría (Ajustes → Auditoría) con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-068 · Aprobar un parte
- **Ruta:** `/timesheets` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Un parte enviado por un empleado de un proyecto de Ana.
- **Pasos:**
  1. Abrir «Pendientes ({n})».
  2. Buscar con «Buscar pendientes» y filtrar con «Pendientes desde» / «Pendientes hasta».
  3. Pulsar «Revisar», comprobar «Horas totales», «H. facturables» y «Coste» y pulsar «Aprobar» (con «Notas (opcional)»).
- **Esperado:**
  - El parte pasa a aprobado, sale de «Pendientes» y la persona recibe aviso.
  - Se lee «{n} registros» al pie.
  - Queda una entrada en la cadena de auditoría (Ajustes → Auditoría) con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-069 · Rechazar un parte con notas
- **Ruta:** `/timesheets` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Un parte pendiente.
- **Pasos:**
  1. Pulsar «Revisar», escribir las «Notas de revisión» y pulsar «Rechazar».
  2. En otro parte pendiente, explicar qué hay que cambiar y pulsar «Devolver».
- **Esperado:**
  - El parte vuelve a la persona con las notas y puede corregirlo y reenviarlo. El devuelto dice además que se devolvió para corregir.
  - Queda una entrada en la cadena de auditoría (Ajustes → Auditoría) con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-070 · Vista «Equipo»
- **Ruta:** `/timesheets` · **Rol:** hr (rrhh) · **Tipo:** funcional
- **Precondición:** Partes de varias personas.
- **Pasos:**
  1. Abrir «Equipo» y buscar con «Buscar equipo».
  2. Filtrar con «Equipo desde» y «Equipo hasta» y ordenar por las columnas Persona, Semana, Total, Fact., Coste y Estado.
- **Esperado:**
  - Se listan los partes de todo el equipo; sin ninguno se lee «Sin hojas de horas del equipo» y «Todavía no hay hojas de horas semanales del equipo».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-071 · El empleado no ve pendientes ni equipo
- **Ruta:** `/timesheets` · **Rol:** employee (luis.vega) · **Tipo:** seguridad
- **Precondición:** Sesión como `luis.vega`.
- **Pasos:**
  1. Abrir «Semana» y mirar las pestañas.
- **Esperado:**
  - Solo existe «Mis hojas de horas»; las rutas de equipo y pendientes responden 403 si se piden a mano.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-072 · Un responsable no aprueba su propio parte
- **Ruta:** `/timesheets` · **Rol:** pm (ana.torres) · **Tipo:** seguridad
- **Precondición:** Parte propio de Ana enviado.
- **Pasos:**
  1. Intentar aprobar el parte propio desde «Pendientes».
- **Esperado:**
  - El sistema lo impide (separación de funciones) o lo manda al responsable superior.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-073 · Abrir directamente `/timer` e `/imputar`
- **Ruta:** `/imputar` y `/timer` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Sesión iniciada.
- **Pasos:**
  1. Escribir `/timer` y después `/imputar` en el navegador.
- **Esperado:**
  - Se abren el cronómetro y el registro de horas con su cabecera propia; ninguna da error.
- **Resultado:** ☐ OK ☐ KO — notas:

## Asistente de reuniones (`/meetings-ai`)

### UAT-MIT-074 · Ver la lista de reuniones y los indicadores
- **Ruta:** `/meetings-ai` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Reuniones grabadas o importadas.
- **Pasos:**
  1. Abrir «Asistente de reuniones».
  2. Mirar las tarjetas «Reuniones», «En curso», «Falta consentimiento» y «Acciones».
  3. Elegir una reunión de la lista.
- **Esperado:**
  - Cada reunión muestra título, duración («{n} min») y «{n} acciones · {creadas} creadas».
  - Al elegirla aparecen resumen, decisiones, acciones, transcripción y participantes; mientras no se elige, «Elige una reunión».
  - Sin reuniones se lee «Aún no hay reuniones».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-075 · Grabar una reunión
- **Ruta:** `/meetings-ai` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Micrófono disponible.
- **Pasos:**
  1. Pulsar «Grabar».
  2. Marcar «He avisado a los asistentes de que se graba» (el aviso explica que hay que avisar a todos).
  3. Grabar unos segundos y parar.
- **Esperado:**
  - Sin marcar el aviso no se puede empezar; al terminar la reunión aparece en la lista y se analiza (resumen, decisiones, acciones).
  - El aviso de grabación y el consentimiento quedan registrados.
  - Queda una entrada en la cadena de auditoría (Ajustes → Auditoría) con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-076 · Pegar una transcripción
- **Ruta:** `/meetings-ai` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Un texto de reunión de ejemplo.
- **Pasos:**
  1. Pulsar «Pegar transcripción», rellenar el título y pegar el texto, guardar.
- **Esperado:**
  - Se crea la reunión y la IA saca resumen y acciones; con el texto vacío no se permite guardar.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-077 · Traer una reunión de Teams, Zoom o Meet
- **Ruta:** `/meetings-ai` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Plataforma configurada en Ajustes → Reuniones.
- **Pasos:**
  1. Pulsar «Traer de Teams, Zoom o Meet», elegir la reunión y confirmar.
- **Esperado:**
  - La reunión se importa con su transcripción; sin plataforma configurada se explica cómo hacerlo.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-078 · Invitar al bot a una llamada
- **Ruta:** `/meetings-ai` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Bot de reuniones activado en la empresa.
- **Pasos:**
  1. Pulsar «Invitar el bot», pegar el enlace de la llamada y confirmar.
- **Esperado:**
  - La reunión sale con «Bot: {estado}» y el bot escribe su mensaje al entrar.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-079 · Bot no disponible
- **Ruta:** `/meetings-ai` · **Rol:** employee (luis.vega) · **Tipo:** negativo
- **Precondición:** Bot de reuniones desactivado.
- **Pasos:**
  1. Mirar el botón «Invitar el bot».
- **Esperado:**
  - Se lee «Invitar el bot no está disponible: el bot de reuniones no está activado en tu empresa.»
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-080 · Buscar y filtrar reuniones
- **Ruta:** `/meetings-ai` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Varias reuniones.
- **Pasos:**
  1. Escribir en «Buscar en títulos, resúmenes y lo que se dijo…».
  2. Elegir un estado en «Filtrar por estado».
- **Esperado:**
  - Se listan «{n} resultados»; sin coincidencias se lee «Nada encontrado en tus reuniones».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-081 · Crear tareas y tickets desde las acciones
- **Ruta:** `/meetings-ai` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Reunión con acciones detectadas.
- **Pasos:**
  1. En «Acciones ({n})» elegir el «Proyecto de las tareas», ajustar responsable y fecha límite.
  2. Pulsar «Tarea» en una acción y «Ticket» en otra.
  3. Pulsar «Crear todas las tareas».
- **Esperado:**
  - Aparecen «Tarea creada», «Ticket {número} creado» y «{n} tareas creadas»; cada acción muestra «Se dijo: «…»» y la tarea o ticket creado existe en Tareas y Service Desk.
  - Sin acciones se lee «La IA no encontró acciones en esta reunión».
  - Queda una entrada en la cadena de auditoría (Ajustes → Auditoría) con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-082 · Editar datos, regenerar y enviar al cuaderno
- **Ruta:** `/meetings-ai` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Reunión abierta.
- **Pasos:**
  1. Pulsar «Editar datos» y cambiar «Título», «Proyecto» y «Cliente»; guardar.
  2. Pulsar «Volver a analizar».
  3. Pulsar «Generar acta» y después «Volver a generar el acta».
  4. Pulsar «Enviar a mi cuaderno».
- **Esperado:**
  - Aparecen «Se está volviendo a analizar», «Acta generada en Documentos» y «Resumen y acciones enviados a tu cuaderno».
  - El acta existe en Documentos y la página en Mi cuaderno.
  - Queda una entrada en la cadena de auditoría (Ajustes → Auditoría) con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-083 · Descargar la transcripción y los subtítulos
- **Ruta:** `/meetings-ai` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Reunión con transcripción.
- **Pasos:**
  1. Pulsar «Transcripción (TXT)» y «Subtítulos (VTT)».
- **Esperado:**
  - Se descargan los dos ficheros con el contenido de la reunión.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-084 · Preguntar a la IA sobre la reunión
- **Ruta:** `/meetings-ai` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Reunión analizada.
- **Pasos:**
  1. En «Preguntar a la IA» escribir «¿qué se decidió sobre el presupuesto?» y pulsar «Preguntar».
- **Esperado:**
  - La respuesta se apoya en la reunión; si no hay información lo dice en lugar de inventarla.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-085 · Audio de la reunión: escuchar, descargar y borrar
- **Ruta:** `/meetings-ai` · **Rol:** employee (luis.vega) · **Tipo:** seguridad
- **Precondición:** Reunión con audio guardado.
- **Pasos:**
  1. En «Audio» pulsar «Escuchar» y «Descargar» en un trozo.
  2. Pulsar «Borrar el audio» y confirmar.
- **Esperado:**
  - Se informa de que cada escucha y descarga quedan registradas y de cuándo se borra solo («Se borra el {fecha}»).
  - Tras borrar se lee «Audio borrado» / «No queda audio de esta reunión»; la transcripción y el análisis se conservan.
  - Queda una entrada en la cadena de auditoría (Ajustes → Auditoría) con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-086 · Consentimiento de los asistentes
- **Ruta:** `/meetings-ai` · **Rol:** employee (luis.vega) · **Tipo:** seguridad
- **Precondición:** Reunión con «Falta consentimiento».
- **Pasos:**
  1. Abrir la reunión y revisar los participantes.
  2. Durante una llamada con el asistente activado, pulsar «Consiento» o «No consiento».
- **Esperado:**
  - Mientras falte consentimiento la reunión no se analiza ni se traduce (si la empresa lo exige).
  - Quien no consiente no envía su audio («No se envía tu audio (no has consentido)»).
  - El consentimiento queda anotado y auditado.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-087 · Borrar una reunión
- **Ruta:** `/meetings-ai` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Reunión propia sin bloqueo legal.
- **Pasos:**
  1. Pulsar «Borrar» y confirmar.
- **Esperado:**
  - Aparece «Reunión borrada»; se borran transcripción, audio y análisis; las tareas y tickets ya creados se conservan.
  - Queda una entrada en la cadena de auditoría (Ajustes → Auditoría) con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-088 · Reunión bajo bloqueo legal
- **Ruta:** `/meetings-ai` · **Rol:** admin (usuario `admin`, superadmin) · **Tipo:** seguridad
- **Precondición:** Reunión con bloqueo legal activo.
- **Pasos:**
  1. Intentar borrarla o purgar su audio.
- **Esperado:**
  - Se lee «Bajo bloqueo legal: no se puede borrar ni purgar su audio o transcripción» y el botón no actúa.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-089 · Cada persona solo ve sus reuniones
- **Ruta:** `/meetings-ai` · **Rol:** employee (marta.gil) · **Tipo:** seguridad
- **Precondición:** Reunión de `luis.vega` sin compartir.
- **Pasos:**
  1. Entrar como `marta.gil` y buscar la reunión; entrar como `admin` y revisar.
- **Esperado:**
  - Marta no la ve; la dirección con permiso «ver todas» sí.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-090 · Mis preferencias de reuniones
- **Ruta:** `/meetings-ai` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Pantalla abierta.
- **Pasos:**
  1. Pulsar «Mis preferencias», cambiar las opciones y guardar.
- **Esperado:**
  - Se guardan las preferencias de la persona y se aplican a las reuniones nuevas.
- **Resultado:** ☐ OK ☐ KO — notas:

## Mi cuaderno (notas tipo OneNote) (`/notebook`)

### UAT-MIT-091 · Crear un cuaderno, una sección y una página
- **Ruta:** `/notebook` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Sesión como `luis.vega`.
- **Pasos:**
  1. Abrir «Mi cuaderno» y pulsar «Nuevo cuaderno»; escribir «Nombre del cuaderno».
  2. Dentro, pulsar «Nueva sección» y escribir «Nombre de la sección».
  3. Pulsar «Nueva página».
  4. Escribir el «Título de la página» y un texto.
- **Esperado:**
  - Se crea el cuaderno con la sección «General» y las nuevas; el árbol «Cuadernos, secciones y páginas» lo muestra.
  - El editor muestra «Cambios sin guardar…», «Guardando…» y «Guardado · {hora}».
  - La página es privada: «Tus notas son privadas: solo las ve quien tú compartas».
  - Queda una entrada en la cadena de auditoría (Ajustes → Auditoría) con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-092 · Formato del texto
- **Ruta:** `/notebook` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Página abierta.
- **Pasos:**
  1. Usar la barra «Formato»: Título 1/2/3, Negrita, Cursiva, Subrayado, Tachado, Resaltar, Enlace, Lista, Lista numerada, Casillas de tarea y Tabla.
  2. Pulsar «Deshacer» y «Rehacer».
  3. Insertar un enlace sin https:// en «Dirección del enlace».
- **Esperado:**
  - Cada formato se aplica y se guarda.
  - Un enlace no válido avisa «El enlace tiene que empezar por https://, http://, mailto: o /».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-093 · Etiquetas y enlaces a elementos de la plataforma
- **Ruta:** `/notebook` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Página abierta con una tarea y un proyecto conocidos.
- **Pasos:**
  1. Escribir «#» y el código de una tarea; escribir «@» y el nombre de una persona.
  2. Pulsar «Etiqueta» y añadir una etiqueta a una casilla.
- **Esperado:**
  - Aparecen sugerencias con código y nombre; el enlace se muestra como chip con su estado y abre el elemento; si no hay permiso el chip dice «Sin acceso».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-094 · Convertir texto en tarea, ticket, demanda, idea o recordatorio
- **Ruta:** `/notebook` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Texto seleccionado o cursor en una casilla.
- **Pasos:**
  1. Pulsar «Convertir en tarea, ticket, demanda, idea o recordatorio».
  2. En «De nota a acción» elegir «Crear», rellenar «Título», «Proyecto» (obligatorio para una tarea) y «Cuándo».
  3. Pulsar «Crear».
- **Esperado:**
  - Se lee «{tipo} creado y enlazado a la nota», la nota muestra su chip con el estado y el elemento existe con el enlace a la nota.
  - Sin selección se lee «Selecciona texto o sitúate en una casilla».
  - Queda una entrada en la cadena de auditoría (Ajustes → Auditoría) con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-095 · Adjuntar ficheros e imágenes
- **Ruta:** `/notebook` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Página abierta.
- **Pasos:**
  1. Pulsar «Adjuntar fichero o imagen» y elegir uno.
  2. En «Adjuntos» pulsar «Borrar adjunto» y confirmar.
- **Esperado:**
  - Aparece «Adjunto guardado» y la imagen se ve en la página; el borrado pide confirmación.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-096 · Dibujo a mano alzada
- **Ruta:** `/notebook` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Página abierta.
- **Pasos:**
  1. Pulsar «Dibujar», elegir «Color» y «Grosor», dibujar, usar «Goma» y «Borrar todo», y guardar.
  2. Pulsar «Editar dibujo» después.
- **Esperado:**
  - El dibujo se inserta en la página y se puede reabrir y editar.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-097 · Nota de voz
- **Ruta:** `/notebook` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Micrófono y transcripción disponibles.
- **Pasos:**
  1. Pulsar «Grabar nota de voz», hablar y pulsar «Parar y transcribir».
- **Esperado:**
  - El texto transcrito se inserta; con silencio se lee «No se entendió nada en la grabación» y sin permiso «No se pudo usar el micrófono».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-098 · IA sobre la página
- **Ruta:** `/notebook` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** IA activada en Ajustes del cuaderno.
- **Pasos:**
  1. Pulsar «IA» y elegir «Resumir la página», «Extraer tareas» y «Ordenar ideas».
  2. Pulsar «Insertar al final».
- **Esperado:**
  - Se muestra el resultado con el aviso «Generado con la IA de la empresa: revísalo antes de usarlo.»; «Extraer tareas» sin tareas dice «No se encontraron tareas».
  - Al insertar se añade al final de la página.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-099 · Organizar: subpáginas, mover, renombrar, colores
- **Ruta:** `/notebook` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Varias páginas.
- **Pasos:**
  1. Abrir el menú «Acciones de «{nombre}»» de una página y usar «Nueva subpágina», «Subir», «Bajar», «Convertir en subpágina de la anterior» y «Sacar de la subpágina».
  2. En una sección usar «Renombrar», cambiar el color y «Mover a «{cuaderno}»».
- **Esperado:**
  - El árbol refleja el nuevo orden y jerarquía y se mantiene tras recargar.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-100 · Exportar a Markdown y a PDF
- **Ruta:** `/notebook` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Sección con páginas.
- **Pasos:**
  1. En el menú de una sección elegir «Exportar a Markdown» y «Exportar a PDF».
- **Esperado:**
  - Se descargan los ficheros con el contenido de las páginas.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-101 · Buscar en mis cuadernos
- **Ruta:** `/notebook` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Varias páginas con texto.
- **Pasos:**
  1. Escribir en «Buscar en mis cuadernos» una palabra del texto.
  2. Escribir una palabra inexistente.
- **Esperado:**
  - «Resultados» muestra las páginas que la contienen y abre la elegida; si no hay se lee «Sin resultados».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-102 · Compartir un cuaderno o una sección
- **Ruta:** `/notebook` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** La empresa permite compartir cuadernos.
- **Pasos:**
  1. Pulsar «Compartir cuaderno», elegir «Compartir con» una persona, «Qué» («Cuaderno entero» o «Solo la sección»), «Permiso» («Lectura» o «Edición») y pulsar «Compartir».
  2. Entrar como la otra persona y abrir el cuaderno.
  3. Pulsar «Dejar de compartir» y confirmar.
- **Esperado:**
  - La persona lo ve en «Compartido»; con edición varias personas escriben a la vez («En vivo · {n} más») y con lectura aparece «Solo lectura».
  - Tras dejar de compartir desaparece para esa persona.
  - Si la empresa no lo permite se lee «La empresa no permite compartir cuadernos.»
  - Queda una entrada en la cadena de auditoría (Ajustes → Auditoría) con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-103 · Compartir con mis agentes de código (MCP)
- **Ruta:** `/notebook` · **Rol:** employee (luis.vega) · **Tipo:** seguridad
- **Precondición:** Cuaderno abierto en «Compartir cuaderno».
- **Pasos:**
  1. Marcar «Compartir con mis agentes de código (MCP), solo lectura».
- **Esperado:**
  - Se explica que solo un agente conectado con la credencial de esa persona puede buscar y leer el cuaderno; nadie más lo ve y el cambio queda auditado.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-104 · Índice de búsqueda común
- **Ruta:** `/notebook` · **Rol:** employee (luis.vega) · **Tipo:** seguridad
- **Precondición:** Cuaderno propio.
- **Pasos:**
  1. Abrir «Índice de búsqueda», marcar «Incluir en el índice de búsqueda» y guardar; después desmarcar.
- **Esperado:**
  - Por defecto el cuaderno es privado y no sale en la búsqueda común; al incluirlo, solo su dueño lo ve en la búsqueda; al desmarcar desaparece.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-105 · Papelera: borrar, restaurar y vaciar
- **Ruta:** `/notebook` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Una página, una sección y un cuaderno propios.
- **Pasos:**
  1. Pulsar «Borrar página» y confirmar «¿Mandar la página (y sus subpáginas) a la papelera?».
  2. Abrir «Papelera ({n})» y pulsar «Restaurar» en un elemento.
  3. Pulsar «Borrar definitivamente» en otro y confirmar.
  4. Pulsar «Vaciar papelera» y confirmar.
- **Esperado:**
  - Aparecen «Movido a la papelera», «Restaurado», «Borrado» y «Papelera vaciada»; con la papelera vacía se lee «La papelera está vacía».
  - Los elementos bajo bloqueo legal no se purgan.
  - Queda una entrada en la cadena de auditoría (Ajustes → Auditoría) con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-106 · Edición sin conexión y conflicto
- **Ruta:** `/notebook` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Página abierta; desconectar la red.
- **Pasos:**
  1. Escribir texto sin conexión y reconectar.
  2. Editar la misma página desde otro navegador antes de reconectar.
- **Esperado:**
  - Se lee «Sin conexión ({n} pendientes)» y «guardado en este equipo; se enviará al volver la red»; al reconectar se sincroniza.
  - Si la página cambió en otro sitio, lo escrito se guarda como copia («La página cambió en otro sitio: lo tuyo se guardó como copia aparte»).
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-107 · Notas rápidas y todas mis tareas
- **Ruta:** `/notebook` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Casillas pendientes en varias páginas.
- **Pasos:**
  1. Pulsar el icono «Notas rápidas (Mi cuaderno)» de la cabecera, escribir una nota y «Abrir en Mi cuaderno».
  2. En «Tareas y etiquetas» revisar las casillas de todos los cuadernos.
- **Esperado:**
  - La nota rápida queda guardada en el cuaderno y la vista de tareas junta las casillas pendientes con fecha y aviso.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-108 · Plantillas de página
- **Ruta:** `/notebook` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Plantillas por defecto activas.
- **Pasos:**
  1. Pulsar «Nueva página» y elegir una plantilla («Nueva página: Acta de reunión»).
- **Esperado:**
  - La página nace con el contenido de la plantilla.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-109 · Nadie lee cuadernos ajenos
- **Ruta:** `/notebook` · **Rol:** admin (usuario `admin`, superadmin) · **Tipo:** seguridad
- **Precondición:** Cuaderno privado de `luis.vega`.
- **Pasos:**
  1. Entrar como `admin` y buscar el cuaderno o abrirlo por su dirección.
- **Esperado:**
  - La dirección tampoco lo ve ni lo encuentra («Los cuadernos son privados: ni dirección los lee»).
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-110 · Acceso excepcional con bloqueo legal
- **Ruta:** `/notebook` · **Rol:** admin (usuario `admin`, superadmin) · **Tipo:** seguridad
- **Precondición:** Bloqueo legal activo o solicitud RGPD en curso sobre una persona. Ajustes → Mi cuaderno.
- **Pasos:**
  1. Abrir «Acceso excepcional», elegir «Persona», elegir de la lista uno de sus bloqueos legales (por la referencia del caso) o de sus solicitudes en curso, escribir la «Justificación», elegir «Formato» y pulsar «Descargar con acceso excepcional».
  2. Confirmar «Este acceso queda auditado a tu nombre con el motivo. ¿Continuar?».
- **Esperado:**
  - Se descarga el cuaderno y aparece «Descargado y auditado»; sin bloqueo o solicitud válidos se rechaza.
  - El acceso queda en la cadena de auditoría con el motivo.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-111 · Cuaderno en inglés y chino
- **Ruta:** `/notebook` · **Rol:** employee (luis.vega) · **Tipo:** i18n
- **Precondición:** Idioma cambiado.
- **Pasos:**
  1. Abrir el cuaderno en inglés y en chino.
- **Esperado:**
  - Todos los menús, avisos y botones están traducidos.
- **Resultado:** ☐ OK ☐ KO — notas:

## Revisiones PIR (post-implantación) (`/pir`)

### UAT-MIT-112 · Ver mis PIR pendientes
- **Ruta:** `/pir` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Una PIR asignada a Luis como responsable o participante.
- **Pasos:**
  1. Abrir «Revisiones PIR» (pestaña «Mis PIR»).
  2. Leer código, título, estado y fecha prevista de cada fila.
- **Esperado:**
  - La lista muestra solo las asignadas o por aprobar; sin ninguna se lee «No tienes PIR pendientes» y «Aquí salen las que tienes asignadas y las que te toca aprobar».
  - Una PIR con fecha prevista pasada se marca como «Vencida: debía hacerse el {fecha}».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-113 · Rellenar el cuestionario y enviar a aprobación
- **Ruta:** `/pir` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** PIR en estado programado o en curso, asignada a Luis.
- **Pasos:**
  1. Abrir la PIR (ficha «PIR»).
  2. Rellenar «Criterios de éxito» (Sí, Parcial o No con comentario), «Preguntas», «¿Se cumplieron los objetivos?» y «Resultado global», y «Resumen».
  3. En una PIR de cambio responder «Hubo marcha atrás» (con detalle si procede).
  4. Pulsar «Enviar a aprobación».
- **Esperado:**
  - Al guardar el estado pasa de programado a en curso; al enviar queda enviado («Enviada por {quien} el {cuando}»).
  - El aprobador recibe aviso.
  - Queda una entrada en la cadena de auditoría (Ajustes → Auditoría) con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-114 · Enviar sin completar
- **Ruta:** `/pir` · **Rol:** employee (luis.vega) · **Tipo:** negativo
- **Precondición:** PIR sin criterios ni resultado.
- **Pasos:**
  1. Pulsar «Enviar a aprobación» con campos obligatorios vacíos, y en un cambio sin indicar la marcha atrás.
- **Esperado:**
  - El envío se rechaza indicando que falta resultado, objetivos, criterios o «Indica si hubo marcha atrás (obligatorio para enviar).»
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-115 · Añadir participantes, KPIs, incidencias y beneficios
- **Ruta:** `/pir` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** PIR en curso.
- **Pasos:**
  1. Pulsar «Añadir participante» y elegir una persona.
  2. Pulsar «Añadir KPI» y rellenar Indicador, Unidad, Antes, Después y Objetivo.
  3. Buscar un ticket en «Buscar ticket por número o título» y enlazarlo en «Incidencias provocadas».
  4. En una PIR de proyecto, rellenar «Beneficios: conseguidos frente a previstos» y marcar «Actualizar el valor real del beneficio del proyecto».
  5. Añadir un interesado con puntuación del 1 al 5.
- **Esperado:**
  - Cada elemento se añade y se puede quitar con «Quitar {nombre}».
  - La satisfacción muestra «Media {x}».
  - Actualizar el beneficio escribe el valor real en el proyecto y queda en la cadena de auditoría.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-116 · Acciones de mejora y lecciones
- **Ruta:** `/pir` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** PIR en curso.
- **Pasos:**
  1. Pulsar «Añadir acción», escribir «Acción», responsable y «Fecha límite».
  2. Marcar una acción como hecha con «Marcar hecha».
  3. Pulsar «Añadir lección aprendida», rellenar título, categoría, tipo («Evitar» o «Repetir»), «Qué pasó» y «Recomendación» y pulsar «Crear lección».
- **Esperado:**
  - Se lee «Acción creada como tarea {tarea}» (o, sin proyecto de mejora continua, «Acción guardada sin tarea: no hay proyecto…»).
  - La lección aparece como «Lección {código} creada en el módulo de lecciones» y existe en Lecciones aprendidas.
  - Queda una entrada en la cadena de auditoría (Ajustes → Auditoría) con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-117 · Aprobar, devolver y cerrar
- **Ruta:** `/pir` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** PIR enviada de un cambio ajeno a Ana.
- **Pasos:**
  1. Abrir la PIR en «Mis PIR» (o «Todas»).
  2. Pulsar «Devolver» con comentario y comprobar que vuelve a la persona.
  3. Tras reenviar, pulsar «Aprobar» (cuadro «Aprobar la PIR {código}», con comentario) y después «Cerrar».
- **Esperado:**
  - Devolver pasa la PIR a en curso con «Devuelta para completar: {comentario}».
  - Aprobar y cerrar muestran «Aprobada por…» y «Cerrada por…».
  - Queda una entrada en la cadena de auditoría (Ajustes → Auditoría) con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-118 · Segregación: quien implantó no aprueba
- **Ruta:** `/pir` · **Rol:** pm (ana.torres) · **Tipo:** seguridad
- **Precondición:** Cambio implantado por Ana; la empresa exige segregación.
- **Pasos:**
  1. Abrir la PIR de ese cambio como `ana.torres` e intentar aprobar.
- **Esperado:**
  - Se lee «Implantaste o gestionaste esto (o eres su responsable): la empresa exige que la apruebe otra persona.» y la aprobación se rechaza; la infracción queda registrada.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-119 · Reabrir y descartar
- **Ruta:** `/pir` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** PIR aprobada o cerrada y otra opcional no iniciada.
- **Pasos:**
  1. Pulsar «Reabrir» e indicar el motivo.
  2. En una PIR opcional pulsar «Descartar».
- **Esperado:**
  - La PIR reabierta vuelve a en curso con su motivo en la línea de tiempo; solo las opcionales se pueden descartar.
  - Queda una entrada en la cadena de auditoría (Ajustes → Auditoría) con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-120 · Ver todas las PIR y filtrar
- **Ruta:** `/pir` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Varias PIR.
- **Pasos:**
  1. Abrir la pestaña «Todas» y filtrar por estado (incluido «vencido»).
  2. En el Service Desk, en los cambios, pulsar el indicador «Cerrados con PIR pendiente».
  3. Desmarcar «Solo de cambios cerrados desde el {fecha}».
- **Esperado:**
  - La lista muestra solo lo que el rol puede ver, con las vencidas marcadas.
  - Desde el indicador se abre «Todas» ya filtrada: cambios, pendientes, obligatorias y cerrados desde la fecha de la cifra. Al desmarcar salen también los anteriores.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-121 · Informes de cumplimiento y de éxito
- **Ruta:** `/pir` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Pestaña «Informes» visible para quien gestiona PIR.
- **Pasos:**
  1. Abrir «Informes», elegir el «Periodo» y revisar «Cumplimiento de las PIR obligatorias» («Hechas a tiempo», «A tiempo», «Tarde», «Vencidas») y «Tasa de éxito de cambios y proyectos».
  2. Abrir una vencida de «PIR obligatorias vencidas».
- **Esperado:**
  - Los números coinciden con las listas; sin datos se lee «No hay PIR vencidas» o «Sin PIR revisadas en el periodo».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-122 · El empleado no ve los informes
- **Ruta:** `/pir` · **Rol:** employee (luis.vega) · **Tipo:** seguridad
- **Precondición:** Sesión como `luis.vega`.
- **Pasos:**
  1. Abrir «Revisiones PIR» y escribir `?tab=informes` en la dirección.
- **Esperado:**
  - Solo existen «Mis PIR» y «Todas»; la pestaña de informes no se muestra y la dirección cae en «Mis PIR».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-123 · Borrar una PIR
- **Ruta:** `/pir` · **Rol:** admin (usuario `admin`, superadmin) · **Tipo:** seguridad
- **Precondición:** PIR sin bloqueo legal.
- **Pasos:**
  1. Pulsar «Borrar» y confirmar «¿Borrar la PIR {código}? Queda en la auditoría; un bloqueo legal lo impide.».
- **Esperado:**
  - La PIR desaparece y queda en la cadena de auditoría; bajo bloqueo legal el borrado se rechaza.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-124 · Configuración y plantillas de PIR
- **Ruta:** `/pir` · **Rol:** admin (usuario `admin`, superadmin) · **Tipo:** funcional
- **Precondición:** Ajustes → PIR (la configuración vive en Ajustes).
- **Pasos:**
  1. Cambiar «Días hasta la PIR de un cambio», «Avisar estos días antes» y la obligatoriedad; guardar.
  2. Crear una plantilla con «Nueva plantilla» y varios criterios y preguntas; guardar.
  3. Editar la plantilla y guardar otra vez.
- **Esperado:**
  - Se lee «Guardado»; al guardar un cuestionario distinto se publica una versión nueva y las PIR ya programadas conservan la suya; sin texto en criterios o preguntas se lee «Cada criterio y cada pregunta necesitan texto al menos en un idioma.»
  - Queda una entrada en la cadena de auditoría (Ajustes → Auditoría) con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

## Mis cuentas (FDE: ingenieros desplegados en cliente) (`/fde`)

### UAT-MIT-125 · Ver mis cuentas y su salud
- **Ruta:** `/fde` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Luis está asignado a un cliente como FDE (Asignaciones).
- **Pasos:**
  1. Abrir «Mis cuentas» (pestaña «Cuentas»).
  2. En una tarjeta pulsar «Ver salud».
- **Esperado:**
  - La tarjeta muestra «Valor entregado», «Despliegues», «UAT pendiente», «Incidencias», «Siguiente hito», «Horas del mes», «Peticiones» y «Datos del cliente».
  - La salud muestra los componentes con puntos, peso y «Datos disponibles: {pct} del peso» y la tendencia mensual.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-126 · Sin cuentas asignadas
- **Ruta:** `/fde` · **Rol:** employee (marta.gil) · **Tipo:** negativo
- **Precondición:** Persona sin asignaciones FDE.
- **Pasos:**
  1. Abrir «Mis cuentas».
- **Esperado:**
  - Se lee «No llevas ninguna cuenta» y «Pide a tu responsable que te asigne a un cliente».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-127 · Ver todas las cuentas con gestión
- **Ruta:** `/fde` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Rol de gestión.
- **Pasos:**
  1. Activar «Ver todas las cuentas».
- **Esperado:**
  - Aparecen también las cuentas que no lleva Ana; el empleado no ve ese interruptor.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-128 · Alta y edición de un despliegue
- **Ruta:** `/fde` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Cuenta asignada.
- **Pasos:**
  1. Abrir «Despliegues», pulsar «Nuevo despliegue» y rellenar «Nombre», «Entorno», «Alojamiento», «Región», «Versión», «URL pública», «Estado» y «Responsable».
  2. Rellenar «Referencia de credenciales», integraciones, «Configuración (JSON)» y «Manual de operación (runbook)».
  3. Pulsar «Guardar».
  4. Cambiar la «Versión» y guardar.
- **Esperado:**
  - Aparece «Guardado»; un cambio de versión queda en «Historial de despliegues» con «antes {anterior}».
  - La «URL pública» no admite usuario ni contraseña, la configuración debe ser JSON válido («No es un objeto JSON válido») y la credencial es solo una referencia al gestor de accesos, nunca un secreto.
  - Queda una entrada en la cadena de auditoría (Ajustes → Auditoría) con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-129 · Ver retirados y abrir un despliegue
- **Ruta:** `/fde` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Despliegues activos y retirados.
- **Pasos:**
  1. Pulsar «Ver retirados».
  2. Pulsar «Abrir» en un despliegue.
- **Esperado:**
  - Se listan o no los retirados; sin ninguno se lee «No hay despliegues»; abrir muestra la ficha con su historial.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-130 · Resultados de valor y mediciones
- **Ruta:** `/fde` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Cuenta elegida en «Valor».
- **Pasos:**
  1. Elegir la cuenta, pulsar «Nuevo resultado» y rellenar «Indicador», «Unidad», «Valor de partida», «Objetivo», «Fecha comprometida», «Responsable del cliente» y «Ahorro anual».
  2. Marcar «Publicar en el portal del cliente».
  3. Pulsar «Anotar medición» con valor, fecha y nota.
- **Esperado:**
  - Aparece «Medición anotada»; el progreso se recalcula («Progreso {pct}») y los indicadores «Objetivos cumplidos», «Días hasta el primer valor», «Ahorro anual» y «ROI estimado» cambian.
  - El resultado publicado muestra «En el portal» y lo ve el cliente en su portal.
  - Queda una entrada en la cadena de auditoría (Ajustes → Auditoría) con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-131 · Elegir cuenta primero
- **Ruta:** `/fde` · **Rol:** employee (luis.vega) · **Tipo:** negativo
- **Precondición:** Pestaña «Valor», «Datos del cliente» o «Del campo al producto» sin cuenta elegida.
- **Pasos:**
  1. Abrir la pestaña sin elegir cuenta.
- **Esperado:**
  - Se lee «Elige una cuenta» con la explicación de que se sigue por cuenta.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-132 · Informes ejecutivos para el portal del cliente
- **Ruta:** `/fde` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Cuenta elegida en «Portal del cliente».
- **Pasos:**
  1. Elegir «Mes» y pulsar «Preparar borrador».
  2. Revisar y corregir «Texto del informe».
  3. Pulsar «Vista previa (PDF)» y después «Publicar».
  4. Pulsar «Preparar borrador» del mismo mes con el informe publicado; después «Retirar» y otra vez «Preparar borrador».
- **Esperado:**
  - Publicado no se puede rehacer («retíralo antes de rehacerlo»); retirado, vuelve a borrador con el mismo código y las cifras al día.
  - El borrador sale «Redactado con: {motor}»; el texto solo se corrige en borrador.
  - Al publicar se lee «Publicado en el portal; el correo sale a la hora programada» y consta «Enviado a {n} personas»; al retirar, «Retirado del portal».
  - Queda una entrada en la cadena de auditoría (Ajustes → Auditoría) con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-133 · Pedir aprobación al cliente y anunciar mantenimiento
- **Ruta:** `/fde` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Cuenta con portal.
- **Pasos:**
  1. Pulsar «Pedir aprobación», rellenar tipo, título, descripción, importe y fecha límite y «Enviar al cliente».
  2. Pulsar «Anunciar mantenimiento» con nombre, inicio, fin, despliegue e impacto.
- **Esperado:**
  - Aparece «Aprobación enviada al cliente» y la firma del cliente se verá en «Aprobaciones del cliente».
  - El mantenimiento visible y próximo se muestra en la página de estado del cliente y se le avisa.
  - Queda una entrada en la cadena de auditoría (Ajustes → Auditoría) con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-134 · Del campo al producto: petición, necesidad y decisión
- **Ruta:** `/fde` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Cuenta elegida.
- **Pasos:**
  1. Pulsar «Nueva petición de campo» y rellenar título, justificación, área y prioridad.
  2. Seleccionar varias peticiones y pulsar «Agrupar ({n})».
  3. Elegir «Necesidad nueva» o añadir a una abierta y guardar.
  4. Pulsar «Decidir» en la necesidad: elegir decisión, «Épica nueva» o «Épica existente» y proyecto.
- **Esperado:**
  - Aparecen «Petición {código} registrada», «Necesidad {código} guardada» y «Decisión guardada»; la necesidad muestra «Peso {peso} · {clientes} clientes · {ingresos} en 12 meses · urgencia ×{factor}».
  - Al aceptar se crea o enlaza la épica y «Ya enlazada con la épica» sale en las peticiones.
  - Queda una entrada en la cadena de auditoría (Ajustes → Auditoría) con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-135 · Parches por cliente (deuda de fork)
- **Ruta:** `/fde` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Cuenta elegida y una tarea conocida.
- **Pasos:**
  1. Escribir el «Código de la tarea» y pulsar «Marcar como solo para el cliente».
  2. Quitar la marca con «Solo para el cliente: {código}».
- **Esperado:**
  - Aparece «Tarea marcada como solo para el cliente» y la tarea sale en «Tareas solo para el cliente» (y los PR en «PR solo para el cliente»).
  - Queda una entrada en la cadena de auditoría (Ajustes → Auditoría) con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-136 · Activos reutilizables
- **Ruta:** `/fde` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Pestaña «Activos».
- **Pasos:**
  1. Pulsar «Nuevo activo» («Proponer») y rellenar «Nombre», «Tipo», «Versión», «Repositorio o ruta» y «Descripción».
  2. Buscar con «Buscar por código, nombre o descripción» y filtrar por tipo y estado.
  3. En un activo pulsar «Anotar uso» eligiendo cuenta, despliegue y versión; después «Quitar el uso en {cliente}».
- **Esperado:**
  - El activo nace como borrador y la edición del estado (validado u obsoleto) solo la hacen dirección o PM («Validar o dar por obsoleto lo decide dirección o el PM»).
  - Aparece «Uso anotado»; sin usos se lee «Aún no se usa en ningún cliente».
  - Queda una entrada en la cadena de auditoría (Ajustes → Auditoría) con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-137 · Incorporación de datos del cliente por fases
- **Ruta:** `/fde` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Cuenta elegida en «Datos del cliente».
- **Pasos:**
  1. Pulsar «Nueva fuente de datos» y rellenar «Fuente o sistema» y «Responsable del cliente».
  2. Marcar una fase con «Marcar «{fase}»» indicando fecha, resultado y notas; en la última fase elegir «Valida (contacto del cliente)».
  3. Pulsar «Deshacer» en una fase.
- **Esperado:**
  - Aparece «Fuente {código} creada» y «Fase marcada»; cada fase muestra «Hecha» o «Pendiente», «firmada por {nombre}» y «Avance {pct}».
  - La validación exige un contacto del cliente.
  - Queda una entrada en la cadena de auditoría (Ajustes → Auditoría) con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-138 · Agenda de campo y estancias
- **Ruta:** `/fde` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Pestaña «Agenda».
- **Pasos:**
  1. Elegir la vista «Por persona» o «Por cliente» y filtrar «Todas las personas».
  2. Pulsar «Nueva estancia»: persona, cuenta, desde, hasta, «Modalidad», «Ubicación» y «Notas».
  3. Abrir una estancia y revisar «Gastos del viaje» y «Ausencias en esas fechas».
  4. Pulsar «Borrar estancia» y confirmar.
- **Esperado:**
  - La estancia recibe un código para enlazar gastos (campo «Viaje» del gasto) y se muestra «Total de gastos» y «Sin ausencias aprobadas en esas fechas» cuando no hay.
  - Aparece «Estancia borrada».
  - Queda una entrada en la cadena de auditoría (Ajustes → Auditoría) con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-139 · Carrera FDE y preparar el perfil
- **Ruta:** `/fde` · **Rol:** admin (usuario `admin`, superadmin) · **Tipo:** funcional
- **Precondición:** Pestaña «Carrera».
- **Pasos:**
  1. Pulsar «Preparar perfil FDE».
  2. Revisar «Mis competencias FDE» y «Ruta formativa» y pulsar «Ir a Habilidades».
- **Esperado:**
  - Aparece «Perfil FDE preparado: {competencias} competencias, {cursos} cursos, {evaluacion} evaluación» y el rol «FDE» con su menú reducido; si no está preparado se lee «El perfil FDE aún no está preparado en tu empresa: pídelo a dirección».
  - Queda una entrada en la cadena de auditoría (Ajustes → Auditoría) con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-140 · Asignaciones FDE (solo gestión)
- **Ruta:** `/fde` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Rol pm.
- **Pasos:**
  1. Abrir «Asignaciones», pulsar «Nueva asignación» y elegir persona, cliente, «Papel» y fechas; pulsar «Asignar».
  2. Pulsar «Terminar asignación» y confirmar la fecha.
- **Esperado:**
  - Aparece «Asignación creada» y «Asignación terminada»; «Solo vigentes» filtra la lista y el historial queda.
  - Queda una entrada en la cadena de auditoría (Ajustes → Auditoría) con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-141 · El empleado no ve la pestaña de asignaciones
- **Ruta:** `/fde` · **Rol:** employee (luis.vega) · **Tipo:** seguridad
- **Precondición:** Sesión como `luis.vega`.
- **Pasos:**
  1. Abrir `/fde?pestana=asignaciones`.
- **Esperado:**
  - La pestaña «Asignaciones» no existe para él y se abre «Cuentas»; la API de asignaciones responde 403.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-142 · Un externo no entra en Mis cuentas
- **Ruta:** `/fde` · **Rol:** subcontractor (usuario externo; si la demo no trae ninguno, crearlo desde Subcontratas) · **Tipo:** seguridad
- **Precondición:** Sesión de subcontractor.
- **Pasos:**
  1. Escribir `/fde` en la dirección.
- **Esperado:**
  - Se muestra la pantalla de acceso prohibido (403) y no se carga ningún dato de la pantalla pedida.
- **Resultado:** ☐ OK ☐ KO — notas:

## Ausencias (`/absences`)

### UAT-MIT-143 · Pedir unas vacaciones
- **Ruta:** `/absences` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Luis con saldo de vacaciones.
- **Pasos:**
  1. Abrir «Ausencias» y pulsar «Pedir ausencia».
  2. Elegir el tipo, «Desde» y «Hasta» (modo «Días») y, si procede, «Medio día el primer día».
  3. Revisar «Lo que pasará»: saldo tras pedirla, plazas por día y turno, aprobaciones previstas y documentos.
  4. Pulsar «Pedir».
- **Esperado:**
  - La vista previa se calcula en vivo («Calculando…») y muestra «Saldo» («quedan X; después, Y»), cupos («Libres» / «Lleno») y «Aprobaciones».
  - La ausencia sale en «Mis ausencias» como Pendiente y llega a la bandeja del aprobador.
  - Queda una entrada en la cadena de auditoría (Ajustes → Auditoría) con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-144 · Ausencia por horas
- **Ruta:** `/absences` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Tipo que admite horas.
- **Pasos:**
  1. En «Pedir ausencia» elegir el modo «Horas», una «Franja horaria» y «Hora de inicio» / «Hora de fin».
- **Esperado:**
  - Se calculan las horas que cuentan según el horario («{n} h de la franja caen fuera de tu horario y no cuentan») y la ausencia se ve en el calendario con el reloj de parcial.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-145 · Saldo insuficiente y fechas incoherentes
- **Ruta:** `/absences` · **Rol:** employee (luis.vega) · **Tipo:** negativo
- **Precondición:** Saldo bajo.
- **Pasos:**
  1. Pedir más días de los que quedan.
  2. Poner «Hasta» anterior a «Desde».
- **Esperado:**
  - Se avisa «queda en negativo» o se impide si el negativo no está permitido («Negativo permitido hasta»); con fechas invertidas no se envía.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-146 · Lista de espera por cupo lleno
- **Ruta:** `/absences` · **Rol:** employee (marta.gil) · **Tipo:** funcional
- **Precondición:** Cupo de un día ya completo.
- **Pasos:**
  1. Pedir una ausencia en ese día.
  2. Pulsar «Pedir y entrar en lista de espera».
- **Esperado:**
  - Se avisa «No queda plaza: irías la {n}ª en la lista de espera» y la ausencia sale con «{n}ª en la lista de espera»; al cancelar otra, pasa el siguiente.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-147 · Adjuntar documentos al pedir y después
- **Ruta:** `/absences` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Tipo que pide documento.
- **Pasos:**
  1. Marcar «Adjuntar documentos ahora (opcional)» y subir un fichero con «Fichero».
  2. Más tarde abrir el detalle y usar «Adjuntar» con «Tipo de documento».
- **Esperado:**
  - El documento aparece en «Documentos» del detalle con «vence el {fecha}»; los datos de salud muestran «Datos de salud: acceso restringido y auditado».
  - Queda una entrada en la cadena de auditoría (Ajustes → Auditoría) con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-148 · Ver detalle de una ausencia
- **Ruta:** `/absences` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Ausencia pedida.
- **Pasos:**
  1. Pulsar las fechas de la fila (o «Detalle»).
- **Esperado:**
  - Se ve «Detalle de la ausencia» con sustituto, aprobación por pasos, plazas, línea de tiempo y documentos.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-149 · Editar y cancelar mi ausencia
- **Ruta:** `/absences` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Ausencia pendiente.
- **Pasos:**
  1. Pulsar «Editar», cambiar fechas y guardar.
  2. Pulsar «Cancelar» y confirmar «Se libera su plaza y, si alguien espera, pasa el siguiente.».
- **Esperado:**
  - La edición recalcula la vista previa; al cancelar el estado pasa a cancelada y se libera la plaza.
  - Queda una entrada en la cadena de auditoría (Ajustes → Auditoría) con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-150 · Aprobar y rechazar desde «Por decidir»
- **Ruta:** `/absences` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Una ausencia pendiente de un compañero del equipo de Ana.
- **Pasos:**
  1. Abrir la pestaña «Por decidir».
  2. Revisar «Por qué ({n} reglas)», «Impacto en la cobertura» y «Compañeros ausentes».
  3. Pulsar «Aprobar»; en otra, escribir la «Nota (opcional; se envía a la persona si rechazas)» y pulsar «Rechazar».
- **Esperado:**
  - La aprobación pasa de estado y notifica a la persona; el rechazo envía la nota.
  - Si la aprobación deja días bajo el mínimo, el aviso dice «Dejaría {n} día(s) y turno(s) por debajo del mínimo».
  - Sin pendientes se lee «Nada por decidir».
  - Queda una entrada en la cadena de auditoría (Ajustes → Auditoría) con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-151 · Gestionar una ausencia: ampliar, dar plaza, pedir documento
- **Ruta:** `/absences` · **Rol:** hr (rrhh) · **Tipo:** funcional
- **Precondición:** Ausencia aprobada o en lista de espera.
- **Pasos:**
  1. Abrir el detalle con rol de gestión y pulsar «Gestionar».
  2. Usar «Ampliar» con «Nuevo último día», «Dar plaza ahora», «Pedir otro documento» («Fecha límite») y «Dispensar».
- **Esperado:**
  - Cada acción cambia la ausencia y notifica; «Dar plaza ahora» saca a la persona de la lista de espera.
  - Queda una entrada en la cadena de auditoría (Ajustes → Auditoría) con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-152 · Calendario y cobertura del equipo
- **Ruta:** `/absences` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Ausencias del mes.
- **Pasos:**
  1. Abrir «Calendario y cobertura» y moverse entre meses.
- **Esperado:**
  - Se ven las ausencias del equipo con su tipo (las privadas como «Ausencia» sin motivo) y la leyenda del reloj; si no hay se lee «Nadie del equipo tiene ausencias este mes».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-153 · El empleado no ve el calendario del equipo
- **Ruta:** `/absences` · **Rol:** employee (luis.vega) · **Tipo:** seguridad
- **Precondición:** Sesión como `luis.vega`.
- **Pasos:**
  1. Abrir «Calendario y cobertura».
- **Esperado:**
  - Se lee «Solo para responsables: el calendario del equipo lo ven RRHH, jefes de equipo, PM y administración.»
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-154 · Cuadrante y cobertura de turnos
- **Ruta:** `/absences` · **Rol:** hr (rrhh) · **Tipo:** funcional
- **Precondición:** Turnos configurados en Ajustes → Ausencias.
- **Pasos:**
  1. Abrir «Cuadrante» y asignar turnos; abrir «Cobertura» y revisar el mapa por turno.
- **Esperado:**
  - El cuadrante guarda los turnos y la cobertura muestra requeridas frente a disponibles; solo RRHH y dirección ven estas pestañas.
  - Queda una entrada en la cadena de auditoría (Ajustes → Auditoría) con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-155 · Configurar ausencias redirige a Ajustes
- **Ruta:** `/absences` · **Rol:** hr (rrhh) · **Tipo:** funcional
- **Precondición:** Rol hr.
- **Pasos:**
  1. Escribir `/absences?tab=config`.
- **Esperado:**
  - Se redirige a Ajustes → Ausencias; no hay botón «Configurar» en la pantalla.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-156 · Saldos del año
- **Ruta:** `/absences` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Saldos cargados.
- **Pasos:**
  1. Mirar las tarjetas de saldo.
- **Esperado:**
  - Cada tarjeta explica «{usado} usados · {pedido} pedidos · de {total}», arrastre, ajustes, «Próximas caducidades» y «Al cierre del periodo».
- **Resultado:** ☐ OK ☐ KO — notas:

## Horas extra (`/overtime`)

### UAT-MIT-157 · Pedir horas extra antes de hacerlas
- **Ruta:** `/overtime` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Horas extra activadas por la empresa.
- **Pasos:**
  1. Abrir «Horas extra» (pestaña «Mis horas extra»).
  2. En «Pedir horas extra» elegir «Fecha», «Tipo», «Hora inicio»/«Hora fin» (o «Horas»), «Compensación», «Proyecto», «Ticket», «Sustituto» y «Motivo».
  3. Revisar «Vista previa» y pulsar «Enviar petición».
- **Esperado:**
  - La vista previa muestra acumulado del día, semana, mes y año, presupuesto restante, descanso, días seguidos, «Horas ponderadas» y «Aprobaciones previstas».
  - Aparece «Petición enviada» y la petición sale en «Mis peticiones».
  - Queda una entrada en la cadena de auditoría (Ajustes → Auditoría) con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-158 · Validaciones al pedir
- **Ruta:** `/overtime` · **Rol:** employee (luis.vega) · **Tipo:** negativo
- **Precondición:** Formulario abierto.
- **Pasos:**
  1. Enviar sin motivo (si la empresa lo exige), con 0 y con 30 horas.
- **Esperado:**
  - Se leen «Explica el motivo» y «Las horas tienen que ser más de 0 y como mucho 24»; si una regla lo bloquea se lee «Falta: {texto}» y no se envía.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-159 · Declaración posterior
- **Ruta:** `/overtime` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Un día con horas imputadas fuera de horario.
- **Pasos:**
  1. Elegir una fecha pasada y pedir las horas ya hechas.
- **Esperado:**
  - La petición se marca como declaración posterior y el origen se ve en «Origen».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-160 · Editar y cancelar una petición pendiente
- **Ruta:** `/overtime` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Petición pendiente.
- **Pasos:**
  1. Pulsar «Editar», cambiar horas y «Guardar cambios».
  2. Pulsar «Cancelar» y en «Cancelar la petición» dejar una nota.
- **Esperado:**
  - Aparecen «Petición guardada» y «Petición cancelada»; las aprobadas no se pueden editar.
  - Queda una entrada en la cadena de auditoría (Ajustes → Auditoría) con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-161 · Filtrar mis peticiones
- **Ruta:** `/overtime` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Varias peticiones.
- **Pasos:**
  1. Elegir un estado en «Todos los estados».
- **Esperado:**
  - Se listan las aprobadas, pendientes o rechazadas; sin ninguna se lee «No tienes horas extra en este periodo».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-162 · Aprobar y rechazar desde «Por aprobar»
- **Ruta:** `/overtime` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Petición pendiente de un compañero de Ana.
- **Pasos:**
  1. Abrir «Por aprobar» y abrir la petición.
  2. Ajustar «Horas autorizadas» (de 0 a n), escribir «Nota» y pulsar «Aprobar»; en otra pulsar «Rechazar».
- **Esperado:**
  - Aparecen «Horas extra aprobadas» o «Horas extra rechazadas» y la persona lo ve con el «Motivo del rechazo».
  - No se puede decidir sobre peticiones propias («No puedes decidir sobre esta petición (por ejemplo, porque es tuya)»).
  - Queda una entrada en la cadena de auditoría (Ajustes → Auditoría) con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-163 · Ciclo completo de una petición
- **Ruta:** `/overtime` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Petición decidida.
- **Pasos:**
  1. En «Gestión» abrir una fila para ver «Ciclo completo».
  2. Revisar «Línea de tiempo», «Evaluación de las reglas», «Aprobación», «El día», «Compensación» y «Liquidación».
- **Esperado:**
  - Cada bloque cuenta qué pasó y por qué; las reglas muestran «aplica» o «no aplica».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-164 · Liquidar horas extra
- **Ruta:** `/overtime` · **Rol:** hr (rrhh) · **Tipo:** funcional
- **Precondición:** Horas aprobadas con compensación en pago.
- **Pasos:**
  1. Abrir el ciclo y pulsar «Liquidar», escribir «Referencia» de la nómina y confirmar.
- **Esperado:**
  - Aparece «Horas extra liquidadas», sale «Liquidada el» y la petición deja «Sin liquidar».
  - Queda una entrada en la cadena de auditoría (Ajustes → Auditoría) con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-165 · Gestión: filtros, nómina y exportación
- **Ruta:** `/overtime` · **Rol:** hr (rrhh) · **Tipo:** funcional
- **Precondición:** Pestaña «Gestión».
- **Pasos:**
  1. Filtrar por estado, origen, tipo, compensación, persona, proyecto, equipo y departamento y pulsar «Limpiar filtros».
  2. Cambiar la vista a «Para nómina» y pulsar «Exportar CSV».
- **Esperado:**
  - Se muestran «{n} peticiones» con «A pagar» y «Pendientes»; sin coincidencias se lee «No hay horas extra con estos filtros»; el CSV contiene las filas y factores.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-166 · Resumen frente a límites y presupuestos
- **Ruta:** `/overtime` · **Rol:** hr (rrhh) · **Tipo:** funcional
- **Precondición:** Pestaña «Resumen».
- **Pasos:**
  1. Elegir periodo y «Agrupar por», revisar «Límites publicados» y «Horas fuera de horario sin autorizar».
- **Esperado:**
  - Los consumos muestran «Consumido el {pct} %» y «Quedan {restantes} de {total}»; los días sin autorizar abren su petición.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-167 · El empleado no ve gestión ni resumen
- **Ruta:** `/overtime` · **Rol:** employee (luis.vega) · **Tipo:** seguridad
- **Precondición:** Sesión como `luis.vega`.
- **Pasos:**
  1. Abrir «Horas extra» y escribir `?tab=gestion` en la dirección.
- **Esperado:**
  - Solo existen «Mis horas extra» y «Por aprobar»; la dirección cae en «Mis horas extra» y la API de gestión responde 403.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-168 · Horas extra desactivadas
- **Ruta:** `/overtime` · **Rol:** employee (luis.vega) · **Tipo:** negativo
- **Precondición:** Funcionalidad desactivada en Ajustes.
- **Pasos:**
  1. Abrir «Horas extra».
- **Esperado:**
  - Se lee «Las horas extra no están activadas».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-169 · Configuración vive en Ajustes
- **Ruta:** `/overtime` · **Rol:** hr (rrhh) · **Tipo:** funcional
- **Precondición:** Rol hr.
- **Pasos:**
  1. Escribir `/overtime?tab=config`.
- **Esperado:**
  - Se redirige a Ajustes → Horas extra, donde se guardan tolerancia, compensaciones, flujo y presupuestos («Ajustes guardados»), con el cambio auditado.
- **Resultado:** ☐ OK ☐ KO — notas:

## Documentos: explorador, carpetas y subida (`/documents`)

### UAT-MIT-170 · Recorrer el árbol de carpetas
- **Ruta:** `/documents` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Carpetas y documentos de la demo.
- **Pasos:**
  1. Abrir «Documentos» (pestaña «Explorador»).
  2. Pulsar «Todos los documentos» y después una carpeta del árbol «Carpetas».
- **Esperado:**
  - La lista muestra los documentos de la carpeta con título, tipo, estado, versiones, tamaño, actualizado y autor, solo de lo que el rol puede leer.
  - Sin carpetas visibles se lee «No hay carpetas que puedas ver».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-171 · Subir un documento
- **Ruta:** `/documents` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Permiso de editor en una carpeta.
- **Pasos:**
  1. Pulsar «Subir», elegir carpeta, fichero, título, tipo, clasificación y etiquetas.
  2. Confirmar.
- **Esperado:**
  - El documento aparece en la carpeta como versión 1 (vigente si no pide aprobación) con su huella SHA-256 en «Versiones».
  - Queda una entrada en la cadena de auditoría (Ajustes → Auditoría) con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-172 · Subida rechazada
- **Ruta:** `/documents` · **Rol:** employee (luis.vega) · **Tipo:** negativo
- **Precondición:** Carpeta donde Luis solo es lector.
- **Pasos:**
  1. Intentar subir un fichero.
  2. Subir un fichero con un tipo que exige metadatos obligatorios vacíos.
- **Esperado:**
  - El servidor responde 403 con mensaje claro, o indica los campos obligatorios que faltan; no se crea el documento.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-173 · Buscar, filtrar y vista rejilla
- **Ruta:** `/documents` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Varios documentos.
- **Pasos:**
  1. Escribir en «Buscar por título, etiqueta o contenido…».
  2. Filtrar por «Tipo», clasificación, «Estado» y etiquetas.
  3. Cambiar «Vista» entre «Lista» y «Rejilla».
  4. Pulsar «Limpiar filtros».
- **Esperado:**
  - La búsqueda encuentra por título y por contenido («En el contenido de los documentos») con «Buscando en los documentos…»; si la búsqueda en contenido falla se lee «La búsqueda en el contenido no está disponible ahora.»
  - Sin coincidencias se lee «Nada en el contenido de los documentos que puedes leer».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-174 · Acciones masivas sobre documentos
- **Ruta:** `/documents` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Varios documentos seleccionados.
- **Pasos:**
  1. Marcar varios y usar «Mover», «Clasificar» y «A la papelera» (confirmar «¿Mandar {n} documentos a la papelera?»).
- **Esperado:**
  - Aparece «Hecho en {n} documentos» o «Hecho en {bien}; {mal} no se pudieron (permiso, reserva o bloqueo)».
  - Queda una entrada en la cadena de auditoría (Ajustes → Auditoría) con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-175 · Crear, mover y ajustar una carpeta
- **Ruta:** `/documents` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Rol con permiso de crear carpetas.
- **Pasos:**
  1. Pulsar «Nueva carpeta», escribir nombre y guardar.
  2. Abrir «Ajustes de la carpeta {nombre}»: «Clasificación», retención, tipo por defecto y «Hereda los permisos de la carpeta de arriba».
  3. Usar «Mover la carpeta {nombre}».
- **Esperado:**
  - Aparecen «Carpeta guardada» y «Carpeta movida»; las carpetas del sistema se pueden renombrar y ajustar pero no mover.
  - Al crearla sin «Hereda los permisos…» (o al quitárselo), quien lo hace la sigue viendo y administrando, con su concesión en «Permisos».
  - Queda una entrada en la cadena de auditoría (Ajustes → Auditoría) con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-176 · Mandar una carpeta a la papelera
- **Ruta:** `/documents` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Carpeta con documentos.
- **Pasos:**
  1. Pulsar «Mandar {nombre} a la papelera» y confirmar «¿Mandar la carpeta «{nombre}» a la papelera con todo lo que contiene?».
- **Esperado:**
  - Se lee «A la papelera: {carpetas} carpetas y {documentos} documentos» y desaparece del árbol.
  - Queda una entrada en la cadena de auditoría (Ajustes → Auditoría) con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-177 · Permisos de una carpeta
- **Ruta:** `/documents` · **Rol:** admin (usuario `admin`, superadmin) · **Tipo:** seguridad
- **Precondición:** Carpeta con y sin herencia.
- **Pasos:**
  1. Abrir «Permisos de {nombre}» y pulsar para conceder acceso a una persona, un rol, un departamento o un equipo con nivel y «Caducidad (opcional)».
  2. Añadir una denegación con «Denegar (excepción)».
  3. Quitar una concesión y confirmar «¿Quitar la concesión de {sujeto}?».
  4. Desactivar «Hereda los permisos…».
- **Esperado:**
  - Aparecen «Acceso guardado» y «Acceso quitado»; sin sujeto se lee «Indica a quién se concede».
  - Denegar gana a conceder en el mismo sitio; una carpeta con herencia cortada muestra «Excepción: no hereda».
  - Las personas afectadas ven u ocultan los documentos al instante.
  - Queda una entrada en la cadena de auditoría (Ajustes → Auditoría) con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-178 · Un empleado sin permiso no ve la carpeta
- **Ruta:** `/documents` · **Rol:** employee (luis.vega) · **Tipo:** seguridad
- **Precondición:** Carpeta sin concesiones para Luis.
- **Pasos:**
  1. Entrar como `luis.vega` y buscarla por árbol y por búsqueda.
  2. Abrir directamente la dirección de un documento de esa carpeta.
- **Esperado:**
  - No aparece en árbol, lista ni búsqueda y la dirección responde 403 o «sin acceso».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-179 · Documentos de la empresa en el menú «Documentos» para externos
- **Ruta:** `/documents` · **Rol:** subcontractor (usuario externo; si la demo no trae ninguno, crearlo desde Subcontratas) · **Tipo:** seguridad
- **Precondición:** Sesión de subcontractor.
- **Pasos:**
  1. Escribir `/documents` en el navegador.
- **Esperado:**
  - Se muestra la pantalla de acceso prohibido (403) y no se carga ningún dato de la pantalla pedida.
- **Resultado:** ☐ OK ☐ KO — notas:

## Documentos: ficha, vista previa y versiones (`/documents`)

### UAT-MIT-180 · Abrir la ficha de un documento
- **Ruta:** `/documents` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Un documento legible.
- **Pasos:**
  1. Pulsar un documento de la lista.
  2. Recorrer las pestañas «Vista previa», «Versiones», «Metadatos», «Acceso», «Enlaces», «Ciclo de vida», «Historial» y «Preguntar».
- **Esperado:**
  - La ficha muestra título, versión («versión {n}»), clasificación efectiva y las pestañas permitidas por el nivel de acceso; la dirección guarda el documento abierto.
  - En ningún sitio se ve un UUID, un identificador interno ni un nombre técnico.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-181 · Vista previa de PDF e imagen
- **Ruta:** `/documents` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Un PDF y una imagen.
- **Pasos:**
  1. Abrir cada uno en «Vista previa».
- **Esperado:**
  - Se ve «Vista previa de {nombre}» paginada; sin fichero se lee «Este documento aún no tiene fichero» y un tipo sin soporte dice «Sin vista previa para este tipo de fichero».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-182 · Vista previa de Excel y CSV
- **Ruta:** `/documents` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Un fichero Excel con varias hojas y un CSV.
- **Pasos:**
  1. Abrir el Excel y cambiar de hoja en «Hojas».
  2. Abrir el CSV.
  3. Abrir una hoja vacía y un fichero grande.
- **Esperado:**
  - Se muestra la tabla con las celdas y la primera fila queda fija al desplazarse; una hoja vacía dice «Hoja vacía» y un fichero grande «Se muestran las primeras {n} filas; descarga el fichero para verlo entero.»
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-183 · Vista previa de vídeo y audio con transcripción
- **Ruta:** `/documents` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Un vídeo o audio transcrito.
- **Pasos:**
  1. Abrir el medio y pulsar un tramo de «Transcripción».
  2. Pulsar «Transcribir de nuevo» y «Borrar transcripción».
- **Esperado:**
  - El reproductor salta al momento del tramo; se muestran proveedor, idioma, duración y el aviso RGPD de que la voz es dato personal.
  - Bajo bloqueo legal no se puede borrar («El documento está bajo bloqueo legal: su transcripción no se puede borrar»).
  - Queda una entrada en la cadena de auditoría (Ajustes → Auditoría) con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-184 · Abrir en la página citada
- **Ruta:** `/documents` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Una cita del asistente (`?doc=…&pagina=…`).
- **Pasos:**
  1. Pulsar una cita en «Preguntar a los documentos» o abrir la dirección de la cita.
- **Esperado:**
  - El documento se abre en la página citada con «Abierto en la página {n}; la cita está en el párrafo {n}».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-185 · Marca de agua en confidencial
- **Ruta:** `/documents` · **Rol:** employee (luis.vega) · **Tipo:** seguridad
- **Precondición:** Documento con clasificación efectiva «confidencial» o superior.
- **Pasos:**
  1. Ver la vista previa y pulsar «Descargar» (descarga marcada).
  2. Probar con un Word y con un PDF cifrado.
- **Esperado:**
  - La vista previa muestra la capa «CLASIFICACIÓN · persona · fecha» y el PDF descargado lleva el mismo texto en diagonal en cada página («Descargado con marca de agua»).
  - Un formato sin marca se descarga avisando «Este formato no admite marca de agua: se ha descargado sin ella» y un PDF que no se puede marcar no se entrega («No se ha podido poner la marca de agua a este fichero…»).
  - Queda una entrada en la cadena de auditoría (Ajustes → Auditoría) con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-186 · Subir una versión nueva
- **Ruta:** `/documents` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Documento con permiso de editor.
- **Pasos:**
  1. Abrir «Versiones» y pulsar «Elegir fichero» y «Nota del cambio»; subir.
- **Esperado:**
  - Aparece «Versión subida»: la nueva es vigente (o borrador si el tipo pide aprobación) y la anterior queda obsoleta; cada versión muestra «Subida por» y su huella.
  - Queda una entrada en la cadena de auditoría (Ajustes → Auditoría) con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-187 · Aprobación de una versión y separación de funciones
- **Ruta:** `/documents` · **Rol:** pm (ana.torres) · **Tipo:** seguridad
- **Precondición:** Tipo documental que exige aprobación; una versión subida por Luis y una subida por Ana.
- **Pasos:**
  1. Como `ana.torres` aprobar con «Aprobar la versión {n}» la versión de Luis.
  2. Intentar aprobar la versión propia.
  3. Rechazar otra versión con «Rechazar la versión {n}».
- **Esperado:**
  - La de Luis pasa a vigente y la anterior a obsoleta; la propia está bloqueada («No puedes decidir la versión {n}: la subiste tú (separación de funciones)») y la infracción consta en GRC.
  - Si hay flujo se ve «Pendiente de aprobación: {flujo}» y «Paso {actual} de {total}, lo decide {quien}».
  - La decisión queda en la cadena de auditoría.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-188 · Retirar la versión vigente
- **Ruta:** `/documents` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Versión vigente.
- **Pasos:**
  1. Pulsar «Retirar la versión {n}» y confirmar.
- **Esperado:**
  - La versión queda obsoleta y el documento sin versión vigente.
  - Queda una entrada en la cadena de auditoría (Ajustes → Auditoría) con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-189 · Reservar un documento
- **Ruta:** `/documents` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Documento editable.
- **Pasos:**
  1. Pulsar «Reservar»; entrar como `marta.gil` e intentar subir versión, cambiar metadatos, mover y borrar.
  2. Pulsar «Liberar» (y como `admin` «Forzar la liberación»).
- **Esperado:**
  - Marta ve «Lo tiene reservado {nombre} hasta {fecha}…» y todas las acciones están bloqueadas (423); al liberar vuelven.
  - Queda una entrada en la cadena de auditoría (Ajustes → Auditoría) con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-190 · Metadatos y clasificación
- **Ruta:** `/documents` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Documento con tipo que pide campos.
- **Pasos:**
  1. Abrir «Metadatos» y rellenar los campos del tipo y la «Descripción»; guardar.
  2. Cambiar «Clasificación propia» y pulsar «Guardar la clasificación».
  3. Añadir y quitar etiquetas.
- **Esperado:**
  - Aparecen «Metadatos guardados» y «Clasificación guardada»; la efectiva nunca baja de la de su carpeta, su tipo o la empresa; los obligatorios vacíos se rechazan.
  - Queda una entrada en la cadena de auditoría (Ajustes → Auditoría) con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-191 · Enlaces con fichas
- **Ruta:** `/documents` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Documento editable y un proyecto o cliente.
- **Pasos:**
  1. Abrir «Enlaces», pulsar «Enlazar con una ficha», buscar por código o nombre y enlazar.
  2. Quitar el enlace.
- **Esperado:**
  - Aparecen «Enlace creado» y «Enlace quitado»; el documento sale en la pestaña Documentos del proyecto o cliente.
  - Queda una entrada en la cadena de auditoría (Ajustes → Auditoría) con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-192 · Ciclo de vida: revisión y retención
- **Ruta:** `/documents` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Tipo con revisión periódica cada n meses.
- **Pasos:**
  1. Abrir «Ciclo de vida», leer «Próxima revisión» y pulsar «Marcar como revisado».
  2. Con la retención vencida elegir «Conservar» (con «Días más») o «Eliminar» y confirmar.
- **Esperado:**
  - Aparece «Revisión anotada: cuenta el siguiente plazo» y la fecha se recalcula; la disposición muestra «Disposición anotada».
  - Lo bajo bloqueo legal no permite eliminar.
  - Queda una entrada en la cadena de auditoría (Ajustes → Auditoría) con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-193 · Historial del documento
- **Ruta:** `/documents` · **Rol:** admin (usuario `admin`, superadmin) · **Tipo:** auditoría
- **Precondición:** Documento con cambios.
- **Pasos:**
  1. Abrir «Historial».
- **Esperado:**
  - Se listan fecha, acción y detalle de cada cambio; sin entradas se lee «Sin entradas en la auditoría».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-194 · Favoritos
- **Ruta:** `/documents` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Documento legible.
- **Pasos:**
  1. Pulsar la estrella «Añadir a favoritos» en la ficha y abrir la pestaña «Favoritos».
  2. Pulsar «Quitar de favoritos».
- **Esperado:**
  - Aparece «Añadido a favoritos» y el documento sale en «Mis documentos favoritos» con «Favorito desde»; sin favoritos se lee «Aún no tienes favoritos».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-195 · Resumen con IA y clasificación
- **Ruta:** `/documents` · **Rol:** employee (luis.vega) · **Tipo:** seguridad
- **Precondición:** Un documento público y otro estrictamente confidencial.
- **Pasos:**
  1. Pulsar «Resumen con IA» en cada uno.
- **Esperado:**
  - En el público se genera el resumen («Resumen generado»); en el restringido se lee «No sale a la IA externa» o se usa solo la IA local según el tope de la empresa.
  - La consulta queda auditada.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-196 · Papelera de documentos
- **Ruta:** `/documents` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Documento propio.
- **Pasos:**
  1. Mandar un documento a la papelera («Documento en la papelera»).
  2. Abrir la pestaña «Papelera», elegir «La mía» y pulsar «Restaurar {título}».
  3. Mandar otro y pulsar «Borrar del todo» confirmando.
  4. Como `admin` elegir «La de la empresa» y pulsar «Vaciar la papelera».
- **Esperado:**
  - Aparecen «Documento restaurado» y «Documento borrado del todo»; con la carpeta también en la papelera se pregunta «Restaurar también su carpeta» o «Dejarlo en la raíz».
  - Vaciar muestra «Papelera vaciada: {n} borrados, {retenidos} retenidos por bloqueo legal».
  - Sin nada se lee «La papelera está vacía».
  - Queda una entrada en la cadena de auditoría (Ajustes → Auditoría) con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-197 · Papelera de carpetas
- **Ruta:** `/documents` · **Rol:** admin (usuario `admin`, superadmin) · **Tipo:** funcional
- **Precondición:** Carpeta mandada a la papelera.
- **Pasos:**
  1. En «Papelera» → «Carpetas en la papelera» pulsar restaurar.
  2. Probar con una carpeta cuya carpeta padre también esté en la papelera.
- **Esperado:**
  - Aparece «Carpeta restaurada»; si el padre está en la papelera se pide restaurarlo antes («Restaura antes la carpeta que la contenía»).
  - Queda una entrada en la cadena de auditoría (Ajustes → Auditoría) con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-198 · Preguntar a los documentos
- **Ruta:** `/documents` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Documentos indexados.
- **Pasos:**
  1. Abrir la pestaña «Preguntar», escribir en «Tu pregunta» y pulsar «Preguntar».
  2. Pulsar una cita.
  3. Pulsar «Útil» en una respuesta y «No útil» en otra, escribiendo un comentario.
  4. Usar «Solo sobre este documento» y «Solo en esta carpeta».
- **Esperado:**
  - La respuesta lleva citas con página, párrafo, hoja o minuto y se apoya solo en documentos que la persona puede leer; si no hay información lo dice («No hay información suficiente…»).
  - Aparece «Marcada como útil» o «Marcada como no útil», y «No útil» avisa de que se apunta como hueco de conocimiento.
  - Sin permiso de preguntar la pestaña no existe.
  - Queda una entrada en la cadena de auditoría (Ajustes → Auditoría) con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-199 · Configuración de documentos y salud del índice
- **Ruta:** `/documents` · **Rol:** admin (usuario `admin`, superadmin) · **Tipo:** funcional
- **Precondición:** Ajustes → Documentos.
- **Pasos:**
  1. Revisar «Salud del índice» y pulsar «Reindexar todo» confirmando.
  2. Crear un tipo con «Nuevo tipo» (nombre en es/en/zh, campos de metadatos, clasificación mínima, retención, revisión y aprobación) y guardar.
  3. Borrar un tipo.
- **Esperado:**
  - Aparecen «Reindexado en cola: irá por lotes» y «Tipo guardado»; sin los tres idiomas se rechaza («Nombre y etiquetas son obligatorios en español, inglés y chino.»); un tipo con documentos se desactiva en lugar de borrarse.
  - Solo quien administra la empresa puede cambiar los ajustes («Solo quien administra la empresa puede cambiarlos»).
  - Queda una entrada en la cadena de auditoría (Ajustes → Auditoría) con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

## Gastos y políticas de gasto (`/expenses`)

### UAT-MIT-200 · Crear un gasto en borrador
- **Ruta:** `/expenses` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Sesión como `luis.vega`.
- **Pasos:**
  1. Abrir «Gastos» (pestaña «Mis gastos») y pulsar «Nuevo gasto».
  2. Rellenar «Descripción», «Categoría» (Viajes, Alojamiento, Dietas, Software, Hardware, Formación, Subcontratación u Otros), «Proyecto», «Importe», «Moneda» y «Fecha del gasto».
  3. Pulsar «Crear gasto».
- **Esperado:**
  - El gasto sale en la lista con código, tipo, descripción, importe, estado «Borrador» y fecha.
  - Las tarjetas «Total» y «Pendientes» se actualizan.
  - Queda una entrada en la cadena de auditoría (Ajustes → Auditoría) con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-201 · Escanear un recibo con IA
- **Ruta:** `/expenses` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** IA configurada y una foto de recibo.
- **Pasos:**
  1. En «Nuevo gasto» pulsar «Subir recibo» dentro de «Escanear recibo con IA».
- **Esperado:**
  - Mientras analiza se lee «Analizando…» y se rellenan los campos («¡Recibo escaneado! Revisa y completa los campos.»); un fallo dice «Error al escanear el recibo».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-202 · Kilometraje y gasto de viaje
- **Ruta:** `/expenses` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Categoría de viajes.
- **Pasos:**
  1. Escribir «Kilómetros» y comprobar el importe («km × tarifa»).
  2. Rellenar «País», «Ciudad», «Asistentes» y «Viaje» (por ejemplo el código de una estancia).
- **Esperado:**
  - El importe se calcula solo con la tarifa; el tope por asistente se divide entre ellos y el viaje agrupa los gastos para sus topes.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-203 · Validaciones del gasto
- **Ruta:** `/expenses` · **Rol:** employee (luis.vega) · **Tipo:** negativo
- **Precondición:** Formulario abierto.
- **Pasos:**
  1. Guardar sin descripción, con importe 0 o negativo y con fecha futura (si la política lo impide).
- **Esperado:**
  - Se señalan los campos obligatorios («Descripción *», «Importe *», «Fecha del gasto *») y el servidor rechaza importes inválidos con «No se pudo guardar el gasto».
  - Importe 0 o negativo (al crear y al editar): el servidor lo rechaza y el error sale junto a «Importe» («debe ser mayor que 0», en el idioma del operador). Con kilómetros el importe vacío sí vale: lo calcula el servidor (PENDIENTE 94).
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-204 · Adjuntar justificantes y comprobar políticas
- **Ruta:** `/expenses` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Gasto en borrador con políticas activas.
- **Pasos:**
  1. Abrir el detalle (pulsar su descripción: «Justificantes, reparto y políticas»).
  2. En «Justificantes y documentos» elegir el «Tipo del documento que vas a adjuntar» y pulsar «Adjuntar».
  3. Revisar «Políticas de gasto»: «Cumple todas las políticas», excesos y «Documentos y justificación requeridos».
  4. Quitar un justificante («¿Quitar este justificante del gasto?»).
- **Esperado:**
  - La comprobación dice «Comprobando las políticas…» y después qué se cumple, cuánto se excede («{politica}: {pct} % por encima») y si «Necesitará {n} nivel(es) más de aprobación».
  - Los documentos requeridos pasan a «Cumplido» al adjuntarlos.
  - Queda una entrada en la cadena de auditoría (Ajustes → Auditoría) con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-205 · Repartir un gasto entre proyectos
- **Ruta:** `/expenses` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Gasto en borrador.
- **Pasos:**
  1. En «Reparto entre proyectos» pulsar «Añadir proyecto», elegir proyectos y porcentajes; guardar con «Guardar reparto».
  2. Probar con porcentajes que no sumen 100.
- **Esperado:**
  - Aparece «Reparto guardado» con «Suma 100 %»; con otra suma se rechaza; cada proyecto cuenta su parte.
  - Queda una entrada en la cadena de auditoría (Ajustes → Auditoría) con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-206 · Enviar el gasto a aprobación
- **Ruta:** `/expenses` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Gasto en borrador con justificante.
- **Pasos:**
  1. Pulsar «Enviar» en la fila.
  2. En «Confirmar el envío» revisar «Quién lo aprueba» (por política o «Responsable de nivel {n}») y «Avisos» y pulsar «Enviar».
- **Esperado:**
  - La vista previa del envío enseña cadena de aprobación, bloqueos («Lo impide») y a quién se informará.
  - El gasto pasa a «Pendiente» con «Enviado {fecha}» y llega a la bandeja del aprobador; sin flujo se lee «lo revisará quien gestiona los gastos».
  - Queda una entrada en la cadena de auditoría (Ajustes → Auditoría) con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-207 · Envío bloqueado por una política
- **Ruta:** `/expenses` · **Rol:** employee (luis.vega) · **Tipo:** negativo
- **Precondición:** Política que exige un justificante o un tope.
- **Pasos:**
  1. Enviar un gasto sin el justificante exigido.
- **Esperado:**
  - El envío se bloquea indicando «Lo impide» y «Adjunta lo que falta o escribe la justificación (notas) en el detalle del gasto»; no se crea la solicitud.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-208 · Retirar y eliminar mi gasto
- **Ruta:** `/expenses` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Un gasto pendiente y uno en borrador.
- **Pasos:**
  1. Pulsar «Retirar» en el pendiente y confirmar.
  2. Pulsar «Eliminar» en el borrador y confirmar «¿Eliminar este gasto?».
- **Esperado:**
  - El retirado vuelve a borrador y el eliminado desaparece.
  - Queda una entrada en la cadena de auditoría (Ajustes → Auditoría) con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-209 · Editar un gasto rechazado
- **Ruta:** `/expenses` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Gasto rechazado con motivo.
- **Pasos:**
  1. Pulsar «Editar» en la fila rechazada, corregir y volver a enviar.
- **Esperado:**
  - Se ve el motivo del rechazo, se puede corregir y el nuevo envío reinicia la aprobación.
  - Queda una entrada en la cadena de auditoría (Ajustes → Auditoría) con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-210 · Buscar, filtrar, ordenar y exportar
- **Ruta:** `/expenses` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Varios gastos.
- **Pasos:**
  1. Escribir en «Buscar código o descripción...», elegir proyecto y estado y poner «Desde» / «Hasta»; pulsar «Limpiar».
  2. Ordenar por #, Tipo, Descripción, Importe, Estado y fecha.
  3. Pulsar «Exportar Excel».
- **Esperado:**
  - La lista se filtra y ordena; sin coincidencias se lee «Ningún gasto coincide con los filtros aplicados.»; sin gastos «Sin gastos» y «Crea tu primer gasto para empezar a registrarlos.».
  - El Excel de Luis trae solo sus gastos; el de dirección, jefes de proyecto, jefes de equipo y RRHH, los de toda la empresa. Nunca incluye identificadores internos.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-211 · Aprobar y rechazar gastos pendientes
- **Ruta:** `/expenses` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Gasto enviado por `luis.vega` en un proyecto de Ana.
- **Pasos:**
  1. Abrir «Pendientes de aprobación».
  2. Buscar por «Buscar código, descripción o solicitante...» y pulsar «Revisar».
  3. Ver el justificante («Ver justificante / factura adjunta») y pulsar «Aprobar»; en otro escribir «Motivo de rechazo» y pulsar «Rechazar».
- **Esperado:**
  - El resumen dice «{n} gasto(s) pendientes de revisión · {total} en total»; el aprobado pasa a «Aprobado» y el rechazado a «Rechazado» con su motivo; Luis recibe aviso.
  - Sin pendientes se lee «No hay gastos pendientes».
  - Queda una entrada en la cadena de auditoría (Ajustes → Auditoría) con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-212 · Un aprobador no aprueba su propio gasto
- **Ruta:** `/expenses` · **Rol:** pm (ana.torres) · **Tipo:** seguridad
- **Precondición:** Gasto propio de Ana en «Pendientes».
- **Pasos:**
  1. Intentar aprobar el gasto propio.
- **Esperado:**
  - Se impide por separación de funciones y la infracción queda registrada en GRC.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-213 · Gastos del equipo y reembolso
- **Ruta:** `/expenses` · **Rol:** hr (rrhh) · **Tipo:** funcional
- **Precondición:** Gastos aprobados de varias personas.
- **Pasos:**
  1. Abrir la pestaña «Equipo», filtrar por proyecto y estado y revisar «Total gastos», «Facturable», «No facturable», «Nº gastos» y «Por categoría».
  2. Pulsar «Reembolsar» en un gasto aprobado.
- **Esperado:**
  - Los totales y la distribución cuadran con la lista; el gasto pasa a «Reembolsado»; si falla se lee «No se pudo marcar como reembolsado».
  - Sin datos se lee «Sin gastos del equipo».
  - Queda una entrada en la cadena de auditoría (Ajustes → Auditoría) con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-214 · El empleado no ve las pestañas de gestión
- **Ruta:** `/expenses` · **Rol:** employee (luis.vega) · **Tipo:** seguridad
- **Precondición:** Sesión como `luis.vega`.
- **Pasos:**
  1. Abrir «Gastos».
- **Esperado:**
  - Solo existe «Mis gastos» (no hay «Pendientes de aprobación» ni «Equipo»); la API de gastos del equipo responde 403.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-215 · Enlace a las políticas de gasto
- **Ruta:** `/expenses` · **Rol:** admin (usuario `admin`, superadmin) · **Tipo:** funcional
- **Precondición:** Rol admin.
- **Pasos:**
  1. Pulsar «Políticas de gasto» en la cabecera.
- **Esperado:**
  - Se abre Ajustes → Políticas en el dominio de gastos; quien no administra ve el aviso de que hace falta permiso.
- **Resultado:** ☐ OK ☐ KO — notas:

## Aprobaciones (bandeja) (`/approvals`)

### UAT-MIT-216 · Ver mis aprobaciones pendientes
- **Ruta:** `/approvals` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Solicitudes pendientes de Ana (gastos, partes, ausencias…).
- **Pasos:**
  1. Abrir «Aprobaciones».
  2. Revisar «Total pendientes» y las tarjetas (nombre de la entidad, «Solicitado por», «Paso {n}», «Pendiente desde hace …» en días, meses o años, nunca en miles de horas).
- **Esperado:**
  - Solo salen las pendientes de Ana; sin ninguna se lee «Sin aprobaciones pendientes» y «No tienes solicitudes pendientes de aprobación».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-247 · Ficha de una solicitud: qué se aprueba y su circuito
- **Ruta:** `/approvals` (y «Bandeja de entrada» → «Aprobaciones») · **Rol:** admin y pm (ana.torres); employee (luis.vega) como solicitante · **Tipo:** funcional · usabilidad · seguridad
- **Precondición:** Un flujo de gasto con dos pasos (1: dirección, 2: PM) y un gasto enviado por Luis.
- **Pasos:**
  1. Como admin, abrir «Aprobaciones» y pulsar el título de la solicitud del gasto.
  2. Revisar «Qué se aprueba» y pulsar «Abrir en su pantalla».
  3. Volver, abrir otra vez la ficha, escribir una nota y pulsar «Aprobar».
  4. Como pm, abrir la misma solicitud.
  5. Como Luis, abrir la solicitud desde sus solicitudes; como rrhh, intentar abrirla con su enlace.
- **Esperado:**
  - Se abre un panel lateral con el estado, «Pedida por Luis Vega · fecha», el flujo y «El paso actual espera desde …».
  - «Qué se aprueba» enseña importe con su moneda, categoría, descripción, fecha, proyecto («código · nombre»), «Facturable / No facturable» y «Adjunto / Sin justificante»; ningún identificador. «Abrir en su pantalla» lleva a Gastos.
  - El circuito muestra el paso 1 «En curso» con «Pueden decidir: …» y el paso 2 «Pendiente»; tras aprobar, el paso 1 «Aprobado» con quién, cuándo y la nota, y el panel se cierra y la tarjeta desaparece de la bandeja.
  - La pm ve «Te toca decidir este paso» con Aprobar/Rechazar; Luis ve la ficha sin botones (no decide lo suyo); rrhh no la ve («no encontrada»).
  - El panel se desplaza entero aunque el circuito sea largo y se cierra con «Cerrar» o Escape.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-217 · Filtrar y ordenar la bandeja
- **Ruta:** `/approvals` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Varias solicitudes de tipos distintos.
- **Pasos:**
  1. Elegir un tipo en «Filtrar por entidad».
  2. Cambiar «Ordenar solicitudes» entre «Más antiguas primero» y «Más recientes primero».
- **Esperado:**
  - La lista cambia según el tipo y el orden; el contador «{n} en cola para aprobar» es correcto.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-218 · Aprobar y rechazar una solicitud
- **Ruta:** `/approvals` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Una solicitud pendiente.
- **Pasos:**
  1. Pulsar «Aprobar» en una (con comentario si lo pide).
  2. Pulsar «Rechazar» en otra desde la lista, sin escribir nada, y luego escribiendo el motivo.
  3. Abrir la ficha de otra y mirar «Rechazar» con la nota vacía.
- **Esperado:**
  - Rechazar pide el motivo y no deja seguir sin él; en la ficha, «Rechazar» está apagado hasta que hay nota. Quien la pidió lee el motivo.
  - Aparece «Decisión registrada»; la entidad (gasto, parte, ausencia) cambia de estado y la persona solicitante es avisada.
  - Queda una entrada en la cadena de auditoría (Ajustes → Auditoría) con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-219 · Aprobación masiva
- **Ruta:** `/approvals` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Varias solicitudes.
- **Pasos:**
  1. Seleccionar varias con «Seleccionar solicitud {nombre}» ({selected} seleccionadas de {total}) y aprobar.
- **Esperado:**
  - Aparece «{count} seleccionados aprobados»; si alguna falla se lee «No se pudieron aprobar las solicitudes seleccionadas» y se indica cuál.
  - Queda una entrada en la cadena de auditoría (Ajustes → Auditoría) con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-220 · Delegar durante una ausencia
- **Ruta:** `/approvals` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Rol con aprobaciones.
- **Pasos:**
  1. Abrir «Fuera de la oficina», pulsar «Delegar en», elegir persona, «Desde» y «Hasta» y «Guardar».
  2. Entrar como la persona delegada.
  3. Volver y pulsar «Quitar».
- **Esperado:**
  - La delegada ve las solicitudes de Ana en ese periodo y la bandeja de Ana muestra «delegado hasta el {fecha}»; al quitar la delegación se restablece.
  - Queda una entrada en la cadena de auditoría (Ajustes → Auditoría) con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-221 · Separación de funciones en la aprobación
- **Ruta:** `/approvals` · **Rol:** pm (ana.torres) · **Tipo:** seguridad
- **Precondición:** Una solicitud creada por la propia Ana.
- **Pasos:**
  1. Abrir la solicitud propia e intentar aprobarla.
- **Esperado:**
  - La aprobación se rechaza (el solicitante no puede aprobar lo suyo) y queda como infracción en GRC.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-222 · Aprobar desde el correo sin sesión
- **Ruta:** `/approvals` · **Rol:** pm (ana.torres) · **Tipo:** seguridad
- **Precondición:** Correo con enlace firmado de aprobación.
- **Pasos:**
  1. Abrir el enlace del correo sin sesión iniciada y decidir.
  2. Repetir con el mismo enlace y con uno alterado.
- **Esperado:**
  - El enlace firmado permite decidir una vez; el segundo uso o un enlace alterado se rechazan con un mensaje claro.
  - Queda una entrada en la cadena de auditoría (Ajustes → Auditoría) con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-223 · Las definiciones de flujos no están aquí
- **Ruta:** `/approvals` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Rol pm.
- **Pasos:**
  1. Leer el aviso informativo de la pantalla.
- **Esperado:**
  - Se explica que la operación diaria está aquí y que los flujos se definen en Ajustes → Flujos de aprobación (solo dirección).
- **Resultado:** ☐ OK ☐ KO — notas:

## Mis equipos y licencias (`/my-equipment`)

### UAT-MIT-224 · Ver lo que tengo asignado
- **Ruta:** `/my-equipment` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Luis con un portátil y una licencia asignados.
- **Pasos:**
  1. Abrir «Mis equipos y licencias».
  2. Revisar las tarjetas «Equipos», «Licencias», «Actas por firmar» y «Peticiones en curso» y las pestañas «Equipos», «Licencias», «Actas», «Peticiones» e «Historial».
- **Esperado:**
  - Cada equipo muestra «Desde», «Devolver antes de» si es préstamo y averías abiertas; sin equipos se lee «No tienes equipos asignados» y «Si necesitas uno, pídelo con «Pedir equipo»».
  - Un préstamo vencido se destaca («Tienes un préstamo vencido»).
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-225 · Pedir un equipo
- **Ruta:** `/my-equipment` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Catálogo de equipos publicado.
- **Pasos:**
  1. Pulsar «Pedir equipo», elegir «Tipo de equipo», «Préstamo hasta (opcional)» y «Motivo», y pulsar «Enviar petición».
- **Esperado:**
  - Aparece «Petición enviada» y sale en «Peticiones» siguiendo su aprobación (se asigna del stock o se pide la compra).
  - Queda una entrada en la cadena de auditoría (Ajustes → Auditoría) con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-226 · Pedir una licencia
- **Ruta:** `/my-equipment` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Catálogo de licencias.
- **Pasos:**
  1. Pulsar «Pedir licencia», elegir la licencia, motivo y enviar.
- **Esperado:**
  - La petición sigue su aprobación y, aprobada, la licencia aparece en «Licencias».
  - Queda una entrada en la cadena de auditoría (Ajustes → Auditoría) con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-227 · Comunicar una avería
- **Ruta:** `/my-equipment` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Equipo asignado.
- **Pasos:**
  1. Pulsar «Comunicar avería» en un equipo, rellenar «¿Qué le pasa?» y «Urgencia» y pulsar «Abrir ticket».
- **Esperado:**
  - Se lee «Avería comunicada: ticket {ticket}» y el equipo muestra «{n} avería(s) abierta(s)».
  - Queda una entrada en la cadena de auditoría (Ajustes → Auditoría) con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-228 · Devolver un equipo
- **Ruta:** `/my-equipment` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Equipo asignado.
- **Pasos:**
  1. Pulsar «Devolver» y confirmar.
- **Esperado:**
  - Se lee «Devolución abierta: te avisarán para entregarlo» y se crea el ticket de devolución; al entregar se registra el acta de devolución.
  - Queda una entrada en la cadena de auditoría (Ajustes → Auditoría) con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-229 · Liberar una licencia que ya no necesito
- **Ruta:** `/my-equipment` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Licencia asignada.
- **Pasos:**
  1. Pulsar «Ya no la necesito» y «Liberar».
- **Esperado:**
  - Aparece «Licencia liberada» y vuelve a la bolsa o queda libre; si venía «De la bolsa del proyecto» se indica su origen.
  - Queda una entrada en la cadena de auditoría (Ajustes → Auditoría) con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-230 · Firmar un acta de entrega
- **Ruta:** `/my-equipment` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Acta pendiente de firma.
- **Pasos:**
  1. Abrir «Actas» y pulsar «Ver y firmar» o «Firmar acta de entrega»; revisar «Ver el PDF» y pulsar «Firmar».
- **Esperado:**
  - Aparece «Acta firmada» y desaparece de pendientes; si la firma es externa se lee «La firma de esta acta llega por correo del proveedor de firma electrónica».
  - Queda una entrada en la cadena de auditoría (Ajustes → Auditoría) con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-231 · Solo veo lo mío
- **Ruta:** `/my-equipment` · **Rol:** employee (marta.gil) · **Tipo:** seguridad
- **Precondición:** Equipos asignados a `luis.vega`.
- **Pasos:**
  1. Entrar como `marta.gil` y abrir «Mis equipos y licencias».
- **Esperado:**
  - Marta solo ve los suyos; ninguna petición ni acta de Luis aparece.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-232 · Historial
- **Ruta:** `/my-equipment` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Equipos devueltos.
- **Pasos:**
  1. Abrir «Historial» y «Lo que tuve».
- **Esperado:**
  - Se listan los recursos que tuvo con fechas; sin nada se lee «Sin historial».
- **Resultado:** ☐ OK ☐ KO — notas:

## Portal del proveedor (visto desde un operador interno) (`/supplier-portal`)

El portal del proveedor es para personas externas con acceso concedido; el detalle de lo que ve un proveedor está en 20_portales_externos.md. Aquí solo se comprueba lo que ve un operador interno.

### UAT-MIT-233 · Un operador interno no tiene acceso al portal
- **Ruta:** `/supplier-portal` · **Rol:** employee (luis.vega) · **Tipo:** seguridad
- **Precondición:** Sesión como `luis.vega`.
- **Pasos:**
  1. Escribir `/supplier-portal` en la dirección.
  2. Buscar «Portal del proveedor» en el menú «Mi trabajo».
- **Esperado:**
  - La entrada no aparece en el menú y la dirección lleva a acceso prohibido; no se muestra ningún dato de proveedores.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-234 · La dirección tampoco lo usa
- **Ruta:** `/supplier-portal` · **Rol:** admin (usuario `admin`, superadmin) · **Tipo:** seguridad
- **Precondición:** Sesión de administración.
- **Pasos:**
  1. Escribir `/supplier-portal`.
- **Esperado:**
  - Se muestra la pantalla de acceso prohibido (403) y no se carga ningún dato de la pantalla pedida.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-235 · Solo el externo con acceso lo ve
- **Ruta:** `/supplier-portal` · **Rol:** subcontractor (usuario externo; si la demo no trae ninguno, crearlo desde Subcontratas) · **Tipo:** funcional
- **Precondición:** Externo con acceso concedido en la ficha de su proveedor.
- **Pasos:**
  1. Abrir «Portal del proveedor».
  2. Recorrer «Paquetes de trabajo», «Servicios», «Informes», «Consumo registrado» y «Estados de cuenta».
- **Esperado:**
  - Se ven solo los datos de su proveedor; sin acceso se lee «No tienes acceso al portal del proveedor» y con el proveedor suspendido «puedes consultar, pero no subir nada».
- **Resultado:** ☐ OK ☐ KO — notas:

## Mi departamento (portal de la unidad interna) (`/mi-departamento`)

### UAT-MIT-236 · Persona sin unidad interna
- **Ruta:** `/mi-departamento` · **Rol:** employee (marta.gil) · **Tipo:** negativo
- **Precondición:** Persona cuyo departamento no es una unidad interna.
- **Pasos:**
  1. Abrir «Mi departamento».
- **Esperado:**
  - Se lee «No perteneces a ninguna unidad interna» con la explicación de que las unidades se deducen de la ficha de RR. HH.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-237 · Resumen de mi unidad
- **Ruta:** `/mi-departamento` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Unidad interna creada para el departamento de Luis (Clientes internos).
- **Pasos:**
  1. Abrir «Mi departamento» (pestaña «Resumen»).
  2. Revisar «Proyectos activos», «Hitos por firmar», «Pruebas por firmar», «Tickets abiertos», «SLA en plazo» y «Presupuesto {año}».
- **Esperado:**
  - Los números cuadran con las demás pestañas; la persona con varias unidades elige «Unidad» y el responsable ve «Vista de dirección».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-238 · Proyectos de mi unidad y su ficha
- **Ruta:** `/mi-departamento` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Proyectos de la unidad.
- **Pasos:**
  1. Abrir «Proyectos» y pulsar «Abrir {nombre}».
  2. Revisar «Jefe de proyecto», «Avance», «Hitos», «Pruebas de aceptación» y «Descripción».
- **Esperado:**
  - La ficha muestra solo información apta para el cliente interno; sin proyectos se lee «No hay proyectos de tu unidad».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-239 · Firmar o rechazar un hito
- **Ruta:** `/mi-departamento` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Hito pendiente de firma para la unidad.
- **Pasos:**
  1. Abrir «Hitos», pulsar «Firmar» en «Firmar el hito «{nombre}»», escribir una «Nota» y pulsar «Aprobar» (en otro «Rechazar»).
- **Esperado:**
  - Aparecen «Hito aprobado» o «Hito rechazado» y el hito deja de estar pendiente; el equipo del proyecto es avisado.
  - Sin hitos se lee «No hay hitos pendientes de firma».
  - Queda una entrada en la cadena de auditoría (Ajustes → Auditoría) con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-240 · Firmar una prueba de aceptación (UAT)
- **Ruta:** `/mi-departamento` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** UAT pendiente de firma.
- **Pasos:**
  1. Abrir «Pruebas de aceptación», abrir una y revisar «Guía de pruebas», «Casos de prueba» con «Pasos», «Resultado esperado» y «Resultado obtenido».
  2. Firmar con «Firmar la prueba «{nombre}»» eligiendo el resultado.
- **Esperado:**
  - Aparece «Prueba firmada» y la ficha muestra «Firmada por {nombre} el {fecha}» con el resultado «Superada» o «Fallida».
  - Queda una entrada en la cadena de auditoría (Ajustes → Auditoría) con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-241 · Tickets y SLA
- **Ruta:** `/mi-departamento` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Tickets de la unidad.
- **Pasos:**
  1. Abrir «Tickets y SLA» y revisar «Resueltos», «En plazo» y «OLA incumplidos» y la tabla Número, Título, Prioridad, Estado, Creado y SLA.
- **Esperado:**
  - Cada ticket indica «En plazo» o «Fuera de plazo»; sin tickets se lee «No hay tickets de tu unidad».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-242 · Coste y presupuesto: solo responsable y finanzas
- **Ruta:** `/mi-departamento` · **Rol:** employee (luis.vega) · **Tipo:** seguridad
- **Precondición:** Luis no es responsable de la unidad.
- **Pasos:**
  1. Abrir «Coste y presupuesto» y la pestaña de «Cargos» como Luis y como el responsable de la unidad.
- **Esperado:**
  - Quien no es responsable no ve costes ni cargos; el responsable ve «Coste total», «Presupuesto», cargos y «Líneas del cargo» con cantidad y precio.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-243 · Pedir un proyecto o un servicio
- **Ruta:** `/mi-departamento` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Pestaña «Peticiones».
- **Pasos:**
  1. Pulsar «Pedir proyecto o servicio», elegir «Proyecto» o «Servicio», rellenar título, «Presupuesto estimado», «Inicio deseado» y «Fin deseado» y enviar.
  2. Para un servicio del catálogo usar «Abrir el catálogo».
- **Esperado:**
  - Aparece «Petición enviada» y sale en la lista con «pedida el {fecha}»; en el flujo de demanda llega como solicitud. Sin peticiones se lee «No has hecho ninguna petición».
  - Queda una entrada en la cadena de auditoría (Ajustes → Auditoría) con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-244 · Valorar el servicio (NPS o CSAT)
- **Ruta:** `/mi-departamento` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Aún no valorado este mes.
- **Pasos:**
  1. En «Resumen» pulsar «Valorar», elegir «Tipo de valoración» («NPS» o «CSAT»), «Puntuación» y «Comentario» y pulsar «Enviar».
  2. Intentar valorar de nuevo el mismo mes.
- **Esperado:**
  - Aparece «Gracias por tu valoración»; solo se permite una respuesta al mes y los responsables ven las valoraciones agregadas «sin tu nombre».
  - Queda una entrada en la cadena de auditoría (Ajustes → Auditoría) con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-245 · Adopción y beneficios
- **Ruta:** `/mi-departamento` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Proyecto con plan de adopción y beneficios.
- **Pasos:**
  1. Abrir «Adopción y beneficios» y revisar «Plan de adopción y formación» y «Caso de negocio y beneficios».
- **Esperado:**
  - Se ven el plan y los beneficios previstos y conseguidos de la unidad.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-246 · Un externo no accede a Mi departamento
- **Ruta:** `/mi-departamento` · **Rol:** subcontractor (usuario externo; si la demo no trae ninguno, crearlo desde Subcontratas) · **Tipo:** seguridad
- **Precondición:** Sesión de subcontractor.
- **Pasos:**
  1. Escribir `/mi-departamento`.
- **Esperado:**
  - Se muestra la pantalla de acceso prohibido (403) y no se carga ningún dato de la pantalla pedida.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-252 · Mi departamento abre al momento
- **Ruta:** `/mi-departamento` · **Rol:** responsable de una unidad interna · **Tipo:** rendimiento
- **Precondición:** Demo de 10 años; unidad con personas, tickets y servicios compartidos.
- **Pasos:**
  1. Pulsar «Mi departamento» en el menú.
  2. Abrir la pestaña de coste y presupuesto.
- **Esperado:**
  - La pantalla reacciona al pulsar y el resumen se ve en unos 2 segundos como mucho; el coste, también.
  - Las cifras coinciden con las de la unidad en «Clientes internos».
- **Resultado:** ☐ OK ☐ KO — notas:

## Calendario y videollamada

### UAT-MIT-249 · Calendario del mes
- **Ruta:** `/calendar` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Una tarea con vencimiento, una ausencia aprobada y un sprint en el mes.
- **Pasos:**
  1. Buscar «Calendario» en la búsqueda global y abrirlo.
  2. Pasar de mes con las flechas y volver con «Hoy».
  3. Usar «Filtrar por tipo de evento».
  4. Cambiar el idioma a inglés y a chino.
- **Esperado:**
  - Pulsar un evento abre su origen y «+N» enseña el día entero. Cada tarea, hito, inicio y fin de sprint sale en su día; una ausencia ocupa todos sus días. El total del mes cuadra con lo pintado y cambia con el filtro.
  - El filtro y la leyenda solo tienen Tarea, Hito, Sprint y Ausencia (y Estancia para quien trabaja en clientes).
  - El mes y los días de la semana salen en el idioma elegido. Solo se ve lo que la persona puede ver en las pantallas de origen.
  - Si falla una de las consultas se avisa con botón de reintentar, no un mes vacío.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-250 · Entrar en una videollamada y usar sus controles
- **Ruta:** `/chat/call/:callId` · **Rol:** employee (luis.vega) y pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Servidor de llamadas configurado y una conversación entre los dos.
- **Pasos:**
  1. Iniciar la llamada desde el chat y aceptarla con la otra persona.
  2. Silenciar, apagar la cámara, compartir pantalla, levantar la mano y activar subtítulos.
  3. Abrir el chat y los participantes; escribir un mensaje.
  4. Salir con una persona y terminar para todos con la otra.
- **Esperado:**
  - Cada control cambia de estado a la vista de la otra persona; el chat y los participantes son los de la llamada.
  - Solo se ven nombres de personas: ni el identificador de la sala ni el nombre del servidor.
  - Salir deja la llamada en marcha; terminarla la cierra para todos. Sin servidor configurado se avisa con claridad.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-256 · La otra persona se entera de la llamada y entra
- **Ruta:** `/chat` · **Rol:** employee (luis.vega) y pm (ana.torres) · **Tipo:** funcional · usabilidad
- **Precondición:** Una conversación entre los dos; repetir en un canal.
- **Pasos:**
  1. Como Ana, pulsar «Videollamada» (y en otra prueba escribir `/meet`).
  2. Como Luis, mirar la campana y la conversación y pulsar «Unirse».
  3. Terminar la llamada y volver a mirar la conversación; abrir otra vez el aviso.
  4. Silenciar la conversación como Luis y repetir.
- **Esperado:**
  - A Luis le llega «Ana Torres te llama por vídeo» (o «te llama», si es de voz), que abre la llamada; en la conversación sale «Llamada iniciada» con «Unirse», sin nombres de sala ni identificadores.
  - Al terminar, el mensaje pasa a «Llamada terminada» sin botón, y el aviso antiguo dice que la llamada ya ha terminado.
  - Con la conversación silenciada no hay aviso, pero sí el mensaje. En conversaciones con clientes no sale el mensaje: el cliente tiene su propio aviso de llamada.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-251 · Videollamada ajena
- **Ruta:** `/chat/call/:callId` · **Rol:** employee (diego.mora) · **Tipo:** seguridad
- **Precondición:** Una llamada en curso en la que Diego no participa.
- **Pasos:**
  1. Abrir la dirección de esa llamada.
- **Esperado:**
  - No entra: se ve el motivo y no aparece ningún participante ni mensaje.
- **Resultado:** ☐ OK ☐ KO — notas:

## Todo se abre, se edita y se enlaza

### UAT-MIT-257 · Avisos, menciones y panel llevan a su origen
- **Ruta:** `/inbox` y `/work-dashboard` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Un aviso de tarea, una mención en un comentario y una mención en el chat.
- **Pasos:**
  1. En «Notificaciones» pulsar una cifra y después un aviso.
  2. Volver, abrir «Menciones», leer una mención larga y pulsar «Ver la conversación».
  3. Buscar una tarea por su código y por su título desde una mención.
  4. En el panel pulsar una barra y una fila de las listas.
- **Esperado:**
  - La cifra filtra la lista; el aviso abre su elemento y queda leído.
  - La mención se lee entera y su enlace abre la conversación.
  - La búsqueda de tareas enseña código y título; sin resultado, «Sin coincidencias».
  - Cada fila del panel abre su elemento. Nada que parezca pulsable se queda sin respuesta.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-258 · Ficha de la tarea: dónde encaja, avance y comentarios
- **Ruta:** `/tasks` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Una tarea de Luis con proyecto, épica, sprint y un comentario suyo.
- **Pasos:**
  1. Abrir la tarea desde el tablero y después desde las vistas de tabla, línea temporal y calendario.
  2. Pulsar el proyecto, la épica y el sprint.
  3. Editar la tarea, cambiar «Fase» y «Avance (%)» y guardar.
  4. Pulsar «Editar comentario» en el comentario propio y buscarlo en el de otra persona.
- **Esperado:**
  - Es la misma ficha desde todas las vistas.
  - Los tres datos abren su pantalla.
  - La fase y el avance se guardan y se ven al volver a abrirla.
  - Solo se edita el comentario propio.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-259 · Corregir horas de otro día y revisar un parte línea a línea
- **Ruta:** `/time` y `/timesheets` · **Rol:** employee (luis.vega) y pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Horas de Luis en varios días de la semana; un parte suyo enviado y otro ya aprobado.
- **Pasos:**
  1. Con Luis, en la semana pulsar un día anterior; editar una de sus horas y borrar otra.
  2. Buscar una hora ya aprobada.
  3. Con Ana, en `/timesheets` pulsar «Revisar» en el parte enviado.
  4. Abrir también el parte ya aprobado.
- **Esperado:**
  - Se ven las horas del día elegido; las aprobadas dicen «Aprobada», las facturadas «Facturada», y no se editan.
  - El parte enseña cada línea con su proyecto y su tarea, el total y tres botones: «Aprobar», «Rechazar» y «Devolver».
  - El aprobado se abre en solo lectura con quién lo revisó y cuándo.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-260 · Historial de aprobaciones
- **Ruta:** `/approvals` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Solicitudes ya aprobadas y rechazadas.
- **Pasos:**
  1. Abrir la pestaña «Historial».
  2. Filtrar por estado y por «De quién».
  3. Abrir una solicitud.
- **Esperado:**
  - Cada fila enseña la solicitud, cuándo se pidió y cuándo se resolvió; solo salen las que Ana puede ver.
  - La ficha enseña el circuito con quién decidió y sus notas, sin botones de decidir.
  - Sin resultados: «No hay solicitudes con este filtro».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-261 · Reuniones, PIR, horas extra y equipos: editar y seguir los enlaces
- **Ruta:** `/meetings-ai`, `/pir`, `/overtime`, `/my-equipment` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Una reunión con acciones, una PIR con una acción cerrada, una petición de horas extra aprobada y un ticket de equipo.
- **Pasos:**
  1. En la reunión pulsar «Editar el texto de la acción», guardar y abrir la tarea, el ticket y «Abrir el acta».
  2. En la PIR cambiar responsable y fecha de una acción y pulsar «Reabrir acción» en la cerrada.
  3. En horas extra abrir la petición propia y mirar su recorrido.
  4. En «Mis equipos» abrir el ticket y la compra.
- **Esperado:**
  - Los cambios se guardan y quedan en la auditoría.
  - La petición enseña cada paso con quién lo dio y su fecha.
  - Los enlaces llevan código y nombre; si ya no se puede ver lo enlazado, se dice en lugar de fallar.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-262 · Tareas recurrentes: alta, edición y baja (PENDIENTE 90)
- **Ruta:** `/tasks?view=recurrentes` · **Rol:** pm (con `colaboracion.gestionar`); comprobar también con un subcontratado · **Tipo:** funcional
- **Precondición:** Un proyecto activo con al menos una persona del equipo.
- **Pasos:**
  1. Abrir la pestaña «Recurrentes» y pulsar «Nueva».
  2. Elegir proyecto, título, frecuencia «Semanal», lunes y miércoles, responsable y fecha de inicio; guardar.
  3. Editarla: frecuencia «Personalizada» cada 10 días y fecha de fin; guardar.
  4. Probar una fecha de fin anterior a la de inicio.
  5. Pausarla desmarcando «Activa» y después borrarla.
  6. Entrar como subcontratado y abrir `/tasks`.
- **Esperado:**
  - La lista enseña cada cuánto, desde, hasta (o «Sin fin»), la próxima vez, el proyecto con código y nombre y el responsable por su nombre.
  - Las fechas imposibles no se guardan y el mensaje dice por qué.
  - Borrar pide confirmación. Las tareas ya creadas se quedan.
  - El subcontratado no ve la pestaña ni las reglas de la empresa.
  - La auditoría guarda el alta, el cambio (antes y después) y la baja.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-263 · Chat: editar un equipo, borrador y ajustes de retención (PENDIENTE 90)
- **Ruta:** `/chat` · **Rol:** empleado (equipo y borrador); admin (retención) · **Tipo:** funcional
- **Precondición:** Un equipo del chat creado por la persona y una conversación abierta.
- **Pasos:**
  1. En el equipo pulsar «Editar», cambiar el nombre y la descripción; guardar.
  2. En una conversación escribir un mensaje sin enviarlo, ir a otra y volver; recargar la página.
  3. Enviar el mensaje.
  4. Como admin, en la administración del chat abrir los ajustes de retención, cambiar los meses que se guardan los mensajes y el tope; guardar. Probar unos meses por defecto mayores que el tope.
- **Esperado:**
  - El equipo cambia de nombre en la lista sin recargar.
  - El texto escrito sigue ahí al volver y tras recargar; al enviarlo, el borrador desaparece.
  - Unos meses por defecto mayores que el tope no se guardan y se dice por qué. El cambio queda en la auditoría.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-264 · Tarea nueva con un campo personalizado obligatorio vacío
- **Ruta:** `/tasks` → Nueva tarea · **Rol:** pm · **Tipo:** negativo · i18n
- **Precondición:** el proyecto tiene un campo personalizado de tarea obligatorio de texto (y uno sí/no obligatorio).
- **Pasos:**
  1. Rellenar título y proyecto, dejar vacío (o solo con espacios) el campo obligatorio y pulsar «Crear tarea».
  2. Escribir un valor en el campo y volver a pulsar.
- **Esperado:**
  - En el paso 1 el campo queda marcado con «Este campo es obligatorio» (en/zh en su idioma) y **no se crea la tarea** (antes se creaba y después fallaban los valores).
  - Al escribir, el error del campo se quita; en el paso 2 se crea con sus valores. El sí/no sin marcar se guarda como «no».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-265 · Editar una tarea dejando vacío un campo personalizado obligatorio
- **Ruta:** `/tasks` → ficha de la tarea → Editar · **Rol:** pm · **Tipo:** negativo
- **Precondición:** tarea con el campo obligatorio relleno.
- **Pasos:**
  1. Vaciar el campo obligatorio, cambiar el título y pulsar «Guardar».
- **Esperado:**
  - El campo se marca con «Este campo es obligatorio» y no se guarda nada (ni el título).
- **Resultado:** ☐ OK ☐ KO — notas:

## Importar mis horas y mis gastos desde Excel (`/time`, `/expenses`)

### UAT-MIT-266 · Importar mis imputaciones de horas desde Excel
- **Ruta:** `/time` (botón «Importar») · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** `luis.vega` es miembro de un proyecto activo con una tarea abierta y tiene ya una imputación de 2 h ese proyecto el lunes pasado; hay un periodo cerrado anterior. PENDIENTE 99.
- **Pasos:**
  1. Pulsar «Importar» y «Descargar plantilla»; abrir el Excel.
  2. Rellenar: fila 2 el lunes pasado, el proyecto por su código y la tarea por su código, 2 h (la que ya existe); fila 3 el martes, 7,5 h; fila 4 el miércoles, 25 h; fila 5 una fecha del periodo cerrado; fila 6 un proyecto del que no es miembro; fila 7 igual que la 3.
  3. Subirlo y pulsar «Revisar».
  4. Corregir las filas 4 a 7 (quitarlas), volver a subirlo y pulsar «Importar 1 filas».
- **Esperado:**
  - El asistente avisa de que se importan sus propias horas con las reglas de imputar a mano.
  - Revisión: fila 2 «Ya existe»; fila 4 «Con errores» (más de 24 h en un día); fila 5 (periodo cerrado); fila 6 (no es miembro del proyecto); fila 7 (repetida en el fichero). El botón de importar sigue desactivado mientras haya errores.
  - Tras corregir, el resultado dice «Imputaciones: 1» y la imputación del martes sale en «Tiempo» a su nombre. Auditoría: «CREATE» de la imputación con origen importación y un «IMPORT» con el resumen; el historial de importaciones (visto por un PM) la lista con quién y cuándo, sin nombre de fichero.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-267 · Importar mis gastos desde Excel (entran en borrador)
- **Ruta:** `/expenses` (botón «Importar») · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** existen la categoría «Viajes y transporte» y un proyecto cerrado. PENDIENTE 99.
- **Pasos:**
  1. Pulsar «Importar», descargar la plantilla y mirar la hoja «Valores admitidos».
  2. Rellenar: fila 2 un taxi de 23,40 EUR en «Viajes y transporte»; fila 3 importe 0; fila 4 categoría «Golf»; fila 5 facturable al proyecto cerrado; fila 6 igual que la 2.
  3. Subirlo y pulsar «Revisar»; quitar las filas 3 a 6 e importar.
  4. Abrir «Mis gastos» y enviar el gasto importado.
- **Esperado:**
  - La plantilla trae las categorías y monedas por su nombre en el idioma de la persona (repetir en inglés y chino), nunca códigos técnicos.
  - Revisión: filas 3 a 6 «Con errores» con su columna y motivo (importe no válido, categoría no permitida, proyecto cerrado, repetida en el fichero); nada se guarda mientras haya errores.
  - El resultado dice «Gastos: 1»; el gasto sale en «Mis gastos» en borrador con su código. Al enviarlo se aplican las políticas de gasto y entra en aprobación como uno hecho a mano. Auditoría: «CREATE» del gasto y un «IMPORT».
  - Volver a importar el mismo fichero: la fila sale «Ya existe» y no se duplica.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-268 · «Mi día» de una instalación nueva: las horas salen del catálogo, sin jerga (PENDIENTE 102)
- **Ruta:** `/work-dashboard` · **Rol:** employee (luis.vega) y hr (rrhh@example.com) · **Tipo:** funcional
- **Precondición:** instalación recién hecha con `setup` (nadie ha certificado nada a mano) y horas imputadas esta semana.
- **Pasos:**
  1. Entrar como luis.vega y abrir «Mi día»; mirar la línea de origen de «Horas esta semana» y «Horas este mes».
  2. Repetir como rrhh@example.com.
  3. Como admin, editar la definición de «Horas imputadas» en «Métricas» (queda en borrador) y volver a «Mi día» como luis.vega; después, como admin.
- **Esperado:**
  - Pasos 1 y 2: la línea dice «Catálogo de métricas…» (la cifra oficial, la misma que BI y Nexus); ningún aviso de error ni «no está certificada».
  - Paso 3, luis.vega: la tarjeta enseña la cifra del panel con «Dato del panel», sin jerga de certificación ni enlaces al catálogo (repetir en inglés «Dashboard figure» y chino «面板数据»).
  - Paso 3, admin: «Dato del panel: La métrica «Horas imputadas» no está certificada · Ver la métrica en el catálogo»; el enlace abre su ficha en «Métricas». Nunca se ve la clave técnica.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-269 · Formulario de gasto: ayudas que no repiten la etiqueta
- **Ruta:** `/expenses` → «Nuevo gasto» · **Rol:** employee (luis.vega) · **Tipo:** usabilidad
- **Precondición:** ninguna. PENDIENTE 152.
- **Pasos:**
  1. Abrir el formulario de gasto y mirar «Descripción», «Importe» y «Notas adicionales».
  2. Escribir kilómetros.
- **Esperado:**
  - Los campos vacíos no repiten su etiqueta como texto de ejemplo.
  - Bajo «Kilómetros» sale entera la ayuda «Sólo kilometraje: el importe = km × tarifa» (antes cortada en «…km × tari»); con kilómetros, bajo «Importe» sale «Se calcula: km × tarifa» y el importe queda bloqueado.
- **Resultado:** ☐ OK ☐ KO — notas:

## Listas largas por páginas y contadores en vivo (PENDIENTE 138, 139 y 154)

### UAT-MIT-270 · Lista de tareas por páginas con orden del servidor
- **Ruta:** `/tasks?view=list` · **Rol:** admin (administrador de la demo) · **Tipo:** rendimiento
- **Precondición:** la demo (decenas de miles de tareas). Pestaña «Red» abierta.
- **Pasos:**
  1. Abrir la vista «Lista» y bajar hasta el final de la tabla.
  2. Pulsar la cabecera «Prioridad» dos veces.
- **Esperado:**
  - Al abrir: una petición `GET /tasks?…page=1&page_size=50` y una `GET /tasks/summary`; el pie dice «Se muestran 50 de N»
    con N el total real; al acercarse al final se pide la página siguiente.
  - Ordenar vuelve a pedir la página 1 con `sort=priority` / `sort=-priority`: el orden vale para todas las tareas. La
    columna «Real» no ordena.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-271 · Números reales en las columnas del tablero
- **Ruta:** `/tasks` · **Rol:** admin · **Tipo:** funcional
- **Precondición:** la demo, sin filtros (más de 500 tareas: se ve el aviso «Se muestran 500 de N tareas»).
- **Pasos:**
  1. Leer el número de cada columna del tablero y pasar el ratón por él.
- **Esperado:**
  - El número es el de todas las tareas de ese estado con los filtros (no las cargadas); si hay más que tarjetas, el
    texto al pasar el ratón dice «Se ven n de N en esta columna». El límite WIP se compara con el número real.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-272 · Contadores de la barra superior sin sondeo
- **Ruta:** cualquier pantalla · **Rol:** pm (ana.torres) y admin en dos navegadores · **Tipo:** rendimiento
- **Precondición:** pestaña «Red» abierta en el navegador de ana.torres; WebSocket conectado.
- **Pasos:**
  1. Dejar la pantalla quieta 3 minutos y contar peticiones a `/unread-count`, `/alerts`, `pending-my-action/count`,
     `/activity/mentions/my` y `/collaboration/notifications`.
  2. Desde admin, pedir una aprobación cuyo aprobador sea ana.torres; mencionarla en un comentario.
  3. Cortar la red unos segundos (modo sin conexión) y volver.
- **Esperado:**
  - Paso 1: ninguna (antes, ~5 por minuto). Paso 2: llega un mensaje `contadores` por el WebSocket y se piden solo esos
    contadores; los números suben sin recargar. Paso 3: con el socket caído vuelve el sondeo lento (cada 2 min) y, al
    reconectar, el contador del chat se recupera.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-MIT-273 · Saldos por persona por páginas
- **Ruta:** `/absences` → administración → «Personas» · **Rol:** hr · **Tipo:** rendimiento
- **Precondición:** más de 50 personas visibles.
- **Pasos:**
  1. Abrir «Personas» y pasar a la página 2; buscar un nombre.
- **Esperado:**
  - Cada página pide `GET /absences/balances?page=…&page_size=50` (solo calcula esos saldos) con el total real en la
    paginación; la búsqueda va al servidor al dejar de escribir. «Recalcular bolsa» sigue aplicando a todas las personas
    filtradas, no solo a la página.
- **Resultado:** ☐ OK ☐ KO — notas:
