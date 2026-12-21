# Service Desk — manual

Cómo funciona el Service Desk de Contecflow, para quien lo usa (agentes,
responsables, administradores y clientes del portal) y para quien lo instala y
lo opera. Lo descrito aquí está en el código y tiene pruebas automáticas.
Lo que no se ha podido probar contra un sistema real se dice en cada apartado.

---

## Parte I — Uso

### 1. El ciclo de vida del ticket y sus avisos

Cada cambio de un ticket avisa a quien le toca, venga de donde venga: la
pantalla, el portal, el correo, un SMS, un flujo, una regla de escalado o la
monitorización.

| Momento | Quién recibe aviso |
|---|---|
| Se abre | El solicitante (acuse con el número) y el agente asignado; sin agente, la cola. |
| Se asigna | El agente nuevo. |
| Entra en una cola sin agente | Los miembros de la cola. |
| Un agente responde en público | El solicitante, por correo. |
| El solicitante responde | El agente y los observadores. |
| Comentario interno | El agente y los observadores. **Nunca** el solicitante. Se escribe desde el panel del ticket marcando **Nota interna** bajo la caja de comentario; el agente la ve con la etiqueta *Nota interna* y el portal del cliente no la devuelve. |
| Se resuelve | El solicitante, con el texto de la resolución. |
| Cambia de estado o de prioridad | Los observadores (la prioridad, solo en la campana). |
| SLA en riesgo o incumplido | El agente (o la cola) y los responsables de la cola. |
| Escalado | Las personas que diga la regla. |
| P1/P2 nuevo, SLA incumplido o escalado | Además, quien esté **de guardia** en la cola, también por SMS. |

Nadie recibe aviso de su propio cambio. La excepción es el acuse de recibo de
quien abre el ticket por el portal o por correo: es justo para esa persona.

Los agentes reciben siempre el aviso en la campana; el correo a agentes se
puede apagar (*Avisos → A quién se avisa*). Los textos se cambian en
**Service Desk → Configuración → Avisos**, por idioma (español e inglés), con
vista previa. Cada aviso se puede apagar y volver a su texto por defecto.

El número entre corchetes del asunto (`[INC-0042]`) se pone siempre: es lo que
hace que la respuesta del cliente vuelva al mismo ticket.

**Seguir un ticket.** En el detalle, *Seguir* te apunta como observador: recibes
sus avisos sin ser el agente.

**Resolver.** *Resolver* pide el texto de la resolución, porque es lo que recibe
el cliente en el correo.

### 2. SLA

Cada política SLA dice cuántas horas hay para responder y para resolver según
la prioridad, y **cuándo corre el reloj**:

- **24x7**: siempre.
- **Un calendario de servicio**: los de *Calendarios SLA* (menú Soporte), con
  jornada, zona horaria, días laborables y festivos. Varios clientes pueden
  compartir uno. Es el **único** calendario SLA (D-04, 30-11-2026, migración
  229): `sla_schedules`/`sla_holidays`, sin pantalla, se copiaron aquí con los
  mismos ids (columnas nuevas `is_default`, `origen` y `country` del festivo) y
  `/bookings/sla-schedules*` queda como alias (deprecated) sobre estos
  calendarios, con el cálculo del motor SLA.
  **Festivos de la empresa (D-04 residual, 30-11-2026, migración 232, decidido):**
  los de *Ajustes › calendario laboral* (`holidays`) que valen para toda la
  empresa (sin sede ni destino) cuentan como no laborables en el SLA **por
  defecto**, además de los del calendario y los «festivos generales». Cada
  calendario tiene la opción *Contar los festivos de la empresa*
  (`cuenta_festivos_empresa`, activada por defecto) para un servicio que sí
  atiende esos días. Con horario propio o sin política cuentan siempre. La
  comprobación de un día de la pantalla usa el mismo criterio
  (`company_holiday`). Código: `sla_service.festivos_de_empresa`, el mismo
  criterio que el calendario de empresa del planificador.
- **Horario propio**: jornada, días y zona de la propia política.

El reloj se para mientras el ticket está pendiente del cliente o de un tercero.
Cambiar la **urgencia o el impacto** recalcula la prioridad con la matriz y,
si cambia, los vencimientos desde la apertura (no desde ahora). Lo mismo
cualquier otro cambio de prioridad: fijarla a mano en el formulario, la acción
de escalado «subir prioridad», vincular a un incidente mayor (P1), aceptar un
triaje de IA, la sincronización con Jira y «Volver al estado anterior». Un
ticket resuelto, cerrado o cancelado no se recalcula. «Volver al estado
anterior» también suma los minutos en pausa, como cualquier reanudación.

El estado del SLA (*En plazo*, *En riesgo*, *Incumplido*, *En pausa*) se revisa
cada 5 minutos. *En riesgo* quiere decir que se ha consumido el porcentaje de
aviso (por defecto, el 70 %) **en horas del calendario**: un P1 abierto el
viernes a última hora no está en riesgo el domingo. Cada paso a *en riesgo* o a
*incumplido* avisa una sola vez.

**Qué política se aplica.** La del contrato; si no hay, la del cliente; si no,
la política por defecto. En cada política se ve qué clientes y contratos la
usan, y desde ahí se asigna.

**OLA de cada cola.** El SLA mide lo que se le promete al cliente. El OLA mide
lo que tarda **cada cola** con el ticket, y sirve para saber qué equipo lo
retiene. Se fija en *Configuración → Grupos*, en el campo *OLA (horas)*; si se
deja vacío, la cola no tiene OLA.

- El reloj arranca cuando el ticket entra en la cola, venga de donde venga: al
  abrirlo, por una regla de enrutado, por el escalado o porque alguien lo
  mueve. Si pasa a otra cola, el reloj vuelve a empezar con el OLA de la nueva.
- Corre en el calendario del SLA del ticket y no cuenta el tiempo en pausa
  dentro de esa cola.
- Al vencer, avisa **una sola vez** al agente y a los responsables (★) de la
  cola que lo tenía, aunque el ticket ya se haya movido. La plantilla del aviso
  es *OLA de la cola incumplido* (*Configuración → Avisos*), y el mismo evento
  puede arrancar un flujo (*Se incumple el OLA de su cola*).
- En el ticket se ve como *OLA · cola*, con su vencimiento.
- Cambiar las horas de una cola se aplica en la siguiente revisión, cada 5
  minutos, a los tickets que ya están en ella.
- Los tickets que ya estaban abiertos y en una cola al instalar la migración
  108 empiezan a contar desde ese momento, porque no se sabe cuándo entraron.

**UC: el plazo del proveedor.** Cuando un ticket queda *Pendiente de un
tercero*, corre el reloj del contrato de soporte del proveedor (UC). El plazo
se pone en *Licencias y activos → Contratos → Plazo del proveedor (UC,
horas)*; un contrato sin plazo no es de soporte.

- **Qué contrato.** El que se elija en el bloque SLA del ticket (*UC · contrato
  del proveedor*). Si no se elige, el del proveedor del activo de ALM enlazado
  al CI del ticket, solo si es uno: con dos contratos posibles no se adivina.
- **Cuándo corre.** Solo mientras el ticket espera al tercero: al salir de ese
  estado se para, y al volver empieza de cero. No se para con la pausa del SLA
  del cliente, porque esperar al tercero es justo lo que mide. Cuenta en el
  calendario del SLA del ticket.
- **Respuesta del proveedor.** Si el contrato tiene también *Respuesta del
  proveedor (UC, horas)*, corre ese plazo desde que se empieza a esperar. Cuando
  el proveedor contesta, el agente pulsa *El proveedor ha respondido* en el
  bloque SLA del ticket y ese reloj se para. Al volver a esperar al tercero,
  los dos plazos empiezan de cero.
- **Al vencer** cada plazo avisa una vez (campana y correo) al agente y a los
  responsables de la cola, con el proveedor y el contrato, y puede arrancar un
  flujo (*UC incumplido*). Queda como evento de SLA de tipo `uc` (resolución)
  o `uc_response` (respuesta).

### 3. Escalado

*Configuración → Escalado.* Cada regla dice **cuándo** (SLA en riesgo, SLA
incumplido, horas sin moverse, sigue sin agente, se reabre tras resolverse) y
**entonces** (avisar al jefe del agente, avisar a los responsables de la cola,
avisar a unas personas, mover a otra cola o subir la prioridad). Se puede
limitar a unas prioridades o a una cola.

Cada regla salta **una vez por ticket**. La de inactividad vuelve a saltar si el
ticket sigue parado otras tantas horas. Debajo se ven las últimas escaladas.

### 4. Correo entrante

*Configuración → Correo entrante.*

- Cada correo al buzón de soporte abre un ticket; quien escribe se reconoce
  como contacto del portal o como usuario.
- Una respuesta con `[INC-0042]` en el asunto se añade al ticket como
  comentario, sin el correo anterior citado. Si estaba resuelto, se reabre
  (salvo con `SD_REOPEN_ON_REPLY` apagado); si estaba pendiente del cliente o
  de un tercero, vuelve a curso; si estaba cerrado, se abre uno nuevo enlazado.
- Alguien ajeno que cite un número no puede comentar un ticket que no es suyo:
  se le abre uno nuevo.
- Las respuestas automáticas (fuera de oficina, rebotes, listas) se descartan,
  y el mismo correo no se procesa dos veces.
- Los adjuntos se guardan como documentos del ticket.

La pantalla tiene *Probar conexión*, *Leer ahora* y los últimos correos con lo
que se hizo con cada uno.

### 5. Peticiones del catálogo con aprobación

Un servicio del catálogo puede pedir aprobación e indica **quién aprueba**. El
ticket nace *pendiente de aprobación* y no se puede empezar, resolver ni cerrar
hasta que se decide. El aprobador recibe el aviso y lo ve en la pestaña **Por
aprobar**; también puede decidir un administrador. Quien pidió el servicio no
puede decidir sobre su propia petición, aunque sea administrador (segregación
de funciones). Aprobar libera el ticket; **rechazar pide el motivo** y cancela el
ticket. El solicitante recibe la decisión. En el portal se ve *Pendiente de
aprobación*.

### 6. Cambios

*Service Desk → Cambios*, con cuatro vistas: Lista, Calendario, Versiones y
Congelaciones.

- **Cambios estándar (23-11-2026).** Un cambio solo es estándar si referencia
  un modelo del **catálogo de cambios estándar** (*Configuración → Service desk →
  Cambios estándar*) aprobado por el CAB, vigente y cuyo alcance lo cubre; ver
  «Catálogo de cambios estándar» más abajo. El tipo lo fija el servidor.
- **Enviar al CAB.** Un cambio estándar de bajo riesgo se aprueba solo. El
  resto va al comité: los miembros de la cola configurada como CAB; en una
  emergencia, solo sus responsables. Cada miembro vota en el panel del cambio, y
  **votar en contra pide motivo**. Se aprueba al llegar al quórum (por defecto,
  mayoría) y se rechaza en cuanto ya no se puede alcanzar. Un cambio no se
  aprueba editándolo (409). Hay dos vías directas (en el panel del cambio,
  pestaña *Aprobación*, desde el 16-11-2026): un
  administrador fuera del CAB decide con `POST /sd/changes/{id}/approve`, y el
  *fast-track* de emergencia (`POST /sd/changes/{id}/cab/fast-track`,
  responsables, con aprobadores y justificación) lo pasa a emergencia y
  aprobado. En ninguna de las dos aprueba quien pidió el cambio.
- **Programar.** Solo un cambio aprobado, con inicio y fin, y fuera de las
  **congelaciones** (salvo los de emergencia).
- **Calendario.** Los cambios del mes, las versiones y las congelaciones.
  Marca los **choques**: dos cambios a la vez sobre el mismo elemento de
  configuración. Avisa, no bloquea.
- **Versiones.** Agrupan cambios que salen juntos. Una versión no se publica
  con cambios pendientes de implementar.

### 7. Monitorización y guardias

**Monitorización** (*Configuración → Monitorización*). Cada alerta del sistema
de monitorización abre una incidencia con la prioridad de su gravedad, enlazada
a su elemento de configuración. Si la alerta se repite, no abre otra: suma
avisos. Al recuperarse se anota en la incidencia, y si nadie la estaba
trabajando se resuelve sola.
Cada alerta es una fila de la bandeja común de avisos y alertas (`notifications`,
`canal = "alerta_monitorizacion"`, clase `MonitoringAlert`; 01-12-2026, D-28 resto,
migración 252: antes `sd_monitoring_alerts`, mismos ids).

**Guardias** (*Configuración → Guardias*). Calendarios por cola, con turnos.
Arriba se ve quién está de guardia ahora.

### 8. Base de conocimiento

- **Revisión (opcional).** Con la revisión activada, el autor *envía a
  revisión* y un revisor *publica* o *devuelve* con lo que hay que cambiar.
- **Portal.** Mientras el cliente escribe su petición, ve los artículos que
  podrían resolvérsela. Si uno le sirve, pulsa *Me lo ha resuelto*: no abre la
  petición y el artículo cuenta un ticket evitado.
- **Sugerencia al agente.** *Sugerir respuesta* propone un borrador con IA y
  enseña los artículos relacionados y, desde el 30-11-2026 (F2 del gestor
  documental), los **documentos que pueden resolverlo** (`doc_matches`, del
  índice de documentos, con los permisos de quien la pide y su cita: documento,
  versión y página). Al borrador solo llegan los extractos hasta el tope de
  clasificación para la IA externa (D6; docs/DOCUMENTOS.md §20). Si la IA
  no está disponible, lo dice; no inventa un borrador.
- **Una sola base e índice común (30-11-2026, F4 del gestor documental,
  migración 226).** La «KB de IA» (`ai_kb_articles`) se fusionó aquí con los
  mismos ids (`is_ai_generated`, `categoria_ia`); lo generado por IA nace en
  borrador interno y pasa por la revisión de siempre. Los artículos no tienen
  ya vector propio (`embedding`/`embedding_vec` retirados): las sugerencias al
  agente y al portal, el contexto de Nexus y el bot del portal buscan en el
  índice común (fuente `kb`) con el permiso de quien pregunta (interno: lo no
  archivado; externo: lo publicado; portal: lo publicado y público) y, si el
  índice aún no tiene un artículo, por palabras. Las abstenciones de las
  preguntas a Documentos y las respuestas valoradas como no útiles se suman a
  las **preguntas sin respuesta** (origen `indice_*`). docs/DOCUMENTOS.md §26.

### 9. Tiempo y facturación

Al registrar tiempo en un ticket se puede marcar **facturable**. Si el ticket
tiene proyecto, el tiempo pasa a los **partes** del agente con las reglas de
siempre: pertenecer al proyecto, tener tarifa, no imputar en fechas bloqueadas,
respetar los topes y redondear a medias horas. Desde los partes llega a la
factura. Si una regla lo impide, el tiempo se queda en el ticket y la pantalla
dice por qué.

### 10. Página de estado

*Configuración → Página de estado.* Componentes, su estado e incidentes
declarados. La dirección pública es `/status?org=<slug>` y hay un fragmento
para insertarla en una web. Cada organización ve solo la suya.

### 11. Flujos que arrancan solos

En el diseñador de flujos, el nodo de **Inicio** puede declarar *Arranca solo
cuando* (se crea un ticket, cambia de estado, el SLA se incumple…) y una
condición, por ejemplo `priority == p1_critical`. Ese flujo no se arranca dos
veces sobre el mismo ticket, y los cambios que hace no disparan otros flujos.
El nodo *Estado* cambia el ticket de verdad; *Notificar* avisa en la campana o
también por correo, a `$assignee`, `$group`, `$requester`, una lista de usuarios
o un rol.

### 12. Herramientas

La pestaña **Herramientas** reúne la asignación recomendada, la
auto-resolución, la correlación de alertas, el despliegue de cambios y el
asistente de llamadas. Lo que hacen, sin adornos:

- **Asignación recomendada:** por reglas ponderadas (carga, histórico,
  habilidades, guardias). No hay modelo entrenado.
- **Asistente de llamadas:** clasifica por palabras clave los turnos que llegan
  ya transcritos. No hay telefonía ni reconocimiento de voz.
- **Analítica predictiva:** estadística sobre el histórico y reglas.

### 13. CMDB y descubrimiento

Hay **una sola CMDB** (*Soporte → CMDB*). Es la misma en la que se elige el CI
de un ticket, un problema, un cambio o un error conocido, y la que alimentan el
descubrimiento automático y los agentes. Hasta noviembre de 2026 había dos y lo
que se editaba en la pantalla no se podía elegir en un ticket.

- **Inventario.** Cada CI tiene código (`CI-0001`), clase, estado (operativo,
  degradado, mantenimiento, retirado), entorno, criticidad, host, IP y versión.
  Además, los **datos propios de su clase**: sistema operativo y RAM en un
  servidor, motor y puerto en una base de datos, imagen y clúster en un
  contenedor… Al cambiar de clase solo se guardan los datos de la nueva.
  Se busca por nombre, código, host o IP.
- **Clases y sus datos (administradores).** En la pestaña *Clases* se decide
  qué datos propios pide cada clase: se añaden, se quitan, se ordenan, se les
  pone etiqueta y tipo (texto, número o fecha). Mientras la organización no
  guarde ninguna, se usan los de fábrica y la pestaña lo dice; al guardar la
  primera clase, los de todas pasan a ser suyos. Los datos ya guardados en un
  CI no se borran al quitar un campo: dejan de pedirse.
- **Relaciones.** Desde 🔗: *depende de*, *aloja a*, *conecta con*, *tiene
  copia en*, *lo monitoriza* y *forma parte de*. Se leen desde el CI que las
  tiene («web-01 aloja a Portal»). Alimentan el análisis de impacto, la
  topología, el grafo 3D y la correlación de alertas, que busca la causa en
  aquello de lo que depende el CI afectado y en el servidor que lo aloja.
- **Historial.** Desde 📋: cada campo que cambia, quién lo cambió y cuándo; lo
  que cambia el descubrimiento aparece como «por el descubrimiento». Desde la
  migración 256 vive en la auditoría común encadenada (ver «Historiales en la
  auditoría común», al final).
- **Borrar** un CI lo oculta del inventario; los tickets, problemas y cambios
  que lo citan lo conservan.
- **Descubrimiento.** Los proveedores (AWS, Azure, GCP, Kubernetes, vSphere,
  SNMP) crean y actualizan CIs en la organización del proveedor, marcados como
  *Descubierto*. Un escaneo completo retira lo que el proveedor ya no
  encuentra; un escaneo SNMP puntual no retira nada. Dos proveedores del mismo
  tipo (dos cuentas AWS) ya no se pisan. Si cambia la configuración de un CI
  se marca **Deriva** hasta que se aprueba la línea base.
- **Agentes.** En la pestaña *Agentes* se registra un agente por servidor y se
  copia su token (solo se enseña una vez). Cada envío del agente actualiza su
  CI, y la tabla dice cuándo fue el último y qué CI le corresponde. Revocar un
  agente rechaza sus envíos siguientes.
- **Quién ve qué.** Cada organización ve sus CIs, sus agentes, su deriva y sus
  duplicados; la deduplicación nunca compara CIs de organizaciones distintas.

### 14. Activos (Soporte → Licencias y activos)

Hay **un solo inventario de activos**: el de *Licencias y activos* (ALM), con
proveedores, contratos, licencias, instalaciones y centros de coste. Hasta
noviembre de 2026 había otro, del Service Desk, sin pantalla.

- **Proveedores = terceros de la ficha única** (01-12-2026, migración 255,
  D-19). La pestaña *Proveedores* lista los terceros de Proveedores con el rol
  «fabricante» (misma ficha, mismo NIF, mismos datos; `alm_vendors` se retiró).
  Contratos, licencias, activos, facturas y el contrato UC de un ticket apuntan
  a ese tercero; el plazo UC no cambia. Ver
  [PROVEEDORES_Y_EXTERNALIZACION.md](PROVEEDORES_Y_EXTERNALIZACION.md) §18.

- **Enlace con la CMDB.** En la ficha de un activo, *Ciclo de vida y CMDB →
  CI*, se elige el elemento de la CMDB que sostiene (el servidor físico del CI
  «web-01», el portátil de un puesto…). Así el análisis de impacto de un CI
  enseña sus activos, y el panel de un CI en la topología los lista.
- **Fechas de ciclo de vida.** Además de la garantía: fin de vida del
  fabricante, fin de leasing, próximo mantenimiento y su contrato.
- **Vencen pronto.** Arriba de la pestaña *Activos*, la lista de fechas que
  vencen en los próximos 30, 60, 90 o 180 días, de la más cercana a la más
  lejana; en rojo lo que vence en una semana.
- **Ticket de renovación.** El botón 🔁 de un activo (o *Abrir ticket de
  renovación* en la lista) abre una petición de servicio con el CI del activo.
  Si ya hay una abierta para ese activo, la enseña en vez de abrir otra.
  Además, cada día a las 07:05 se abre sola para lo que vence dentro de
  `SD_ASSET_REFRESH_DAYS` días (por defecto 7; 0 lo apaga).
- **Historial.** El botón 📋 enseña cada cambio: estado, asignación, ubicación,
  CI, fechas, quién y cuándo. Desde la migración 256 cada cambio es una entrada
  `alm.asset.history` de la auditoría común encadenada (antes `alm_asset_history`).

---

## Parte II — Instalación y operación

### 15. Lo que corre en segundo plano (Celery beat)

Medido en `app/worker.py` (16-11-2026). Las horas van en `DEFAULT_TIMEZONE`.

| Tarea | Cada | Qué hace |
|---|---|---|
| `sd_procesar_eventos_de_ticket` | al confirmar cada cambio, y 1 min | Avisos, correo, webhooks y flujos de la bandeja `sd_ticket_events`. |
| `sla_breach_scan` | 5 min | Estado del SLA, OLA y UC, avisos de riesgo e incumplimiento, y escalado. |
| `sd_leer_buzones` | 2 min | Lee el buzón de soporte de cada organización. |
| `asset_expiry_scan` | diario, 07:05 | Ticket de renovación de los activos que vencen dentro de `SD_ASSET_REFRESH_DAYS`. |
| `autonomous_agent_scan` | 5 min | Agente autónomo sobre tickets nuevos (playbooks; puede autorresolver). Solo en las organizaciones con `SD_AUTONOMOUS_AGENT_ENABLED` (ver Límites). |
| `cmdb_discovery_run` | 15 min | Descubrimiento de los proveedores con la ventana vencida. |
| `change_impact_batch_score` | 10 min | Puntuación de impacto de los cambios. |
| `alert_correlation_scan` | 30 min | Agrupa alertas abiertas y busca el CI raíz. |
| `predictive_scan` | 30 min | Predicción de riesgo de los tickets abiertos. |
| `predictive_model_eval_retrain` | 6 h | Evalúa y reentrena el modelo predictivo. |
| `problem_auto_detect` | cada hora (:05) | Propone problemas a partir de incidentes repetidos. |
| `routing_outcome_scan` | cada hora (:20) | Registra el resultado de las asignaciones para la recomendada. |
| `analytics_snapshot` | cada hora (:50) | Foto de métricas ITSM. |
| `kedb_expiry_scan` | diario, 06:30 | Errores conocidos caducados. |
| `kedb_effectiveness_scan` | diario, 07:00 | Eficacia de los workarounds. |
| `compliance_check` | lunes, 06:00 | Informe de cumplimiento ITSM. |
| `kb_pasada_de_calidad` | diario, 03:10 | Calidad de la base de conocimiento: artículos viejos y contradictorios. |
| `resumen_diario_de_avisos` | cada hora (:05) | Resumen diario de avisos por correo, a la hora `NOTIFICATIONS_DIGEST_HOUR` de cada usuario. |

Si el broker no responde al confirmar, la tarea periódica recoge los eventos.
Un evento que falla se reintenta hasta `SD_EVENT_MAX_ATTEMPTS` veces y se queda
con su último error en `sd_ticket_events.last_error`.

### 16. Credenciales (Ajustes → Credenciales)

| Proveedor | Para qué |
|---|---|
| SMTP | Correo saliente de los avisos, por organización. |
| Service Desk mailbox | El buzón: `protocol` = `imap` (host, puerto, usuario, contraseña, carpeta) o `graph` (buzón de Microsoft 365). |
| Microsoft 365 / Graph | Aplicación de Azure con permiso de aplicación **Mail.ReadWrite** (para `graph`). Microsoft 365 no admite usuario y contraseña por IMAP. Si la prueba del buzón da 403 (09-12-2026), el aviso dice cuál de las dos causas es, según los permisos que lleva el token: `buzon_graph_sin_permiso` (falta Mail.Read/Mail.ReadWrite de tipo «Aplicación» con consentimiento) o `buzon_graph_directiva_exchange` (el permiso está, pero una directiva de acceso de aplicaciones de Exchange Online o RBAC para aplicaciones no incluye ese buzón: `Test-ApplicationAccessPolicy -Identity <buzón> -AppId <id>`). |
| Inbound webhooks | `inbound_email_secret`: el secreto de la pasarela de correo, el de la organización de la dirección que recibe (`SD_INBOUND_ADDRESS`) o, si no tiene, `INBOUND_EMAIL_SECRET` del `.env` (obligatorio en staging y producción, 24 caracteres como mínimo). Dos entradas: `POST /api/v1/sd/inbound-email` (cabecera `X-Contecflow-Email-Secret`) y `POST /api/v1/sd/multichannel/inbound/email` (cabecera `X-Inbound-Secret` o `token`/`signature` en el cuerpo). Sin secreto, 403. |
| Monitoring alerts | `ingest_token`: el token de `POST /api/v1/sd/events/{origen}` (cabecera `X-Contecflow-Event-Token`). |
| Twilio | SMS: la firma de Twilio es **obligatoria**; sin `auth_token` no entra ningún SMS. La organización sale del número que lo recibe: el ajuste `TWILIO_PHONE_NUMBERS` o la credencial `from_number`; un número que declaran dos organizaciones no es de ninguna. |

### 17. Ajustes (Ajustes → Config. dinámica)

**SLA:** `SLA_BUSINESS_HOURS_ONLY`, `SLA_BUSINESS_START_HOUR`,
`SLA_BUSINESS_END_HOUR`, `SLA_BUSINESS_DAYS` (jornada sin política; días ISO,
1 = lunes) y `SLA_PREDICTION_WARNING_PCT` (umbral de *en riesgo*).

**Service Desk:**

| Ajuste | Por defecto | Qué decide |
|---|---|---|
| `SD_NOTIFY_REQUESTER_ON_CREATE` / `_ON_REPLY` / `_ON_RESOLVE` | sí | Correos al solicitante. |
| `SD_NOTIFY_AGENTS_BY_EMAIL` | sí | Correo a agentes (la campana, siempre). |
| `SD_INBOUND_ADDRESS` | — | Dirección de soporte: identifica a la organización y es el Reply-To. |
| `SD_REOPEN_ON_REPLY` | sí | Una respuesta reabre un ticket resuelto. |
| `SD_CHANNEL_TICKET_TYPE` | incident | Tipo del ticket que abre un correo o un SMS. |
| `SD_INBOUND_REQUIRE_SENDER_AUTH` | sí | Un correo actúa como su remitente (comenta como él, cambia el estado) solo si SPF/DKIM/DMARC pasan para su dominio en `Authentication-Results`; si no, comenta como externo (auditoría 22-11-2026, A-SD6). |
| `SD_INBOUND_AUTHSERV_ID` | — | Servidor de correo (authserv-id) cuya cabecera `Authentication-Results` vale; vacío: la de arriba. |
| `SD_MAIL_MAX_PER_RUN` / `SD_MAIL_MAX_ATTACHMENT_MB` | 50 / 15 | Correos por pasada y tamaño máximo de adjunto. |
| `SD_CAB_GROUP_ID` | — | Cola que hace de CAB. Sin ella, un cambio normal no se puede enviar. |
| `SD_CAB_APPROVAL_RULE` | majority | majority, all o any. |
| `SD_CHANGE_AUTO_APPROVE_MAX_RISK` | 30 | Riesgo máximo con el que un cambio estándar se aprueba solo. |
| `SD_STANDARD_CHANGE_MAX_FAILURE_PCT` | 20 | Tasa de fallo (%) por encima de la cual un modelo de cambio estándar se suspende y sus cambios vuelven al CAB. |
| `SD_STANDARD_CHANGE_MIN_CLOSURES` | 5 | Cierres que necesita un modelo antes de que cuente su tasa de fallo. |
| `SD_STANDARD_CHANGE_REVIEW_DAYS` | 365 | Días que dura la aprobación de un modelo hasta su revisión periódica (si el modelo no fija los suyos). |
| `SD_EVENT_SEVERITY_MAP` | JSON | Gravedad de la alerta → prioridad. |
| `SD_EVENT_AUTO_RESOLVE` | sí | Resolver la incidencia al recuperarse la alerta si nadie la tocó. |
| `SD_ONCALL_PRIORITIES` / `SD_ONCALL_SMS` | P1,P2 / sí | Qué avisa a la guardia, y si por SMS. |
| `SD_KB_REQUIRE_REVIEW` / `SD_KB_REVIEWER_GROUP_ID` | no / — | Revisión de artículos y quién revisa (sin cola: administradores). |
| `SD_TIME_TO_TIMESHEET` | sí | El tiempo de un ticket con proyecto pasa a los partes. |
| `SD_ASSET_REFRESH_DAYS` | 7 | Días antes de un vencimiento de un activo en que se abre solo su ticket de renovación; 0 lo apaga. |
| `SD_EVENT_MAX_ATTEMPTS` / `SD_EVENT_BATCH_SIZE` | 5 / 200 | Reintentos y tamaño de pasada de la bandeja. |
| `SD_AUTONOMOUS_AGENT_ENABLED` | no | Agente autónomo (umbrales `SD_AUTONOMY_RESOLVE_THRESHOLD` 0,80 y `SD_AUTONOMY_SUGGEST_THRESHOLD` 0,50). |
| `TWILIO_PHONE_NUMBERS` | — | Números de Twilio de la organización (CSV): identifican la organización de un SMS o llamada. |
| `KEDB_DEFAULT_REVIEW_DAYS` | 90 | Días hasta la revisión de un error conocido. |

Los ajustes de calidad de la base de conocimiento (`SD_KB_RAG_*`,
`SD_KB_CORRECTION_MATCH`, `SD_KB_STALE_DAYS`, `SD_KB_CONTRADICTION_*`) y sus
valores están en el README (*Service Desk & ITSM → Settings*).

La búsqueda semántica de la base de conocimiento usa vectores guardados solo
con `SEMANTIC_EMBEDDINGS_BACKEND=transformer`. Con el respaldo TF-IDF busca por
palabras, porque ese codificador fija su vocabulario en cada proceso y sus
vectores no se pueden guardar.

### 18. Monitorización: formato

`POST /api/v1/sd/events/{origen}` con la cabecera `X-Contecflow-Event-Token`.

- **Alertmanager:** el cuerpo tal cual (`{"alerts": [...]}`); la clave es la
  `fingerprint`, el CI sale de `instance`, `host` o `service`.
- **Genérico:** un objeto o una lista con `key` y `title` obligatorios, más
  `status` (firing/resolved), `severity`, `description` y `ci`.

### 19. Seguridad y organizaciones (cambios de 2026-11)

- `GET /sd/catalog`, `GET /sd/kb`, `GET /sd/kb/{id}` y `POST /sd/kb/{id}/helpful`
  piden un cliente del portal o un usuario. Antes respondían sin login con el
  contenido interno de todas las organizaciones. Ninguna página anónima los
  usaba.
- La página de estado pública va por organización (`?org=<slug>`).
- La numeración (secuencias y números de ticket, problema, artículo e
  incidencia mayor) es única **por organización**. Antes la segunda
  organización no podía numerar.
- Un administrador o PM ve los tickets de su organización, también los del
  portal o el correo sin agente. Un empleado ve los suyos, los que tiene
  asignados y los que debe aprobar.
- **Una sola CMDB (migración 110).** `cmdb_items`, `cmdb_relations` y
  `cmdb_categories` desaparecen; sus filas pasan a `sd_configuration_items` y
  `sd_ci_relations` conservando el id. Un CI con el mismo nombre en la misma
  organización se funde con el que ya había en vez de duplicarse; `runs_on`
  A→B pasa a `hosts` B→A; el historial (`cmdb_changelog`) y los agentes
  (`cmdb_agent_registrations`) apuntan ya a la CMDB que queda. La API vieja
  `/cmdb/items`, `/cmdb/relations` y `/cmdb/categories` ya no existe: todo va
  por `/sd/cmdb` (añade `DELETE /sd/cmdb/{id}`, `GET /sd/cmdb/{id}/changelog` y
  `DELETE /sd/cmdb/relations/{id}`; el listado acepta `q`, `ci_type` y
  `status`).
- **Los CIs se ven por organización.** Antes se acotaban solo por responsable o
  proyecto, así que un CI sin ninguno —todos los descubiertos— no lo veía nadie
  salvo el superadministrador. La migración 110 rellena la organización que
  falta desde el responsable, el proyecto, los tickets que citan el CI (si son
  de una sola organización) o, si la instalación tiene una sola organización,
  esa. Si nada de eso la da, se queda sin ella.
- **Descubrimiento y agentes.** El check-in de un agente retiraba los CIs de
  todos los demás agentes, y un escaneo SNMP puntual los de todos los demás
  dispositivos SNMP. Ya no. Los CIs descubiertos nacen en la organización del
  proveedor (antes, sin organización), y la deriva, la salud de la
  reconciliación, los duplicados y los agentes se acotan por organización.
- **Un solo inventario (migración 111).** `sd_assets` y `sd_asset_history`
  desaparecen; sus filas pasan a `alm_assets` y a la nueva `alm_asset_history`
  conservando el id. Un activo con el mismo número de serie que uno de ALM se
  funde con él. Lo que ALM no tiene como columna (código, pedido, proveedor en
  texto, licencia, etiquetas) queda en las notas. Tipos: `cloud` pasa a `vm` y
  el resto a `other`; estados: `deployed` y `loaned` a `in_use`, `in_stock` y
  `pending_order` a `available`, `disposed` a `retired`. `/sd/assets` ya no
  existe; lo nuevo está en `/alm/assets`: `GET /expiring?days=`,
  `GET /by-ci/{ci}`, `GET /{id}/history` y `POST /{id}/refresh-ticket`.
- **WebSocket (avisos en tiempo real).** Desde agosto de 2026 el saludo de los
  cuatro WebSocket (avisos, avisos del portal, chat de colaboración y edición de
  documentos) respondía 500: las guardas globales de la API (zona horaria, ABAC
  y matriz GRC) pedían una petición HTTP que un WebSocket no tiene. La campana
  no recibía nada en vivo. Ahora las guardas no evalúan los WebSocket, que se
  autentican con su ticket de un solo uso (`GET /ws/ticket`). Hay que
  **reiniciar el servidor** para que lo coja.
- **UC (migración 113).** `alm_contracts.resolution_hours` (plazo del
  proveedor) y en `sd_tickets` el contrato aplicado y su reloj
  (`uc_contract_id`, `uc_started_at`, `uc_due`, `uc_breached`). El monitor de
  SLA lo evalúa en la misma pasada que el OLA (`uc_incumplidos`). Además, el
  cambio de un contrato de ALM limpia los valores como el alta: un número vacío
  ya no llega a una columna numérica.
- **UC con plazo de respuesta (migración 115).** `alm_contracts.response_hours`
  y en `sd_tickets` `uc_vendor_responded_at`, `uc_response_due` y
  `uc_response_breached`. La respuesta se anota con
  `PATCH /sd/tickets/{id}` y `{"uc_vendor_responded": true}`.
- **KB con pgvector (migración 116).** Si el Postgres tiene la extensión
  `vector`, la migración crea `sd_kb_articles.embedding_vec`, la rellena con
  los vectores guardados, y la búsqueda de sugerencias (agente y portal) la
  hace la base: distancia del coseno con índice HNSW, que se crea la primera
  vez que se guarda un vector (su dimensión depende del modelo). Sin la
  extensión no se crea nada y se compara en Python. Para activarlo en una
  instalación existente: usar la imagen `pgvector/pgvector:pg16` y ejecutar
  `python -c "from app.db.session import engine; from app.services.service_desk.kb_vectores import preparar; c=engine.begin().__enter__(); preparar(c)"`.
  Ojo: pasar de `postgres:16-alpine` (musl) a esa imagen (glibc) cambia el
  orden del texto; hay que hacer `REINDEX DATABASE` antes de usarla. La
  columna no está en el modelo ORM a propósito (en una base sin pgvector cada
  consulta fallaría); la prueba de paridad la admite solo a ella.
- **Portal de cliente: no dejaba entrar a nadie.** Desde julio el login del
  portal responde con el sobre `{data, meta}` y el cliente HTTP del portal
  solo desenvolvía las listas: leía `client` vacío y volvía a la pantalla de
  entrada sin decir nada. Ahora desenvuelve también los objetos, como el de la
  aplicación. Además el usuario del portal nacía sin organización y el filtro
  de organización le ocultaba sus proyectos («El proyecto asignado no
  existe»): ahora hereda la de su cliente.
- **Renovación de activos.** El escaneo diario buscaba si ya había ticket con un
  `LIKE` sobre el título y lo creaba sin organización, así que no lo veía nadie.
  Ahora el activo guarda su ticket abierto (`refresh_ticket_id`), no abre otro
  mientras siga abierto, y el ticket nace en la organización del activo con el
  numerador de siempre.
- **Lo que no se trajo.** La amortización propia del inventario viejo (vida fija
  de 5 años en el código): ALM ya calcula el valor contable con los años de
  cada activo. Las auditorías de licencias y de software, que contaban butacas
  escritas a mano en el activo: ALM las hace sobre licencias e instalaciones
  (*Cumplimiento*).

### 20. Límites conocidos

- La nota interna es la del panel del ticket (`sd_ticket_comments` con
  `is_public = False`). La página aparte `/internal-comments` y su tabla
  `ticket_internal_comments` ya no existen: la migración 146 pasó sus filas a
  `sd_ticket_comments`.
- El agente autónomo está **apagado por defecto**. Se enciende por
  organización en *Ajustes → Service Desk* (`SD_AUTONOMOUS_AGENT_ENABLED`), con
  sus umbrales (`SD_AUTONOMY_RESOLVE_THRESHOLD`, 0,80, y
  `SD_AUTONOMY_SUGGEST_THRESHOLD`, 0,50). Evalúa cada ticket nuevo una sola
  vez, prueba primero los playbooks de la organización y deja constancia en el
  registro de ejecuciones. Su comentario es **público**. Desde el 16-11-2026
  tiene pantalla (*Herramientas → Agente autónomo*) y modo sugerir/ejecutar:
  ver «Service desk — mejoras de mercado (16-11-2026)».
- El panel del agente (`/agent-dashboard`) se calcula al pedirlo desde
  `sd_tickets` (la tabla `agent_metric_snapshots` se borró en la migración
  146). El mérito es del agente asignado **ahora**: si se reasigna un ticket ya
  resuelto, cuenta para el nuevo.
- El Kanban carga como mucho 200 tickets vivos y avisa si hay más; para el resto, la lista *Todos* (paginada, con búsqueda en el servidor).
  *Mi cola* (los asignados a quien mira) se pagina de 50 en 50.

- Sin probar contra un IMAP, un Microsoft 365, un Alertmanager o un Twilio
  reales: las pruebas los sustituyen.
- Las clases **base** de CI (servidor, base de datos, contenedor…) siguen
  siendo fijas (`CIType`): el descubrimiento y el impacto dependen de ellas.
  Encima, cada empresa crea sus clases propias (*CMDB → Clases propias*,
  migración 174) apoyadas en una clase base. Los datos propios de clase
  siguen siendo los de la clase base (pestaña *Clases*).
- Un CI que llegó sin organización, responsable ni proyecto, en una instalación
  con varias organizaciones, solo lo ve el superadministrador: la migración 110
  no adivina de quién es (véase el apartado 19).
- El OLA puede fijarse por prioridad (*Configuración → SLA condicionales y
  OLA*); sin objetivo para una prioridad vale el de la cola.
- La búsqueda por vectores solo usa el índice si el Postgres tiene pgvector
  (ver *KB con pgvector* en el apartado 19); con la imagen `postgres:16-alpine`
  de la pila local compara en Python, como antes. Y solo hay vectores con el
  modelo de frases (`SEMANTIC_EMBEDDINGS_BACKEND=transformer`); sin él se
  busca por palabras.
- La migración 100 (numeración por organización) y la 097 solo cambian
  restricciones en PostgreSQL; en SQLite el esquema sigue saliendo de la cadena
  como antes.

---

## Una función por capacidad (30-11-2026, duplicados D-14)

Medido en [propuestas/DUPLICADOS.md](propuestas/DUPLICADOS.md) D-14: cada capacidad tenía 2-4 copias que podían dar
resultados distintos para el mismo ticket según la pantalla. Ahora:

| Capacidad | La función | Quién la usa |
|---|---|---|
| Asignar agente | `service_desk/asignacion.elegir`: reglas (en el alta) → semántico si la empresa lo activa → enrutado por disponibilidad, rapidez, CSAT y habilidades (`ml_routing_service`) | Alta del ticket, *Auto-asignar*, *Asignación inteligente*, recomendación y explicación de la IA |
| Confianza de auto-resolución | `ai_auto_resolution_service.confianza_de_auto_resolucion` (KB 60 %, éxito histórico 40 %) y la guarda `bloqueo_de_auto_resolucion` (P1, posible incidente de seguridad) | Auto-resolución con IA, agente autónomo de playbooks (`score_auto_resolution` delega), explicación de la IA |
| Radio de impacto de un CI | `cmdb_relation_service.get_ci_impact_payload` | Resumen de impacto, vista 3D (`calculate_blast_radius` solo da la forma) |
| RCA con IA | `problem_service.suggest_rca_from_ai` | Problemas (ya era una) |
| Riesgo de un cambio | `change_impact_service.riesgo.score_change_risk` | CAB, informe de impacto, simulación y *Evaluar riesgo con IA* (la IA explica y propone mitigaciones en `impact_analysis_json.ai_assessment`; no cambia la cifra) |

Cambios visibles: la IA ya no resuelve sola un P1 ni un posible phishing; el agente de playbooks puntúa con la misma
confianza (sin el 30 % por prioridad de antes) y la explicación enseña el umbral de la empresa; la recomendación sin
grupo solo propone agentes de la empresa; la vista 3D del radio de impacto ve toda la CMDB (antes solo 200 CI) y un CI
que no existe da 404; *Evaluar riesgo con IA* ya no pisa la puntuación ni el informe de impacto del CAB.

---

## Service desk — mejoras de mercado (16-11-2026)

Lo que ya existía solo por API tiene pantalla, y se añaden SLA condicionales,
ciclos de vida, tareas de catálogo por etapas, aprobación multinivel del
catálogo, canales conversacionales, clases de CI propias y un asistente del
portal que actúa. Migración `174_service_desk_mercado`. Las integraciones
(Slack, Teams, WhatsApp) se han probado **solo con dobles**: nada contra un
Slack, un Teams o un WhatsApp reales.

### IA en el ticket

En el detalle de cada ticket, el bloque **IA del ticket**:

- **Riesgo de incumplir el SLA**: probabilidad, minutos que quedan y previsión
  de resolución (`/sd/predictive/tickets/{id}/sla-breach`).
- **Triaje**: categoría, prioridad y agente propuestos, con *Aplicar* o
  *Descartar* (`/ai-planning/triage/{id}`). El triaje y su aceptación se acotan
  a la empresa del ticket, y el agente propuesto es de la empresa (antes, el
  menos cargado de toda la instalación).
- **Posibles duplicados**: tickets parecidos de la empresa, con el porcentaje
  y el motivo (texto parecido, mismo solicitante, mismo CI, mismo servicio).
  *Fusionar en …* fusiona este ticket en el elegido. Ajustes:
  `SD_DUPLICATE_WINDOW_DAYS`, `SD_DUPLICATE_MIN_SIMILARITY`,
  `SD_DUPLICATE_MAX_CANDIDATES`.
- **Análisis y explicación**: propuesta de resolución con sus artículos y la
  confianza de autorresolución frente a su umbral.
- **Asignación inteligente**: los agentes de la cola con su puntuación por
  disponibilidad, rapidez, satisfacción y habilidades; *Asignar* a uno o
  *Asignar al mejor*.

**Cola por riesgo** (*Herramientas*): mis tickets ordenados por riesgo de SLA y
valor de negocio; el peso del riesgo es `SD_QUEUE_SLA_RISK_WEIGHT` (0,65,
antes fijo en el código).

### Agente autónomo

*Herramientas → Agente autónomo*, con tres vistas:

- **Registro**: lo que hizo o propuso en cada ticket, paso a paso. En modo
  sugerir, cada propuesta tiene *Aplicar* (se ejecuta en nombre de quien la
  aplica) o *Descartar*.
- **Playbooks**: los de serie y los de la empresa; un administrador crea y
  edita los suyos (palabras, categorías, prioridad máxima, si puede resolver,
  pasos: comentario público, avisar, escalar, resolver).
- **Configuración** (administrador): encendido, **modo** (`suggest`: deja la
  propuesta; `execute`: la ejecuta), umbrales y qué playbooks de serie están
  apagados en la empresa (`SD_AUTONOMOUS_AGENT_MODE`,
  `SD_AUTONOMOUS_DISABLED_PLAYBOOKS`).

Por defecto el modo es **sugerir**. Las empresas que ya tenían el agente
encendido conservan **ejecutar** (lo guarda la migración 174).

Playbooks, registro, estadísticas y la pasada manual se acotan a la empresa de
quien llama: antes eran de toda la instalación y `/scan` lo podía lanzar
cualquiera sobre todas las empresas; ahora es `POST`, de administrador, solo
sobre la suya. La pasada de Celery también va empresa a empresa.

### Problemas y errores conocidos

En *Problemas*, **Gestionar** abre el ciclo completo del problema:

- **Incidentes**: los vinculados (con «causante») y buscar y vincular más.
- **Causa raíz**: el asistente de causa raíz con **las plantillas del
  servidor** (las de serie y las propias; antes eran tres fijas en la
  pantalla) y **Aprobar el análisis** con evidencia (administrador; hace
  falta una causa raíz escrita).
- **Cambio**: crea la petición de cambio que elimina la causa raíz.
- **Error conocido**: publicar en la KEDB (solución temporal, días hasta la
  revisión, artículo de la base), *Marcar como revisado* y su **efectividad**.

*Plantillas de causa raíz* (administrador): crear plantillas propias con sus
pasos y desactivarlas.

### Cambios y CAB

En el panel de cada cambio, **Análisis del cambio**:

- **Impacto**: el análisis guardado (o *Generar*) y el **radio de impacto de
  la CMDB** de cada CI afectado.
- **Matriz de riesgo** por CI.
- **Vuelta atrás**, **Pruebas** y **Comunicaciones**: el plan guardado, o
  *Generar* / *Volver a generar*.
- **¿Y si…?**: otra parada, otro tipo, otra hora o día, o quitar CIs, sin
  guardar nada.
- **Aprobación**: el flujo del CAB, programar la **reunión del CAB**
  (responsables), la **aprobación directa** de un administrador (rechazar
  pide motivo) y la **vía rápida de emergencia** (responsables, con
  aprobadores y justificación). Quien pidió el cambio no puede usar ninguna.
- **Votos del CAB (30-11-2026, D-18)**: cada voto es una fila de `votos_de_comite` (`comite = "itil"`; la misma
  tabla que el CAB de los cambios de proyecto, migración `238_flujos_motor_comun`). Quórum (cualquiera, todos,
  mayoría o un número; se rechaza en cuanto ya no se puede llegar) y segregación de funciones son los comunes
  (`flujos_comunes.aprobaciones`).

Vista nueva **Panel del CAB**: los cambios que esperan al CAB, del más al menos
arriesgado, con filtro de riesgo mínimo y los que aún no tienen riesgo.

Seguridad: las rutas de análisis, planes y simulación de un cambio
(`/sd/changes/{id}/…`) leían y generaban sobre cualquier cambio por su id, de
cualquier empresa. Ahora comprueban la empresa (404 si no es la suya).

### Catálogo

- **Aprobación multinivel y condicional.** Un servicio que pide aprobación
  elige *Un aprobador* (lo de siempre) o *Flujo de aprobaciones*: la petición
  se aprueba en la bandeja común de **Aprobaciones** con el tipo «Petición del
  catálogo» (`catalog_request`), con los niveles, condiciones, delegaciones y
  plazos del motor común; el flujo se fija en el servicio o se elige por
  condiciones. El **motor de políticas** tiene el dominio «Peticiones del
  catálogo» (servicio, categoría, tipo, prioridad, cliente, proyecto,
  departamento y persona) para añadir niveles, aprobar sola o bloquear. La
  decisión final vuelve al ticket: aprobada, nacen sus tareas; rechazada, se
  cancela con el motivo. Si el motor no puede abrir la solicitud (por ejemplo,
  un cliente del portal sin usuario interno), cae en el aprobador de respaldo
  o en los administradores. Un servicio en modo flujo sin ningún flujo activo
  no se puede guardar.
- **Tareas de ejecución estructuradas** (`sd_service_item_tasks`): cada tarea
  con cola, persona (o la que asigne la cola), **SLA propio en horas** y
  **etapa**. Las de la misma etapa nacen a la vez; las de la siguiente, al
  terminar todas las de la anterior; al acabar la última, la petición se
  resuelve. La petición enseña sus tareas con su vencimiento y las etapas que
  faltan. La migración pasa el JSON antiguo a filas (etapa 1).
- **Catálogo inteligente** en el formulario de ticket: servicios recomendados
  y más pedidos, *Sugerir servicio* a partir de lo escrito y *Rellenar*.
  `suggest` y `prefill` ya no son solo de administrador.

### SLA, OLA y estados

- **SLA condicionales** (*Configuración → SLA condicionales y OLA*): reglas
  por servicio, tipo de ticket, cliente, contrato y prioridad (vacío =
  cualquiera), en orden. La primera que encaja fija las horas de respuesta y
  de resolución (si fija solo una, la otra sale de la política) y,
  opcionalmente, el calendario de una política. Se aplica al abrir y en cada
  recálculo, siempre desde la apertura.
- **OLA por prioridad**: horas por prioridad en cada cola; sin valor, el OLA
  de la cola.
- **Festivos: un solo sitio.** `/sd/sla-holidays` y su tabla desaparecen. Sus
  festivos pasan a un calendario SLA *Festivos generales* por empresa,
  marcado **Festivos generales de la empresa** (cuenta en todos sus SLA, tenga
  o no la política ese calendario); los que eran de una política llevan la
  política en el festivo. Cuentan exactamente igual que antes.
- **Ciclos de vida por tipo de ticket** (*Configuración → Ciclos de vida*):
  estados propios («Esperando pieza»…) con su **estado base**, estado inicial
  y, si se quiere, solo los pasos permitidos. El ticket guarda el estado base
  en `status`, así que SLA, pausas (`pending_*`), OLA, UC, avisos, flujos,
  portal e informes siguen igual; el estado propio va en `lifecycle_state`. Un
  cambio de estado por la vía de siempre elige el estado propio que cae en esa
  base.

### Puesto del agente

- **Aviso de colisión**: en el ticket se ve quién más lo está mirando o
  escribiendo, en tiempo real, por el WebSocket de avisos (`ticket_presence`;
  caducidad `SD_PRESENCE_TTL_SECONDS`, 45 s; con Redis, entre procesos).
- **Contexto del cliente**: solicitante, cliente, contrato, tickets abiertos y
  recientes, satisfacción y, si se usa ALM, sus **equipos y licencias**
  asignados (a la persona o a su cliente). Correo y teléfono solo para quien
  ve contactos ajenos.
- **Mi panel** (pestaña): widgets por vista (operación, responsable,
  dirección) con datos reales. Cada persona guarda el suyo; un administrador
  puede guardar el de la empresa. Antes cualquier agente cambiaba el de toda
  la empresa.

### Canales

- **Slack, app interactiva**: además de los comandos de siempre, `ticket
  <asunto>` (ahora con empresa, numeración, SLA y avisos), `ver`, `comentar`,
  `asignarme`, `encurso` y `resolver` con el número del ticket. La tarjeta del
  ticket trae botones *Asignarme*, *En curso* y *Abrir*
  (`/sd/channels/slack/interactions`, firma de Slack con el secreto de la
  empresa del workspace y ventana de 5 minutos; la tarjeta se actualiza solo
  por `hooks.slack.com`).
- **Teams**: revisado. Mismos comandos (la tabla es común); el token de Bot
  Framework se verifica (firma, emisor, audiencia y caducidad) y la respuesta
  solo va al `serviceUrl` del token. Sin pruebas contra un Teams real.
- **WhatsApp Business (Meta Cloud API)**: cada mensaje abre o sigue el ticket
  de esa conversación; las respuestas del agente salen por WhatsApp. Firma
  `X-Hub-Signature-256` con el secreto de la empresa del número (sin firma
  válida, 403); los mensajes repetidos se ignoran.
- **Chat en vivo del portal**: el asistente contesta con la base de
  conocimiento; *Hablar con una persona* crea el ticket y la conversación
  espera agente. Los agentes la atienden en la pestaña **Conversaciones**
  (atender, contestar por el canal del cliente, cerrar). Lo que escribe el
  agente queda también como comentario público del ticket.

### CMDB

- **Descubrimiento** (administrador): proveedores AWS, Azure, GCP, Kubernetes,
  vSphere y SNMP con su configuración, lanzar uno o todos, sus ejecuciones y
  *Aprobar línea base*. La configuración (credenciales) se guarda **cifrada**
  (antes, en claro; la migración cifra la existente); la pantalla ve los
  secretos como `***`.
- **Reconciliación** de duplicados con su confianza, *Fusionar duplicados* y
  el informe de **deriva**.
- **Impacto**: radio de impacto de un CI y qué se rompe si se retira.
- **Clases propias**: clases de la empresa sobre una clase base; el CI elige
  su clase en el formulario.

### Asistente del portal que actúa

En el portal, *Service Desk → Asistente y chat*: el cliente pregunta por sus
tickets («¿cómo va INC-0042?») y lo ve al momento; pide algo del catálogo y el
asistente **propone** la petición del servicio que mejor encaja, que solo se
crea si confirma; «he olvidado mi contraseña» propone la petición del servicio
de restablecimiento si la empresa lo tiene integrado
(`SD_PASSWORD_RESET_SERVICE_ID`) y, si no, lo dice. Las herramientas del
portal están en la política común de herramientas de IA
(`POLITICAS_DEL_PORTAL`, falla cerrada). Las propuestas caducan
(`SD_PORTAL_ASSISTANT_ACTION_TTL_MINUTES`, 15). Textos en los ocho idiomas del
portal.

### Límites

- WhatsApp: una conversación por número mientras su ticket siga abierto.
  (Adjuntos y ventana de 24 h: ver «Canales en tiempo real», 17-11-2026.)
- Slack: los botones no abren formularios (comentar y resolver van por
  comando). Los textos de la tarjeta de Slack están en castellano, como el
  resto del bot. (Hilos ↔ ticket: ver «Canales en tiempo real».)
- Los widgets de *Mi panel* (salvo la cola) se pintan como datos
  estructurados, sin gráficos.

## Traducción en tiempo real (16-11-2026)

**Qué ve el agente.**
- En el ticket y en la bandeja de conversaciones, los mensajes del cliente aparecen en el idioma de la interfaz del agente, con la marca «Traducido automáticamente del …» y el botón «Ver original».
- Las notas internas también se traducen, pero solo entre agentes.
- Si no se puede traducir (tope de gasto, proveedor caído…), se ve el original con el motivo.

**Responder.**
- En una respuesta pública, «Vista previa en el idioma del cliente» enseña lo que recibirá. Se puede corregir y cambiar de idioma.
- El idioma del cliente se toma, por este orden, del contacto, del portal y del detectado en sus mensajes.
- Si el agente cambia su texto después de la vista previa, hay que regenerarla.
- Sin vista previa (por ejemplo, desde Slack), la respuesta se traduce sola si la empresa lo tiene activado.
- Las notas internas nunca salen al cliente.

**Glosario.** Ajustes → Sistema → Traducción. Recoge los nombres de producto y las siglas que no se traducen, o que se traducen siempre igual.

**Base de conocimiento.**
- En la edición de un artículo, el panel «Versiones en otros idiomas» genera las versiones en los idiomas del portal.
- Cada versión queda en revisión hasta que la publica un revisor.
- El portal muestra la versión publicada en el idioma del cliente. Si el original cambia, la versión se marca como desfasada.

**Chat interno y editor.**
- En el chat, «Traducir» en cada mensaje.
- En los editores, `/traducir` traduce a cualquier idioma.

**Tickets automáticos de ALM.** Los tickets de renovación, avería, devolución, petición y compra se leen en el idioma de cada uno.

**Configuración** (administrador): Ajustes → Sistema → Traducción.
1. Activar.
2. Elegir el proveedor: la IA de la empresa, DeepL o Azure. Las credenciales son de la propia empresa y se guardan cifradas.
3. Marcar los canales.
4. Decidir si se envía también el original y si se traducen solas las respuestas sin vista previa.

Por defecto está **activado** en cada empresa; un administrador puede apagarlo en Ajustes → Sistema → Traducción y entonces no sale ningún texto a un traductor. El gasto cuenta para el tope diario de IA de la empresa.

## Canales en tiempo real (17-11-2026)

Probado **solo con dobles** (Slack, Meta y el LLM simulados en
`tests/test_canales_tiempo_real_2026_11.py`): nada contra un Slack, un WhatsApp
o un proveedor de IA reales.

### Hilos de Slack ↔ ticket

- **Cómo se ata un hilo a un ticket** (la conversación del canal `slack`, con
  `external_id = <canal>:<ts del mensaje raíz>`):
  - `/contecflow ticket <asunto>`: con el token del bot, la tarjeta del ticket
    se publica en el canal donde se escribió el comando y su hilo queda atado
    (sin token, la tarjeta sale como respuesta del comando, sin hilo).
  - **Canal de avisos** (`SD_SLACK_TICKET_CHANNEL`, id del canal): cada ticket
    nuevo publica allí su tarjeta y el hilo queda atado.
  - **Canales de entrada** (`SD_SLACK_INTAKE_CHANNELS`, ids separados por
    comas): cada mensaje raíz abre un ticket (con sus adjuntos) y el bot cuelga
    la tarjeta en su hilo.
- **Lo que se escribe en el hilo** entra como **comentario público** del
  ticket. Autor: el usuario de Contecflow con el mismo correo que en Slack
  (`users.info`); si no, el contacto del portal con ese correo; si no,
  «Cliente externo (nombre)». Una respuesta del cliente saca el ticket de
  «pendiente de cliente» (y reanuda el SLA).
- **Adjuntos de Slack**: se descargan con el token del bot (solo de
  `files.slack.com`, con tope) y pasan por las mismas comprobaciones que los de
  WhatsApp (abajo).
- **Respuestas del ticket al hilo**: la respuesta pública de un agente en el
  ticket (o desde la bandeja de conversaciones) sale al hilo, con su nombre, en
  el idioma del cliente si la traducción lo hace (las notas internas nunca).
- **Sin bucles ni duplicados**: se ignoran los mensajes de bots (también el
  nuestro), las ediciones y los borrados; un reintento de Slack no duplica; lo
  que entró por el hilo no vuelve al hilo.
- **Seguridad**: Events API en `POST /api/v1/sd/channels/slack/events`, firma
  de Slack (HMAC-SHA256, 5 minutos) con el signing secret de la empresa dueña
  del workspace (`SLACK_TEAM_ID`); un workspace sin empresa o con varias, 403.
  El evento se procesa fuera de la petición (Slack pide respuesta en 3 s). El
  token del bot es la credencial **cifrada** `slack.bot_token` de cada empresa.
  Todas las llamadas salen por `cliente_httpx` (IP final y redirecciones
  validadas) con la espera saliente. Permisos de la app: `docs/DESPLIEGUE.md`.

### WhatsApp: adjuntos y ventana de 24 h

- **Recibir**: imagen, documento, audio (incluidas notas de voz), vídeo y
  sticker. Se descargan por su id con el token de la empresa (solo HTTPS y de
  los hosts de Meta), con tope `SD_CHANNEL_MAX_ATTACHMENT_MB` (16). Se valida
  el tipo (extensión, tipo declarado, bytes mágicos; sin SVG, ejecutables ni
  comprimidos) y pasa el **antivirus** (clamd si `CLAMAV_ENABLED`; si no, la
  firma de prueba EICAR). Lo que pasa queda como **documento del ticket**; lo
  que no, se anota en el mensaje con el motivo, y lo bloqueado por el antivirus
  queda en la auditoría.
- **Enviar desde el ticket**: en la bandeja de conversaciones, *Enviar
  adjunto* manda un documento del ticket (se sube a los medios de WhatsApp; en
  Slack, al hilo).
- **Ventana de 24 h** (regla de Meta): pasado un día desde el último mensaje
  del cliente solo salen **plantillas aprobadas**. Con plantilla configurada
  (Credenciales → WhatsApp: `template_name`, `template_language`; la plantilla
  tiene dos variables: número del ticket y texto) la respuesta sale dentro de
  ella; sin plantilla, el agente recibe un aviso y no se guarda nada. Los
  adjuntos solo salen dentro de la ventana. La bandeja enseña la ventana y cómo
  salió cada mensaje (con plantilla, no entregado, fuera de ventana).
- Las respuestas públicas que un agente escribe **en el ticket** también salen
  por WhatsApp si el ticket tiene una conversación abierta.

### Chat del portal y bandeja, inmediatos

- Van por los WebSocket que ya había: el del portal
  (`/ws/portal-notifications`) y el de avisos de los operadores
  (`/ws/notifications`). Mensaje nuevo, «escribiendo…», «leído» y traspaso a
  agente llegan al momento. Una sola conexión por pestaña (el portal la
  comparte entre la página y el chat).
- **Acotado**: el cliente solo recibe y toca sus conversaciones; un operador
  recibe las de su empresa mientras tiene la bandeja abierta (latido cada
  30 s).
- **Reconexión** con espera creciente; al volver, se recupera lo que llegó sin
  socket. **Sondeo** (5 s) solo si el socket no está.
- Con varios procesos hace falta Redis (`REDIS_URL`): los avisos van por el
  canal de cada destinatario.

### Asistente del portal con IA

> **21-12-2026 (PENDIENTE 93):** el portal ya no usa este flujo por separado. El asistente único del portal
> (`portal_valor/asistente_unico.py`, [portal/PORTAL_DE_VALOR.md §8](portal/PORTAL_DE_VALOR.md)) ofrece estas mismas
> herramientas (tickets, base de conocimiento, catálogo y contraseña, con las mismas tablas, políticas y propuestas)
> junto a las de la cuenta en **una sola llamada** a la IA (función `portal_valor`); `SD_PORTAL_ASSISTANT_AI` sigue
> siendo el interruptor (apagado = palabras).
> **21-12-2026 (PENDIENTE 94):** retirado el código muerto del flujo antiguo: `asistente_del_portal_ia.py` (entero),
> `asistente_del_portal.interpretar`, el ajuste `SD_PORTAL_ASSISTANT_MAX_TOKENS` (el tope es
> `PORTAL_ASISTENTE_CUENTA_MAX_TOKENS`) y la función `portal_assistant` del Hub de IA (una ruta guardada con ese nombre
> se ignora). Siguen el canal de traducción `portal_assistant`, la clave `portal_assistant` de la copia RGPD y la
> auditoría `PORTAL_ASSISTANT`. Lo de abajo es el diseño original (histórico).

- **Entiende con la IA de la empresa** (módulo `portal_assistant`: su
  proveedor y modelo se eligen en *Hub de IA → Por función*; cuenta para el
  tope de gasto diario y pasa los guardarraíles de gobierno). Elige una
  herramienta del portal: estado de **sus** tickets, **buscar en la base de
  conocimiento** publicada (solo artículos públicos, en su idioma si hay
  versión), **pedir del catálogo** o **restablecer la contraseña**. Las dos
  últimas solo se **proponen**: se crean cuando el cliente pulsa *Sí, pedirlo*.
- El servidor valida todo lo que dice el modelo (herramienta en
  `POLITICAS_DEL_PORTAL`, ticket del cliente, servicio de su catálogo
  visible); una herramienta desconocida no se ejecuta.
- Contesta en el **idioma del portal** (los 8) y conserva los últimos turnos
  como contexto.
- **Sin IA** (sin proveedor, error, tope de gasto alcanzado o respuesta
  ilegible) o con `SD_PORTAL_ASSISTANT_AI` apagado: el reconocimiento por
  palabras de siempre, con el aviso «La IA no está disponible ahora».
- **Auditoría**: cada acción (consulta, búsqueda, propuesta, confirmación,
  descarte) queda como `PORTAL_ASSISTANT` con su motor (`ai` | `rules`).

### Ajustes nuevos (Service Desk)

| Ajuste | Por defecto | Qué hace |
|---|---|---|
| `SD_SLACK_TICKET_CHANNEL` | vacío | Canal donde se publica la tarjeta de cada ticket nuevo (hilo atado) |
| `SD_SLACK_INTAKE_CHANNELS` | vacío | Canales de entrada: cada mensaje raíz abre un ticket |
| `SD_CHANNEL_MAX_ATTACHMENT_MB` | 16 | Tope de los adjuntos de WhatsApp y Slack |
| `SD_PORTAL_ASSISTANT_AI` | sí | El asistente del portal entiende con la IA |

Credenciales nuevas: `slack.bot_token` (cifrada), `whatsapp.template_name` y
`whatsapp.template_language`. Migración `179_canales_tiempo_real`.

### Límites

- Slack: no se sincronizan ediciones ni borrados de mensajes del hilo; la
  tarjeta y el prefijo del autor van en castellano.
- WhatsApp: fuera de la ventana no salen adjuntos (Meta solo admite
  plantillas); la plantilla debe tener exactamente dos variables de cuerpo.
- Los adjuntos que llegan por un canal no se envían de vuelta al cliente del
  chat del portal (el portal ve los documentos de su ticket).
- El asistente del portal no ejecuta nada por su cuenta: toda petición pasa por
  la confirmación del cliente.

### CMDB de software y vulnerabilidades (19-11-2026)

Qué software corre en cada CI, con qué está hecho (SBOM), con qué configuración, qué vulnerabilidades le afectan y su remediación: ver [CMDB_SOFTWARE_Y_VULNERABILIDADES.md](CMDB_SOFTWARE_Y_VULNERABILIDADES.md). El análisis de impacto de un cambio incluye `software_on_cis`; un hallazgo abre ticket, problema o cambio sobre los CIs afectados.

## Arreglos de la auditoría del 22-11-2026 (informe 03, 23-11-2026)

Qué cambia para quien usa y opera el Service Desk. Detalle y estado por hallazgo:
`docs/auditoria/PENDIENTE.md`.

- **Agente autónomo.** La confianza es 0-1 de verdad (la puntuación de la base de conocimiento se
  divide entre 100) y los umbrales `SD_AUTONOMY_*` vuelven a decidir. Un playbook casa por palabra
  completa de sus `trigger_keywords` (una categoría sola no basta). Un ticket que hable de seguridad
  (phishing, malware, brecha…) siempre va a una persona (motivo `seguridad`).
- **Auto-resolución con IA.** La confianza que declara el modelo ya no cuenta (base de conocimiento
  60 % + histórico 40 %). La propuesta queda como **borrador interno** salvo que la empresa active
  la regla `auto_publish` en la configuración de auto-resolución; aun así no se publica sin artículo
  de la base de conocimiento ni si el texto parece una inyección de instrucciones. El texto del
  ticket va al modelo delimitado como dato. La llamada lleva la empresa del ticket: aplica sus
  guardarraíles y su redacción de datos personales (sin usuario, con el sujeto de sistema). La
  resolución pasa por la vía normal: historial, SLA, encuesta y auditoría. El bucle de aprendizaje
  cuenta también las reaperturas.
- **Cambios.** Máquina de estados (`TRANSICIONES_DE_CAMBIO`): `borrador → enviado/revisión CAB →
  aprobado → programado → en curso → implantado → revisión → cerrado`; `aprobado` solo lo da el
  CAB (o un administrador fuera del comité, o la auto-aprobación de un estándar de bajo riesgo). Un
  despliegue solo arranca sobre un cambio aprobado o programado. El solicitante no vota su cambio;
  un CAB ya votado no se reinicia; el fast-track de emergencia abre un ECAB con los aprobadores
  indicados (sin el solicitante) en vez de aprobar con una sola persona. El informe semanal de
  cumplimiento lee quién aprobó de verdad (`approved_by`) y los cambios `closed_failed`.
- **SLA.** La pausa se cuenta en el **calendario del SLA** (horario laboral, festivos), no en reloj
  de pared; reanudar a mano no la cuenta dos veces; pasar de una espera a otra no la pierde;
  resolver un ticket en espera cierra la pausa. Si el enrutado cambia la prioridad, los
  vencimientos se recalculan.
- **Enrutado y asignación.** Solo reglas y agentes de la empresa del ticket; sin empresa, el ticket
  queda en la cola. Las acciones de una regla se validan (prioridad, nivel, grupo y agente de la
  empresa).
- **Canales.** Correo: el remitente actúa como esa persona solo con SPF/DKIM/DMARC superados
  (`SD_INBOUND_REQUIRE_SENDER_AUTH`, `SD_INBOUND_AUTHSERV_ID`). Slack: la persona se identifica por
  su ID de Slack (`users.info` → correo), no por el nombre que ella misma elige.
- **Problemas y conocimiento.** La RCA con IA funciona; un aviso del proveedor no se escribe como
  causa raíz. El artículo que nace de un error conocido queda **en revisión** e interno. El
  incidente mayor agrupa sus tickets. La fusión solo une tickets de la misma empresa y cliente.
- **Flujos.** Una rama sin conectar deja el run en error (no sigue por la primera arista); un
  evento sin empresa no lanza flujos; un nodo de aprobación exige el rol del nodo.

**GRC.** Auditoría nueva: cada resolución automática (`audit_log` con `origen`), cierre y
reapertura de periodos de ingresos. Retención: 9 tipos nuevos (ver README, §15). Privilegios:
`GET /services/{id}/provisioning` pasa a administración; exportar BI a Excel/Word exige
`analitica.ver`. RGPD: la supresión solo toca filas de las empresas de la persona.

### Ronda 2 de service desk (23-11-2026)

Cambios visibles de los hallazgos medios y bajos del informe 03:

- **Filtro «SLA incumplido»** del listado: descuenta las pausas (en el calendario del SLA), no cuenta la
  respuesta ya dada a tiempo y un ticket en espera tiene el reloj parado.
- **Búsqueda** de tickets: `%` y `_` se buscan como texto.
- **Portal**: el contrato y el CI que cuelga un cliente han de ser suyos (contrato de su cliente; CI de su
  proyecto); si no, 404.
- **Escalado**: la cola de destino, la cola de la regla y las personas a avisar han de ser de la empresa
  (422 `escalado_cola_ajena` / `escalado_destinatario_ajeno`); mover de cola o subir la prioridad deja historial.
- **Enrutado**: las condiciones de hora y día usan la zona horaria de la empresa (`DEFAULT_TIMEZONE`) y
  admiten rangos que cruzan la medianoche («22:00-06:00»).
- **Cambios**: las fechas con zona («…+01:00») se guardan convertidas a UTC; una fecha ilegible es 422.
  Los avisos por Slack van al webhook de la empresa del cambio (credencial Slack o ajuste
  `SLACK_WEBHOOK_URL` de la empresa), nunca al global. El script de marcha atrás trae el plan comentado:
  se revisa y se activa paso a paso.
- **Peticiones del catálogo**: si alguna tarea se cancela, la petición ya no se resuelve sola; decide el agente.
- **CSAT**: solo 1 a 5 (422 fuera de rango).
- **Avisos de ticket**: el webhook, los flujos y el cierre de la petición se hacen antes de enviar correos
  y SMS, para que un reintento no los repita.
- **Jira**: el estado que llega de Jira pasa por el flujo central (historial, SLA, encuesta, auditoría).
- **Buzón de entrada**: la prueba de conexión dice el tipo de error, no el texto del servidor.
- **Informe de cumplimiento**: la muestra de cuentas inactivas lleva ids, no correos.
- **Formularios dinámicos**: leerlos ya no guarda las reglas por defecto.

Las sesiones del agente de voz están en su tabla `sd_voice_sessions` (migración 200,
`service_desk/voice_agent_service.py`), con retención y bloqueo legal (`app/db/bloqueo_legal.py`); en
`AppSetting` solo queda la configuración.

### Catálogo de cambios estándar (23-11-2026, A-SD19)

ITIL 4: un cambio estándar es un procedimiento **preaprobado** por el CAB, no un
tipo que declara el solicitante. Antes bastaba con elegir «estándar» para que un
cambio de riesgo bajo se aprobase solo (hallazgo A-SD19 del informe 03).

**El modelo** (`sd_standard_change_models`, uno por empresa; *Configuración →
Service desk → Cambios estándar*, capacidad `sd.gestionar`):

- nombre, descripción, **procedimiento** (pasos de implantación), vuelta atrás y prueba:
  rellenan los planes del cambio que lo use si vienen vacíos;
- **riesgo máximo** (`low` … `critical`);
- **alcance**: CIs concretos, tipos de CI y servicios (un CI de tipo `service` y los CIs
  relacionados con él en la CMDB, un salto). Sin nada marcado vale para cualquier CI;
  con algo marcado, **todos** los CIs afectados del cambio tienen que caer dentro (y el
  cambio necesita al menos uno);
- ciclo de vida: `proposed` → `approved` → `suspended` → (`proposed`) y `retired` (baja
  lógica, `is_active = false`); estados en `app/models/service_desk/_enums.py`
  (`ESTADO_MODELO_*`);
- quién lo propuso, **quién lo aprobó y cuándo**, **próxima revisión** (`next_review_at` =
  aprobación + `review_interval_days` del modelo o `SD_STANDARD_CHANGE_REVIEW_DAYS`);
- **uso** (`use_count`: cambios aprobados con el modelo) y **tasa de fallo**
  (`failure_count` / cierres).

**Reglas** (`app/services/service_desk/cambios_estandar_service.py`):

- Proponer y editar: `sd.gestionar`. **Aprobar como estándar**: `sd.gestionar`, ser
  miembro de la cola del CAB (`SD_CAB_GROUP_ID`) o administrador, y **no** haberlo
  propuesto (SoD, `exigir_que_no_sea_suyo`, módulo GRC `itsm_change`).
- Editar el procedimiento, la vuelta atrás, la prueba, el riesgo o el alcance de un
  modelo aprobado lo devuelve a `proposed`: lo aprobado era otro procedimiento.
- **Vigente** = aprobado, activo y con la revisión sin vencer. Caducada la revisión,
  deja de ser estándar hasta que se vuelva a aprobar.
- Cada cierre de un cambio estándar (`closed_success` / `closed_failed`) suma al modelo.
  Con al menos `SD_STANDARD_CHANGE_MIN_CLOSURES` cierres y una tasa de fallo por encima de
  `SD_STANDARD_CHANGE_MAX_FAILURE_PCT`, el modelo **se suspende solo** y sus cambios
  vuelven al CAB. Reactivarlo lo deja en `proposed` (nueva aprobación) con los
  contadores de cierre a cero.
- **El tipo lo fija el servidor.** Al crear un cambio, `change_type` llega siempre como
  `normal` salvo que se pida `standard` **con** `standard_model_id`:
  - sin modelo: 422 `cambio_estandar_sin_modelo`;
  - modelo de otra empresa, sin aprobar, suspendido, caducado, de baja, con riesgo menor
    que el del cambio o fuera de alcance: 409 `cambio_estandar_no_aplica` con el motivo
    (`sin_aprobar`, `suspendido`, `caducado`, `retirado`, `riesgo`, `fuera_de_alcance`…).
  - El tipo y el modelo solo se cambian en `draft`/`submitted` (409 `cambio_tipo_no_editable`).
- **Auto-aprobación**: además de `auto_risk_score ≤ SD_CHANGE_AUTO_APPROVE_MAX_RISK`, el
  modelo tiene que seguir encajando al enviar el cambio; si ya no (suspendido, caducado,
  fuera de alcance), el servidor lo pasa a `normal` y va al CAB.
- El flujo de demanda (`tipo_cambio = estandar`) necesita `modelo_estandar_id` en el
  expediente; sin él crea un cambio normal.

**API** (`/api/v1/sd/standard-changes`): `GET` (lista; `solo_vigentes=true` para el
selector del alta de cambio; `incluir_bajas`), `GET /{id}`, `POST` (proponer), `PATCH /{id}`,
`POST /{id}/approve`, `POST /{id}/suspend` (`reason`), `POST /{id}/reactivate`,
`DELETE /{id}` (baja). Leer: `sd.completo`; el resto, `sd.gestionar`.

**Pantalla del cambio**: en el alta (*Service Desk → Cambios → Nuevo*), al elegir el tipo
«Estándar» aparece el selector de modelo (solo los vigentes); sin modelo no se puede crear.

**GRC**: altas, ediciones, aprobaciones, suspensiones (a mano o automáticas, con la tasa),
reactivaciones y bajas van a `audit_log` (`resource = sd_standard_change_model`,
`metadata.accion`). El modelo no tiene datos personales salvo quién propuso y aprobó
(claves a `users`, `ON DELETE SET NULL`). No se borra: la baja es lógica y los cambios que
lo usaron conservan la referencia (`sd_change_requests.standard_model_id`, `ON DELETE SET
NULL`). Migración: `198_cambios_estandar_y_portal`.

## Diseñador de flujos sobre el núcleo común (30-11-2026, D-01)

- La expresión de un nodo de decisión (`campo OP valor`, nueve operadores, o `campo` solo) se lee con el adaptador
  del lenguaje común (`flujos_comunes.condiciones.desde_expresion_sd`); sigue sin haber `eval`. Diferencia: un número
  que llega como texto se compara como número.
- El nodo `approval` exige además la segregación de funciones común: quien lanzó la ejecución no la aprueba (403 y
  registro SoD).
- `http_call` y `create_ticket` usan las acciones comunes (`llamar_webhook` con el guardia de salida central;
  `crear_ticket` con la numeración del SD). Mismas ramas y mismo resultado guardado en el paso.
- Las esperas (`wait`) las despierta el latido común `flujos-reloj` (cada minuto).

### Ejecución sobre el motor BPMN común (30-11-2026, FLUJOS_EN_BPM P4/P6)

- Cada versión publicada de un blueprint se traduce al guardar a un proceso BPMN ejecutable (el proceso del
  blueprint en el BPM, con huella). Las ejecuciones **nuevas** (botón «Ejecutar», API
  `POST /workflow-designer/blueprints/{id}/runs` y disparadores de ticket) son instancias del motor BPMN común;
  la pantalla de ejecuciones, su detalle, «Reanudar» y «Cancelar» funcionan igual (mismas rutas y misma forma).
- Cada nodo automático (estado, decisión, aviso, llamada HTTP, crear ticket) se ejecuta con el mismo ejecutor de
  siempre; la rama se elige con la misma regla (rama exacta, `next` con una sola salida, salida por defecto). La
  aprobación también se puede decidir desde la bandeja del BPM, con el mismo rol y la misma segregación.
- Un disparador de ticket arranca el flujo dentro de la transacción del ticket (como antes) y, si no puede, el
  ticket sigue su camino (se anota en el log). No se arranca otro flujo del mismo blueprint sobre el mismo ticket
  mientras uno esté vivo (en cualquiera de los dos motores).
- Lo que ya estaba en curso en el motor viejo termina en él. Ajuste `FLUJOS_EN_MOTOR_BPMN` por empresa
  (Configuración → Automatizaciones) para volver atrás mientras el motor viejo no se haya retirado; se retira solo
  (copia comprobada fila a fila de `sd_workflow_runs`/`sd_workflow_run_steps` a las instancias, con los mismos
  ids) cuando ya no le queda nada en curso. Detalle: [docs/BPM.md](BPM.md) §15.

## Sin ids a la vista (30-11-2026)

Regla permanente de la herramienta (docs/GUIA_DE_DISENO.md §10 «Nunca ids a la vista»). En este módulo:

- Ejecuciones del diseñador: `target_entity_label` (número/código y título del destino) y `current_node_type` (el nodo actual por su tipo traducido) junto a los ids; la cabecera de una ejecución es «Ejecución del <fecha>», no el id.
- Correlación de alertas: `ci_label` y `root_ci_labels` («código · nombre» del CI).
- Auditoría del chat (Administración del chat): `entity_label` y `actor_name`; tipo y acción traducidos (`legible.tipo`, `legible.accion`).
- Detecciones de seguridad: el título cita a la persona por su nombre.

## Campos dinámicos en el motor de formularios común (Auditorías F7, 30-11-2026)

Los **campos** de los formularios dinámicos de una empresa (`fields`) viven en el motor de formularios común
([AUDITORIAS.md](AUDITORIAS.md) §16): una plantilla con el **mismo id** que su fila de `sd_dynamic_form_rules` (`uso
= service_desk`), una versión congelada por cada cambio; el tipo exacto (`context_ci`, …), la fuente y el atributo en
`extra`. Los **valores de cada ticket** son su envío (`frm_envios`, mismo id que el ticket), evaluado con el tipo, el
impacto y la urgencia del ticket como contexto de las condiciones; antes eran un ajuste por ticket en `app_settings`.
`GET/PUT /sd/dynamic-forms` y el historial siguen igual (dan y reciben las reglas completas). Las **pistas de
enrutado** no son un formulario (medido): se quedan en `regla_json` y, como la visibilidad, se evalúan en pantalla con
el dialecto común (`cumple`: todos los operadores y combinadores; antes solo `equals` e `in`). Las reglas globales
del portal (sin empresa) siguen en `app_settings`. Migración `242_formularios_comunes_datos` (copia comprobada fila a
fila; borra los ajustes por ticket copiados y quita `fields` de `regla_json` solo si cuadra).

Desde la migración 256 cada guardado de las reglas deja además su entrada en la auditoría común encadenada
(`sd.dynamic_forms`: quién, por qué, de qué versión a cuál); las últimas 30 versiones siguen en
`sd_dynamic_form_rule_history` para restaurar.

## Historiales en la auditoría común (01-12-2026, migración 256)

El historial del ticket, la línea del SLA y el historial de cada CI ya no son tablas propias
(`sd_ticket_history`, `sd_sla_events`, `cmdb_changelog`): cada cambio es una entrada de la auditoría común encadenada
(`audit_logs`, con su huella y triggers de solo añadir). Detalle y decisión tabla a tabla en
[propuestas/DUPLICADOS.md](propuestas/DUPLICADOS.md) (D-15, historiales de producto).

- **Historial del ticket** (`sd_ticket.history`; `app/services/service_desk/historial_del_ticket.py`): lo que se ve en
  el detalle y en el portal tiene la misma forma. Estado, prioridad, agente y cola no se apuntan dos veces: la entrada
  de su evento de ticket es la línea del historial. Por eso ahora aparecen también los cambios hechos desde el portal,
  los flujos o el correo. La regla de escalado «reabierto» y la validación de la autorresolución leen de aquí.
- **Línea del SLA** (`GET /sd/tickets/{id}/sla/events`): pausar y reanudar dejan su entrada (`sd_ticket.sla`); los
  avisos e incumplimientos de SLA, OLA y UC son su evento de ticket (una sola entrada por hecho).
- **Historial del CI** (`GET /sd/cmdb/{id}/changelog`, deriva del descubrimiento, vista por máquina del software):
  misma forma; el resumen sale en el idioma de quien mira (claves `historial.ci_*` y `historial.sw_*`).
- **Escalado:** el evento `escalated` de la cadena lleva el id de la regla. Desde el 07-12-2026 (PENDIENTE 30,
  migración 270) es el **único** registro del disparo: el motor lee de ahí el último disparo de cada regla en cada
  ticket (`metadata.disparado_en`), y la lista «Últimos escalados» de Ajustes y la métrica de BI también;
  `sd_escalation_logs`, que guardaba lo mismo, se retiró.
- El historial ya no desaparece al borrar el ticket o el CI; lo importado conserva su id en pantalla.

## Rendimiento con la demo de 10 años (13-12-2026, PENDIENTE 78)

- **Candidatos de enrutado (`GET /sd/tickets/{id}/routing-candidates`)**: la puntuación de cada agente
  (`ml_routing_service._Lote`) se calcula para todo el grupo con consultas agrupadas (tickets abiertos, feedback de
  enrutado con su velocidad y CSAT, CSAT de tickets cerrados de respaldo y media global perezosa), con la misma
  semántica de filtros que antes; `score_agent_for_ticket_ml` usa el mismo lote con un solo agente. Mismas puntuaciones
  en 120 tickets de 8 grupos. ~700 consultas y ~2,1 s → 29 consultas y 150-290 ms (grupo de 72 personas).
- **Calendario SLA**: `sla_service.calendario_del_ticket` se memoriza por sesión (política y empresa); se olvida al
  confirmar o deshacer.
- **Lista de tickets**: carga el elemento de servicio con `selectinload` (una consulta en lugar de una por ticket) e
  índice `ix_sd_tickets_organization_id_created_at` (migración 361): la consulta de la página, 310 ms → 4 ms.

## Fichas, enlaces y correcciones (17-12-2026, PENDIENTE 88)

- **Direcciones**: pestaña, ticket, problema, cambio, artículo, filtros y herramienta (`?herramienta=`) van en la URL.
  `GET /sd/tickets` admite `abiertos`, `desde` y `hasta`.
- **Incidente mayor**: `GET /sd/major-incidents/{id}` (tickets con el alcance de quien mira) y `PATCH` (`sd.administrar`,
  auditado). `resolved_at` se pone al resolver y se quita al reabrir. Las personas elegidas tienen que ser de la empresa.
- **Tiempo del ticket**: `GET /sd/tickets/{id}/time-logs`; `PATCH` y `DELETE …/{log}` (`sd.trabajar`). Solo el autor o
  `sd.administrar` (403 `tiempo_de_otro`) y nunca lo que ya pasó a partes (409 `tiempo_en_partes`). El total del ticket se
  ajusta con la diferencia.
- **Problemas**: `DELETE /sd/problems/{pid}/link-ticket/{tid}` desvincula sin borrar el ticket. Crear o pasar un problema a
  «error conocido» lo publica a la vez en la lista de errores conocidos, y exige solución temporal (400
  `error_conocido_sin_solucion_temporal`); tampoco se puede vaciar después. Lo que se corrige después en el problema (título, descripción, causa y solución
  temporal) se copia a su error conocido activo.
- **Quién ve los problemas**: toda la empresa (`scope_problem_query`). Antes se acotaba por responsable, proyecto o CI, y uno
  sin ninguno de los tres no lo veía nadie. Crear, editar y desvincular siguen en `sd.administrar`.
- **Conocimiento**: `PUT /sd/kb/corrections/{id}` (`sd.completo`) corrige una respuesta guardada; si cambia la pregunta, se
  vuelve a indexar. Las versiones de un artículo se leen y se recuperan.
- **CMDB**: `GET /sd/cmdb/{id}/detail` (datos, zona y hasta 50 tickets visibles) y `POST /sd/cmdb/{id}/merge`
  (`cmdb.administrar`): todo lo que apunta al duplicado (tickets, relaciones, activos, cambios, problemas…) pasa al que se
  conserva, se quitan las relaciones repetidas y el duplicado queda **retirado, no borrado**. Los dos historiales dicen con
  quién se fusionó. Un elemento ya retirado no se fusiona (409). **No hay forma de deshacerlo.** La fusión masiva del informe
  de duplicados usa el mismo servicio (`app/services/cmdb/fusion.py`).
- **Límite**: el selector de cambio de los planes de despliegue enseña los 200 primeros.
