# UAT · Soporte e ITSM (área SOP)

**Alcance.** Grupo «Soporte e ITSM» del menú lateral: estado del soporte, Service Desk (lista y cola, creación y detalle del ticket, estados, SLA, escalados, comentarios y notas internas, tiempo, aprobaciones, cambios, incidentes mayores, problemas, errores conocidos, base de conocimiento, conversaciones, mi panel y herramientas), la configuración del Service Desk que rige SLA, colas, enrutado, escalado, guardias, avisos y catálogo (Ajustes › Service Desk), el diseñador de flujos (`/sd/workflow-designer`), CMDB (inventario, topología, impacto, zonas y conductos, software, vulnerabilidades, riesgo, agentes, clases y descubrimiento), Licencias y activos, altas y bajas de equipos y licencias, y el panel del agente.

**Roles y accesos.** «Estado del soporte», «Service Desk» y «Panel del agente»: el estado del soporte lo ven los internos (admin, pm, team_lead, hr, employee); el Service Desk lo ve todo el mundo, pero el externo (subcontractor) solo ve sus propios tickets y las pestañas «Mi cola», «Todos» y «Por aprobar»; el resto de pestañas (Mi panel, Conversaciones, Cambios, Incidentes mayores, Problemas, Errores conocidos, Base de conocimiento, Herramientas) son del personal interno. CMDB y Licencias y activos: admin y pm; «Panel del agente»: admin y pm; altas y bajas de equipos: admin, pm, team_lead y hr (con acciones de personas para admin, pm y hr). Zonas y conductos, y el alta o baja de software: admin y pm; aprobar excepciones de vulnerabilidad y configurar fuentes de avisos: solo admin; agentes y clases de la CMDB: solo admin. Las secciones de Ajustes › Service Desk las abre quien gestiona el Service Desk (admin, pm, team_lead y hr), con administración reservada a admin. Usuarios de la demo: admin (superadmin), ana.torres y carlos.ruiz (pm), luis.vega, marta.gil, sara.lope, diego.mora, elena.pardo (employee), rrhh@example.com (hr).

**Convenciones comunes.** «Auditoría» = Ajustes › Auditoría: debe existir la entrada con la acción, el recurso por su número o nombre y el usuario, sin identificadores técnicos. Los tickets se identifican por su número (INC-…, REQ-…, PRB-…), los elementos de la CMDB por su código. Ningún caso debe mostrar UUID, ids ni nombres técnicos en pantalla; si aparecen, el caso es KO. Quien no tiene permiso ve «Acceso denegado — No tienes permiso para acceder a esta ruta.».

## Resumen

| Pantalla | Casos |
|---|---|
| Estado del soporte (/support-dashboard) | UAT-SOP-001 a UAT-SOP-004 |
| Service Desk: lista de tickets y cola (/service-desk) | UAT-SOP-005 a UAT-SOP-008 |
| Service Desk: crear un ticket | UAT-SOP-009 a UAT-SOP-013 |
| Service Desk: detalle del ticket | UAT-SOP-014 a UAT-SOP-028 |
| Service Desk: Mi panel y Conversaciones | UAT-SOP-029 a UAT-SOP-030 |
| Service Desk: Cambios | UAT-SOP-031 a UAT-SOP-032 |
| Service Desk: incidentes mayores, problemas y errores conocidos | UAT-SOP-033 a UAT-SOP-035 |
| Service Desk: Base de conocimiento | UAT-SOP-036 a UAT-SOP-038 |
| Service Desk: herramientas | UAT-SOP-039 |
| Service Desk: configuración (Ajustes › Service Desk) | UAT-SOP-040 a UAT-SOP-051 |
| CMDB: inventario (/cmdb) | UAT-SOP-052 a UAT-SOP-060, UAT-SOP-104 |
| CMDB: software y vulnerabilidades | UAT-SOP-061 a UAT-SOP-072, UAT-SOP-091 |
| Licencias y activos (/alm) | UAT-SOP-073 a UAT-SOP-080 |
| Altas y bajas de equipos y licencias (/alm/altas-y-bajas) | UAT-SOP-081 a UAT-SOP-086 |
| Panel del agente (/agent-dashboard) | UAT-SOP-087 a UAT-SOP-088 |
| Idioma y rendimiento del grupo | UAT-SOP-089 a UAT-SOP-090 |
| Todo se abre, se edita y se enlaza | UAT-SOP-092 a UAT-SOP-099 |

Total de casos: 99.

## Estado del soporte (/support-dashboard)

### UAT-SOP-001 · Ver el panel de soporte
- **Ruta:** `/support-dashboard` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** demo con tickets de varios meses.
- **Pasos:**
  1. Abrir «Estado del soporte» en el grupo «Soporte e ITSM».
  2. Mirar el título «Panel de soporte» y su subtítulo «Volumen, tiempos y cumplimiento del SLA del servicio de soporte».
  3. Leer «Tickets totales», «Abiertos», «Resueltos», «MTTR», «CSAT medio» e «Incumplimientos de SLA».
  4. Leer el indicador «Cumplimiento del SLA» y «FCR — 1er contacto».
- **Esperado:**
  - Las cifras tienen valor y los indicadores muestran su frase («Excelente», «Aceptable» o «Por debajo del objetivo»). Ninguna cifra muestra «NaN».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SOP-002 · Volumen, prioridades y rendimiento de agentes
- **Ruta:** `/support-dashboard` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** panel abierto.
- **Pasos:**
  1. Revisar «Volumen por tipo» y «Distribución por prioridad».
  2. Revisar la tabla «Rendimiento de agentes» y ordenar por «Agente», «Total», «Tasa de resolución», «MTTR», «CSAT» e «Incumplimientos de SLA».
- **Esperado:**
  - Los gráficos y la tabla coinciden entre sí (la suma por tipo es el total de tickets). Los agentes se ven por nombre, nunca por identificador.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SOP-003 · Panel de soporte sin tickets
- **Ruta:** `/support-dashboard` · **Rol:** admin · **Tipo:** negativo
- **Precondición:** empresa nueva sin tickets.
- **Pasos:**
  1. Abrir «Estado del soporte».
- **Esperado:**
  - «Sin datos de métricas — Crea y gestiona tickets para ver las métricas ITIL aquí», «Sin tickets en este periodo» y «Sin datos de agentes en este período». No hay errores.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SOP-004 · Acceso al panel de soporte por rol
- **Ruta:** `/support-dashboard` · **Rol:** subcontractor (externo) · **Tipo:** seguridad
- **Precondición:** sesión de un externo.
- **Pasos:**
  1. Comprobar que el menú no ofrece «Estado del soporte».
  2. Escribir `/support-dashboard`.
- **Esperado:**
  - «Acceso denegado». El externo solo trabaja con sus tickets en el Service Desk.
- **Resultado:** ☐ OK ☐ KO — notas:

## Service Desk: lista de tickets y cola (/service-desk)

### UAT-SOP-005 · Mi cola y Todos los tickets
- **Ruta:** `/service-desk` · **Rol:** employee (sara.lope) · **Tipo:** funcional
- **Precondición:** demo con tickets asignados a sara.lope.
- **Pasos:**
  1. Abrir «Service Desk» (título «Service Desk», subtítulo «Gestión centralizada de tickets, incidencias y solicitudes de soporte»).
  2. En la pestaña «Mi cola» mirar los tickets asignados a ella.
  3. Abrir «Todos».
- **Esperado:**
  - «Mi cola» solo muestra sus tickets y «Todos» muestra los de la empresa, con columnas «Nº», «Título del ticket», «Prioridad», «Estado», «Tipo», «SLA límite» y «Asignado a». Los tickets con SLA vencido llevan el aviso «SLA vencido».
  - Las pestañas visibles son «Mi cola», «Todos», «Mi panel», «Conversaciones», «Cambios», «Incidentes mayores», «Problemas», «Errores conocidos», «Base de conocimiento» y «Herramientas».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SOP-006 · Buscar, filtrar y ordenar tickets
- **Ruta:** `/service-desk` · **Rol:** pm (carlos.ruiz) · **Tipo:** funcional
- **Precondición:** pestaña «Todos» abierta.
- **Pasos:**
  1. Escribir en «Buscar ticket, nº, solicitante…» un número y luego un nombre de solicitante.
  2. Filtrar por «Todas las prioridades», «Todos los estados» y «Todos los tipos» eligiendo valores concretos y volviendo al valor «Todos».
  3. Ordenar por cada columna (Nº, Título del ticket, Prioridad, Estado, Tipo, SLA límite, Asignado a) en ambos sentidos.
- **Esperado:**
  - La lista se acota y ordena correctamente en cada paso; el orden queda indicado en la cabecera. Sin coincidencias: «Sin tickets».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SOP-007 · Abrir el detalle de un ticket y volver
- **Ruta:** `/service-desk` · **Rol:** employee (diego.mora) · **Tipo:** funcional
- **Precondición:** lista visible.
- **Pasos:**
  1. Pulsar un ticket de la lista.
  2. Revisar título, número, estado, prioridad, SLA de respuesta y de resolución, solicitante y agente.
  3. Pulsar «Cerrar detalle».
- **Esperado:**
  - El detalle muestra los datos del ticket con el número (por ejemplo INC-0042) y se cierra volviendo a la lista.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SOP-008 · Un externo solo ve sus tickets
- **Ruta:** `/service-desk` · **Rol:** subcontractor (externo) · **Tipo:** seguridad
- **Precondición:** el externo tiene tickets propios y existen otros de la empresa.
- **Pasos:**
  1. Abrir «Service Desk» con la sesión del externo.
  2. Mirar las pestañas y la lista «Todos».
  3. Escribir el número de un ticket ajeno en la barra de direcciones del detalle (enlace compartido).
- **Esperado:**
  - Solo ve las pestañas «Mi cola», «Todos» y «Por aprobar» y únicamente sus tickets; el ticket ajeno no se abre (sin permiso o no encontrado).
- **Resultado:** ☐ OK ☐ KO — notas:

## Service Desk: crear un ticket

### UAT-SOP-009 · Crear un incidente
- **Ruta:** `/service-desk` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** ninguna.
- **Pasos:**
  1. Pulsar «Nuevo ticket».
  2. Elegir «Tipo» = Incidente, escribir «Título del ticket *» y «Descripción *».
  3. Elegir «Urgencia» e «Impacto» y comprobar que la «Prioridad» se calcula.
  4. Elegir «Cliente», «Contacto» (o escribir «Nombre del solicitante» y «Correo del solicitante») y «Asignado a».
  5. Guardar.
- **Esperado:**
  - Aviso «Ticket creado INC-…» con número correlativo (mayor que el último incidente, sin repetirse); el ticket aparece en la lista con SLA de respuesta y de resolución puestos según la política. Si hay reglas de enrutado, se muestra «Enrutado sugerido:».
  - Queda entrada en auditoría con el número del ticket.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SOP-010 · Crear una solicitud de servicio con servicio del catálogo
- **Ruta:** `/service-desk` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** catálogo con algún servicio (por ejemplo uno con aprobación).
- **Pasos:**
  1. En «Nuevo ticket» elegir «Tipo» = Solicitud de servicio y un «Servicio».
  2. Rellenar título y descripción y guardar.
- **Esperado:**
  - Se crea con numeración REQ-…; si el servicio exige aprobación, el ticket queda pendiente de aprobación y aparece en «Por aprobar» de la persona que aprueba.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SOP-011 · Validación al crear un ticket
- **Ruta:** `/service-desk` · **Rol:** employee · **Tipo:** negativo
- **Precondición:** modal «Nuevo ticket» abierto.
- **Pasos:**
  1. Guardar con título y descripción vacíos.
  2. Escribir un correo de solicitante sin formato válido.
- **Esperado:**
  - Cada campo obligatorio muestra su error y no se crea el ticket; el correo inválido se rechaza.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SOP-012 · Numeración correlativa de tickets por tipo
- **Ruta:** `/service-desk` · **Rol:** pm · **Tipo:** funcional
- **Precondición:** ninguna.
- **Pasos:**
  1. Crear dos incidentes seguidos y una solicitud de servicio y un problema.
  2. Comparar los números.
- **Esperado:**
  - Los incidentes llevan números consecutivos (INC-n e INC-n+1), la solicitud usa REQ-… y los problemas PRB-…, cada serie con su propio contador y sin repeticiones.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SOP-013 · Importar campos dinámicos desde un CSV
- **Ruta:** `/service-desk` · **Rol:** admin · **Tipo:** funcional
- **Precondición:** sesión de admin; modal «Nuevo ticket» abierto.
- **Pasos:**
  1. Pulsar «Campos dinámicos» (solo lo ve admin), pegar un CSV con cabeceras y pulsar «Previsualizar».
  2. Cambiar la «Etiqueta del campo» y el tipo (por ejemplo «Lista de opciones») y pulsar «Aplicar importación».
  3. En el historial pulsar «Restaurar» en una versión anterior.
- **Esperado:**
  - Aviso «Campos dinámicos importados» y los campos salen en el formulario; «Configuración restaurada» al restaurar. Un pm no ve el botón «Campos dinámicos». Queda auditoría.
- **Resultado:** ☐ OK ☐ KO — notas:

## Service Desk: detalle del ticket

### UAT-SOP-014 · Ciclo de vida: empezar, resolver y cerrar
- **Ruta:** `/service-desk` · **Rol:** employee (sara.lope) · **Tipo:** funcional
- **Precondición:** ticket asignado a sara.lope en estado Asignado.
- **Pasos:**
  1. Abrir el ticket y pulsar «Empezar».
  2. Pulsar «Resolver», escribir «Cómo se ha resuelto» y pulsar «Resolver».
  3. Pulsar «Cerrar».
- **Esperado:**
  - El estado pasa a En progreso, Resuelto y Cerrado con aviso «Ticket actualizado»; el texto de resolución queda en el ticket y lo recibe el solicitante por correo; el SLA de resolución se marca cumplido. Cada cambio queda en auditoría.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SOP-015 · Resolver sin texto de resolución
- **Ruta:** `/service-desk` · **Rol:** employee · **Tipo:** negativo
- **Precondición:** ticket en curso.
- **Pasos:**
  1. Pulsar «Resolver» y dejar «Cómo se ha resuelto» vacío; intentar confirmar.
- **Esperado:**
  - No se resuelve: se exige el texto, porque es lo que recibe el cliente.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SOP-016 · Editar un ticket
- **Ruta:** `/service-desk` · **Rol:** pm · **Tipo:** funcional
- **Precondición:** ticket abierto.
- **Pasos:**
  1. Pulsar «Editar».
  2. Cambiar «Tipo», «Prioridad», «Urgencia», «Impacto», «Estado», «Descripción *», «Resolución aplicada» y «Etiquetas (separadas por coma)».
  3. Pulsar guardar.
  4. Volver a editar poniendo texto no válido en «Campos dinámicos (JSON)».
- **Esperado:**
  - «Ticket actualizado» y los cambios visibles; con JSON inválido: «Campos dinámicos inválidos: JSON no válido» y no se guarda.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SOP-017 · Comentario público y nota interna
- **Ruta:** `/service-desk` · **Rol:** employee (sara.lope) · **Tipo:** funcional
- **Precondición:** ticket con solicitante con correo.
- **Pasos:**
  1. Escribir en «Enviar comentario» un texto y pulsar «Enviar comentario».
  2. Escribir otro y marcar «Nota interna» antes de enviarlo.
  3. Abrir el mismo ticket desde el portal del cliente.
- **Esperado:**
  - Aviso «Comentario añadido». El comentario público le llega al solicitante por correo; la nota interna lleva la etiqueta «Nota interna», avisa solo al agente y a los observadores y no aparece nunca en el portal del cliente. Con «Nota interna» marcada no se muestra la vista previa de salida.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SOP-018 · Respuestas rápidas y sugerencia con IA
- **Ruta:** `/service-desk` · **Rol:** employee · **Tipo:** funcional
- **Precondición:** respuestas rápidas creadas en Ajustes; IA disponible (o no).
- **Pasos:**
  1. Pulsar «Respuestas rápidas», buscar una con «Buscar respuesta...» y elegirla.
  2. Pulsar «Sugerir respuesta».
- **Esperado:**
  - La respuesta rápida se inserta en el comentario agrupada por categoría («General» si no la tiene). La sugerencia propone un borrador con los artículos relacionados y los documentos que pueden resolverlo (con cita); si la IA no está disponible lo dice («Error al sugerir respuesta IA») y no inventa borrador.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SOP-019 · Registrar tiempo en el ticket
- **Ruta:** `/service-desk` · **Rol:** employee (sara.lope) · **Tipo:** funcional
- **Precondición:** ticket asignado a ella.
- **Pasos:**
  1. En «Tiempo total» escribir 30, elegir la «Unidad» y marcar «Facturable».
  2. Pulsar «Añadir».
  3. Revisar la hoja de horas de sara.lope.
- **Esperado:**
  - Aviso «Añadido a tus partes (0,5 h)» o, si no puede pasar a partes, «Registrado en el ticket. No pasa a partes: <motivo>». El botón «Añadir» está deshabilitado con el tiempo vacío. Queda auditoría.
  - Debajo sale cada apunte con quién, cuándo y cuánto (corregirlo: UAT-SOP-093).
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SOP-020 · Asignar el ticket a otro agente
- **Ruta:** `/service-desk` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** ticket sin asignar o asignado a otro.
- **Pasos:**
  1. En «Seleccionar agente...» elegir una persona.
- **Esperado:**
  - El ticket pasa a ese agente y se le avisa en la campana (y por correo si no lo ha apagado); el estado pasa a Asignado. Nadie recibe aviso de su propio cambio. Queda auditoría.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SOP-021 · Escalar un ticket
- **Ruta:** `/service-desk` · **Rol:** employee · **Tipo:** funcional
- **Precondición:** ticket abierto.
- **Pasos:**
  1. Pulsar «Escalar».
- **Esperado:**
  - Aviso «Ticket escalado», el nivel de soporte sube (L1 a L2 a L3) y se avisa a quien dice la regla de escalado; queda en auditoría.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SOP-022 · Pausar y reanudar el SLA, y pendiente de cliente
- **Ruta:** `/service-desk` · **Rol:** pm · **Tipo:** funcional
- **Precondición:** ticket con SLA en marcha.
- **Pasos:**
  1. Pulsar «Pausar SLA»; comprobar «SLA pausado» y que el indicador pasa a pausado.
  2. Pulsar «Reanudar SLA».
  3. Cambiar el estado a «Esperando cliente» (en «Editar») y pulsar «Volver al estado anterior».
- **Esperado:**
  - El reloj del SLA se detiene y se reanuda sin perder tiempo; «SLA reanudado»; el estado «Esperando cliente» pausa el SLA y «Vuelve al estado anterior» lo recupera. Los eventos de SLA quedan reflejados en el ticket.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SOP-023 · Ticket pendiente de un tercero
- **Ruta:** `/service-desk` · **Rol:** pm · **Tipo:** funcional
- **Precondición:** ticket con contrato de un tercero activo con horas de respuesta o resolución.
- **Pasos:**
  1. Poner el ticket en «Pendiente de un tercero».
  2. Pulsar «El proveedor ha respondido».
- **Esperado:**
  - Se registra la respuesta del proveedor con su fecha y el botón desaparece.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SOP-024 · Dividir un ticket
- **Ruta:** `/service-desk` · **Rol:** pm · **Tipo:** funcional
- **Precondición:** ticket con una descripción larga.
- **Pasos:**
  1. Pulsar «Dividir ticket».
  2. En «Dividir ticket <nº>» escribir el título del hijo, «Descripción del ticket hijo» y «Descripción que queda en el ticket original».
  3. Pulsar «Crear subticket» (con título vacío el botón está deshabilitado).
- **Esperado:**
  - Aviso «Ticket creado <nº hijo>»; el hijo aparece vinculado y el original conserva su descripción. Queda auditoría de la creación.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SOP-025 · Seguir un ticket y fusionar duplicados
- **Ruta:** `/service-desk` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** dos tickets duplicados.
- **Pasos:**
  1. En un ticket pulsar «Seguir» y luego «Dejar de seguir».
  2. Escribir en «Número del ticket duplicado (p. ej. INC-0042)» el número del otro y un «Motivo», y pulsar «Fusionar».
  3. Confirmar el aviso de que no se puede deshacer.
- **Esperado:**
  - Al seguir se recibe los avisos del ticket sin ser el agente. Al fusionar: «<nº> fusionado», el duplicado se cierra como duplicado y sus comentarios pasan al ticket. «Fusionar» está deshabilitado sin número. Queda auditoría.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SOP-026 · Aprobar o rechazar una petición con aprobación
- **Ruta:** `/service-desk` · **Rol:** pm (ana.torres) como aprobadora · **Tipo:** funcional
- **Precondición:** solicitud de servicio con aprobación pendiente de ana.torres.
- **Pasos:**
  1. Abrir la pestaña «Por aprobar» y comprobar el contador.
  2. Abrir el ticket y leer «Pendiente de aprobación de <nombre>. No se puede empezar hasta que se decida.».
  3. Pulsar «Rechazar», escribir el «Motivo (lo recibe el solicitante)» y confirmar.
  4. Repetir con otra solicitud pulsando «Aprobar».
- **Esperado:**
  - «Decisión guardada»; la rechazada indica el motivo y la aprobada queda desbloqueada para empezar. Sin pendientes: «Por aprobar — No tienes peticiones pendientes de aprobar.». Queda auditoría con el aprobador.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SOP-027 · Solo aprueba quien tiene el turno
- **Ruta:** `/service-desk` · **Rol:** employee (luis.vega) · **Tipo:** seguridad
- **Precondición:** petición pendiente de aprobación de otra persona.
- **Pasos:**
  1. Abrir el ticket con luis.vega, que no es aprobador.
- **Esperado:**
  - No aparecen los botones «Aprobar» ni «Rechazar» (solo los ve el aprobador o quien administra el Service Desk).
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SOP-028 · Tablero de tickets
- **Ruta:** `/service-desk` · **Rol:** pm · **Tipo:** funcional
- **Precondición:** pestaña «Todos» con vista de tablero.
- **Pasos:**
  1. Cambiar a la vista de tablero y arrastrar un ticket a otra columna de estado.
  2. Con más tickets de los mostrables, leer el aviso del tablero.
- **Esperado:**
  - El ticket cambia de estado y queda en auditoría; si falla: «No se pudo mover el ticket»; el aviso «Se muestran N de M tickets; usa la lista con filtros para ver el resto.» aparece al truncar. Las columnas vacías muestran «Sin tickets».
- **Resultado:** ☐ OK ☐ KO — notas:

## Service Desk: Mi panel y Conversaciones

### UAT-SOP-029 · Mi panel y su personalización
- **Ruta:** `/service-desk` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** pestaña «Mi panel».
- **Pasos:**
  1. Cambiar entre las vistas de operación, gestión y dirección.
  2. Pulsar «Personalizar», usar «Subir», «Bajar» y «Quitar» sobre los widgets y pulsar «Guardar mi panel».
  3. Pulsar «Volver al de la empresa» (si procede) y probar «Cancelar».
  4. Como admin pulsar «Guardar para la empresa».
- **Esperado:**
  - «Guardado»; el panel personal sustituye al de la empresa para esa persona. Con cero widgets el guardado está deshabilitado y se muestra «Tu panel no tiene widgets». Solo admin ve «Guardar para la empresa».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SOP-030 · Conversaciones de canales: atender y cerrar
- **Ruta:** `/service-desk` · **Rol:** employee · **Tipo:** funcional
- **Precondición:** conversaciones de WhatsApp, Slack o portal en la demo.
- **Pasos:**
  1. Abrir «Conversaciones» y cambiar el filtro de estado.
  2. Abrir una conversación y pulsar «Atender».
  3. Escribir una respuesta; adjuntar un fichero y pulsar «Enviar adjunto».
  4. Pulsar «Cerrar».
- **Esperado:**
  - Las que piden una persona salen primero; al atender pasa a estar con un agente; el mensaje llega al cliente con su estado de entrega; al cerrar sale del filtro «abiertas». Sin ninguna: «No hay conversaciones.». Queda auditoría.
- **Resultado:** ☐ OK ☐ KO — notas:

## Service Desk: Cambios

### UAT-SOP-031 · Crear y editar una solicitud de cambio
- **Ruta:** `/service-desk` · **Rol:** admin · **Tipo:** funcional
- **Precondición:** pestaña «Cambios».
- **Pasos:**
  1. Pulsar «Nueva solicitud de cambio» y rellenar el título, el tipo de cambio (estándar, normal o urgente), la descripción, la justificación de negocio, el plan de implementación, el plan de vuelta atrás, el plan de pruebas y la descripción de impacto.
  2. Guardar y abrir el cambio; revisar las secciones «Descripción», «Justificación de negocio», «Plan de implementación», «Plan de vuelta atrás», «Plan de pruebas» y «Descripción de impacto».
  3. Pulsar «Editar», cambiar un plan y guardar.
  4. Abrir la pestaña como pm (ana.torres) y como employee (sara.lope).
- **Esperado:**
  - El cambio recibe número correlativo (CHG-… o CR-…) y aparece con su estado; los cambios estándar piden un modelo del catálogo. Sin cambios: «Sin cambios registrados». Queda auditoría de alta y modificación.
  - Ana y Sara leen los cambios, pero no ven «Nueva solicitud de cambio» ni «Editar»: los registra dirección.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SOP-032 · Cambiar el estado de un cambio y análisis de impacto
- **Ruta:** `/service-desk` · **Rol:** admin y, para votar, un miembro del comité · **Tipo:** funcional
- **Precondición:** cambio en borrador.
- **Pasos:**
  1. Cambiar el estado del cambio siguiendo el flujo (enviar, aprobar o rechazar por el CAB, implementar).
  2. Revisar el análisis de impacto del cambio (elementos de la CMDB afectados, dependencias, riesgo).
- **Esperado:**
  - Aviso «Estado actualizado» en cada paso; el análisis muestra los elementos afectados por su nombre y el riesgo; el cambio de una persona no lo aprueba la misma persona. Queda auditoría.
  - Quien no es de dirección no ve las acciones que cambian el estado; un miembro del comité abre el cambio y vota.
- **Resultado:** ☐ OK ☐ KO — notas:

## Service Desk: incidentes mayores, problemas y errores conocidos

### UAT-SOP-033 · Declarar un incidente mayor
- **Ruta:** `/service-desk` · **Rol:** pm (carlos.ruiz) · **Tipo:** funcional
- **Precondición:** pestaña «Incidentes mayores».
- **Pasos:**
  1. Pulsar «Declarar incidente mayor».
  2. Escribir «Título del incidente *», elegir «Severidad» (P1 o P2) y «Descripción del impacto».
  3. Guardar.
  4. Ordenar por «Nº», «Título del ticket», «Severidad», «Estado», «Comandante», «Declarado» y «Resuelto».
  5. Abrir la pestaña como employee (sara.lope).
- **Esperado:**
  - «Incidente mayor declarado»; aparece con estado Activa, el comandante asignado y la fecha de declaración; se avisa a quien esté de guardia (también por SMS si procede). Sin ellos: «Sin incidentes mayores». Queda auditoría.
  - Sara ve los incidentes, pero no el botón «Declarar incidente mayor».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SOP-034 · Problemas: crear, investigar causa raíz y promover a error conocido
- **Ruta:** `/service-desk` · **Rol:** admin · **Tipo:** funcional
- **Precondición:** pestaña «Problemas».
- **Pasos:**
  1. Pulsar «Nuevo problema», rellenar «Título *», «Descripción», «Causa raíz», «Solución temporal», «Solución definitiva (opcional)», «Prioridad» y «Estado», y guardar.
  2. Pulsar «Causa raíz» y completar el asistente de análisis de causa raíz.
  3. Pulsar «Editar», cambiar el estado y guardar.
  4. Pulsar la acción de pasar a error conocido y confirmar «¿Pasar «<título>» a error conocido?».
  5. Crear otro problema y pulsar el icono «Eliminar <título>» confirmando.
  6. Crear uno sin responsable, proyecto ni elemento afectado, y abrir la pestaña como pm (ana.torres).
  7. Con admin, corregir la solución temporal del problema que ya es error conocido y abrir «Errores conocidos».
- **Esperado:**
  - «Problema creado» con número PRB-… correlativo, «Problema actualizado», «El problema ya es un error conocido» y «Problema eliminado». Sin problemas: «Sin problemas registrados». El título vacío deshabilita el guardado. Queda auditoría.
  - Ana no ve «Nuevo problema», «Editar», «Causa raíz» ni «Eliminar»; con «Ver» consulta la ficha del problema.
  - Ana ve también el que no tiene responsable, proyecto ni elemento. Una persona de otra empresa no ve ninguno.
  - El error conocido enseña la solución temporal corregida.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SOP-035 · Errores conocidos: crear y editar
- **Ruta:** `/service-desk` · **Rol:** admin · **Tipo:** funcional
- **Precondición:** pestaña «Errores conocidos».
- **Pasos:**
  1. Pulsar «Nuevo error conocido», rellenar título, descripción, causa raíz, «Solución temporal», «Solución definitiva», «Prioridad» y «Estado», y pulsar «Crear error conocido».
  2. Pulsar «Editar», cambiar y «Guardar cambios».
- **Esperado:**
  - «Error conocido creado» y «Error conocido actualizado». Sin errores: «Sin errores conocidos». El agente ve la solución temporal al abrir un ticket relacionado.
  - Un pm o un empleado ven la lista, pero no «Nuevo error conocido» ni «Editar».
- **Resultado:** ☐ OK ☐ KO — notas:

## Service Desk: Base de conocimiento

### UAT-SOP-036 · Artículo de KB: crear, revisar y publicar
- **Ruta:** `/service-desk` · **Rol:** employee (sara.lope) y pm (carlos.ruiz, miembro del grupo revisor) · **Tipo:** funcional
- **Precondición:** revisión de artículos activada en Ajustes y un grupo revisor con carlos.ruiz.
- **Pasos:**
  1. Como sara.lope pulsar «Nuevo artículo», rellenar «Título *» y el contenido y guardar («Artículo creado»).
  2. Pulsar «Enviar a revisión».
  3. Como carlos.ruiz pulsar «Devolver» y escribir «Qué hay que cambiar (lo recibe el autor)».
  4. Como sara.lope ver «Revisión: <nota>» en el borrador, corregir y reenviar.
  5. Como carlos.ruiz pulsar «Publicar».
  6. Como carlos.ruiz escribir otro artículo, enviarlo a revisión y mirar sus botones.
- **Esperado:**
  - El artículo pasa por borrador, en revisión y publicado; la nota de revisión se ve en el borrador; el publicado se puede volver a borrador con el botón de pausa. Queda auditoría de cada paso.
  - Sara no ve «Publicar» ni «Devolver», ni puede elegir «Publicado» al crear el artículo: solo los ven el grupo revisor y dirección.
  - En su propio artículo en revisión, Carlos no ve «Publicar»: lo publica otra persona.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SOP-037 · KB: buscar, leer, valoraciones y eliminar
- **Ruta:** `/service-desk` · **Rol:** employee · **Tipo:** funcional
- **Precondición:** artículos publicados.
- **Pasos:**
  1. Escribir en «Buscar artículos» una palabra y pulsar «Leer» en un resultado.
  2. Mirar «Valoraciones útiles» y «Visitas».
  3. Como pm pulsar «Eliminar <título>» y confirmar «¿Eliminar artículo?».
- **Esperado:**
  - Solo salen los artículos que coinciden; las visitas suben al leer; «Artículo eliminado». Sin resultados: «Sin artículos» con el texto específico de búsqueda. Queda auditoría de la baja.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SOP-038 · KB en el portal: ticket evitado
- **Ruta:** `/service-desk` y portal del cliente · **Rol:** pm y cliente de demostración · **Tipo:** funcional
- **Precondición:** artículo público que resuelve una petición habitual.
- **Pasos:**
  1. En el portal del cliente empezar a escribir una petición que coincida con el artículo.
  2. Pulsar «Me lo ha resuelto» en el artículo sugerido.
  3. Volver a Service Desk y mirar el contador del artículo.
- **Esperado:**
  - No se abre la petición y el artículo suma un ticket evitado.
- **Resultado:** ☐ OK ☐ KO — notas:

## Service Desk: herramientas

### UAT-SOP-039 · Herramientas del Service Desk
- **Ruta:** `/service-desk` · **Rol:** pm · **Tipo:** funcional
- **Precondición:** pestaña «Herramientas».
- **Pasos:**
  1. Recorrer las subpestañas «Asignación recomendada», «Resolución automática», «Correlación de alertas», «Despliegue de cambios», «Cola por riesgo» y «Agente autónomo».
  2. En «Cola por riesgo» abrir un ticket.
  3. Como admin comprobar que existe además «Asistente de llamadas».
- **Esperado:**
  - Cada subpestaña carga sin errores y sin identificadores a la vista. «Asistente de llamadas» solo se ve con permiso de administración del Service Desk.
- **Resultado:** ☐ OK ☐ KO — notas:

## Service Desk: configuración (Ajustes › Service Desk)

### UAT-SOP-040 · Política SLA: crear y asignar a un cliente
- **Ruta:** Ajustes › Service Desk › Políticas SLA (`/settings`) · **Rol:** admin · **Tipo:** funcional
- **Precondición:** calendario de servicio creado.
- **Pasos:**
  1. Abrir la sección «Políticas SLA» y pulsar «Nueva política SLA».
  2. Rellenar nombre, horas de respuesta y de resolución por prioridad y elegir «24x7» o un calendario.
  3. Guardar y pulsar «Asignar a cliente o contrato», elegir «Cliente» o «Contrato» y «Guardar».
  4. Editar y eliminar otra política confirmando «¿Eliminar esta política SLA?».
- **Esperado:**
  - «Política SLA creada», «Política SLA actualizada» y «Política SLA eliminada»; el ticket nuevo de ese cliente toma sus plazos. Sin políticas: «Sin políticas SLA». Queda auditoría.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SOP-041 · Cálculo del SLA con calendario laboral
- **Ruta:** `/service-desk` · **Rol:** pm · **Tipo:** funcional
- **Precondición:** política con calendario (jornada 9-18, sin fines de semana) y otra 24x7.
- **Pasos:**
  1. Crear un incidente de prioridad alta un viernes a las 17:30 con la política del calendario y otro con la 24x7.
  2. Comparar el «SLA límite» de ambos.
- **Esperado:**
  - El de calendario salta el fin de semana y los festivos (también los de la empresa si el calendario cuenta festivos) y vence el lunes; el 24x7 corre sin pausas.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SOP-042 · Calendarios SLA
- **Ruta:** `/sla-calendars` (Calendarios SLA) · **Rol:** pm · **Tipo:** funcional
- **Precondición:** ninguna.
- **Pasos:**
  1. Abrir Calendarios SLA y crear un calendario con jornada, zona horaria, días laborables y un festivo.
  2. Comprobar un día con el comprobador del calendario.
- **Esperado:**
  - El calendario aparece y el comprobador indica si el día cuenta como laborable según jornada, festivos propios y de la empresa. Queda auditoría.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SOP-043 · Grupos de agentes y colas
- **Ruta:** Ajustes › Service Desk › Grupos (`/settings`) · **Rol:** admin · **Tipo:** funcional
- **Precondición:** ninguna.
- **Pasos:**
  1. Abrir «Grupos» y pulsar «Nuevo grupo de agentes».
  2. Escribir el nombre, añadir miembros con «Añadir miembro» y las horas del acuerdo de nivel interno (OLA).
  3. Guardar; editar y eliminar otro confirmando «¿Eliminar el grupo «<nombre>»?».
- **Esperado:**
  - «Grupo creado», «Grupo actualizado», «Grupo eliminado». El grupo sale como cola en los tickets y los miembros reciben el aviso de «Entra en una cola sin agente». Sin grupos: «Sin grupos». Queda auditoría.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SOP-044 · Reglas de enrutado
- **Ruta:** Ajustes › Service Desk › Enrutamiento (`/settings`) · **Rol:** admin · **Tipo:** funcional
- **Precondición:** grupo de agentes creado.
- **Pasos:**
  1. Pulsar «Nueva regla de enrutado», escribir «Nombre de la regla *» y «Orden».
  2. Añadir una condición (por ejemplo «Título del ticket» con «urgente») y una acción («Asignar al grupo»); guardar.
  3. Crear un ticket cuyo título contenga «urgente».
  4. Editar y eliminar la regla confirmando «¿Eliminar la regla de enrutado «<nombre>»?».
- **Esperado:**
  - «Regla creada», el ticket cae en el grupo; sin acciones: «Define al menos una acción»; sin nombre: «El nombre es obligatorio». Una regla sin condiciones se aplica a todos los tickets. «Regla actualizada» y «Regla eliminada». Queda auditoría.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SOP-045 · Reglas de escalado
- **Ruta:** Ajustes › Service Desk › Escalado (`/settings`) · **Rol:** admin · **Tipo:** funcional
- **Precondición:** ticket con SLA a punto de vencer (o simulado).
- **Pasos:**
  1. Pulsar «Nueva regla»; elegir el momento (SLA en riesgo, SLA incumplido, horas sin moverse, sin agente o reapertura) y la acción (avisar al jefe del agente, a los responsables de la cola, a personas concretas, mover de cola o subir la prioridad); limitar por prioridad o cola.
  2. Guardar («Regla guardada»).
  3. Dejar que el ticket llegue a ese momento y mirar el historial de escaladas.
  4. Editar y eliminar la regla.
- **Esperado:**
  - La regla salta una sola vez por ticket (la de inactividad se repite si sigue parado el mismo tiempo); se avisa a las personas indicadas y el historial muestra la escalada. Sin reglas: «Sin reglas de escalado»; sin historial: «Todavía no ha saltado ninguna regla.». Queda auditoría.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SOP-046 · Avisos del Service Desk por idioma
- **Ruta:** Ajustes › Service Desk › Avisos (`/settings`) · **Rol:** admin · **Tipo:** funcional
- **Precondición:** ninguna.
- **Pasos:**
  1. Pulsar «Editar» en un aviso, cambiar asunto y cuerpo en español y ver la vista previa.
  2. Guardar («Aviso guardado»).
  3. Pulsar «Volver al texto por defecto».
- **Esperado:**
  - El texto personalizado se usa en los correos de ese aviso; el guardado se bloquea con asunto o cuerpo vacío; el botón de volver solo sale si está personalizado. El número entre corchetes del asunto (por ejemplo `[INC-0042]`) se pone siempre.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SOP-047 · Guardias, monitorización y página de estado
- **Ruta:** Ajustes › Service Desk › Guardias, Monitorización y Página de estado (`/settings`) · **Rol:** admin · **Tipo:** funcional
- **Precondición:** grupo de agentes creado.
- **Pasos:**
  1. En «Guardias» pulsar «Nuevo calendario de guardia», elegir la cola y guardar; pulsar «Añadir turno» y elegir persona y fechas.
  2. Leer si «Nadie está de guardia ahora mismo.».
  3. En «Monitorización» copiar la dirección de recepción con el botón de copiar («Dirección copiada») y mirar las alertas recibidas.
  4. En «Página de estado» añadir un servicio que verán los clientes en la página pública.
- **Esperado:**
  - Los turnos aparecen ordenados; quien está de guardia recibe los P1 y P2 nuevos también por SMS. Sin calendarios: «Sin calendarios de guardia»; sin alertas: «Todavía no ha llegado ninguna alerta.». Queda auditoría de turnos.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SOP-048 · Correo entrante crea y actualiza tickets
- **Ruta:** Ajustes › Service Desk › Correo entrante (`/settings`) · **Rol:** admin · **Tipo:** funcional
- **Precondición:** buzón de correo entrante configurado (o la bandeja de la demo).
- **Pasos:**
  1. Enviar un correo al buzón con un asunto nuevo.
  2. Responder desde el correo del cliente al aviso recibido (asunto con `[INC-…]`).
- **Esperado:**
  - El primero crea un ticket con acuse de recibo al solicitante; la respuesta se añade como comentario del mismo ticket.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SOP-049 · Catálogo, plantillas, respuestas rápidas y anuncios
- **Ruta:** Ajustes › Service Desk (`/settings`) · **Rol:** admin · **Tipo:** funcional
- **Precondición:** ninguna.
- **Pasos:**
  1. En «Catálogo» crear una categoría («Nueva categoría») y un servicio («Nuevo servicio») con aprobación y tareas de cumplimiento («Añadir tarea»).
  2. En «Plantillas» pulsar «Nueva plantilla» y rellenar tipo, prioridad y «Descripción inicial del ticket»; probar «Desactivar».
  3. En «Respuestas rápidas» pulsar «Añadir respuesta» con «Atajo (opcional)» y «Categoría».
  4. En «Anuncios» pulsar «Nuevo anuncio», escribir «Título» y pulsar «Publicar anuncio».
- **Esperado:**
  - Avisos «Categoría creada», «Servicio creado», «Plantilla creada», y el anuncio se ve a los agentes y, si se marcó, a los clientes en su portal. Pedir el servicio crea cada tarea como ticket en su cola y, con todas hechas, la petición se resuelve sola. Sin elementos: sus estados vacíos. Queda auditoría.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SOP-050 · Diseñador de flujos del Service Desk
- **Ruta:** `/sd/workflow-designer` · **Rol:** pm (carlos.ruiz) · **Tipo:** funcional
- **Precondición:** ninguna.
- **Pasos:**
  1. Abrir el diseñador de flujos.
  2. Crear un flujo, añadir pasos, guardarlo y activarlo.
  3. Provocar que se dispare (por ejemplo, crear un ticket del tipo configurado) y abrir las ejecuciones.
- **Esperado:**
  - El flujo se guarda y se ejecuta sobre el motor común de procesos; la ejecución muestra sus pasos con el resultado; queda auditoría de alta y activación. Un empleado no accede (solo admin y pm: «Acceso denegado»).
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SOP-051 · Acceso denegado a la configuración del Service Desk
- **Ruta:** Ajustes › Service Desk (`/settings`) · **Rol:** employee (luis.vega) · **Tipo:** seguridad
- **Precondición:** sesión como luis.vega.
- **Pasos:**
  1. Abrir Ajustes y buscar la sección del Service Desk.
- **Esperado:**
  - La sección no aparece. Un team_lead sí puede consultar la configuración, pero no administrarla (canales, SLA, plantillas y agente son de dirección).
- **Resultado:** ☐ OK ☐ KO — notas:

## CMDB: inventario (/cmdb)

### UAT-SOP-052 · Inventario de elementos de configuración
- **Ruta:** `/cmdb` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** demo con CI.
- **Pasos:**
  1. Abrir «CMDB»; título «CMDB», subtítulo «Base de datos de configuración e inventario de activos TI».
  2. Leer «CIs» y las tarjetas por estado.
  3. Buscar por «Nombre, código, host o IP», filtrar «Tipo» y «Estado» y pulsar «Limpiar».
- **Esperado:**
  - La lista se filtra y «Limpiar» la restablece. Con filtros sin coincidencia: «Ningún CI coincide con los filtros»; con inventario vacío: «Sin elementos de configuración».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SOP-053 · Crear un CI
- **Ruta:** `/cmdb` · **Rol:** pm · **Tipo:** funcional
- **Precondición:** ninguna.
- **Pasos:**
  1. Pulsar «Nuevo CI».
  2. Rellenar «Nombre CI», «Tipo» (clase base o clase propia), «Estado», «Entorno», «Criticidad» y «Descripción».
  3. Guardar.
- **Esperado:**
  - El CI aparece con su código correlativo (CI-…); queda en auditoría con alta del CI.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SOP-054 · Validación y edición de un CI
- **Ruta:** `/cmdb` · **Rol:** pm · **Tipo:** negativo
- **Precondición:** CI existente.
- **Pasos:**
  1. Abrir «Nuevo CI» y guardar sin nombre.
  2. Editar un CI con «Editar CI», cambiar «Criticidad» y guardar.
- **Esperado:**
  - Sin nombre el campo marca error y no se guarda; la edición se refleja. Fallo genérico: «No se pudo guardar el CI».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SOP-055 · Relaciones e historial de un CI
- **Ruta:** `/cmdb` · **Rol:** pm · **Tipo:** funcional
- **Precondición:** dos CI.
- **Pasos:**
  1. Pulsar «Relaciones» en un CI, elegir «Tipo de relación» y «CI destino…» y pulsar «Añadir relación».
  2. Quitar la relación con «Quitar relación».
  3. Pulsar «Ver historial de cambios».
- **Esperado:**
  - La relación aparece y desaparece; sin relaciones: «Sin relaciones definidas». El historial muestra cada cambio con persona y fecha (viene de la auditoría); sin cambios: «Sin cambios registrados».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SOP-056 · Borrar un CI
- **Ruta:** `/cmdb` · **Rol:** admin · **Tipo:** funcional
- **Precondición:** CI sin dependencias críticas.
- **Pasos:**
  1. Pulsar borrar en un CI y leer el aviso «¿Borrar «<nombre>»? …».
  2. Confirmar.
- **Esperado:**
  - El CI desaparece; si falla: «No se pudo borrar el CI». Queda auditoría.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SOP-057 · Topología, 3D e impacto
- **Ruta:** `/cmdb` · **Rol:** pm · **Tipo:** funcional
- **Precondición:** CI con relaciones.
- **Pasos:**
  1. Abrir «Topología», elegir «CI central» y «Radio de expansión», y pulsar «Limpiar».
  2. Pulsar un nodo y revisar el panel; pulsar «Ver como CI central» y «Editar CI»; cerrar con «Cerrar panel de detalle».
  3. Abrir «3D e impacto» y «Impacto».
- **Esperado:**
  - El grafo muestra los CI dentro del radio; el panel de detalle muestra los datos; la vista de impacto lista lo que se ve afectado si cae un CI, por su nombre.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SOP-058 · Zonas y conductos: crear zona y conducto
- **Ruta:** `/cmdb` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** pestaña «Zonas y conductos» (admin y pm).
- **Pasos:**
  1. Pulsar «Nueva zona», escribir «Código», «Nombre», «Descripción» y los niveles «Nivel de seguridad objetivo (SL-T, 0-4)» y «Nivel de seguridad alcanzado (SL-A, 0-4)» por requisito fundamental; guardar.
  2. Repetir para una segunda zona.
  3. Pulsar «Nuevo conducto» (deshabilitado con menos de dos zonas), elegir «Zona de origen» y «Zona de destino», «Protocolos», marcar «Cifrado» y guardar.
  4. En «Elemento en su zona» buscar el elemento por su nombre o su código, elegir «Zona» y pulsar «Asignar».
- **Esperado:**
  - «Guardado» en cada paso; la tabla de zonas muestra «Zona», «Elementos» y «Nivel de seguridad» (alcanza el objetivo o tiene brecha); la de conductos «Entre» las dos zonas. Un conducto con la misma zona de origen y destino es rechazado. Cada elemento está en una sola zona. Sin zonas: «Sin zonas»; sin conductos: «Sin conductos». Queda auditoría de alta de zona y conducto y de la asignación.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SOP-059 · Zonas y conductos: editar y dar de baja
- **Ruta:** `/cmdb` · **Rol:** pm · **Tipo:** funcional
- **Precondición:** zona con elementos y un conducto.
- **Pasos:**
  1. Pulsar «Editar» en la zona, subir el «SL-A» hasta el objetivo y guardar.
  2. Pulsar «Dar de baja» en la zona y confirmar.
- **Esperado:**
  - Al igualar el alcanzado al objetivo la zona pasa a «alcanza el objetivo». Al dar de baja la zona sus elementos quedan sin zona y sus conductos también se dan de baja. Queda auditoría.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SOP-060 · Zonas y conductos: acceso por rol
- **Ruta:** `/cmdb` · **Rol:** employee (luis.vega) y team_lead · **Tipo:** seguridad
- **Precondición:** sesiones de ambos.
- **Pasos:**
  1. Abrir `/cmdb` con luis.vega.
  2. Con un team_lead intentar abrir la CMDB.
- **Esperado:**
  - Ambos ven «Acceso denegado» (CMDB es de admin y pm); la pestaña «Zonas y conductos» solo la ven quienes tienen el permiso de zonas.
- **Resultado:** ☐ OK ☐ KO — notas:

## CMDB: software y vulnerabilidades

### UAT-SOP-061 · Catálogo de software
- **Ruta:** `/cmdb` · **Rol:** pm · **Tipo:** funcional
- **Precondición:** pestaña «Software».
- **Pasos:**
  1. Leer las tarjetas «Software», «Instancias», «Máquinas», «Hallazgos abiertos», «Fuera de plazo», «Explotadas (KEV)», «Sin soporte en producción», «Deriva e incumplimientos», «Conflictos de licencia» y «Sin responsable».
  2. Buscar «Nombre, fabricante, purl o CPE» y filtrar «Categoría», «Origen» y «Ciclo de vida».
  3. Pulsar «Exportar inventario».
- **Esperado:**
  - Las cifras y la lista cuadran; el filtro sin coincidencia da «Ningún software coincide con los filtros» y con catálogo vacío «El catálogo está vacío». La exportación descarga el inventario.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SOP-062 · Alta y ficha de un software con versiones
- **Ruta:** `/cmdb` · **Rol:** pm · **Tipo:** funcional
- **Precondición:** ninguna.
- **Pasos:**
  1. Pulsar «Nuevo software», rellenar nombre (mínimo 2 caracteres), fabricante, categoría, «Responsable» y «Descripción», y guardar.
  2. Abrir la ficha; en versiones pulsar «Nueva versión» y rellenar «Versión», «Rama» y «Es la última versión»; guardar.
  3. Importar ramas (aviso «N ramas importadas») si hay origen de fin de vida.
  4. Pulsar «Retirar» sobre el software.
- **Esperado:**
  - El software y su versión aparecen; con la versión vacía el guardado está deshabilitado; «Retirado» lo marca como retirado sin borrarlo. Queda auditoría.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SOP-063 · Composición del software (SBOM)
- **Ruta:** `/cmdb` · **Rol:** pm · **Tipo:** funcional
- **Precondición:** software con una versión.
- **Pasos:**
  1. En la composición elegir la versión, «Formato», marcar «Reemplazar la composición» y subir un fichero de composición.
  2. Pulsar «Añadir componente», rellenar «Nombre», «Versión», «Relación», «Ámbito», «Licencia (SPDX)», «Dependencia directa» y guardar.
  3. Quitar un componente con «Quitar componente».
- **Esperado:**
  - Aviso «Importado: N nuevos, N actualizados, N quitados» (o «No se han podido leer: <ficheros>» / «N componentes sin versión: sus hallazgos serán «posible afectado»»); el árbol de composición muestra los componentes y los conflictos de licencia. Sin componentes: «Sin componentes registrados».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SOP-064 · Instancias de software en una máquina
- **Ruta:** `/cmdb` · **Rol:** pm · **Tipo:** funcional
- **Precondición:** CI y software.
- **Pasos:**
  1. Pulsar «Nueva instancia» y elegir «Software», «Máquina», «Versión», «Nombre», «Entorno», «Estado», «Exposición», «Puertos», «Ruta de instalación», «Ruta de la configuración», «Formato de la configuración» y «Configuración en texto»; guardar.
  2. Abrir la instancia y mirar el historial de configuración y las relaciones («Añadir relación»).
  3. Pulsar «Retirar» sobre la instancia.
- **Esperado:**
  - La instancia sale en la ficha de la máquina; la configuración queda enmascarada y con historial; se puede vincular a otras instancias o CI; retirar pide confirmación. Queda auditoría.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SOP-065 · Dónde se usa y Por máquina
- **Ruta:** `/cmdb` · **Rol:** pm · **Tipo:** funcional
- **Precondición:** instancias cargadas.
- **Pasos:**
  1. Abrir «Dónde se usa», escribir «nginx» o «php < 8.2» y pulsar «Buscar» (acepta además «pkg:npm/lodash»); filtrar «Entorno».
  2. Abrir «Por máquina», elegir «Máquina» o filtrar y revisar software instalado, tickets abiertos, activos, licencias e historial.
- **Esperado:**
  - Con menos de 2 caracteres «Buscar» está deshabilitado y se lee «Escribe qué buscas»; con resultados salen «Instancias», «Software que lo lleva», «Máquinas» y «Como componente»; sin coincidencias: «Nada coincide con «<texto>»». Sin elegir máquina: «Elige una máquina o aplicación».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SOP-066 · Conciliar activos y detectar duplicados
- **Ruta:** `/cmdb` · **Rol:** pm · **Tipo:** funcional
- **Precondición:** activos de ALM con software.
- **Pasos:**
  1. Pulsar «Conciliar» (con activos) y leer el aviso con los programas nuevos, instalaciones y licencias vinculadas.
  2. Pulsar «Duplicados», elegir cuál «Conservar» y fusionar.
- **Esperado:**
  - Se crean los programas y se vinculan; la fusión da «Software fusionado»; sin duplicados: «No hay duplicados». Queda auditoría.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SOP-067 · Vulnerabilidades: hallazgos y sincronización
- **Ruta:** `/cmdb` · **Rol:** pm · **Tipo:** funcional
- **Precondición:** fuentes de avisos configuradas (o cargadas desde fichero).
- **Pasos:**
  1. Abrir «Vulnerabilidades» y pulsar la acción de sincronizar.
  2. Mirar los hallazgos ordenados por prioridad, con su gravedad, CVSS, EPSS y marca de explotada (KEV).
  3. Abrir un hallazgo (ventana con el identificador del aviso) y recorrer sus pestañas.
- **Esperado:**
  - Aviso «Sincronizado: N hallazgos nuevos, N resueltos» (con las fuentes que fallaron si hay); la lista ordena por prioridad. Sin hallazgos: «Sin hallazgos».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SOP-068 · Gestionar un hallazgo: estado, ticket de remediación y excepción
- **Ruta:** `/cmdb` · **Rol:** pm (ana.torres) y admin · **Tipo:** funcional
- **Precondición:** hallazgo abierto.
- **Pasos:**
  1. En el hallazgo cambiar el estado (incluido «falso positivo»), escribir «Notas» y guardar («Guardado»).
  2. En «Remediar con» elegir ticket o cambio, «Proyecto», «Plan de implantación» y «Plan de vuelta atrás» y pulsar «Crear <tipo>».
  3. Como pm pedir una excepción: «Motivo» (mínimo 10 caracteres), «Controles compensatorios» y «Caduca»; pulsar la acción de pedir.
  4. Como admin aprobar la excepción.
- **Esperado:**
  - «<tipo> creado» con su número; «Excepción pedida» queda pendiente hasta que la apruebe otra persona con permiso (solo admin aprueba); con motivo corto o sin fecha el botón está deshabilitado. La excepción caduca en su fecha y el hallazgo vuelve a abierto. Queda auditoría con quién pidió y quién aprobó.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SOP-069 · Riesgo y línea base de configuración
- **Ruta:** `/cmdb` · **Rol:** admin · **Tipo:** seguridad
- **Precondición:** pestaña «Riesgo» y software con línea base.
- **Pasos:**
  1. Abrir «Riesgo» y revisar la deriva de configuración y los incumplimientos.
  2. Aprobar una línea base.
  3. Con un pm intentar aprobar otra.
- **Esperado:**
  - «Línea base aprobada» solo para admin; el pm no puede aprobarla (error de permisos). Queda auditoría.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SOP-070 · Fuentes de avisos y credenciales
- **Ruta:** `/cmdb` · **Rol:** admin · **Tipo:** seguridad
- **Precondición:** pestaña de configuración del software.
- **Pasos:**
  1. En cada fuente (NVD, OSV, GitHub, EPSS, KEV, fin de vida) revisar «Dirección», escribir «Clave de NVD» o «Token de GitHub» y pulsar la prueba de conexión.
  2. Activar «Sincronizar automáticamente cada noche», fijar licencias «Permitidas» y «Prohibidas» y «Abrir ticket desde» una gravedad.
  3. Pulsar «Guardar»; probar «Descartar cambios» y «Quitar» la clave.
- **Esperado:**
  - «Configuración guardada»; la clave se muestra como «Clave puesta» y nunca en claro; «Conexión con <fuente> correcta» o error; un pm no ve esta configuración (solo admin). Queda auditoría sin el valor del secreto.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SOP-071 · Escaneos y descubrimiento
- **Ruta:** `/cmdb` · **Rol:** admin · **Tipo:** funcional
- **Precondición:** pestaña «Descubrimiento» (solo admin).
- **Pasos:**
  1. Pulsar «Nueva conexión», rellenar «Nombre», elegir «Tipo», «Cada cuántos minutos» (mínimo 15) y «Activa»; guardar.
  2. Probar la conexión y pulsar «Escanear ahora».
  3. Abrir «Ejecuciones».
- **Esperado:**
  - Con menos de 2 caracteres de nombre no se guarda; «Conexión correcta» o «No se ha podido conectar»; «Ejecuciones» lista cada sincronización con su estado (o «Todavía no se ha sincronizado»). Sin conexiones: «No hay conexiones de escaneo». Queda auditoría.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SOP-072 · Agentes y clases de la CMDB
- **Ruta:** `/cmdb` · **Rol:** admin · **Tipo:** funcional
- **Precondición:** pestañas «Agentes», «Clases» y «Clases propias» (solo admin).
- **Pasos:**
  1. En «Agentes» escribir «Nombre del agente», elegir «Plataforma» y pulsar «Registrar»; copiar el token y pulsar «Ocultar token».
  2. Pulsar «Revocar agente» y confirmar.
  3. En «Clases» elegir «Tipo», añadir campos con «+ Añadir campo» (clave, etiqueta, tipo), ordenarlos con «Subir» y «Bajar», quitar uno y pulsar «Guardar cambios».
- **Esperado:**
  - «Agente registrado» y el token solo se enseña una vez; «Agente revocado»; «Campos de la clase guardados». Sin agentes: «No hay agentes registrados. Registra el primero arriba.». Un pm no ve estas pestañas. Queda auditoría.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SOP-091 · Ticket automático: uno por versión que hay que actualizar
- **Ruta:** `/settings/cmdb-software`, `/cmdb` · **Rol:** admin · **Tipo:** funcional
- **Precondición:** Un producto con varias vulnerabilidades altas en una misma versión instalada y otra versión también afectada; ticket automático activado a partir de «Alta».
- **Pasos:**
  1. Esperar al trabajo diario de software y vulnerabilidades (04:20).
  2. Abrir «Service Desk» y buscar por el nombre del producto.
  3. Abrir el ticket y, en «Vulnerabilidades», los hallazgos de esa versión.
  4. Importar otra vulnerabilidad alta de la misma versión y repetir el trabajo.
- **Esperado:**
  - Hay un ticket por cada versión afectada, no uno por vulnerabilidad; el título dice producto, versión y cuántas son.
  - El texto lista las vulnerabilidades y dónde está instalado; todos los hallazgos enlazan con ese ticket y están «En curso».
  - La vulnerabilidad nueva se añade al mismo ticket con un comentario interno; no se abre otro.
- **Resultado:** ☐ OK ☐ KO — notas:

## Licencias y activos (/alm)

### UAT-SOP-073 · Resumen de licencias y activos
- **Ruta:** `/alm` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** demo con licencias, activos y contratos.
- **Pasos:**
  1. Abrir «Licenses & Assets» (título «Licencias y activos», subtítulo «Proveedores, contratos, licencias, hardware y cumplimiento normativo»).
  2. Revisar el «Resumen» y pulsar «Ver renovaciones».
  3. Recorrer los grupos «Inventario», «Quién tiene qué», «Costes y contratos» y «Uso real» y sus pestañas.
- **Esperado:**
  - El resumen muestra cifras y renovaciones próximas («Sin renovaciones urgentes» si ninguna). Los grupos contienen: Resumen, Licencias, Activos, Proveedores, Contratos; Asignaciones, Préstamos, Actas, Historial; Costes, Renovaciones, Conciliación, Centros de coste, Cumplimiento; y Uso real.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SOP-074 · Proveedores: alta, edición y baja
- **Ruta:** `/alm` · **Rol:** pm · **Tipo:** funcional
- **Precondición:** pestaña «Proveedores».
- **Pasos:**
  1. Pulsar «Nuevo proveedor», rellenar el formulario y guardar.
  2. Buscar con «Buscar proveedor...».
  3. Pulsar «Editar proveedor <nombre>» y cambiar un dato.
  4. Pulsar «Eliminar <nombre>» y confirmar.
- **Esperado:**
  - El proveedor se crea, se encuentra al buscar y se modifica; la baja pide confirmación. Sin proveedores: «Sin proveedores». Queda auditoría.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SOP-075 · Contratos de proveedor
- **Ruta:** `/alm` · **Rol:** pm · **Tipo:** funcional
- **Precondición:** pestaña «Contratos» y un proveedor.
- **Pasos:**
  1. Pulsar «Nuevo contrato», rellenar proveedor, importe total y anual, horas de respuesta y resolución, y fechas; guardar.
  2. Pulsar «Editar contrato <nombre>» y luego «Eliminar contrato <nombre>» confirmando.
  3. Probar horas negativas o cero.
- **Esperado:**
  - El contrato aparece y se actualiza; horas no positivas o importes negativos muestran su error («Horas…», «No puede ser negativo»). Sin contratos: «Sin contratos». Queda auditoría.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SOP-076 · Licencias: registrar, asignar y liberar
- **Ruta:** `/alm` · **Rol:** pm · **Tipo:** funcional
- **Precondición:** pestaña «Licencias» y personas.
- **Pasos:**
  1. Pulsar «Registrar licencia» y rellenar producto, métrica, puestos totales, precio de compra y coste anual; guardar.
  2. Pulsar «Asignar licencia <nombre>» y elegir a la persona.
  3. Abrir «Ficha de <nombre>» (historial) y, en Asignaciones, pulsar «Liberar».
  4. Probar puestos con decimales o negativos.
- **Esperado:**
  - Los puestos usados suben y bajan con la asignación («Seats usados» o «Pico de uso simultáneo» según la métrica); los valores inválidos muestran «Debe ser un entero» o «No puede ser negativo»; no se asignan más puestos de los comprados. Sin licencias: «Sin licencias». Queda auditoría con titular y fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SOP-077 · Activos: alta, ficha y búsqueda
- **Ruta:** `/alm` · **Rol:** pm · **Tipo:** funcional
- **Precondición:** pestaña «Activos».
- **Pasos:**
  1. Pulsar «Añadir activo» y rellenar nombre, serie, etiqueta, precio de compra, años de amortización, RAM, disco y coste de leasing; guardar.
  2. Buscar con «Buscar activo, serie, tag...».
  3. Abrir «Ficha del activo» y revisar su historial.
- **Esperado:**
  - El activo se crea con su etiqueta; los importes negativos se rechazan; la ficha muestra asignaciones y garantía. Sin activos: «Sin activos». Queda auditoría.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SOP-078 · Asignaciones, préstamos, actas e historial por titular
- **Ruta:** `/alm` · **Rol:** pm · **Tipo:** funcional
- **Precondición:** activos asignados y un préstamo.
- **Pasos:**
  1. En «Asignaciones» filtrar por «Estado» y «Recurso» y pulsar «Devolver», «Liberar» o «Cancelar solicitud» según el caso.
  2. En «Préstamos» revisar la lista.
  3. En «Actas» filtrar por «Estado».
  4. En «Historial» elegir un titular.
- **Esperado:**
  - Cada acción cambia el estado y deja acta; sin datos: «No hay asignaciones con esos filtros», «No hay préstamos», «No hay actas»; sin titular: «Elige un titular — Verás todo lo que ha tenido…». Queda auditoría.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SOP-079 · Costes, renovaciones y conciliación de facturas
- **Ruta:** `/alm` · **Rol:** pm · **Tipo:** funcional
- **Precondición:** contratos con renovación próxima y facturas de proveedor.
- **Pasos:**
  1. En «Costes» agrupar con «Agrupar por» y revisar la refacturación («Nada refacturable en el periodo» si no hay).
  2. En «Renovaciones» tomar una decisión (mantener, reducir o cancelar; la cancelación exige «Motivo» obligatorio) y guardar («Decisión guardada»).
  3. En «Conciliación» pulsar «Nueva factura», rellenar número, importe y fecha, guardar («Factura guardada y conciliada») y pulsar «Conciliar».
  4. En una factura con discrepancia pulsar «Aceptar discrepancia» con nota; probar con el creador de la factura.
- **Esperado:**
  - Las cifras cuadran; una cancelación sin motivo no se guarda; «Enlazar» vincula un gasto y «Quitar el gasto» lo suelta; quien creó la factura no puede aceptar su propia discrepancia (segregación de funciones). Sin facturas: «Sin facturas». Queda auditoría.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SOP-080 · Acceso a licencias y activos
- **Ruta:** `/alm` · **Rol:** employee (elena.pardo) · **Tipo:** seguridad
- **Precondición:** sesión como elena.pardo.
- **Pasos:**
  1. Escribir `/alm`.
- **Esperado:**
  - «Acceso denegado» (Licencias y activos es de admin y pm).
- **Resultado:** ☐ OK ☐ KO — notas:

## Altas y bajas de equipos y licencias (/alm/altas-y-bajas)

### UAT-SOP-081 · Programar una baja
- **Ruta:** `/alm/altas-y-bajas` · **Rol:** hr (rrhh@example.com) · **Tipo:** funcional
- **Precondición:** persona activa con licencias y equipos asignados.
- **Pasos:**
  1. Abrir «Onboarding & offboarding» (título «Altas y bajas de equipos y licencias»).
  2. En «Bajas» leer «Bajas pendientes de devolución», «Bajas programadas» y «Equipos por volver» y filtrar por «Estado».
  3. Pulsar «Programar baja», elegir «Persona», «Fecha de baja» y «Notas»; pulsar «Programar baja».
- **Esperado:**
  - La baja aparece en la tabla (Persona, Motivo, Estado, Fecha de baja, Licencias, Devueltos); con persona o fecha vacías el botón está deshabilitado. El día indicado se desactiva a la persona, se liberan sus licencias y se piden los equipos de vuelta. Queda auditoría.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SOP-082 · Ficha de la baja y anular
- **Ruta:** `/alm/altas-y-bajas` · **Rol:** hr · **Tipo:** funcional
- **Precondición:** baja programada.
- **Pasos:**
  1. Pulsar el nombre de la persona para abrir la baja.
  2. Pulsar «Anular» y confirmar.
- **Esperado:**
  - Aviso «Baja anulada»; solo las bajas programadas se pueden anular. Sin bajas: «Sin bajas».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SOP-083 · Devoluciones de equipos
- **Ruta:** `/alm/altas-y-bajas` · **Rol:** hr · **Tipo:** funcional
- **Precondición:** devoluciones pendientes.
- **Pasos:**
  1. Abrir «Devoluciones» y filtrar por «Estado».
  2. Pulsar «Registrar recepción» en un equipo.
  3. Pulsar «Dar por perdido» en otro y escribir el motivo.
- **Esperado:**
  - «Recepción registrada» y el equipo vuelve al stock; «Equipo dado por perdido» exige motivo (con el motivo vacío el botón está deshabilitado) y se marca vencida la que pasó de fecha. Sin ellas: «Sin devoluciones». Queda auditoría.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SOP-084 · Kits propuestos y kits de alta
- **Ruta:** `/alm/altas-y-bajas` · **Rol:** hr · **Tipo:** funcional
- **Precondición:** persona recién dada de alta a quien aplica un kit.
- **Pasos:**
  1. En «Kits propuestos» marcar los elementos y pulsar «Confirmar» o «Descartar».
  2. En «Kits de alta» pulsar «Nuevo kit», escribir el nombre, añadir elementos con «Añadir licencia» y «Añadir equipo» y pulsar «Guardar».
  3. Editar el kit y retirarlo confirmando «¿Retirar el kit «<nombre>»?».
- **Esperado:**
  - «Kit confirmado», «Kit descartado», «Kit guardado» y «Kit retirado»; el kit sin nombre o sin elementos no se guarda. Sin kits: «Sin kits por confirmar» y «Sin kits de alta». Queda auditoría.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SOP-085 · Peticiones y catálogo del alta
- **Ruta:** `/alm/altas-y-bajas` · **Rol:** hr · **Tipo:** funcional
- **Precondición:** petición fallida o pendiente.
- **Pasos:**
  1. En «Peticiones» pulsar «Reintentar el alta» en una fallida.
  2. En «Catálogo» crear un ítem (tipo licencia o equipo) y pulsar la acción para crear los ítems en el catálogo.
- **Esperado:**
  - Aviso «Ítem guardado» e «Ítems creados en el catálogo»; las peticiones se ven con su estado. Sin peticiones: «Sin peticiones».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SOP-086 · Acciones de personas solo para quien puede
- **Ruta:** `/alm/altas-y-bajas` · **Rol:** team_lead y employee · **Tipo:** seguridad
- **Precondición:** sesiones de un team_lead y de elena.pardo.
- **Pasos:**
  1. Con el team_lead abrir `/alm/altas-y-bajas`.
  2. Con elena.pardo escribir la misma dirección.
- **Esperado:**
  - El team_lead ve la pantalla pero no las pestañas «Bajas» ni «Kits de alta» (solo admin, pm y rrhh); elena.pardo recibe «Acceso denegado».
- **Resultado:** ☐ OK ☐ KO — notas:

## Panel del agente (/agent-dashboard)

### UAT-SOP-087 · Métricas de un agente
- **Ruta:** `/agent-dashboard` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** agentes con tickets resueltos.
- **Pasos:**
  1. Abrir «Agent Dashboard» (título «Panel del agente»).
  2. Sin elegir, leer «Selecciona un agente».
  3. Elegir un «Agente» y leer «Tickets abiertos», «Resueltos (período)», «Tiempo medio (h)», «Cumplimiento SLA» y «CSAT promedio».
  4. Mirar los gráficos «Tickets resueltos», «Cumplimiento SLA» y «Evolución del CSAT».
- **Esperado:**
  - Las cifras coinciden con las de «Estado del soporte» para ese agente; sin valoraciones: «Sin datos» y «Sin valoraciones CSAT en el período.»; sin histórico: «Sin datos históricos».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SOP-088 · Acceso al panel del agente
- **Ruta:** `/agent-dashboard` · **Rol:** employee (sara.lope) · **Tipo:** seguridad
- **Precondición:** sesión como sara.lope.
- **Pasos:**
  1. Escribir `/agent-dashboard`.
- **Esperado:**
  - «Acceso denegado» (el panel de un agente es de admin y pm).
- **Resultado:** ☐ OK ☐ KO — notas:

## Idioma y rendimiento del grupo

### UAT-SOP-089 · Idioma del Service Desk
- **Ruta:** `/service-desk` · **Rol:** pm · **Tipo:** i18n
- **Precondición:** idioma cambiable.
- **Pasos:**
  1. Cambiar el idioma a inglés y a chino y abrir «Service Desk», «CMDB» y «Licencias y activos».
- **Esperado:**
  - Pestañas, botones, estados y avisos cambian de idioma sin claves ni textos en blanco; los avisos al cliente respetan el idioma del solicitante (español e inglés).
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SOP-090 · Rendimiento del Service Desk con la demo
- **Ruta:** `/service-desk`, `/cmdb`, `/support-dashboard` · **Rol:** admin · **Tipo:** rendimiento
- **Precondición:** demo con diez años de tickets.
- **Pasos:**
  1. Abrir la lista «Todos», «Mi panel», «Estado del soporte» y la CMDB con la herramienta de red del navegador abierta.
- **Esperado:**
  - Cada pantalla carga con menos de 30 consultas y la API principal en menos de 300 ms; las listas paginan sin cargar todos los tickets.
- **Resultado:** ☐ OK ☐ KO — notas:

## Todo se abre, se edita y se enlaza

### UAT-SOP-092 · Del ticket a todo lo que lo rodea, y volver por enlace
- **Ruta:** `/service-desk` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Un ticket con solicitante, agente, proyecto, cliente, CI y más de una docena de cambios en su historial.
- **Pasos:**
  1. Abrir el ticket y pulsar el solicitante, el agente, el proyecto, el cliente y el CI.
  2. Pulsar el botón de ver todo el historial y después «Ver menos».
  3. Abrir un artículo sugerido y un posible duplicado.
  4. Copiar la dirección con el ticket abierto y unos filtros puestos, y abrirla en otra pestaña.
  5. En «Estado del soporte» pulsar una tarjeta, una barra y un agente.
- **Esperado:**
  - Cada dato abre su ficha con código y nombre; si la persona no puede verlo, queda en texto.
  - El historial se ve entero.
  - La dirección abre el mismo ticket, pestaña y filtros.
  - Las cifras llevan a la lista ya filtrada (por ejemplo «Fuera de plazo»); el agente, a su panel.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SOP-093 · Corregir el tiempo registrado en un ticket
- **Ruta:** `/service-desk` · **Rol:** employee (sara.lope) y admin · **Tipo:** seguridad
- **Precondición:** Un ticket con un apunte de Sara que no ha pasado a partes, otro que sí y uno de otra persona.
- **Pasos:**
  1. Con Sara, pulsar «Corregir tiempo» en el suyo, cambiar los minutos y guardar.
  2. Buscar la misma acción en el que dice «En partes de horas» y en el de otra persona.
  3. Pulsar «Quitar tiempo» en el suyo y confirmar.
  4. Con admin, corregir el de otra persona.
- **Esperado:**
  - El total del ticket cambia con cada corrección.
  - El que ya está en partes no se toca desde aquí; el de otra persona, solo quien administra.
  - Queda auditoría con el antes y el después.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SOP-094 · Vincular tickets y convertir la solución en artículo
- **Ruta:** `/service-desk` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Un ticket resuelto y otro relacionado.
- **Pasos:**
  1. Pulsar «Vincular», elegir «Tipo de vínculo», buscar el otro por su número y vincularlo.
  2. Abrir el otro ticket y mirar el vínculo.
  3. Quitar el vínculo y confirmar.
  4. En la resolución pulsar «Convertir en artículo», revisar el título y pulsar «Crear borrador».
- **Esperado:**
  - El vínculo se ve en los dos tickets, cada uno con su sentido.
  - El artículo nace en borrador con el problema y la solución, y el ticket enlaza con él («Ver artículo»).
  - Queda auditoría.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SOP-095 · Incidente mayor: ficha, corrección y cierre
- **Ruta:** `/service-desk` · **Rol:** admin y pm (carlos.ruiz) · **Tipo:** funcional
- **Precondición:** Un incidente mayor activo con un ticket vinculado.
- **Pasos:**
  1. Con Carlos, abrir el incidente desde la lista.
  2. Con admin, editar el impacto y el «Responsable de comunicación».
  3. Pulsar «Resolver», sin texto y después explicando la solución.
  4. Pulsar «Cerrar incidente» y, en otro resuelto, «Reabrir».
- **Esperado:**
  - Carlos lo lee entero, con sus tickets, y ve «Solo quien administra el servicio puede cambiar el incidente».
  - Sin explicar la solución no se puede resolver.
  - La fecha de resolución se pone al resolver y se quita al reabrir. Queda auditoría con el antes y el después.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SOP-096 · Problemas, cambios y base de conocimiento
- **Ruta:** `/service-desk` · **Rol:** admin · **Tipo:** funcional
- **Precondición:** Un problema con dos incidentes, un error conocido, un cambio en borrador y un artículo con dos versiones.
- **Pasos:**
  1. En el problema abrir un incidente y pulsar «Desvincular» en el otro.
  2. Crear un problema con el estado de error conocido, sin solución temporal y después con ella. Después, editarlo y vaciar la solución temporal.
  3. En el cambio pulsar «Cancelar cambio» y confirmar.
  4. Abrir el artículo, pulsar «Versiones», leer la anterior y pulsar «Recuperar».
  5. En «Calidad» corregir una respuesta con «Editar respuesta».
- **Esperado:**
  - El ticket desvinculado sigue existiendo.
  - Sin solución temporal se avisa: «Un error conocido necesita una solución temporal». Con ella, aparece en «Errores conocidos». Al vaciarla después sale el mismo aviso y no se guarda.
  - El cambio queda cancelado, no borrado.
  - Recuperar crea una versión más: el texto que había queda en el historial.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SOP-097 · CMDB: ficha del elemento, selector y zonas
- **Ruta:** `/cmdb` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Un CI con atributos, relaciones, zona y tickets.
- **Pasos:**
  1. Pulsar un elemento del inventario y recorrer su ficha.
  2. Abrir desde ella una relación, un ticket y la zona.
  3. En la vista 3D elegir otro elemento escribiendo su nombre.
  4. En «Zonas y conductos» pulsar el número de elementos de una zona.
  5. En «Riesgo» pulsar una fila agrupada y cambiar una vista guardada con «Cambiar la vista».
  6. Abrir el detalle de una vulnerabilidad y pulsar una máquina, un servicio y un cliente.
- **Esperado:**
  - La ficha enseña datos, atributos, zona, relaciones y solo los tickets que Ana puede ver.
  - El buscador encuentra por código, nombre, host o IP desde dos letras.
  - La fila agrupada filtra sus hallazgos. La vista se guarda con los filtros del momento.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SOP-098 · Fusionar dos elementos duplicados de la CMDB
- **Ruta:** `/cmdb` · **Rol:** admin y pm (ana.torres) · **Tipo:** seguridad
- **Precondición:** Dos CI que el informe de duplicados da como el mismo, uno con tickets y relaciones.
- **Pasos:**
  1. Con Ana, abrir el informe de duplicados y los dos elementos.
  2. Con admin, pulsar «Fusionar» y leer el aviso antes de confirmar.
  3. Abrir el que se conserva y el retirado.
- **Esperado:**
  - Ana abre los elementos, pero no ve «Fusionar».
  - Los tickets, las relaciones y los activos pasan al que se conserva, sin relaciones repetidas ni consigo mismo.
  - El duplicado queda retirado, no borrado, y ya no se puede volver a fusionar. No hay acción para deshacerlo. El historial de los dos dice con quién se fusionó.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SOP-099 · Licencias y activos: fichas que se enlazan entre sí
- **Ruta:** `/alm` y `/alm/altas-y-bajas` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Un proveedor con un contrato, dos licencias y un equipo asignado.
- **Pasos:**
  1. Abrir el proveedor y, desde él, el contrato; desde el contrato, una licencia.
  2. Pulsar el titular, el cliente y el proyecto.
  3. Pulsar el correo, el teléfono y la web del proveedor.
  4. Pulsar «Editar» en la ficha del contrato y guardar un cambio.
  5. En «Costes» y «Renovaciones» pulsar un recurso.
  6. En las altas y bajas abrir el equipo, la persona y el ticket; en «Catálogo», editar un elemento.
- **Esperado:**
  - Cada ficha enseña lo suyo: el contrato sus licencias y su documento; el proveedor sus contratos y licencias.
  - La dirección de la ficha se puede copiar y abre lo mismo.
  - Los cambios se guardan con auditoría.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SOP-100 · Aprovisionamiento de un servicio del catálogo (PENDIENTE 90)
- **Ruta:** `/service-desk/config` (Catálogo → servicio → Aprovisionamiento) · **Rol:** admin de service desk · **Tipo:** funcional
- **Precondición:** Un servicio del catálogo y un grupo de soporte de la empresa.
- **Pasos:**
  1. Abrir el aprovisionamiento del servicio y añadir un paso «Comentario», uno «Cambio de estado» y uno «Asignar grupo» eligiendo el grupo de la lista.
  2. Cambiar el orden y guardar.
  3. Pedir el servicio desde el catálogo y mirar el ticket creado.
- **Esperado:**
  - Los pasos salen con su nombre en el idioma de la pantalla; los de sistemas externos (Terraform, Ansible, directorio) se enseñan y se conservan sin editarlos.
  - El ticket recibe el comentario, el estado y el grupo elegido.
  - El cambio de la configuración queda en la auditoría.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SOP-101 · Editar los campos dinámicos del alta de ticket (PENDIENTE 90)
- **Ruta:** `/service-desk` → «Nuevo ticket» → asistente de campos dinámicos · **Rol:** admin de service desk · **Tipo:** funcional
- **Precondición:** Formularios dinámicos con al menos un campo de desplegable.
- **Pasos:**
  1. Abrir el asistente de campos dinámicos desde el alta de ticket.
  2. Cambiar la etiqueta de un campo, marcarlo como obligatorio y añadir una opción al desplegable; guardar.
  3. Quitar otro campo y guardar; después restaurar la versión anterior.
  4. Crear un ticket nuevo.
- **Esperado:**
  - El alta de ticket pide el campo con la etiqueta nueva y como obligatorio, con la opción añadida.
  - El identificador y el tipo del campo no se pueden cambiar.
  - Cada guardado deja una versión que se puede restaurar y una entrada en la auditoría.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SOP-102 · Aprovisionar a mano un ticket desde su ficha (PENDIENTE 90)
- **Ruta:** `/service-desk` → ficha del ticket → «Aprovisionar» · **Rol:** admin de service desk (`sd.administrar`) · **Tipo:** funcional
- **Precondición:** Un servicio del catálogo con el aprovisionamiento activado y al menos un paso (UAT-SOP-100), y un ticket abierto pedido desde ese servicio.
- **Pasos:**
  1. Abrir la ficha del ticket y pulsar «Aprovisionar».
  2. Leer la confirmación y aceptarla.
  3. Abrir con un agente sin `sd.administrar` la misma ficha, y con el admin la ficha de un ticket que no venga del catálogo.
- **Esperado:**
  - La confirmación nombra el servicio, el número del ticket y los pasos en el idioma de la pantalla, sin identificadores.
  - Al acabar sale un aviso con cuántos pasos salieron bien y cuántos con error, y la ficha se refresca (comentario, estado, grupo, historial).
  - La ejecución queda en la auditoría con los tipos de paso y su resultado, sin la configuración de los pasos.
  - El agente sin la capacidad y el ticket sin servicio (o con el aprovisionamiento apagado) no ven el botón; lanzarlo por la API sobre un ticket de otro servicio da error 422 con mensaje traducido.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SOP-103 · Detalle de un playbook del agente autónomo
- **Ruta:** `/service-desk` (Agente autónomo → Playbooks) · **Rol:** agente de service desk y admin · **Tipo:** funcional
- **Precondición:** Playbooks de serie y al menos uno propio.
- **Pasos:**
  1. Como agente sin permiso de administrar, pulsar el nombre de un playbook de serie y luego el de uno propio.
  2. Como admin, abrir uno propio y pulsar «Editar».
- **Esperado:**
  - El detalle enseña las palabras y categorías que lo activan, la prioridad máxima, si puede resolver y sus pasos con su nombre.
  - Los de serie y, sin permiso, los propios se ven sin botón de editar.
  - El admin pasa del detalle al formulario de edición del propio.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-SOP-104 · Importar activos de la CMDB desde Excel
- **Ruta:** `/cmdb` (botón «Importar») · **Rol:** pm · **Tipo:** funcional
- **Precondición:** existe el elemento «Servidor del ERP» en la CMDB; el proyecto «ALPHA» y la persona ana.torres existen. PENDIENTE 98.
- **Pasos:**
  1. Descargar la plantilla y rellenar: «Servidor del ERP» (tipo Servidor); «BD de facturación» (tipo Base de datos, criticidad Alta, proyecto ALPHA, responsable ana.torres); «Router planta 2» (tipo «Tostadora»).
  2. Subirlo y revisar; corregir el tipo a «Red» y volver a subirlo; importar.
- **Esperado:**
  - Primera revisión: «Servidor del ERP» «Ya existe»; «BD de facturación» «Nueva»; «Router planta 2» con error en la columna Tipo y la lista de tipos válidos por su nombre.
  - Tras corregir: «Activos: 2». Cada uno recibe su código CI de la numeración, con su proyecto y responsable, y su historial dice que se creó.
  - Con employee no se ve el botón y la API responde 403.
- **Resultado:** ☐ OK ☐ KO — notas:
