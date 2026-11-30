# Registro de cambios

Cambios que afectan a quien implanta, configura o usa contecflow, de lo más reciente a lo más antiguo. La versión que informa la API (`VERSION`, `/health`) es la `23.9.3`; desde el 24-11-2026 las versiones a producción se publican como etiquetas firmadas `vX.Y.Z` con revisión independiente y SBOM ([docs/seguridad/ciclo_de_desarrollo_seguro.md](docs/seguridad/ciclo_de_desarrollo_seguro.md)); hasta la primera, los cambios se agrupan por la migración de base de datos que los acompaña (la cabeza indica en qué punto está una instalación: `alembic current`).

Para actualizar una instalación: [README §11](README.md#11-actualizar-a-una-versión-nueva) y [docs/DESPLIEGUE.md](docs/DESPLIEGUE.md).

## Preguntar a los datos: sin ids ni nombres técnicos, y «tipo de personal» (30-11-2026; migración `235_analitica_tipo_de_personal`)

Detalle: [docs/MOTOR_ANALITICO.md](docs/MOTOR_ANALITICO.md) §18. Fallos de origen: una respuesta citaba «el proyecto
9a9ae322-…» y una aclaración enseñaba «la vista `ana_v_personas`… columna `rol`» con opciones «X, Y, Z».

- **Nunca un id al usuario**: las dimensiones que son ids (`proyecto_id`, `usuario_id`…) se agrupan por el id pero se
  devuelven por su código y nombre (columnas `legibles` de la capa semántica, solo las que la persona puede ver). Un
  vigilante nuevo (`app/services/analitica/salida/legible.py`) sustituye o esconde cualquier id que quede en la tabla
  (seudónimo si no puede ver el nombre), corrige el texto (UUID, vistas, tablas y columnas técnicas → etiqueta de
  negocio) y limpia las aclaraciones (opciones reales del catálogo, nunca marcadores). Cabeceras de tabla y ejes con
  etiqueta de negocio y unidad (h).
- **Tipo de personal** (interno / externo, es/en/zh) en las vistas de personas e imputaciones, con el dato real: rol
  base Externo o ficha de persona de un proveedor. Glosario «personal interno / externo». La pregunta «horas de
  internos y externos por proyecto» ya no pide aclaración.
- **Métricas** (`metricas.yaml` v4): `horas_imputadas` y `horas_facturables` añaden `usuario_id` y `tipo_personal`.
  **Vuelven a borrador: hay que certificarlas otra vez** (Analítica → Catálogo).
- **Respuesta**: dice el periodo, la unidad (h) y los totales (calculados por el sistema) y nombra las filas como en la
  tabla.
- **Migración 235** (autónoma, PostgreSQL y SQLite): rehace `ana_v_personas` y `ana_v_imputaciones` y vuelve a dar
  SELECT al rol de solo lectura. El almacén DuckDB rehace esas tablas solo.
- **GRC**: la lectura de etiquetas pasa por la política (empresa, alcance, sensibilidad); sin capacidades ni códigos de
  error nuevos; BPM sin cambios.
- **Tests** (escritos, sin ejecutar): `tests/test_motor_analitico_legible.py`.

## Diseño estándar: filas, piezas con borde y ritmo de página (30-11-2026; sin migración)

Punto 11 de `docs/auditoria/2026-11-22/ESTADO_Y_COLA.md` §8. Reglas: [docs/GUIA_DE_DISENO.md](docs/GUIA_DE_DISENO.md)
§8 («Separación entre bloques»), §8.1.1 y §8.5.

- **Acciones de fila**: pieza nueva del kit `AccionesDeFila` (`.ui-acciones` + botones con texto en `sm`, el alto de
  `IconButton` caja); los 23 `<div className="ui-acciones">` pasan a ella. Medido con una regla de ESLint nueva,
  `contec/boton-de-fila-en-sm` (por la sintaxis: `<li>`, `.map`, componentes de fila, sin contar formularios, campos,
  pies de diálogo, vacíos ni enlaces): 14 botones de fila en `md` → 1 (zona de Auditorías F4). El «≈230» del 24-11
  eran sobre todo botones de formularios con clases `*-fila` (`md` correcto).
- **Piezas pequeñas con borde** (`tarjetaAMano` 6 → 0): Buscar usa `Segmentado`; pasos de flujos (GRC) y de procesos
  (BPM) son `Chip`; el plan de una celda de Capacidad es `.ui-chip`; el día del calendario del planificador es
  `.ds-card--inset` (como Calendario); en la barra superior, sin caja alrededor del perfil y «Salir» como
  `IconButton variante="caja"`.
- **Ritmo de página**: `PageShell`, `<Page>` y la página incrustada (Configuración, pestañas) son la misma pila
  (hueco de 20 px, márgenes de los bloques anulados, también dentro de un envoltorio o panel de pestaña sin clase).
  Antes `<Page>` sumaba el margen de sus bloques al hueco y la incrustada dejaba los bloques pegados. Quitados 5
  márgenes que ganaban al hueco (`!important` en pestañas de Licencias y activos y de Hojas de horas; Tareas). Lista de
  menciones con la pila del kit. Vigilante nuevo `scripts/kit/comprobarRitmo.mjs` (sección `ritmo`,
  `margenSobreElHueco` 0).
- **Cupos** (`frontend/kit-pendientes.json`, solo bajan): `tarjetaAMano` 6 → 0, `contec/boton-de-fila-en-sm` 1,
  `margenSobreElHueco` 0; el resto, en su mínimo medido.
- **Tests** (escritos, sin ejecutar): `frontend/src/__tests__/reglasDelKit.test.ts` (regla nueva) y
  `frontend/src/__tests__/ritmoDePagina.test.ts`.

## Todo en GRC y BPM: inventario y vigilantes (30-11-2026; sin migración)

Inventario medido y detalle: [docs/auditoria/2026-11-22/INVENTARIO_GRC_BPM.md](docs/auditoria/2026-11-22/INVENTARIO_GRC_BPM.md).

- **BPM**: 44 módulos de la API y 21 grupos de capacidades no tenían proceso. Se siembran 16 procesos que solo tenían
  diagrama en el catálogo (riesgos, OKR, contratos, presupuestos, activos y licencias, alta y baja de empresa, alta y
  baja de usuario, subcontratistas y su factura, ventas, reuniones, incidente de seguridad, cambios de alcance,
  formulario público, cartera) y 12 lineales nuevos es/en/zh (recertificación de accesos, cambio de seguridad con
  segundo administrador, retención y bloqueo legal, gobierno de la IA, acción del asistente de IA, conexión de
  integraciones, horas extra, cargos internos, lecciones aprendidas, cumplimiento de licencias, vulnerabilidades del
  software, PIR); lineales 58 → 70. 8 procesos corregidos para reflejar el código (RGPD, cambios, gastos, partes,
  ausencias, facturas, KB, anomalías de acceso). Registro módulo → proceso `app/core/procesos_de_modulo.py`.
- **Auditoría común de las escrituras**: entrada `API_WRITE` en la cadena de la empresa cuando una petición confirma
  cambios que ningún servicio audita (66 ficheros de rutas no auditaban nada).
- **RGPD**: la copia de acceso y portabilidad lleva `other_records` con todas las tablas que tienen datos de la
  persona en la empresa, sin secretos.
- **Retención y bloqueo legal**: tipos `collaboration_messages` y `superadmin_accesses`; la purga de accesos del
  superadmin respeta los bloqueos; registro `RETENCIONES` de todas las purgas.
- **SoD**: la decisión de fase de la cartera en pantalla y la publicación de un artículo de la KB con revisión
  obligatoria ya no las hace quien propuso o escribió.
- **Certificaciones**: `procesos_documentados` mide la cobertura de procesos por módulo.
- **Vigilantes** (escritos sin ejecutar): `tests/test_vigilantes_grc_bpm_2026_11_30.py`.

## Auditorías F4: móvil sin conexión (30-11-2026; migración `234_auditorias_f4`)

Manual técnico: [docs/AUDITORIAS.md](docs/AUDITORIAS.md) §13. Migración solo aditiva (`aud_configuracion.dias_copia_local`
y `dias_descarga`; tabla `aud_copias_sin_conexion` con `organization_id`, RLS y único por empresa).

- **Descargar y trabajar sin red**: pestaña Auditorías › **Sin conexión** (instalar la PWA, para llevar, en este
  dispositivo, por resolver, copias en el servidor y configuración) y ejecutor móvil `/auditorias/:id/movil` con la
  evaluación común, una pregunta por pantalla, botones grandes, cámara (foto sin EXIF y reducida al máximo de la
  empresa), firma y ubicación solo si el tipo la exige y la empresa la permite (D8). La ficha tiene «Trabajar sin
  conexión».
- **Copia local cifrada** (AES-GCM, clave no extraíble) en IndexedDB por persona y empresa; caduca a los días de la
  empresa; al cerrar sesión o cambiar de empresa se borra lo descargado y, según la empresa, lo pendiente (nunca si
  se sale sin red).
- **Sincronización** por las rutas de siempre (empezar, respuestas, evidencias, firmas, enviar) con el bloque
  `sin_conexion`; el servidor reevalúa siempre; evidencias y firmas idempotentes por huella y envío repetido sin error.
- **Conflictos**: si otro auditor la tiene o cambió de estado, lo hecho se guarda como copia en el servidor (ficheros en
  Documentos, confidencial como mínimo) para aplicarla o descartarla con motivo; aviso al responsable.
- **API** +5 rutas de escritura (`RUTAS_ESPERADAS` 1565) y 5 de lectura; códigos `aud_copia_repetida`,
  `aud_copia_resuelta` (es/en/zh).
- **GRC**: registro encadenado `DOWNLOAD_OFFLINE`, `SYNC_OFFLINE` (dispositivo, captura y sincronización),
  `CONFLICT_OFFLINE`, `APPLY_OFFLINE`, `DISCARD_OFFLINE`; retención `auditoria_copias_sin_conexion`; RGPD: copia de
  las copias sin conexión y del dispositivo, supresión del dispositivo y de su ubicación. **BPM** `audit_execution`
  recoge el trabajo sin conexión (es/en/zh). **PWA**: service worker `contecflow-pwa-v27`; el indicador de red cuenta
  también las auditorías por subir.
- Sin probar: `tests/test_auditorias_f4.py`, `frontend/src/lib/auditorias/almacenSinConexion.test.ts` (y ajustados
  `test_auditorias_f0.py`, `test_guardas_deniegan.py`).

## Restos del superadmin, citas de NexusAssist y BPM «Del ticket al PR» (30-11-2026; migración `233_citas_de_nexusassist`)

- **Superadmin con empresa elegida, WebSockets**: las conexiones en tiempo real del superadmin (notificaciones,
  documento, cuaderno, chat de colaboración y los dos de BI) ya no se abren sin filtro: la empresa elegida (elección
  abierta y sin caducar de la empresa del ticket) o ninguna (no devuelven filas); cada 30 s se revalida la elección y,
  al salir, cambiar o caducar, se cierran (4403). El token de WebSocket del superadmin lleva la empresa elegida.
  [docs/seguridad/multitenant.md](docs/seguridad/multitenant.md) §7.5.
- **Catálogos de fábrica**: medidas todas las siembras perezosas desde rutas de datos (tabla en multitenant §7.5). Las
  de datos de cada empresa (Certificaciones, auditorías, BPM, SoD, roles, numeración…) siguen en la empresa. Los
  valores de fábrica de los catálogos comunes (tipos y estados de proyecto, estados de tarea, sectores, categorías de
  gasto, tipos de servicio y unidades de proveedor, conectores del marketplace) se escriben siempre como filas
  globales (`app/services/catalogos_de_fabrica.py`); antes, quien los abría primero con una empresa se quedaba una
  copia propia. Los presets de coste por país se siembran en la empresa que lo pide (antes, la segunda siembra daba
  500 por el único país-empresa).
- **Tests e2e**: si quien entra es superadmin, eligen empresa tras el login (`E2E_ORG`, `E2E_MOTIVO`).
- **NexusAssist**: las citas de documentos de una respuesta se guardan en el mensaje (columna `ai_messages.citas`,
  migración `233_citas_de_nexusassist`, aditiva) y salen al recuperar la conversación del historial; sin el extracto
  (minimización RGPD). [docs/DOCUMENTOS.md](docs/DOCUMENTOS.md) §27.4.1.
- **Service Desk**: la semejanza con la base de conocimiento de la auto-resolución filtra por empresa de forma
  explícita (la del ticket), sin depender solo de la sesión; sin empresa, no compara.
- **BPM**: proceso nuevo con diagrama propio «Del ticket al PR (agente de código)» (`ticket_to_pr`, es/en/zh), con
  salidas de rechazo del plan, bloqueo, cancelación y rechazo del CAB, responsable y enlace a `/settings/ticket-a-pr`
  ([docs/BPM.md](docs/BPM.md) §10).
- **Limpieza**: 259 importaciones sin usar quitadas con ruff (F401/F811) en 195 ficheros de `app/`, dejando fuera los
  que pueden reexportar, registrar modelos o rutas o están en obras de otros encargos; una variable sin usar en el
  motor BPMN y otra en la semilla de chats.
- Sin probar: `tests/test_restos_superadmin_y_nexus_2026_11_30.py` (y ajustados `test_bpm_catalogo_traducible.py`,
  `test_auditoria_2026_11_22_sd_ronda2.py`, `test_auditoria_2026_11_22_servicios_m_z.py`, `test_duplicados_bloque_4.py`,
  `test_grc.py`, `test_pendientes_grc_2026_11c.py`, `lineales.test.ts`).

## Auditorías F3 (30-11-2026; migración `231_auditorias_f3`)

Planificación recurrente, LPA y escalado. Manual técnico: [docs/AUDITORIAS.md](docs/AUDITORIAS.md) §12. Migración
solo aditiva (columnas e índices únicos en `aud_planes`, `aud_auditorias`, `aud_escalados`, `aud_configuracion`).

- **Planificación** (pestaña en `/auditorias`): programas anuales con aprobación, planes con recurrencia RRULE
  (`dateutil.rrule`, ya dependencia), ámbitos del árbol, ventana, aviso previo y antelación por plan, asignación fija,
  por rotación, al azar o por carga que salta ausencias aprobadas y respeta la independencia del tipo (D14);
  calendario (rejilla común con las previstas) y cumplimiento del plan.
- **Generación automática** por el planificador común: tarea `auditorias_planificar` (diaria 06:15, beat o APScheduler
  sin Redis; nunca un hilo de la API); una auditoría por ocurrencia y ámbito con clave única por empresa (dos
  planificadores no duplican); aviso previo al auditor una vez. «Generar ahora» desde el plan.
- **LPA**: niveles editables, banco de preguntas por ejecución (al azar o rotando; copia congelada en la auditoría,
  evaluada con la lógica común), cobertura por capa (% NOK, NOK repetidos, ámbitos cubiertos).
- **Escalado** (D9 medido: el motor de políticas no barre en el tiempo ni sube de nivel → reglas propias): tarea
  `auditorias_escalar` (cada hora :25); auditoría vencida, acción vencida, NC mayor y nota roja tras N horas, una vez
  por regla y objeto, aviso por el sistema común, proceso BPM si la empresa lo tiene publicado, resolución sola;
  5 reglas sembradas por empresa (`app/data/auditorias/reglas_escalado.yaml`).
- **GRC**: auditoría encadenada (actor «sistema» para el planificador y el escalado); retención `auditoria_escalados`
  con bloqueo legal; RGPD (copia de escalados, planes y programas; la supresión quita a la persona de los auditores
  de los planes). BPM nuevos `audit_program`, `layered_process_audit` y `lpa_escalation` (es/en/zh; 58 lineales).
- API: +16 rutas de escritura con guarda (`RUTAS_ESPERADAS` 1560); 6 códigos de error y 5 entidades es/en/zh; 5 avisos.
- Sin probar: `tests/test_auditorias_f3.py` (y ajustados `test_auditorias_f0.py`, `test_guardas_deniegan.py`,
  `test_bpm_catalogo_traducible.py`, `lineales.test.ts`).

## Duplicados dudosos y restos (30-11-2026; migración `232_duplicados_dudosos`)

Los duplicados «dudosos» medidos de nuevo y decididos uno a uno ([docs/propuestas/DUPLICADOS.md](docs/propuestas/DUPLICADOS.md)).
La migración es destructiva (borra columnas y una tabla tras copiarlas y comprobarlas; si algo no cuadra, no borra):
`scripts/copia_antes_de_migrar.py` hace la copia antes ([docs/DESPLIEGUE.md](docs/DESPLIEGUE.md) B.2).

- **Festivos de la empresa en el SLA (D-04, decidido).** Los festivos de *Ajustes › calendario laboral* que valen para
  toda la empresa cuentan como no laborables en el SLA **por defecto**. Cada calendario SLA tiene la opción *Contar los
  festivos de la empresa* para un servicio que sí atiende esos días. **Cambio visible:** un vencimiento que cruce uno
  de esos festivos se alarga ese día. [docs/SERVICE_DESK.md](docs/SERVICE_DESK.md).
- **Slack y Teams (D-16):** el token del bot y la URL del webhook son solo la credencial cifrada de la empresa (la
  misma que usan el canal de Slack del service desk y los avisos de cambios); antes también estaban en la configuración
  de Slack y podían no coincidir. Guardar valida la URL (SSRF) y queda en la auditoría.
- **Avisos de paneles de BI (D-28):** compartir o retirar un panel a alguien le avisa en la campana (bandeja común,
  con sus preferencias). La pestaña «Avisos» del panel lee lo mismo. Los avisos sin destinatario, que nadie veía, ya no
  se guardan.
- **IA (D-30):** destino y cabeceras de cada proveedor en un solo sitio para el chat, el agente con herramientas, el
  listado de modelos y la prueba de conexión.
- **Similitud (D-31):** una sola similitud coseno y un solo respaldo sin modelo, en el servicio de vectores.
- **Roadmap de épicas (D-41):** usa el Gantt común (zoom, hoy, retraso, flechas de dependencia). **Cambio visible:**
  las barras van con el color del estado, no con el de la épica.
- **No se unifican, con el motivo medido en su ficha:** proveedores (D-19, ya enlazados y con la evaluación común
  planificada en Auditorías), etiquetas (D-26), adjuntos (D-27, el pipeline ya es común), alertas y avisos del portal
  (resto de D-28), estados de tarea (D-29, capa intencionada), riesgo por reglas y por IA (D-32, dos preguntas) y
  redirecciones antiguas (D-40, marcadores).

## Duplicados del bloque 4 (30-11-2026; migración `230_bitacoras_en_auditoria_comun`)

Una función por capacidad y una bitácora de auditoría ([docs/propuestas/DUPLICADOS.md](docs/propuestas/DUPLICADOS.md)
D-14, D-15, D-36, D-37). La migración es destructiva (borra 3 tablas tras copiarlas y comprobarlas):
`scripts/copia_antes_de_migrar.py` hace la copia antes ([docs/DESPLIEGUE.md](docs/DESPLIEGUE.md) B.2).

- **Service Desk (D-14)** ([docs/SERVICE_DESK.md](docs/SERVICE_DESK.md) «Una función por capacidad»). Un orquestador de
  asignación para el alta, *Auto-asignar*, *Asignación inteligente*, la recomendación y la explicación; una confianza de
  auto-resolución y una guarda (P1, posible incidente de seguridad) para la IA y los playbooks; un recorrido de radio de
  impacto; una puntuación de riesgo del cambio. **Arreglos:** la IA ya no resuelve sola un P1 ni un posible phishing;
  la recomendación sin grupo ya no propone agentes de otras empresas; *Evaluar riesgo con IA* ya no pisa la puntuación
  ni el informe de impacto del CAB (la lectura de la IA va en `ai_assessment`); la vista 3D del radio de impacto ve toda
  la CMDB (antes 200 CI) y un CI que no existe da 404. **Cambio visible:** el agente de playbooks puntúa con la misma
  confianza que la IA (sin el 30 % por prioridad), así que resolverá solo algo menos; la explicación enseña el umbral de
  la empresa. La RCA ya era una (sin cambios).
- **Auditoría (D-15).** Los cambios de ajustes y credenciales (`settings_audit_log`), los eventos GRC (`grc_audit_log`)
  y las acciones del chat del portal (`portal_conversation_audits`) van a la auditoría común encadenada (`audit_logs`).
  El histórico se importa como bloque marcado detrás de la cadena existente, que no se reescribe; deshacer real.
  `/settings/audit-log` y `/grc/audit-log` responden igual. El rastro del chat del portal ya no se borra con la
  conversación. Siguen aparte, con su motivo en la ficha: decisiones ABAC, evaluaciones de guardarraíl de IA,
  historial de aprobaciones financieras, auditoría del chat interno (ya encadenada), accesos de Auditorías y de
  documentos, e historiales de ticket (`sd_ticket_events` es la bandeja de avisos, no un historial).
- **Diálogos (D-36).** 11 diálogos hechos a mano pasan al `Modal` del kit (o `Drawer`: detalle de un cambio): misma
  cabecera, pie, Esc, foco y aviso de cambios sin guardar. El panel de cartera pasa de 960 a 760 px (la tabla se
  desplaza). Vigilante nuevo `dialogoPropio` (cupo 0; excepciones con motivo).
- **Tipos (D-37).** `Client`, `Risk`, `Resource`, `Task` y `Sprint` con una definición en `services/api`.
- **Resumen ejecutivo de demanda** (PDF y PPTX) en el idioma del usuario (es/en/zh): rótulos, «Sí/No», estados,
  decisiones, fechas y números; antes fijos en castellano. La trazabilidad lleva cabecera y el nombre de la fase.
- Sin códigos de error nuevos. Sin probar: `tests/test_duplicados_bloque_4.py` y los ajustados de GRC
  (`test_grc.py`, `test_grc_revision_2026_11b.py`, `test_pendientes_grc_2026_11c.py`) y del chat del portal.

## Duplicados del bloque 3 y ABAC de documentos (30-11-2026; migración `229_duplicados_con_migracion`)

Una fuente por dato en lo que necesitaba migración ([docs/propuestas/DUPLICADOS.md](docs/propuestas/DUPLICADOS.md)
D-02, D-03, D-04, D-20). La migración copia con los **mismos ids**, comprueba fila a fila (si algo no cuadra, para sin
borrar nada), borra las 8 tablas de origen y se deshace de verdad. Es destructiva: `scripts/copia_antes_de_migrar.py`
hace la copia antes ([docs/DESPLIEGUE.md](docs/DESPLIEGUE.md) B.2).

- **Comentarios (D-02).** Una tarea tiene **un solo hilo**: lo que se escribe en su ficha y lo que se escribe en
  Menciones es lo mismo (`threaded_comments`). Los comentarios de las páginas wiki también van al hilo (mismas rutas;
  ahora comentar o resolver exige ver la página). Un ticket comenta solo en el service desk: los comentarios en hilo
  de tickets pasan a **notas internas** (antes el detalle los mostraba como públicos y con autor «Usuario»); comentar
  un ticket desde Menciones deja una nota interna (sin respuestas). La demanda y los paneles de BI siguen con sus
  comentarios (motivo en la ficha).
- **Campos personalizados (D-03).** Un solo sistema (`custom_fields`): los campos de un proyecto son campos de tarea
  con proyecto. La pantalla del proyecto enseña también, de solo lectura, los campos de tarea de la empresa
  («De la empresa»); una clave no puede repetirse entre los dos; borrar un campo de proyecto ya no borra los valores.
- **Calendarios SLA (D-04).** Un solo calendario SLA (`sla_calendars`). Los «SLA schedules» sin pantalla se copiaron
  como calendarios (con su «por defecto» y el país de cada festivo). `/bookings/sla-schedules*` queda como alias
  (deprecated) y calcula el vencimiento con el motor SLA (zona horaria y minutos incluidos).
- **Vistas guardadas (D-20).** Una sola tabla (`saved_filters`): también las vistas de la lista de vulnerabilidades y
  las búsquedas guardadas del chat. Misma API y mismas pantallas.
- **No forzados (D-16, D-17)**, con el motivo medido en su ficha: el cifrado y la rotación de secretos ya son comunes
  a todos los almacenes; los webhooks salientes del chat ya se retiraron el 22-11.
- **ABAC de documentos (regresión del gestor documental F4).** Una política ABAC por proyecto sobre documentos
  (`recurso.project_id`) volvía a no encajar nunca porque el proyecto vive en los enlaces del documento desde F4. Ahora
  se lee de los enlaces, con el mismo predicado que el permiso implícito de proyecto; además `recurso.project_ids`
  (lista) sirve para documentos enlazados a varios proyectos ([docs/DOCUMENTOS.md](docs/DOCUMENTOS.md) §27.6).
- 1 código de error nuevo es/en/zh (`hilo_ticket_sin_respuestas`). Sin probar: `tests/test_duplicados_bloque_3.py` y
  `tests/test_abac_por_recurso.py` §4.

## Biblioteca de Certificaciones editable (30-11-2026; sin migración)

La pestaña **Certificaciones › Biblioteca** ya no es de solo lectura (con `certificaciones.administrar`). Manual
técnico: [docs/CERTIFICACIONES.md](docs/CERTIFICACIONES.md) §3.1.1.

- **Marcos propios** de la empresa: crear, editar, desactivar y reactivar; borrar solo si nunca se usaron (programa,
  auditoría o certificado). Las claves de la plataforma están reservadas.
- **Marcos de la plataforma**: editar nombre, versión, niveles y descripción, y desactivar; nunca se borran. Lo
  editado queda marcado y la puesta al día de la semilla ya no lo pisa.
- **Controles**: crear controles propios, editar, desactivar y reactivar; **correspondencias** control ↔ marco/nivel:
  añadir, editar y quitar con la misma validación que la carga del contenido. Un control cuyas correspondencias se
  tocan queda como editado: la semilla deja de añadirle, cambiarle o recrearle correspondencias.
- Pantalla con acciones por fila (ver controles del marco, editar, desactivar, borrar), «Nuevo marco», «Nuevo
  control», filtro de origen (plataforma/propios) y «Mostrar los desactivados»; pastillas *Plataforma*, *Propio*,
  *Editado* y *Desactivado*. Los marcos propios salen con su nombre en todas las pestañas.
- Lo desactivado no se ofrece en altas nuevas (programas, auditorías, certificados), no entra en las declaraciones
  de aplicabilidad nuevas ni en **Auditorías › generar desde norma**, que ahora ve también los marcos y controles
  propios. Desactivar no borra nada.
- Todo en la auditoría encadenada con antes/después (`DEACTIVATE`/`REACTIVATE` aparte); 12 códigos de error es/en/zh.
  API: +7 rutas de escritura con guarda (1544).
- De paso: el vacío de «Linaje» en Plataforma de datos usa la pieza de vacío del kit.
- Sin probar: `tests/test_certificaciones_biblioteca_2026_11.py` (y ajustado `test_guardas_deniegan.py`).

## Auditorías F2 (30-11-2026; sin migración)

Menú **Auditorías** (D1) con la ejecución en la web. Manual técnico: [docs/AUDITORIAS.md](docs/AUDITORIAS.md) §11.

- **Mi bandeja** única: auditorías por hacer, firmar o revisar, hallazgos por corregir o cerrar, acciones por hacer y
  eficacias por verificar, de Auditorías **y de Certificaciones** (comparten tablas).
- **Hacer una auditoría** en `/auditorias/<id>`: un auditor a la vez, nota y semáforo al momento con la misma
  evaluación que el servidor, fotos, vídeo y adjuntos en Documentos (clasificados; fotos y firmas como mínimo
  confidenciales), firma en pantalla del auditor y del auditado, envío completo, cambios tras enviar con motivo.
- **Revisión y cierre** por otra persona si el tipo exige independencia; hallazgos propuestos → hallazgos; nunca
  favorable con NC mayor abierta. **Informe PDF** con el exportador único y la marca de la empresa.
- **Acciones** con clase y método de causa (simple, 5 porqués, Ishikawa, 8D) que **son tareas**; verificación de
  eficacia diferida; destino del hallazgo a **riesgo** o **lección aprendida**.
- **Panel** de gestión. **Constructor**: subir la imagen del estándar y editar las etiquetas de riesgo.
- **GRC**: 5 reglas SoD nuevas del módulo en GRC › SoD (las empresas existentes las reciben una vez) con la
  infracción registrada; registro ABAC de `/api/v1/auditorias` y `/api/v1/certificaciones` (faltaba).
- **Códigos** `AUD-`/`HAL-`/`PRA-`/`PLA-` por la numeración común (ya no se repiten tras un borrado).
- API `/api/v1/auditorias` (+21 rutas de escritura con guarda: 1535). 33 códigos de error es/en/zh. BPM «Ciclo de una
  auditoría» y «Hallazgo, no conformidad y acción» al día.
- Sin probar: `tests/test_auditorias_f2.py` (y ajustados `test_guardas_deniegan.py`, `test_duplicados_bloques_1_y_2.py`).

## Duplicados, bloques 1 y 2 (30-11-2026; sin migración)

Unificados los duplicados aprobados de [docs/propuestas/DUPLICADOS.md](docs/propuestas/DUPLICADOS.md) (cada ficha lleva su «✅ hecho»). Lo que puede notarse:

- **Numeración de códigos (D-05), arregla un 500.** «Certificaciones › contecflow como proveedor» fallaba con `UNIQUE projects.organization_id, projects.code` (PRJ-0001 sembrado y secuencia nueva en 0); afectaba a todas las altas de proyecto. Ahora hay una sola numeración (`numbering`): secuencia por empresa y entidad bloqueada hasta el commit, que arranca en el mayor número ya usado y salta cualquier código ocupado (altas a mano, semillas, importaciones), con la configuración de Configuración › Numeración. Pasan por ella tickets, problemas, KB, CI, subcontratas, sprints, peticiones del portal, cargos internos, Certificaciones y los proyectos que crean la conversión de oportunidades, el importador CSV (antes `IMP-n`) y las tareas del chat (antes `CHAT-` al azar, ahora `TSK-`). Manual: [docs/NUMERACION.md](docs/NUMERACION.md). Pendiente: los códigos AUD/HAL/PRA/PLA de Auditorías (zona de otro trabajo en curso).
- **Importación CSV de imputaciones (D-06), arregla un control GRC.** Cada fila pasa por la misma validación que el alta normal (cierre de periodo, fecha futura, proyecto asignado, tarifa, topes diario y semanal, duplicados, horas extra) y guarda coste y tarifa congelada; la hoja semanal se recalcula para aprobación. Las filas que incumplen se rechazan con su código; antes entraban sin control y sin coste (margen inflado). El cronómetro usa el mismo tope diario.
- **Aprobación de asignaciones de ALM (D-21).** El importe que evalúa el flujo de aprobación es el coste anual en la moneda de la empresa, con la misma regla que el coste (antes sin convertir moneda: el umbral podía no saltar).
- **Slack y Teams (D-13):** una sola API de envío (`integrations`); mismos mensajes. Los avisos de Teams de M365 salen ya por el emisor común (URL validada).
- **Rutas obsoletas (D-08, D-11):** `/automation-workflows`, `/ai-modules`, `/ai-chat`, las rutas `deprecated` de `advanced-config` (`rate-tables`, `task-types`, `vacation-policies`), varios alias «compat» y `/bookings/gantt-leveling` salen de OpenAPI pero **siguen respondiendo**; si una integración las usa, pásala a la vigente: [docs/integraciones/RUTAS_OBSOLETAS.md](docs/integraciones/RUTAS_OBSOLETAS.md). Arreglado: la lista de flujos multipaso de Enterprise mostraba reglas de automatización.
- **Planificador (D-24):** los pasos tras una espera de los flujos de automatización avanzan solos (tarea nueva `automatizaciones-cola-de-flujos`, cada minuto; antes solo al pulsar «procesar cola»). Los flujos en espera del diseñador del Service Desk y la purga de suscripciones push pasan del bucle de la API al planificador común (`sd-flujos-esperas`, `colaboracion-purgar-suscripciones-push`): con varias réplicas ya no corren dos veces.
- **Exportación (D-22):** CSV y Excel por el exportador único (protección contra fórmulas incluida); Excel de gastos y de BI con el estilo común; PDF del cuaderno y del resumen ejecutivo de demanda con la marca de la empresa.
- **BI (D-23):** la previsión de series y las alertas inteligentes usan el motor analítico (bandas comunes ±1,96·σ; sin Prophet, Holt).
- Sin cambio visible: tareas (D-07), esquemas (D-09), `settingsApi` (D-10), paginación (D-25: sin la cabecera `X-Total-Pages`, que no leía nadie), descargas (D-35), moneda (D-38; las cifras de traducción con IA muestran 4 decimales fijos), estado sin red (D-39) y `docs/CERTIFICACIONES.md` al día con las tablas `aud_*` (D-44).
- Sin probar: `tests/test_duplicados_bloques_1_y_2.py`, `tests/test_exportacion_unica.py`, `frontend/src/__tests__/hooks/useOnlineStatus.test.tsx`, `frontend/src/__tests__/formatearMonedaDecimales.test.ts` (y ajustados `test_dominio_de_tareas_una_sola_vez.py`, `test_auditoria_2026_11_22_mz_ronda2.py`, `test_m365_error_sanitization.py`, `test_asistente_de_reuniones.py`, `test_autoplanificar_sin_fecha.py`, `test_modulos_de_ia_gobernados_2026_11.py`, `test_report_pdf_layout.py`, `test_auditoria_2026_11_arquitectura_c3.py`); se ejecutan en la prueba general.

## Migración 228 (30-11-2026): Documentos F5, portal, medios y cierre del gestor

- **Portal de clientes: «Preguntar» en Wiki y conocimiento.** El cliente pregunta en su idioma (los 8 del portal) sobre lo que ya tiene publicado: KB pública, páginas de wiki del portal de sus proyectos y documentos del portal de sus proyectos. Respuesta con citas que se abren en el portal; nunca documentos internos; permisos aplicados antes de buscar; lo que pase del tope de la IA externa, solo con IA local o en extractos. Se apaga por empresa (`CONOCIMIENTO_PORTAL_ACTIVO`). Rutas `/api/v1/portal/conocimiento/*`.
- **Vídeo y audio**: se transcriben con el STT propio (local primero: faster-whisper, `whisper` o un servidor local; uno externo solo si la clasificación no pasa del tope; si no hay proveedor permitido, la transcripción queda pendiente con estado visible) y se citan **por segundo**: la cita abre el reproductor en ese momento. Ficha: reproductor, transcripción por segmentos, «Transcribir de nuevo» y «Borrar» (RGPD: la voz es dato personal). Tarea nueva `documentos-transcribir` (cada 5 min).
- **Marca de agua en imágenes y ofimática** (convertida a PDF con LibreOffice). **Se acaba la descarga directa** (URL presignada de S3 o enlace con token) de lo confidencial o superior: solo con sesión, por la descarga marcada. Ajustes `DOCUMENTOS_MARCA_SIN_CONVERSOR` (`entregar`/`bloquear`) y `DOCUMENTOS_CONVERSOR_OFIMATICA`.
- **Nexus**: las citas de documentos de una ejecución van en una sola serie (antes cada llamada empezaba en [1]). **NexusAssist** responde con citas numeradas del índice común (documentos, wiki, lecciones, cuaderno) y las de la KB se abren en su artículo.
- **Ficha de hito** con pestaña Documentos (botón «Documentos» en cada hito).
- **Retirados los atributos de compatibilidad** `Document.project_id`/`client_id`/… y `Document.category`: todos los módulos usan enlaces y tipo documental (la API no cambia de forma; la subida acepta `milestone_id`).
- **Cola Celery propia `documentos`**: el worker debe arrancar con `-Q celery,documentos` (docker-compose y setup ya lo hacen; si arrancas el worker a mano, añádelo, o vacía `CELERY_COLA_DOCUMENTOS`). Sin Redis, el planificador integrado usa un ejecutor propio para estas tareas.
- **Texto completo por idioma** (PostgreSQL: «contratos» encuentra «contrato»), docling opcional para tablas de PDF (`CONOCIMIENTO_DOCLING`, apagado).
- **Despliegue**: la imagen trae `ffmpeg` (`CON_MEDIOS=1`); LibreOffice (`CON_OFIMATICA=1`), tesseract (`CON_OCR=1`) y los extras de Python (`CON_EXTRAS_DOCUMENTOS=1`, `requirements-documentos.txt`) son opcionales ([DESPLIEGUE §F.7](docs/DESPLIEGUE.md)).
- **GRC**: tabla nueva `documentos_transcripciones` (empresa, RLS, retención y bloqueo legal propios), preguntas del portal con `client_user_id` (RGPD del usuario del portal), auditoría `TRANSCRIBE`/`TRANSCRIPT_DELETE`; BPM «Transcripción de vídeo y audio» y «Pregunta del cliente a la documentación».
- Detalle: [docs/DOCUMENTOS.md](docs/DOCUMENTOS.md) §27. Sin probar: `tests/test_gestor_documental_f5.py`, `tests/test_retirada_compatibilidad_documentos_f5.py`, `frontend/src/__tests__/gestorDocumentalF5.test.tsx` (y ajustados `test_fusion_de_conocimiento_f4.py`, `test_guardas_deniegan.py` 1535 → 1537, `test_bpm_catalogo_traducible.py`, `lineales.test.ts`); se ejecutan en la prueba general.

## Auditorías F1 (30-11-2026; sin migración): formularios de auditoría

- **Pantalla nueva `/auditorias/formularios`** (solo por dirección hasta F2, que añade el menú «Auditorías»; `auditorias.ver` para ver, `auditorias.plantillas` para editar): biblioteca de plantillas de la empresa y sembradas, constructor de secciones y preguntas de los 17 tipos (peso, obligatoria, crítica, N/A, evidencia exigida, tolerancias, clasificación, control común, niveles LPA, lógica «se ve si» / «obligatoria si»), vista previa con nota y semáforo al momento, versiones (borrador → publicada congelada con huella → nueva versión) con comparación, duplicar, exportar/importar JSON, bancos de preguntas, «generar desde norma» (catálogo de Certificaciones, sin IA) y traducción es/en/zh (catálogo local y, si la empresa lo activa, su servicio de traducción). Manual: [docs/AUDITORIAS.md](docs/AUDITORIAS.md) §10; usuario: README §15.10.
- **API `/api/v1/formularios`**: 17 rutas de escritura con `auditorias.plantillas` (o `auditorias.ver` en la evaluación de la vista previa) y 9 de lectura; `RUTAS_ESPERADAS` 1497 → 1514. Códigos de error `frm_*` en es/en/zh (contenido no válido, no publicable, clave repetida, borrador ya abierto, segregación al publicar, importación, norma sin controles, banco sembrado…).
- **Una lógica, dos lados**: la evaluación (visibilidad, obligatorias, validez, nota, semáforo, hallazgos propuestos) está en `app/services/formularios/evaluar.py` y su gemela `frontend/src/lib/formularios/evaluar.ts`, con test de paridad sobre los mismos casos (`app/data/formularios/casos_de_paridad.json`).
- **Puede notarse**: una versión de formulario publicada ya no se puede cambiar por ningún camino (también por el ORM: guarda en `before_flush`, `app/db/formularios_congelados.py`); se cambia abriendo una versión nueva. Editar una plantilla sembrada la marca como editada y la siembra deja de ponerla al día.
- **GRC y BPM**: auditoría encadenada de cada cambio (crear, guardar, publicar, versionar, descartar, retirar, borrar, duplicar, exportar, importar, traducir); segregación diseñador/publicador opcional (`aud_configuracion.disenador_no_publica`); la copia RGPD incluye las plantillas y versiones de la persona. Proceso BPM `audit_template_publication` (es/en/zh; 67 sembrados, 53 lineales).
- Sin probar: tests en `tests/test_formularios_f1.py` y `frontend/src/lib/formularios/evaluar.test.ts` (y ajustados `test_bpm_catalogo_traducible.py`, `lineales.test.ts`, `test_guardas_deniegan.py`), se ejecutan en la prueba general.

## Migración 227 (30-11-2026): flujos de otros editores en el BPM

- **Todo flujo definido en un editor aparece solo en el BPM como proceso, siempre sincronizado** (paso 1 de 2): flujos de aprobación, reglas y flujos de automatización, flujos de demanda, estados de proyecto, diseñador del service desk, políticas y ciclos de vida de ticket. No cambia cómo se ejecuta ninguno. Excluido, con su motivo: reglas de escalado, enrutado, SLA y formularios dinámicos del service desk, reglas de escalado de auditorías, preferencias de avisos de colaboración y grupos de aprobadores ([docs/BPM.md](docs/BPM.md) §12.1).
- Tabla nueva `bpm_flujos_origen` (empresa NOT NULL, RLS, únicos por empresa); los procesos son `bpmn_processes` con `source_kind = 'flujo'`. Se sincronizan al confirmar un cambio (evento de SQLAlchemy y cola), **al arrancar** (todas las empresas, idempotente por huella) y cada noche (tarea `bpm_flujos_reconciliar`, 03:40). Cambio de definición → versión nueva; origen borrado o inactivo → proceso archivado.
- **Pantalla BPM**: etiqueta y filtro por origen, detalle de solo lectura con «Abrir en su editor» y cifras de uso medidas (ejecuciones, duración media y p90, paso donde más se atasca; «Sin datos» si su motor no lo registra). Textos `bpm_flujos.*` en es/en/zh.
- **API**: `origen` en `GET /bpmn-processes`; `GET /bpmn-processes/{id}/uso-de-flujo`; `POST /bpmn-processes/flujos/sincronizar` (`bpm.gestionar`). Editar, versionar, publicar, retirar, archivar, borrar o iniciar un proceso de flujo da 409 `bpm_proceso_de_flujo_solo_lectura` (es/en/zh).
- **GRC**: auditoría encadenada (`SYNC_CREATE`, `SYNC_VERSION`, `ARCHIVE`, `RESTORE`, `SYNC`); medida nueva `procesos_documentados` de Certificaciones en el control «Procedimientos de operación documentados» (ISO 27001 A.5.37); sin retención (documentación de procesos); RGPD: el responsable se guarda como id.
- **Puede notarse**: tras actualizar, el catálogo del BPM crece con un proceso por cada flujo de los editores; el primer arranque los crea.
- Propuesta del paso 2 (unificar motores, sin implementar): [docs/propuestas/FLUJOS_EN_BPM.md](docs/propuestas/FLUJOS_EN_BPM.md).
- Sin probar: `tests/test_flujos_en_bpm.py` y `frontend/src/pages/bpm/flujos.test.ts` (y ajustado `tests/test_contenido_certificaciones.py`); se ejecutan en la prueba general.

## Migración 226 (30-11-2026): Documentos F4, fusión y retirada de duplicados

- **Una sola base de conocimiento** (deuda #62): los artículos de la «KB de IA» (`ai_kb_articles`) pasan a la del Service Desk con el **mismo id**, su número `KB-xxxx`, etiquetas, visitas, votos, revisor, ticket de origen y categoría (`categoria_ia`, `is_ai_generated`); nunca públicos; con su versión 1. Se borran `ai_kb_articles` y los vectores propios de la KB (`sd_kb_articles.embedding` y `embedding_vec` con sus HNSW). Las rutas `/ai-modules/kb*` siguen igual sobre la KB única; lo generado por IA nace en **borrador** y lo publica quien revisa.
- **Índice común con cuatro fuentes más** (D8): artículos de la KB, páginas de la wiki, lecciones aprendidas y, **solo si su dueño lo activa** por cuaderno, páginas de «Mi cuaderno». Cada una con el permiso de su pantalla aplicado antes de ordenar y su clasificación. Se indexan al cambiar (tras confirmar) y la tarea `conocimiento-reintentar` hace el **reindexado inicial** de todo lo existente.
- **Nexus y Service Desk** sacan la KB del índice común con el permiso de la persona; el portal, lo publicado y público. Arreglado: la búsqueda de la KB de IA sin modelo de frases devolvía vacío (ahora busca por texto).
- **Huecos de conocimiento** desde las abstenciones del índice y las respuestas valoradas como no útiles (`sd_kb_gaps`, origen `indice_*`).
- **D13**: las 5 columnas de ficha de `documents` y `category` desaparecen (lo que quedaba pasa a `documentos_enlaces` y al tipo); las fichas se leen por enlaces. Rutas nuevas `GET /documents/by-client/{id}` y `/by-milestone/{id}`. Se borran las tablas del conector antiguo (`enlaces_documentales`, `carpetas_documentales`, sin filas). Las concesiones de documento y de carpeta **no se fusionan** (motivo en docs/DOCUMENTOS.md §26.6).
- **Papelera de carpetas** (`GET /documents/papelera/carpetas`) y restaurar un documento cuya carpeta está en la papelera **eligiendo** restaurar la carpeta o dejarlo en la raíz (sin elegir: 409 `documento_carpeta_en_papelera`).
- **Valoración de respuestas** («Útil» / «No útil» con comentario): `POST /conocimiento/preguntas/{id}/valorar`, auditada.
- **Marca de agua** para lo confidencial o superior (`DOCUMENTOS_MARCA_DESDE`): vista previa y descarga de PDF (`GET /documents/{id}/descarga-marcada`); un PDF que no se puede marcar no se entrega.
- **Pantallas**: papelera de carpetas, valorar, salud del índice y «Reindexar todo» en Configuración › Documentos, grupo «Documentos» en `/search`, citas pulsables en Nexus Agent, ajuste «Índice de búsqueda» del cuaderno; los enlaces de cita abren la página de wiki, la lección o el artículo de la KB. Textos es/en/zh.
- **Puede notarse**: tras actualizar, el índice tarda unos ciclos de 15 min en tener la KB, la wiki y las lecciones (o «Reindexar todo»); los cuadernos no entran hasta que su dueño lo active. Nada nuevo es visible para quien antes no lo veía.
- **GRC**: auditoría `INDEX_ON`/`INDEX_OFF`, `CONOCIMIENTO_VALORACION`, `DOWNLOAD`; RGPD borra los fragmentos del cuaderno de la persona y la valoración con la pregunta; BPM «Creación de Artículos KB» con descripción al día (es/en/zh, mismos pasos).
- Sin probar: `tests/test_fusion_de_conocimiento_f4.py`, `tests/test_conocimiento_pgvector.py` (sustituye a `test_kb_vectores_pgvector.py`) y casos nuevos en `frontend/src/__tests__/gestorDocumentalPantallas.test.tsx` (ajustados `test_gestor_documental_f1.py`, `test_kb_calidad_2026_11.py`, `test_guardas_deniegan.py`, `test_multitenant_estructura_2026_11_29.py`); se ejecutan en la prueba general. Manual: [docs/DOCUMENTOS.md](docs/DOCUMENTOS.md) §26.

## Motor analítico F5b: ejemplos validados y restos de BI (30-11-2026; sin migración)

- **Ejemplos validados** en `/metricas/catalogo` (pestaña nueva, `analitica.catalogo`): lista con búsqueda, filtros (estado, tipo, origen) y paginación, ver el plan y **retirar / volver a activar** (auditado con antes y después; no se borra). Rutas nuevas `GET /api/v1/analitica/preguntas/ejemplos` y `PUT /api/v1/analitica/preguntas/ejemplos/{id}`; códigos `analitica_ejemplo_no_encontrado` y `analitica_ejemplo_migrado_no_activable` (es/en/zh).
- **18 métricas nuevas en el catálogo** (semilla v3, en borrador hasta certificarlas): `ingresos_cartera`, `costes_cartera`, `margen_bruto_cartera`, `facturas_pendientes_importe`, `clientes_activos`, `pipeline_abierto`, `oportunidades_abiertas`, `proyectos_riesgo_alto`, `margen_medio_proyectos`, `tickets_en_curso`, `tickets_resueltos`, `mttr_minutos`, `sla_cumplimiento_resueltos`, `sla_brechas_resolucion`, `personas_activas`, `ausencias_hoy`, `ausencias_pendientes`, `objetivos_okr`. Las calculadas usan el mismo código que el panel. **Puede notarse**: las teselas de Finanzas, Métricas del service desk y Equipo leen del catálogo (misma cifra que BI y Nexus); el pipeline del panel de Finanzas ya no cuenta las oportunidades canceladas.
- **Canal de auditoría `panel`** para las lecturas de las teselas (antes `api`).
- **NexusAssist** recupera la conversación del motor al restaurar una conversación guardada de «Preguntar a los datos».
- **Excel y PowerPoint de paneles de BI** (`/bi/export/*`) con los rótulos en el idioma de quien descarga.
- **Narrativa ejecutiva**: vuelve a hablar de margen medio, oportunidades abiertas y proyectos en riesgo alto (informe de sistema `exec_kpi_summary` con 3 bloques más; caché `v5`).
- **GRC**: la copia y la supresión RGPD recorren comentarios y reacciones de paneles; tipo de retención nuevo `bi_instantaneas_de_datos` (instantáneas de datasets y datos ETL sin sincronizar guardados en ajustes, con bloqueo legal). Sin capacidades nuevas; BPM sin cambios.
- Sin probar: `tests/test_motor_analitico_f5b.py` y `frontend/src/__tests__/motorAnaliticoF5b.test.tsx` (y ajustados `test_motor_analitico_f5.py` y `cifraDelCatalogo.test.tsx`); se ejecutan en la prueba general. Manual: [docs/MOTOR_ANALITICO.md](docs/MOTOR_ANALITICO.md) §17.

## Arranque: setup.bat en CRLF y Docker detrás de un proxy corporativo (30-11-2026; sin migración)

- **`setup.bat` volvía a fallar** con «El sistema no encuentra la etiqueta por lotes especificada: wait_backend»: había quedado en LF. Vuelve a CRLF y `tests/test_finales_de_linea_setup.py` vigila que los `.bat`/`.cmd` vayan en CRLF y los `.sh` en LF.
- **`setup docker` detrás de un proxy que inspecciona TLS**: las raíces de confianza del equipo se exportan a `deploy/ca/equipo.pem` (fuera de git) y entran en los builds como secreto `ca_equipo` (npm y pip), sin quedar en la imagen. Se construye antes de levantar y el error de construcción ya no se atribuye a las migraciones. [docs/DESPLIEGUE.md](docs/DESPLIEGUE.md) §G.
- Mensajes de pgvector del lanzador sin acentos (la consola de Windows los mostraba rotos).

## Migración 225 (30-11-2026): Auditorías de todo tipo, F0 (datos, migración desde Certificaciones, semillas)

- **Módulo Auditorías y motor de formularios común** (decisiones D1–D14 del 30-11-2026, [docs/propuestas/AUDITORIAS.md](docs/propuestas/AUDITORIAS.md) §7): 20 tablas nuevas (`frm_*` y `aud_*`) con empresa obligatoria, RLS y únicos por empresa. Manual técnico: [docs/AUDITORIAS.md](docs/AUDITORIAS.md); usuario: README §15.10. Sin rutas ni pantallas propias todavía (F1–F3).
- **Puede notarse: Certificaciones se unifica (D2).** `cert_auditorias`, `cert_hallazgos`, `cert_acciones`, `cert_accesos` y `cert_accesos_registro` pasan a `aud_*` con los **mismos ids y códigos** y desaparecen; `cert_paquetes.acceso_id` apunta a `aud_accesos`. La migración comprueba fila a fila y **para sin borrar** si algo no cuadra. Las rutas y la pantalla de Certificaciones responden igual (alias hasta F6). Los códigos `AUD-`/`HAL-` se cuentan sobre todas las auditorías de la empresa. Deshacer: se niega si el módulo ya tiene datos propios, salvo `AUDITORIAS_DESHACER_DESCARTANDO=1`.
- **Semillas en YAML es/en/zh** (`app/data/auditorias/`): 23 tipos (todas las familias, los 7 de certificación con la clave de siempre; ubicación apagada, D8), 4 niveles LPA y 8 plantillas (5S, LPA con banco, ISO 9001, 14001, 45001, Gemba, proveedor, inspección de seguridad) con su versión publicada y congelada (huella SHA-256). Se siembran al arrancar en cada empresa y respetan lo editado.
- **Capacidades** `auditorias.ver`, `.ejecutar`, `.gestionar`, `.plantillas`, `.administrar`. **GRC**: tipos de retención `auditorias`, `auditoria_evidencias` y `auditoria_accesos_registro` con bloqueo legal; RGPD (copia; la supresión quita la ubicación). **BPM**: `audit_execution` y `audit_nonconformity_capa` (es/en/zh; 66 sembrados, 52 lineales). 4 códigos de error es/en/zh.
- Sin probar: tests en `tests/test_auditorias_f0.py` (y ajustados `test_certificaciones.py`, `test_bpm_catalogo_traducible.py`, `lineales.test.ts`), se ejecutan en la prueba general.

## Motor analítico: «¿Por qué ha cambiado?» y «Guardar como ejemplo» en pantalla (30-11-2026; sin migración)

- **¿Por qué ha cambiado?** (`POST /analitica/metricas/{clave}/explicar`, `analitica.metricas`): botón en la ficha de la métrica certificada y en la respuesta del motor cuando es de una métrica. Compara dos periodos (por defecto 30 días y los 30 anteriores), con desglose opcional por dimensión: totales, diferencia, variación, gráfico de barras (paleta de gráficas) y tabla con el aporte de cada valor. En métricas no aditivas avisa (`analitica_cambio_no_aditivo`, traducido) y no hay aporte.
- **Guardar como ejemplo** (`POST /analitica/preguntas/{id}/ejemplo`, `analitica.catalogo`): botón en la respuesta de una conversación, con confirmación y aviso de éxito.
- Sin ruta de listado de ejemplos validados en el servidor: la lista en `/metricas/catalogo` queda pendiente de esa ruta (hecha después, ver «Motor analítico F5b»). Textos es/en/zh en el grupo `analitica`. Sin probar: tests en `frontend/src/__tests__/motorAnaliticoPantallas.test.ts` (se ejecutan en la prueba general).

## Pantallas de Documentos (30-11-2026, F3 del gestor documental; sin migración)

- **`/documents` rehecha** («Documentos»): explorador con árbol de carpetas (crear, ajustar —tipo por defecto, clasificación, retención, heredar o no—, permisos con excepción y caducidad, mover, a la papelera), lista o rejilla con filtros (tipo, clasificación efectiva, estado de la versión, etiquetas, vinculado con proyecto o cliente), búsqueda por título y **en el contenido** (híbrida, con cita) y acciones masivas (mover, clasificar, a la papelera). Manual: README §18.5; técnico: [docs/DOCUMENTOS.md](docs/DOCUMENTOS.md) §25.
- **Ficha del documento**: vista previa que abre la página citada, versiones con estados (enviar a aprobación, aprobar/rechazar —quien subió la versión no puede: separación de funciones—, retirar), metadatos con el formulario del tipo, clasificación propia frente a la efectiva, «quién puede ver esto y por qué», enlaces, revisión periódica, retención y disposición, reindexar, historial de auditoría (con `empresa.administrar`) y preguntar solo a ese documento. El resumen con IA se desactiva, con su aviso, si la clasificación no deja enviarlo a una IA externa.
- **Papelera** (mía y de la empresa) con restaurar, borrar del todo y vaciar (respeta el bloqueo legal).
- **Preguntar a los documentos** (capacidad `conocimiento.preguntar`): chat con las piezas comunes; cada respuesta con sus citas, que abren el documento en la página y el párrafo citados.
- **Configuración › Empresa y marca › Documentos** (`documentos.gestionar`): papelera, clasificación por defecto y tope para la IA externa; tipos documentales con sus campos (es/en/zh), retención, disposición, aprobación y revisión; tipo por defecto de cada carpeta.
- **Puede notarse**: la pestaña Documentos de proyecto, ticket y tarea es ahora el mismo explorador (sin árbol) y **el cliente tiene la suya** (su carpeta); `/documents` pide `documentos.ver` (antes `colaboracion.ver`; los dos son del personal interno). Se retiran `DocumentsPanel` y la pantalla antigua.
- Textos es/en/zh (bloque `documentos`, 438 claves). `comprobarChatUnico` vigila el panel de preguntas. Sin probar: tests en `frontend/src/__tests__/gestorDocumentalPantallas.test.tsx` (se ejecutan en la prueba general).

## Migración 224 (30-11-2026): índice de documentos y preguntas con cita (F2 del gestor documental)

- **Buscar y preguntar a los documentos** (backend; la pantalla llega en F3): cada versión vigente se indexa sola al subirla (PDF con OCR de páginas escaneadas, Word con `python-docx`, Excel, PowerPoint, OpenDocument, HTML y texto) en fragmentos que saben su página, párrafo u hoja. `GET /api/v1/conocimiento/buscar` (búsqueda híbrida: texto completo y vectores) y `POST /api/v1/conocimiento/preguntar` (respuesta con **cita exacta**: documento, versión, página o párrafo; o «no tengo información suficiente»). Manual: [docs/DOCUMENTOS.md](docs/DOCUMENTOS.md) §15-§24.
- **Mismos permisos que la pantalla, antes de ordenar**: el predicado de lectura de F1 va en la misma consulta SQL que ordena por texto o similitud; un documento que no puedes abrir nunca sale en la búsqueda, en la respuesta ni en lo que ve la IA.
- **D6, puede notarse**: si las fuentes son «confidencial» o «restringido», la respuesta solo la redacta un proveedor de IA **local** (Ollama o dirección local/privada; `CONOCIMIENTO_PROVEEDORES_LOCALES`) sin respaldo a otro; sin proveedor local se dan solo los extractos con su cita. Nexus y MCP no reciben en claro lo que pasa del tope. `call_ai` gana `respaldo` y `temperature`.
- **Un único servicio de vectores** (D5, `app/services/conocimiento/vectores.py`): los 6 sitios que llamaban al modelo de frases por su cuenta (sugerencias y calidad de la KB, lecciones, KB de IA, inteligencia de incidentes y asignación semántica) pasan por él. Local por defecto; por empresa, el endpoint de vectores de un proveedor de IA (`CONOCIMIENTO_VECTORES_*`). **Puede notarse**: la KB de IA (`ai_kb_articles`) ya no guarda vectores TF-IDF (no comparables entre procesos): sin el modelo de frases, su búsqueda por vector queda vacía.
- **pgvector (D3)**: el compose pasa a `pgvector/pgvector:pg16`; `setup.sh`/`setup.bat` dicen el estado (`scripts/estado_pgvector.py`) y `python -m app.db.rls` lo activa en una base que cambie de imagen. **Al pasar de `postgres:16-alpine`: `REINDEX DATABASE`** ([docs/DESPLIEGUE.md](docs/DESPLIEGUE.md) §F). Sin pgvector todo funciona con texto completo.
- **Nexus, MCP y Service Desk**: herramientas `buscar_documentos` y `preguntar_documentos` (Nexus) y `search_documents` y `ask_documents` (MCP), con las capacidades de sus rutas; la sugerencia de respuesta del Service Desk vuelve a traer documentos (`doc_matches`) desde el índice.
- **Capacidad nueva** `conocimiento.preguntar` (personal interno). 7 rutas nuevas en `/api/v1/conocimiento` (3 de escritura con guarda). Tareas nuevas `conocimiento-reintentar` (cada 15 min; indexa también los documentos que ya existían) y `conocimiento-salud` (diaria). Grupo de ajustes nuevo `conocimiento` (22 ajustes). Módulo de IA nuevo `conocimiento` (proveedor por función y Gobierno de IA).
- **GRC**: auditoría encadenada de cada búsqueda y pregunta con sus citas (sin el texto), retención y bloqueo legal de fragmentos retirados y preguntas, RGPD (copia y supresión incluyen las preguntas). Ningún proceso BPM cambia.
- **Migración `224_indice_de_conocimiento`** (tras `223_retira_gestor_externo`): tablas `conocimiento_fragmentos`, `conocimiento_indexados` y `conocimiento_preguntas` (empresa obligatoria, RLS); en PostgreSQL, tsvector generado con índice GIN y, si está la extensión, columna `embedding_vec`. Sin probar: la prueba general sigue pendiente (`tests/test_indice_de_conocimiento_f2.py`).

## Cierre del motor analítico (30-11-2026, F6): procesos BPM, cumplimiento, despliegue y vigilantes

- **Todas las fases del motor están escritas** (F0 a F6; manual en [docs/MOTOR_ANALITICO.md](docs/MOTOR_ANALITICO.md), §16). Sin probar: la prueba general es obligatoria antes de subir.
- **BPM**: procesos nuevos «Certificación de métricas» (`metric_certification`: propuesta, ensayo, revisión de negocio, certificación por un administrador distinto del autor, publicada, revisión periódica, retirada) y «Revisión de preguntas analíticas» (`analytics_question_review`); «Revisión Data Governance» incluye la sensibilidad de columnas. 64 procesos sembrados, 48 lineales, textos es/en/zh.
- **Informe de cumplimiento**: tres controles nuevos `analytics_*` (recibos firmados, certificación con separación de funciones, auditoría de preguntas con columnas sensibles y tope de gasto de IA). En Certificaciones, el control «Enmascaramiento de datos» se mide con ellos (medida `analitica_gobernada`).
- **Despliegue**: [docs/DESPLIEGUE.md](docs/DESPLIEGUE.md) §E (rol de solo lectura `contecflow_analitica`, clave de firma de recibos y su rotación, almacén DuckDB por empresa). `setup.sh`, `setup.bat` y `setup docker` generan `ANALITICA_CLAVE_FIRMA` en `.env` si falta (`scripts/clave_de_recibos.py`; guarda el `.env` en tus copias) y el compose monta el volumen `contecflow_analitica_data` en la API y el worker (antes el almacén caía en una carpeta temporal del contenedor).
- **Vigilantes**: `tests/test_motor_analitico_f6.py` (las piezas de BI retiradas no vuelven; toda métrica con textos es/en/zh) y `comprobarChatUnico` vigila también la respuesta del motor y las piezas retiradas.
- **README**: la cabeza de Alembic es `224_indice_de_conocimiento` (176 revisiones; el README decía la 205).

## Migración 223 (30-11-2026): se retira el conector con el gestor documental externo (F0 del gestor documental)

- **Fuera el conector, entero**: su servicio (`app/services/conectores/`), las 15 rutas `/api/v1/conectores/*`, los 8 ajustes de Config. dinámica y de `Settings` (`CONECTOR_*` y los del producto externo), la credencial de Ajustes → Integraciones y su prueba de conexión, la sonda de capacidades, la entrada ABAC, 7 códigos de error (`conector_*` propios y `ficha_sin_documentos_*`), la tarea diaria `purgar-registro-de-conectores`, el tipo de retención `connector_calls`, el panel «Conectores de la casa» de Ajustes, el panel de documentos de las fichas (ticket, proyecto, contrato, artículo, lección, gasto, presupuesto), el grupo de documentos de la búsqueda y los textos es/en/zh. Las sugerencias de respuesta del Service Desk ya no traen documentos externos (los vuelve a dar el índice común, F2). La pestaña Documentos de un proyecto usa el panel de documentos propio.
- **Migración `223_retira_gestor_externo`** (tras `222_gestor_documental`): borra las credenciales guardadas, los 8 ajustes guardados, la política de retención y los bloqueos legales del tipo `connector_calls` y la tabla `conector_llamadas`; idempotente y sin deshacer. **No toca la auditoría encadenada** (`audit_logs`): sus entradas pasadas que nombran al conector se conservan para no romper la cadena de huellas. `enlaces_documentales` y `carpetas_documentales` se quedan, sin servicio y sin filas reales, hasta que la F1 las sustituya.
- Nunca se dio de alta una aplicación real: no se pierde ningún dato. Documentos de contecflow pasa a ser el gestor (opción B, `docs/propuestas/GESTOR_DOCUMENTAL.md`). Sin probar: la prueba general sigue pendiente.

## Migración 222 (30-11-2026): gestor documental F1 (carpetas con permisos heredados, tipos, papelera, estados de versión, clasificación)

- **Documentos pasa a ser un gestor documental** (backend; la pantalla nueva llega en F3): árbol de carpetas por empresa (raíz, «Proyectos» y «Clientes» con una carpeta por ficha), permisos por carpeta que se heredan con excepciones (denegar, cortar la herencia) y el equipo como sujeto nuevo, tipos documentales por empresa con metadatos propios (nombres y campos en es/en/zh) que sustituyen a la categoría fija, versiones con estado (borrador, en aprobación, vigente, obsoleta) aprobadas con los flujos de siempre y **sin que las apruebe quien las subió o envió**, revisión periódica por tipo, papelera con restauración y purga a los `DOCUMENTOS_PAPELERA_DIAS` (30), retención por tipo y carpeta con disposición (papelera, decisión de la dirección o conservar), enlaces con fichas (D13) y huella SHA-256 por versión. Manual técnico: [docs/DOCUMENTOS.md](docs/DOCUMENTOS.md); uso: README §18.5.
- **Clasificación de la información** (D6): público, interno (por defecto, `DOCUMENTOS_CLASIFICACION_POR_DEFECTO`), confidencial y restringido; vale la más alta del documento, su carpeta y su tipo. **Puede notarse**: el resumen con IA de un documento por encima de `CONOCIMIENTO_MAX_CLASIF_EXTERNA` («interno») responde 409 `documento_clasificacion_impide_ia`; un documento restringido ya no lo ve la dirección ni el proyecto sin concesión expresa.
- **Puede notarse en la lista**: la lista de documentos aplica la misma regla que la ficha (antes un no-administrador solo veía en la lista lo suyo y lo concedido a su persona, aunque pudiera abrir los de su proyecto o los concedidos a su rol o departamento). Lo que está en la papelera no sale en la lista ni en la ficha (404).
- **Bloqueo legal**: cubre la papelera y se puede poner por carpeta (toda su rama) o por tipo documental; la purga y la disposición lo respetan y el borrado venga de donde venga también.
- **Capacidades nuevas**: `documentos.ver` (personal interno), `documentos.gestionar` (dirección y PM), `documentos.administrar` (dirección). 33 rutas nuevas en `/api/v1/documents` (24 de escritura). Tareas nuevas `documentos_disposicion`, `documentos_purgar_papelera`, `documentos_revision_periodica` (diarias, por empresa). Enganches para el índice de conocimiento (F2): eventos tras confirmar y `estado_indice`.
- **GRC**: auditoría encadenada de cada acción, RGPD (la copia incluye documentos creados, versiones, permisos y accesos; la supresión quita los permisos personales), BPM: «Aprobación de documento» revisado y dos procesos nuevos, «Revisión periódica de documento» y «Disposición al fin de la retención» (es/en/zh).
- **Migración `222_gestor_documental`** (tras `221_informes_y_programas_unicos`; detrás va la 223 de F0): tablas `documentos_tipos`, `documentos_carpetas`, `documentos_permisos`, `documentos_enlaces` (empresa obligatoria, RLS, únicos por empresa) y columnas nuevas en `documents`, `document_versions` y `document_permissions`. Pone los documentos existentes en el árbol (proyecto, cliente o raíz), siembra los 8 tipos de la categoría, da estado a las versiones (la última vigente, las anteriores obsoletas), copia las 5 fichas enlazadas a `documentos_enlaces` y **no crea permisos nuevos**: nadie ve más que antes. Idempotente; deshacer quita lo nuevo.

## Migración 221 (24-11-2026, hecha el 30-11-2026): un solo constructor de informes y una sola tabla de programas (cierre de F5 del motor analítico)

- **Un solo constructor de informes** (`/informes`; `/report-builder` lleva ahí una versión): un informe es una lista de métricas del catálogo del motor, con las mismas cifras que BI, Nexus, alertas y paneles, auditado y con recibo por métrica. Sustituye al constructor de entidades, a los presets de BI («v2» y «avanzado», que no devolvían datos) y al catálogo de informes de facturación. 24 informes de sistema con los ids de siempre. **Cambio de función**: desaparece el listado de filas de entidades con columnas sueltas (para eso, Exportación de datos o el SQL del motor). Rutas nuevas `/api/v1/analitica/informes*` (7); retiradas `/reports/*`, `/bi/reports/v2/*`, `/bi/intelligence/reports/*` y `/billing-reports/report-catalog/*` (31).
- **Una sola tabla de programas**: las entregas programadas de BI se guardan en `scheduled_reports` como los informes programados (antes, JSON en ajustes) y salen del mismo envío cada hora. `/api/v1/bi/delivery/schedules*` no cambia de forma; `report_preset_id` admite los ids de siempre.
- **Procesos sin persona sobre el motor**: alertas, envíos programados y narrativa usan una identidad de sistema de la empresa (solo métricas certificadas, nunca datos salariales ni personales, auditada como «Sistema · proceso»). Las **alertas inteligentes** pueden vigilar métricas declarativas certificadas. La **narrativa ejecutiva** sale del catálogo (ya no habla de margen medio ni de riesgos altos).
- **Paneles**: una sola colaboración (`/bi/collaboration/*`, con «me gusta»; retirado `/bi/collab/*`), Excel/PowerPoint de paneles por el exportador único (`/bi/export/*` pide ahora `bi.gestionar` y `exportar.usar`), un solo versionado de datos (`/bi/versioning/*`, con `bi.administrar`; retirado `/bi/platform/versioning/*`). Teselas de Proyectos, Mi trabajo y Service desk con la cifra del catálogo y su origen.
- **NexusAssist**: conmutador «Preguntar a los datos».
- **Migración `221_informes_y_programas_unicos`** (tras `220_acceso_de_superadmin`): columnas nuevas en `report_definitions` y `scheduled_reports`; copia idempotente de entregas, presets, plantillas y diseños, plantillas por persona y definiciones de facturación a informes y programas (las que no tienen equivalente exacto quedan marcadas «Revisar»); borra las claves de ajustes copiadas y las reglas sin uso de la entrega condicional. Deshacer quita las columnas. Manual: [docs/MOTOR_ANALITICO.md §15](docs/MOTOR_ANALITICO.md).

## Migración 220 (24-11-2026, hecha el 30-11-2026): el superadmin elige empresa y sus lecturas quedan registradas

- **El superadmin ya no ve todas las empresas a la vez**: para ver o cambiar datos de una empresa la elige en la cabecera, con **motivo obligatorio y duración** (por defecto 60 min, tope 480; `SUPERADMIN_ACCESS_DEFAULT_MINUTES`, `SUPERADMIN_ACCESS_MAX_MINUTES`). Su sesión queda filtrada a esa empresa como la de cualquier usuario suyo, con su propia identidad, y arriba se ve «Estás viendo la empresa X hasta las HH:MM» con «Cambiar» y «Salir». Cambiar o salir vacía lo de la empresa anterior y vuelve al inicio. **Puede notarse**: sin empresa elegida, las pantallas de datos responden 409 `empresa_requerida` y se abre la elección; sin filtro quedan solo las rutas de plataforma (`/auth`, `/plataforma`, `/organizations`, `/ws/notifications/stats`). Una clave de API de un superadmin trabaja en la empresa en la que se creó. «Entrar como» un usuario no cambia.
- **Elegir, cambiar, salir y caducar quedan en la auditoría de la empresa y en la de la plataforma** (`SUPERADMIN_EMPRESA_ELEGIDA`, `_SALIDA`, `_CADUCADA`), con el motivo. `SUPERADMIN_ACTION` lleva la empresa elegida.
- **Registro agregado de lecturas del superadmin**: una entrada `SUPERADMIN_READ` por superadmin, empresa, grupo de ruta y franja (por defecto 1 h), con el recuento, en la auditoría de la empresa leída (la ve su administración). Fuera las rutas de plataforma y de sondeo. Franja, grupo y exclusiones en Configuración › Sistema › Config. dinámica › `tenants` (`SUPERADMIN_READS_*`, solo el superadmin). Tarea nueva `volcar_lecturas_de_superadmin` (cada 15 min, por empresa).
- **Informe de cumplimiento**: control nuevo «Acceso privilegiado de la plataforma» (`platform_privileged_access`). **BPM**: proceso nuevo «Acceso del superadmin a los datos de una empresa» (`superadmin_company_access`, es/en/zh).
- **Migración `220_acceso_de_superadmin`** (tras `219_catalogo_unico_bi`): tablas `accesos_de_superadmin` y `lecturas_de_superadmin`, con empresa obligatoria y RLS. Sin datos que migrar. Detalle: [docs/seguridad/multitenant.md](docs/seguridad/multitenant.md) §7.

## Migración 219 (24-11-2026, hecha el 29-11-2026): motor analítico F5, una sola pieza por función en BI

- **Catálogo único de métricas por empresa**: las 110 métricas del explorador de Informes y las 133 de las alertas inteligentes entran en el catálogo del motor (`/metricas`) con sus textos en castellano, inglés y chino, junto a las declarativas. Se certifican y se retiran igual; una métrica retirada desaparece también de Informes y de las alertas. Misma cifra en BI, alertas, motor y Nexus. Las 4 métricas registradas dos veces quedan en una (sin cambio de cifra).
- **Datos salariales y personales por permiso**: coste por persona, perfiles de coste y series de coste exigen `costes.ver`; ausencias por persona, evaluaciones y sobrecarga, `analitica.datos_personales` (en el motor, Informes, `GET /analytics/query/{id}` —responde 403 `metrica_no_disponible`— y la lista de métricas de alerta). **Cambio de comportamiento**: quien antes veía esas métricas en Informes sin el permiso deja de verlas.
- **Alertas sobre el catálogo**: las reglas aceptan la clave del catálogo (`serie_<clave>`) o la de siempre; las reglas sobre una métrica retirada no se evalúan.
- **Un solo exportador** (CSV con BOM, XLSX, PDF con marca, fórmulas neutralizadas) para Exportación de datos, Constructor de informes, recursos y entregas de BI; nueva `POST /api/v1/analitica/metricas/{clave}/exportar?formato=csv|xlsx|pdf` (`exportar.usar`, auditada, con recibo).
- **Un solo motor de envíos programados**: `run-scheduled-reports` (cada hora) envía también las entregas de BI; retirado el beat `bi-scheduled-delivery`. **Retirada la «entrega condicional»** (`/bi/delivery/rules*`, 5 rutas; nunca enviaba nada): «enviar solo si cambia» es una opción de las entregas.
- **Sensibilidad de campo de Gobierno del dato** = la de la capa semántica (`/metricas/catalogo`).
- **Retirado el Explorador de datos** (`/data-explorer`, `/bi/explore` y `/bi/analytics` llevan a `/preguntar` durante una versión) y el widget de Ask-the-Data del panel ejecutivo.
- **Migración `219_catalogo_unico_bi`** (tras `218_retira_ask_data`): columna `analitica_metricas.capacidad_requerida` (rellenada en las métricas de semilla) y traslado de la sensibilidad de campo guardada en `bi.governance.field_sensitivity` a la capa semántica cuando el campo es una columna suya. Idempotente; deshacer quita la columna. Manual: [docs/MOTOR_ANALITICO.md §14](docs/MOTOR_ANALITICO.md).

## Migración 218 (24-11-2026, hecha el 29-11-2026): motor analítico F4, Nexus y MCP sobre el motor y retirada de Ask-the-Data

- **Nexus responde las cifras con el motor analítico**: herramientas nuevas `consultar_metrica` (sin clave, el catálogo), `preguntar_datos` (pregunta en lenguaje natural, con aclaración) y `explicar_cambio`, de solo lectura, con la capacidad de su ruta (`analitica.metricas` / `analitica.preguntar`). Cada consulta queda auditada con canal `nexus`, con recibo firmado, y la respuesta cita métrica, versión, motor y recibo. NexusAssist responde con el motor si el chat se manda con `context_type: "analitica"` (la conversación del motor viaja en `context_id`; la respuesta trae `analitica` con filas, gráfico, confianza y recibo).
- **La misma cifra en Nexus y en BI**: `get_dashboard_summary` (proyectos activos, tickets sin cerrar, horas de la semana, pipeline ponderado), `get_budget_status` (horas), `get_profitability` (margen, ahora del periodo de BI: los últimos 12 meses) y `get_pipeline` (ponderado de todas las oportunidades de las etapas pedidas, no solo de las listadas) leen las métricas del catálogo. Si el catálogo no la sirve (métrica retirada, sin certificar para quien no edita el catálogo…), responden con su cálculo de siempre y lo dicen en `origen`.
- **MCP**: `list_metrics`, `query_metric`, `ask_data` y `explain_metric_change` (canal `mcp`, misma capacidad que su ruta). Las tres de Nexus no se ofrecen por MCP.
- **Retirado Ask-the-Data**: el servicio, la memoria, el banco de preguntas, la verificación y los valores reales; las rutas `/analytics/ask/conversations*` y `/analytics/ask/examples*`; los ajustes `ASK_DATA_*` (y sus valores guardados); la función de IA `ask_the_data` (su ruta «Por función» pasa a `analitica`). **`POST /analytics/ask` queda como alias durante una versión** (responde el motor con la forma de antes y las cabeceras `Deprecation` y `Link` hacia `POST /api/v1/analitica/preguntar`); `GET /analytics/query/{clave}` atiende además las métricas del motor (alias de `POST /analitica/metricas/{clave}/consultar`).
- **Retirado el almacén OLAP compartido entre empresas y su carga nocturna** (`olap-nightly-etl`, `/analytics/olap/status` y `/olap/refresh`): los KPI de `/analytics/olap/*`, el PDF ejecutivo y la narrativa van siempre a PostgreSQL, sin el desfase de hasta 24 h. Queda el almacén DuckDB **por empresa** del motor (D1). El fichero `olap.duckdb` antiguo se puede borrar a mano; `DUCKDB_PATH` solo sirve ya de carpeta base del almacén si `ANALITICA_ALMACEN_DIR` está vacío. La supresión RGPD pide la recarga completa del almacén de cada empresa de la persona.
- **Retirados los dos constructores visuales de consultas** (`/bi/query-builder/*` y `/bi/intelligence/query-builder/*`, con sus consultas y plantillas guardadas): los sustituye la consulta gobernada de métricas.
- **Previsión y anomalías en un solo cálculo** (`app/services/analitica/explicar/proyeccion.py` y `anomalias.py`), que usan `/bi/forecasting`, `/bi/anomaly` y la inteligencia de BI; nuevas `POST /analitica/metricas/{clave}/proyectar` y `/anomalias` (auditadas, con recibo).
- **Migración `218_retira_ask_data`** (tras `217_cierres_multitenant`): vuelve a copiar lo que faltase de `ask_data_*` al motor y **para sin borrar nada** si alguna fila con empresa no tiene gemela; pasa bloqueos legales y políticas de retención de `ask_data_conversations` a `analitica_conversaciones`; borra los ajustes y consultas guardadas retirados y las tablas `ask_data_examples`, `ask_data_conversations` y `ask_data_turns`. Deshacer recrea las tablas vacías. Manual: [docs/MOTOR_ANALITICO.md §13](docs/MOTOR_ANALITICO.md).

## Migración 217 (24-11-2026, hecha el 29-11-2026): cierres del aislamiento entre empresas

- **Identificadores que enrutan datos hacia una empresa, únicos y con prueba de propiedad**: la dirección de soporte, el workspace de Slack, el tenant de Teams, los números de Twilio y WhatsApp y el dominio propio del portal ya no se pueden guardar si otra empresa declara el mismo valor (409 `identificador_ya_reclamado`). Cada uno se puede verificar (código por correo, código escrito al bot, consulta a la cuenta propia del proveedor o registro TXT) y, si dos empresas declaran el mismo, se entrega a la única que lo ha verificado (si ninguna, a ninguna, también el portal por dominio, que antes caía en cualquiera). Configuración › Integraciones › Credenciales enseña cada identificador, su verificación y el aviso de conflicto. Puede notarse: guardar un identificador que ya usa otra empresa da error y pide verificarlo.
- **El bot de Teams ya no reconoce a nadie por su nombre**: solo por el vínculo de su identidad de Entra ID, que cada persona crea con un código de su perfil (Perfil › Seguridad › Bot de Teams) y escribiendo al bot «vincular <código>». Puede notarse: **quien ya usaba el bot de Teams tiene que vincularse una vez**; hasta entonces el bot le explica cómo. Proceso BPM nuevo `bot_identity_link`.
- **Las conexiones en tiempo real se cortan al perder el acceso**: notificaciones, chats del portal, edición de documentos y del cuaderno y flujos de BI comprueban cada 30 s que la persona sigue activa y en la empresa; si no, se cierran (antes seguían recibiendo datos hasta colgar).
- **Enlaces públicos de estado de proyecto revocables uno a uno** (`GET /portal/share-links`, `DELETE /portal/share-links/{id}`, auditados). Puede notarse: los enlaces emitidos antes de esta versión dejan de abrir (duraban 72 h).
- **Revocar un token de BI embebido corta siempre** (antes, con más de 200 tokens vigentes, podía no hacer nada); `GET /bi/embed/tokens` los lista y la limpieza diaria `purgar_caducados_de_seguridad` borra lo caducado hace más de 30 días.
- **Filas antiguas de ajustes escritas como globales**: `scripts/asignar_filas_globales.py` las asigna a su empresa cuando se puede deducir y deja informe de todas (sin `--aplicar`, solo informa). Ejecútalo tras actualizar.
- **Migración `217_cierres_multitenant`** (tras `216_retira_conector_ext`): 5 tablas nuevas (`vinculos_de_bot`, `codigos_de_verificacion`, `identificadores_verificados`, `enlaces_de_estado_de_proyecto`, `bi_embed_tokens`) con empresa obligatoria y RLS; copia los tokens de BI embebido aún vigentes. Deshacer: borra las tablas. [docs/seguridad/multitenant.md §5-§6](docs/seguridad/multitenant.md)

## Sin migración (29-11-2026): motor analítico F3, pantallas

- **Preguntar a los datos** (`/preguntar`, `analitica.preguntar`): conversación con el motor analítico con el mismo chat que el resto (tus preguntas a la derecha, el motor a la izquierda, historial de conversaciones a la izquierda), respuesta en directo con sus fases, aclaración antes de dar un número si la pregunta es ambigua, texto, gráfico, tabla, de dónde sale el dato (PostgreSQL en directo o almacén, motivo y frescura), confianza («este número es frágil»), «Cómo se ha calculado» (el SQL solo con `analitica.catalogo` o `analitica.auditar`), recibo verificable (verificar firma y descargar) y valorar. `/ask-company` lleva aquí.
- **Métricas** (`/metricas`, `analitica.metricas`): catálogo con estado y versión, ficha, consulta gobernada con dimensiones, filtros y el selector de periodo común; crear y editar en borrador y ensayar (`analitica.catalogo`), certificar y retirar (`analitica.certificar`; nunca quien la creó). Pestaña Auditoría con todas las preguntas y consultas de la empresa (`analitica.auditar`).
- **Capa semántica** (`/metricas/catalogo`, `analitica.catalogo`): entidades y columnas con su sensibilidad (desclasificar exige `analitica.certificar`), relaciones, glosario y frescura del almacén por entidad con carga incremental o completa.
- Menú Analítica y BI con las tres entradas; textos en castellano, inglés y chino. «Data Explorer» sigue hasta que se retire en la F4 (entonces `/data-explorer` llevará a `/preguntar`). Manual: README §33.10 y `docs/MOTOR_ANALITICO.md` §12.

## Migración 215 (29-11-2026): motor analítico F2, preguntar a los datos en lenguaje natural (backend)

- **Nuevo flujo de la pregunta** en `/api/v1/analitica`: `POST /preguntar` y `/preguntar/stream` (SSE), conversaciones propias con memoria, historial, valorar, ejemplos validados y `POST /metricas/{clave}/explicar` («¿por qué ha cambiado?»). Elige una métrica certificada si la hay o escribe SQL (si la empresa lo permite, D3), siempre por la política de solo lectura; aclara antes si la pregunta es ambigua; verifica, puntúa la confianza, propone gráfico y responde en es/en/zh con recibo firmado. Sin pantallas todavía (F3). Manual: `docs/MOTOR_ANALITICO.md` §11.
- **IA de la empresa**: módulo nuevo `analitica` en Gobierno de IA (proveedor por función, interruptor, tope por persona); gasto y tokens por pregunta.
- **Ajustes nuevos (grupo `analitica`)**: `ANALITICA_GASTO_DIARIO_USD`, `ANALITICA_REINTENTOS`, `ANALITICA_UMBRAL_CLARIDAD`, `ANALITICA_MEMORIA_TURNOS`, `ANALITICA_FILAS_A_LA_IA` (0 = no se envía ningún dato al modelo) y `ANALITICA_TOKENS_MAX`; `ANALITICA_PREGUNTAS_POR_MINUTO` ya se aplica.
- Columna `respuesta` en `analitica_preguntas` (dentro de la migración 215, aún sin aplicar en ninguna instalación).

## Migración 216 (24-11-2026): retirado el conector externo de analítica (F0 del motor analítico)

- **Se retira el conector con el producto externo de analítica**: fuera su cliente y servicio, las 11 rutas `/conectores/<producto>/*`, los 4 ajustes (`*_ANALYST_ROLES`, `*_ASK_TIMEOUT_SECONDS`, `*_HANDOFF_ENABLED`, `*_EMBED_ORIGINS`), su credencial y prueba de conexión, la entrada de la CSP (backend, `vite.config.js`), las métricas incrustadas del panel BI, el botón «Pasar a…» de Pregunta a los datos y la pantalla «Preguntar a la empresa». `/ask-company` desaparece del menú y redirige a `/preguntar` (desde la F3 del motor, 29-11-2026; antes, a `/data-explorer`). El conector con el gestor documental externo siguió igual hasta su retirada (migración 223). Puede notarse: quien tuviera configurado el conector deja de verlo (sus ajustes del `.env` se ignoran).
- **Migración `216_retira_conector_ext`** (tras `215_motor_analitico`): borra las credenciales guardadas, el registro de llamadas (`conector_llamadas`) y los ajustes de ejecución guardados del conector retirado. **No toca el registro de auditoría encadenado**. Sin deshacer (los secretos no se reconstruyen).
- Test estructural `tests/test_sin_producto_de_origen.py`: falla si el nombre del producto vuelve a `app/`, `frontend/src` o `docs/`. Auditorías históricas: la mención pasa a «conector externo de analítica (retirado)». [docs/propuestas/MOTOR_ANALITICO.md §4](docs/propuestas/MOTOR_ANALITICO.md)

## Sin migración: certificar contecflow (24-11-2026, terminado el 29-11-2026)

- **Botones e iconos con una sola regla (24-11-2026)**: el tamaño de los botones lo pone el sitio donde están (32 px en filas de tabla y cabeceras de sección, igual que los botones de solo icono; 38 px en cabeceras de página, formularios, filtros, pies de diálogo y estados vacíos; 44 px solo en acceso y páginas públicas) y el icono va según el botón (14, 16 o 18 px). Desaparece el botón extrapequeño de 26 px (359 usos pasan a 32 px) y los iconos quedan en siete tamaños (antes 16, de 9 a 48 px). Los botones y enlaces propios que imitaban a los del sistema (ficha del proyecto, «Exportar Excel», «Ver todas las alertas», administración del chat, Configuración, proyectos, portal…) pasan a ser los estándar. Puede notarse: botones de filas algo más altos, iconos de botón normal de 14 a 16 px y algo más de relleno lateral en los botones.
- **Una sola tarjeta (24-11-2026)**: todas las tarjetas de la aplicación y del portal tienen el mismo fondo, borde y radio, y el relleno va por tamaño (normal 20 px, compacto 12 × 16 px, plano) en vez de los 77 rellenos distintos de antes; dentro, los bloques se separan siempre igual. Se arreglan también los contenedores que declaraban separación sin ser fila ni rejilla (botones pegados, como pasó con «Previsualizar» y «Enviar»).
- **Diálogos con tres anchos y un pie único (24-11-2026)**: los modales, los diálogos del portal y los paneles laterales dejan de tener 17 anchos distintos: `sm` 480, `md` 620 y `lg` 760 (y `xl` solo en vistas grandes); los botones van siempre abajo a la derecha, con «Cancelar» a la izquierda del principal (la acción de borrar, a la izquierda de todo).
- **Mismos radios, separaciones y colores en todas partes (24-11-2026)**: esquinas, huecos y rellenos salen de una sola escala (antes, decenas de valores sueltos: 8, 10, 14, 7, 5, 3 px…), los textos sobre botones y marcas de color siguen al tema y al acento del perfil en vez de ir en blanco fijo, y los campos usan los altos estándar. Puede notarse algo más de aire en filas y tarjetas (10 px pasan a 12, 14 a 16) y esquinas algo más redondeadas (8 px pasan a 10).
- **Etiquetas, cargas, vacíos y avisos iguales en todas partes (29-11-2026)**: las etiquetas de estado (ausencias, políticas, planificador, facturas, licencias…) son la misma pastilla con los mismos colores, y los filtros y etiquetas con aspa (informes, cambios, escalado, chat, grupos del service desk) son el chip estándar; «Cargando…» es siempre la misma rueda centrada (antes, unas 110 formas, de textos sueltos a cajas de hasta 60 px de relleno); las listas vacías muestran el aviso estándar con icono y texto en vez de una frase suelta (unas 150), y los avisos y errores dentro de una pantalla son la misma caja con icono y el color del tipo (aviso, error, información, correcto). Puede notarse: más aire en las cargas y en los vacíos dentro de tarjetas y textos de etiqueta en mayúsculas en los estados.

- **Aislamiento entre empresas, revisión de punta a punta (29-11-2026)**: una empresa ya no puede crear valores globales de catálogos y ajustes (lo que creaba sin empresa quedaba común a todas), ni cambiarlos o borrarlos (403 `valor_sistema_no_editable`, también en cambios masivos), ni guardar filas con la empresa de otra o moverlas de empresa. Arreglados además: un nombre de fichero manipulado podía escribir fuera de la carpeta de documentos y dos subidas de empresas distintas podían pisarse; el bot de Teams/Slack sin vínculo identificaba por nombre en todas las empresas (con varias, ya no identifica a nadie: vincula `TEAMS_TENANT_ID`/`SLACK_TEAM_ID`); una dirección de correo entrante declarada por dos empresas ya no es de ninguna; el buzón del Service Desk no hereda el global; las estadísticas de conexiones WebSocket son solo del superadmin; el portal ya no enseña notas internas en los hilos antiguos ni deja aprobar sin permiso; salir del portal vacía la caché (antes el siguiente cliente del mismo navegador veía lo del anterior) y el service worker ya no guarda respuestas de BI. Puede notarse: un administrador de empresa que intente editar un valor de fábrica recibe el aviso de crear uno propio. [docs/seguridad/multitenant.md](docs/seguridad/multitenant.md)
- **Proceso de versión** (manual, sin hooks ni CI): `setup.bat release` / `./setup.sh release` / `make release`. Quien revisa (no puede ser autor, coautor ni quien confirmó ningún commit de la versión: se comprueba con `git log`) registra `versiones/revisiones/<v>.json` con `release revisar`; `release <v>` exige esa revisión aprobada y sin cambios posteriores, genera los SBOM CycloneDX JSON de backend y frontend, pasa pip-audit y npm audit (bloquean salvo `--aceptar-riesgo "motivo"`) y ruff S informativo, empaqueta el código, escribe el manifiesto con SHA-256 y crea la etiqueta (`git tag -s` si hay clave; si no, avisa). `release verificar` comprueba firma y huellas. Herramientas en `requirements-release.txt`. [docs/seguridad/ciclo_de_desarrollo_seguro.md](docs/seguridad/ciclo_de_desarrollo_seguro.md) · [docs/DESPLIEGUE.md §D](docs/DESPLIEGUE.md)
- **Programa «contecflow como proveedor»** en Certificaciones › Programas (botón, o `POST /api/v1/certificaciones/programas/contecflow`, idempotente): ISO 27001, TISAX AL2/AL3, NIS2, IEC 62443-4-1 y el marco **SOC 1 tipo II** con objetivos de control propios; declaración de aplicabilidad inicial justificada, evidencia automática de la cobertura del producto (enlace al código o documento con su SHA-256) y una tarea por carencia pendiente. [docs/CERTIFICACIONES.md §14](docs/CERTIFICACIONES.md)
- **Exportación del registro de auditoría a un SIEM**: `GET /api/v1/enterprise/audit-log/siem?formato=ecs|cef`, incremental por `seq` (`X-Ultimo-Seq`), sin valores antiguos/nuevos (RGPD), auditada.
- **Registro de las acciones del superadmin**: cada petición que modifica queda en la auditoría (`SUPERADMIN_ACTION`), aunque falle.
- **Aviso de seguridad a clientes**: `SECURITY.md`, registro `docs/seguridad/avisos_de_seguridad.md` y `POST /api/v1/certificaciones/contecflow/avisos-seguridad` (superadmin) a los administradores de todas las empresas.
- Arreglo: las medidas automáticas de recertificación, proveedores, CMDB, vulnerabilidades, CAB e incidentes no se calculaban (sangrado en `programas._medida`).
- BPM: proceso `product_release` (versión del producto: revisión independiente → SBOM → firma → despliegue).

## Migración 214 (24-11-2026)

- **Grabación de llamadas con clientes, con aviso y consentimiento** (214): activable por empresa (apagada por defecto) en Configuración › Portal › Chat del portal, con transcripción, días de retención y texto del aviso. Solo el operador propone; el cliente consiente en su pantalla (o no), todos ven «Grabando» y puede retirarlo (la grabación se para). Cada consentimiento queda como evidencia (tabla `portal_call_recording_consents`: quién, cuándo, llamada, texto y su huella, idioma, IP). Reutiliza la grabación y la transcripción del chat interno y el asistente de reuniones. Auditoría, retención y bloqueo legal, RGPD. Los 409 `portal_llamada_no_se_graba` pasan a `portal_grabacion_desactivada` y `portal_grabacion_sin_consentimiento`. [docs/portal/CHAT_DEL_PORTAL.md §12](docs/portal/CHAT_DEL_PORTAL.md)
- **Conversaciones de ejemplo en la demo**: chat interno y los tres chats del portal con imagen, reacciones, cita, edición, conversación formal con supervisión y chat en vivo con traspaso y ticket (`app/db/seed_parts/chats_demo.py`, idempotente; lo carga `setup demo`). [docs/portal/CHAT_DEL_PORTAL.md §13](docs/portal/CHAT_DEL_PORTAL.md)

## Migraciones 204–212 (24-11-2026)

- **Empresa obligatoria** (208): `organization_id` NOT NULL en 463 tablas (21 exceptuadas y justificadas). Lo que no trae empresa la hereda de su proyecto, ticket o usuario; si no se puede, error con código. Correo del portal único **por empresa**: si una persona tiene cuenta en varias, elige empresa al entrar. [docs/seguridad/empresa_obligatoria.md](docs/seguridad/empresa_obligatoria.md)
- **Chats del portal al nivel del chat interno** (209–211): conversaciones formales, pestaña «Chat» y chat en vivo de Soporte con adjuntos validados, emojis, reacciones, citas, edición y borrado con rastro, «escribiendo…» y «leído». Llamadas y vídeo **solo iniciadas por el operador**, sin grabación con clientes. Un solo chat: las mismas piezas en el interno y en el portal. [docs/portal/CHAT_DEL_PORTAL.md](docs/portal/CHAT_DEL_PORTAL.md)
- **Certificaciones y cumplimiento continuo** (212 y 213): TISAX, NIS2, ISO 27001, SOX, J-SOX e IEC 62443 con biblioteca única de controles, plantillas de proyecto completas, evidencias, auditorías, auditores y certificados. [docs/propuestas/CERTIFICACIONES.md](docs/propuestas/CERTIFICACIONES.md) · [docs/CERTIFICACIONES_CONTENIDO.md](docs/CERTIFICACIONES_CONTENIDO.md) · [docs/CERTIFICACIONES.md](docs/CERTIFICACIONES.md)
  - 21 tablas `cert_*` (organization_id obligatorio, únicos por empresa); la 213 añade `cert_correspondencias.id_semilla` (corregir ids al importar el texto con licencia sin perder enlaces).
  - Biblioteca sembrada por empresa desde `app/data/certificaciones/` (validada, idempotente, puesta al día al arrancar); ISO 27001 y SOC 2 del GRC entran en ella y sus evidencias se enlazan sin copiarlas.
  - Programa desde plantilla: proyecto con tareas RACI (solo lo que aplica según el alcance; las sucesoras heredan dependencias), declaración de aplicabilidad, enlaces tarea↔control y documentos con aprobación.
  - Matriz control × norma × sede × estado, pruebas SOX, cumplimiento continuo (medidas automáticas con evidencia firmada), evidencias sobre Documentos con caducidad, auditorías, hallazgos y CAPA (tareas), auditores y empresas colaboradoras con acceso temporal de solo lectura (`/auditor/:token`, todo registrado), certificados con su ciclo y avisos, incidentes NIS2 con relojes de 24 h / 72 h / 1 mes, proveedores críticos y paquete del auditor firmado (Ed25519).
  - Capacidades `certificaciones.ver|gestionar|auditar|administrar`; SoD (implanta/evalúa, implanta/prueba, corrige/cierra, hace/verifica); auditoría, retención y bloqueo legal, RGPD de auditores externos; Configuración › Seguridad y GRC › Certificaciones; procesos BPM `cert_program`, `cert_audit_capa`, `nis2_incident`; trabajos `cert-vencimientos` y `cert-nis2-relojes`.
- **Salud del cliente** con un único cálculo y datos reales; NPS real (−100 a 100) en BI. README §27.4.
- **Diseño estándar**: campos con la etiqueta del kit (~1.200 migrados), `SelectorDeContexto` para el contexto de cada pantalla, desplegables de ancho común, un solo color para los campos sin rellenar (`--texto-campo-vacio`) y vigilantes que impiden volver atrás. [docs/GUIA_DE_DISENO.md](docs/GUIA_DE_DISENO.md)
- **Avisos de configuración y contadores iguales en toda la aplicación**: los enlaces a Configuración desde otras pantallas solo salen a quien puede configurar esa sección (al resto, «Pídeselo a tu administrador»), y la campana, la bandeja y el chat de la barra superior y del portal muestran los pendientes igual: el botón toma el color y el número va al lado. [docs/GUIA_DE_DISENO.md §8.10-§8.11](docs/GUIA_DE_DISENO.md)
- **Cabeceras de página iguales en toda la aplicación**: todas las pantallas del operador llevan la cabecera estándar (icono, título, subtítulo, acciones a la derecha y «Exportar Excel» si hay lista), también la ficha del proyecto y la administración del chat, con la misma separación hasta el contenido y hasta las pestañas. Una pantalla dentro de Configuración se presenta como sección (título de la sección, sin repetir la cabecera ni un segundo «Exportar Excel»), y dentro de una pestaña (Tiempo, ficha del proyecto) solo deja sus botones. El portal de clientes usa su cabecera propia, igual en todas las secciones. [docs/GUIA_DE_DISENO.md §7.1](docs/GUIA_DE_DISENO.md)
- **Todo traducido**: la biblioteca de Certificaciones (marcos, controles, plantillas y esqueletos de documentos) se ve en inglés y chino, y un programa generado desde plantilla sale en el idioma de quien lo genera; los niveles ya no salen como claves (`anexo_a`, `itgc`). El cliente manda el idioma de la interfaz en la cabecera `X-Idioma` (añadida a CORS). Vigilante `npm run check:i18n:traducido`. [docs/CERTIFICACIONES_CONTENIDO.md §9](docs/CERTIFICACIONES_CONTENIDO.md) · [docs/GUIA_DE_DISENO.md §10.1](docs/GUIA_DE_DISENO.md)
- Calidad: `setup test-postgres`, `setup cobertura` y `setup lint-css` (manuales, sin CI ni hooks).
- Roles de sistema sembrados al arrancar en todas las empresas; catálogo BPM sembrado puesto al día al arrancar.

## Migraciones 199–203 (23-11-2026)

- **«Del ticket al PR»** (203): un agente de código propone el arreglo de un ticket como pull request, en un contenedor aislado y con aprobación humana. Módulo opcional por empresa, apagado por defecto. [docs/integraciones/TICKET_A_PR.md](docs/integraciones/TICKET_A_PR.md)
- **Servidor MCP para agentes de código** (OpenCode, Claude Code): credenciales delegadas `mcp:read` / `mcp:write`, apagado por defecto. [docs/integraciones/MCP.md](docs/integraciones/MCP.md)
- **Mi cuaderno** (202): notas personales tipo OneNote, privadas por defecto, con compartición, plantillas, IA y voz. [docs/CUADERNO.md](docs/CUADERNO.md)
- **Políticas de cuenta por empresa** (199): contraseñas, bloqueo, MFA obligatorio, inactividad, restricciones por IP, revocación al desactivar y restablecimiento de contraseña del portal. [docs/seguridad/politicas_de_cuenta.md](docs/seguridad/politicas_de_cuenta.md)
- **Cadena de colaboración con HMAC y un solo cronómetro por persona** (201); esquema pendiente de la auditoría del 22-11-2026 (200).
- Seguridad de entrada y salida (SSRF, correo con IP fijada, subidas), rutas anónimas con contexto de empresa cerrado y registro de auditoría de solo añadir.
- Documentación: el README pasa a ser el manual completo en castellano; la lista de ajustes sale a [docs/REFERENCIA_DE_AJUSTES.md](docs/REFERENCIA_DE_AJUSTES.md); se retiran los informes históricos.

## Migraciones 189–198 (19 a 22-11-2026)

- **Clientes internos** (193): showback, chargeback, portal «Mi departamento» y servicios compartidos. [docs/CLIENTES_INTERNOS.md](docs/CLIENTES_INTERNOS.md)
- **Flujo de demanda configurable** (195). [docs/FLUJO_DE_DEMANDA.md](docs/FLUJO_DE_DEMANDA.md)
- **Proveedores y externalización** (189) y **portal del proveedor** con aprobación por importe y fuentes de medición (191). [docs/PROVEEDORES_Y_EXTERNALIZACION.md](docs/PROVEEDORES_Y_EXTERNALIZACION.md)
- **CMDB de software, composición y vulnerabilidades**, con índice de riesgo. [docs/CMDB_SOFTWARE_Y_VULNERABILIDADES.md](docs/CMDB_SOFTWARE_Y_VULNERABILIDADES.md)
- **Asistente de reuniones**: Teams, Zoom, Meet, bot invitado y grabación propia. [docs/ASISTENTE_DE_REUNIONES.md](docs/ASISTENTE_DE_REUNIONES.md)
- **Cambios estándar y portal** (198).
- **Observabilidad en Docker**: `setup docker` levanta la aplicación con Prometheus, Alertmanager y Grafana con paneles. [docs/OBSERVABILIDAD.md](docs/OBSERVABILIDAD.md)
- Matriz única de permisos por capacidades; umbrales de semáforo por métrica y empresa; todos los errores con código traducible; renovación de la sesión antes de caducar; configuración única en la pantalla Configuración.

## Migraciones 179–188 (16 a 18-11-2026)

- **Horas extra y trabajo fuera de horario** aprobados por flujos (184), activados por defecto con control «avisar».
- **Turnos en el planificador y ausencias por horas** con saldos, bolsa y reglas (180).
- **Canales en tiempo real**: hilos de Slack, adjuntos de WhatsApp, chat del portal por WebSocket.
- Ajustes por empresa leídos por empresa, roles reales e idioma de salida; marca de empresa.
- **Licencias y hardware (ALM)**: uso real por conectores, recuperación de licencias, cumplimiento y software no controlado.
- Portal de clientes en 8 idiomas; traducción en tiempo real del chat; periodo libre en informes.
- Kit de componentes común en todo el frontend (reglas de ESLint que lo imponen).

## Anteriores

- **Motor de políticas común** (165) para aprobaciones, gastos (166) y ausencias (167). [docs/APPROVAL_ENGINE.md](docs/APPROVAL_ENGINE.md)
- Multiempresa con aislamiento en la sesión y RLS de PostgreSQL; Service Desk ITSM completo; BPM; BI; IA con gobernanza.
