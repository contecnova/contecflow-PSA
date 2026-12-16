# 23 · Trabajos de fondo (UAT-FON)

Alcance: tareas programadas y a demanda del worker (`app/worker.py`, `docs/WORKER_TASKS.md`). Para cada una se indica cómo provocarla y qué comprobar en pantalla. Formas de provocar una tarea: esperar a su hora; ejecutarla en el proceso con `python -c "from app.worker import <tarea>; <tarea>()"`; o encolarla con `<tarea>.delay()` y mirar con `celery -A app.worker.celery_app inspect active` o `inspect scheduled`. La zona horaria de las horas programadas es la de la instalación (por defecto Europe/Madrid). Los casos no dependen de servicios externos salvo los indicados.

| Bloque | Casos |
|---|---|
| Planificador y seguridad de arranque | UAT-FON-001 a 004 |
| Tareas a demanda | UAT-FON-005 a 008 |
| Proyectos, tiempo y facturación | UAT-FON-009 a 018 |
| Service desk, SLA y automatizaciones | UAT-FON-019 a 028 |
| Documentos, cuaderno y conocimiento | UAT-FON-029 a 034 |
| Seguridad, cumplimiento y auditoría | UAT-FON-035 a 046 |
| Personas, ausencias y avisos | UAT-FON-047 a 052 |
| Analítica, IA y mantenimiento | UAT-FON-053 a 061 |

## Planificador y seguridad de arranque

### UAT-FON-001 · Un solo planificador activo
- **Ruta:** arranque del servicio · **Rol:** operador · **Tipo:** funcional
- **Precondición:** entorno de pruebas con Celery.
- **Pasos:**
  1. Arrancar con solo el planificador de la API activo.
  2. Revisar el registro de arranque.
- **Esperado:**
  - Las tareas programadas se registran una vez; no hay ejecuciones duplicadas.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-FON-002 · Los dos planificadores a la vez
- **Ruta:** arranque del servicio · **Rol:** operador · **Tipo:** negativo
- **Precondición:** ambos planificadores activados.
- **Pasos:**
  1. Arrancar.
- **Esperado:**
  - El arranque aborta con mensaje claro, salvo que la comprobación esté desactivada expresamente.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-FON-003 · Zona horaria de las tareas
- **Ruta:** registro del worker · **Rol:** operador · **Tipo:** funcional
- **Precondición:** zona horaria definida.
- **Pasos:**
  1. Cambiar la zona y reiniciar.
  2. Comprobar la hora de ejecución de una tarea diaria.
- **Esperado:**
  - Se ejecuta a la hora local de la zona configurada.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-FON-004 · Worker caído y recuperación
- **Ruta:** Alertmanager · **Rol:** operador · **Tipo:** negativo
- **Precondición:** pila de observabilidad.
- **Pasos:**
  1. Parar el worker, esperar la alerta y volver a arrancarlo.
- **Esperado:**
  - Salta la alerta y, al volver, las tareas pendientes se ejecutan sin duplicarse.
- **Resultado:** ☐ OK ☐ KO — notas:

## Tareas a demanda

### UAT-FON-005 · Entrega de webhooks con reintentos
- **Ruta:** /settings (webhooks) · **Rol:** admin · **Tipo:** funcional
- **Precondición:** receptor que falla.
- **Pasos:**
  1. Provocar un evento y observar el registro de entregas.
- **Esperado:**
  - Tres reintentos con esperas de 60, 300 y 1800 segundos y estado final fallida.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-FON-006 · Ejecución en segundo plano de tareas largas
- **Ruta:** pantalla que lance una exportación grande · **Rol:** admin · **Tipo:** funcional
- **Precondición:** datos de la demo.
- **Pasos:**
  1. Lanzar una exportación o informe pesado.
- **Esperado:**
  - La pantalla no se bloquea y al terminar aparece el resultado o aviso.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-FON-007 · Tarea de agente con límite de tiempo
- **Ruta:** /nexus-agent · **Rol:** pm (`ana.torres@example.com`) · **Tipo:** negativo
- **Precondición:** proveedor de IA configurado.
- **Pasos:**
  1. Lanzar una tarea de agente muy larga.
- **Esperado:**
  - Se corta en el límite de tiempo (aviso a los 280 s y fin a los 300 s) con mensaje claro, sin bloquear al resto.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-FON-008 · Sincronización de datos de un conector
- **Ruta:** mercado de conectores · **Rol:** admin · **Tipo:** funcional
- **Precondición:** conector instalado.
- **Pasos:**
  1. Lanzar la sincronización.
- **Esperado:**
  - Resultado y fecha de última sincronización visibles.
- **Resultado:** ☐ OK ☐ KO — notas:

## Proyectos, tiempo y facturación

### UAT-FON-009 · Recordatorios de evaluaciones
- **Ruta:** /performance · **Rol:** employee (`luis.vega`) · **Tipo:** funcional
- **Precondición:** evaluación pendiente.
- **Pasos:**
  1. Ejecutar la tarea de recordatorios diarios.
- **Esperado:**
  - El empleado recibe el aviso en su campana, una sola vez por día.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-FON-010 · Motor de alertas diario
- **Ruta:** /alertas · **Rol:** pm · **Tipo:** funcional
- **Precondición:** proyecto con desviación de presupuesto.
- **Pasos:**
  1. Ejecutar el motor de alertas.
- **Esperado:**
  - Aparece la alerta y no se duplica al ejecutarlo de nuevo.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-FON-011 · Avisos de campaña de presupuestos
- **Ruta:** campana · **Rol:** pm · **Tipo:** funcional
- **Precondición:** campaña de presupuestos abierta con fecha próxima.
- **Pasos:**
  1. Ejecutar el recordatorio.
- **Esperado:**
  - Los responsables reciben el aviso con la fecha límite.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-FON-012 · Imputaciones que faltan
- **Ruta:** campana y /timesheets · **Rol:** employee (`luis.vega`) · **Tipo:** funcional
- **Precondición:** empleado sin imputar el día anterior.
- **Pasos:**
  1. Ejecutar la comprobación y el resumen de imputaciones.
- **Esperado:**
  - El empleado y su responsable reciben el aviso y quien sí imputó no.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-FON-013 · Facturas de iguala
- **Ruta:** /finance (facturas) · **Rol:** admin · **Tipo:** funcional
- **Precondición:** contrato de iguala con periodo cumplido.
- **Pasos:**
  1. Ejecutar la generación de facturas de iguala.
- **Esperado:**
  - Se crea una factura por contrato y no se repite al volver a ejecutar.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-FON-014 · Informes programados
- **Ruta:** /reports · **Rol:** pm · **Tipo:** funcional
- **Precondición:** informe programado con destinatarios.
- **Pasos:**
  1. Ejecutar la tarea horaria en su hora.
- **Esperado:**
  - Se envía el informe a los destinatarios y se anota la última ejecución.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-FON-015 · Reconocimiento mensual de ingresos
- **Ruta:** /finance · **Rol:** admin · **Tipo:** auditoría
- **Precondición:** contratos con ingresos por reconocer.
- **Pasos:**
  1. Ejecutar la tarea mensual.
- **Esperado:**
  - Se generan los asientos del mes una sola vez y constan en auditoría.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-FON-016 · Tipos de cambio
- **Ruta:** /settings (monedas) · **Rol:** admin · **Tipo:** funcional
- **Precondición:** fuente de cambios accesible (si no, anotarlo).
- **Pasos:**
  1. Ejecutar la actualización de tipos de cambio.
- **Esperado:**
  - Los tipos se actualizan con fecha; si la fuente falla, se conservan los anteriores y se avisa.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-FON-017 · Sincronización periódica con Jira
- **Ruta:** /settings (Jira) · **Rol:** admin · **Tipo:** funcional
- **Precondición:** Jira configurado (o emulador).
- **Pasos:**
  1. Ejecutar la sincronización.
- **Esperado:**
  - Se traen los cambios y se muestra la última sincronización; los errores no rompen la tarea.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-FON-018 · Curva S diaria
- **Ruta:** proyecto > valor ganado · **Rol:** pm · **Tipo:** funcional
- **Precondición:** proyecto con planificación.
- **Pasos:**
  1. Ejecutar la tarea diaria.
- **Esperado:**
  - Se añade el punto del día en la curva S del proyecto.
- **Resultado:** ☐ OK ☐ KO — notas:

## Service desk, SLA y automatizaciones

### UAT-FON-019 · Vigilancia de SLA (cada 5 minutos)
- **Ruta:** service desk · **Rol:** pm · **Tipo:** funcional
- **Precondición:** ticket con SLA a punto de vencer.
- **Pasos:**
  1. Ejecutar la vigilancia.
- **Esperado:**
  - El ticket se marca en riesgo o incumplido y se avisa al responsable una sola vez.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-FON-020 · Lectura de buzones (cada 2 minutos)
- **Ruta:** service desk · **Rol:** pm · **Tipo:** funcional
- **Precondición:** buzón configurado (o emulador) con un correo nuevo.
- **Pasos:**
  1. Esperar a la lectura o ejecutarla.
- **Esperado:**
  - Se crea el ticket y el correo no se procesa dos veces.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-FON-021 · Eventos de tickets
- **Ruta:** service desk · **Rol:** pm · **Tipo:** funcional
- **Precondición:** automatización que reaccione a un evento de ticket.
- **Pasos:**
  1. Cambiar el estado de un ticket y esperar la tarea de eventos.
- **Esperado:**
  - La automatización se ejecuta una vez y queda registrada en su historial.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-FON-022 · Eventos y barrido de automatizaciones
- **Ruta:** /automations · **Rol:** pm · **Tipo:** funcional
- **Precondición:** automatización activa.
- **Pasos:**
  1. Provocar el evento y esperar el barrido de 15 minutos.
- **Esperado:**
  - Se ejecuta y consta en el historial sin duplicados.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-FON-023 · Reloj de flujos (cada minuto)
- **Ruta:** /bpm · **Rol:** pm · **Tipo:** funcional
- **Precondición:** flujo con temporizador.
- **Pasos:**
  1. Esperar al vencimiento del temporizador.
- **Esperado:**
  - El flujo avanza al paso siguiente en el minuto siguiente.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-FON-024 · Reconciliación de flujos de BPM
- **Ruta:** /bpm · **Rol:** pm · **Tipo:** funcional
- **Precondición:** flujos con estado inconsistente de pruebas.
- **Pasos:**
  1. Ejecutar la reconciliación de las 03:40.
- **Esperado:**
  - Se corrigen los flujos y queda registro de lo corregido.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-FON-025 · Detección automática de problemas
- **Ruta:** service desk > Problemas · **Rol:** pm · **Tipo:** funcional
- **Precondición:** varios incidentes repetidos.
- **Pasos:**
  1. Ejecutar la detección.
- **Esperado:**
  - Se propone o crea un problema agrupando los incidentes, sin duplicar.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-FON-026 · Descubrimiento de CMDB
- **Ruta:** /cmdb · **Rol:** admin · **Tipo:** funcional
- **Precondición:** origen de descubrimiento configurado (o emulador).
- **Pasos:**
  1. Ejecutar el descubrimiento y el de software diario.
- **Esperado:**
  - Los elementos nuevos aparecen y los existentes se actualizan.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-FON-027 · Sincronización de ticket a PR
- **Ruta:** ticket a PR · **Rol:** pm · **Tipo:** funcional
- **Precondición:** ejecución con PR abierto.
- **Pasos:**
  1. Ejecutar la tarea de sincronización.
- **Esperado:**
  - El estado de la ejecución refleja el del PR.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-FON-028 · Reintento de webhooks entrantes
- **Ruta:** auditoría · **Rol:** admin · **Tipo:** auditoría
- **Precondición:** entrada fallida pendiente.
- **Pasos:**
  1. Esperar al ciclo de un minuto.
- **Esperado:**
  - Se reintenta y consta el resultado final.
- **Resultado:** ☐ OK ☐ KO — notas:

## Documentos, cuaderno y conocimiento

### UAT-FON-029 · Avisos del cuaderno
- **Ruta:** cuaderno · **Rol:** employee (`luis.vega`) · **Tipo:** funcional
- **Precondición:** nota con recordatorio vencido.
- **Pasos:**
  1. Ejecutar la tarea de avisos del cuaderno.
- **Esperado:**
  - El autor recibe el aviso una sola vez.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-FON-030 · Papelera del cuaderno
- **Ruta:** cuaderno > Papelera · **Rol:** employee · **Tipo:** funcional
- **Precondición:** notas en papelera pasado el plazo.
- **Pasos:**
  1. Ejecutar la tarea de papelera.
- **Esperado:**
  - Las notas vencidas se eliminan definitivamente y las recientes se conservan.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-FON-031 · Disposición y papelera de documentos
- **Ruta:** /documents · **Rol:** admin · **Tipo:** funcional
- **Precondición:** documentos con plazo de retención cumplido y otros en papelera.
- **Pasos:**
  1. Ejecutar las tareas de documentos.
- **Esperado:**
  - Se aplica la disposición definida; los documentos con bloqueo legal no se tocan.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-FON-032 · Revisión periódica de documentos
- **Ruta:** /documents · **Rol:** responsable del documento · **Tipo:** funcional
- **Precondición:** documento con revisión vencida.
- **Pasos:**
  1. Ejecutar la tarea.
- **Esperado:**
  - El responsable recibe el aviso de revisión.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-FON-033 · Indexado de documentos y conocimiento
- **Ruta:** /documents y base de conocimiento · **Rol:** employee · **Tipo:** funcional
- **Precondición:** documento nuevo.
- **Pasos:**
  1. Esperar a la tarea de indexado y buscar un texto del documento.
- **Esperado:**
  - El documento aparece en la búsqueda.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-FON-034 · Sondeo y retención de reuniones
- **Ruta:** /reuniones · **Rol:** pm · **Tipo:** funcional
- **Precondición:** reuniones con grabación antigua.
- **Pasos:**
  1. Ejecutar sondeo y retención.
- **Esperado:**
  - Se traen reuniones nuevas y se eliminan las que superan el plazo, salvo con bloqueo legal.
- **Resultado:** ☐ OK ☐ KO — notas:

## Seguridad, cumplimiento y auditoría

### UAT-FON-035 · Verificación diaria de la cadena de auditoría
- **Ruta:** /enterprise > Auditoría · **Rol:** admin · **Tipo:** auditoría
- **Precondición:** registros de auditoría existentes.
- **Pasos:**
  1. Ejecutar la tarea de las 03:05 y abrir la pantalla.
- **Esperado:**
  - La cadena figura como íntegra con la fecha de la última verificación.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-FON-036 · Cadena rota detectada
- **Ruta:** /enterprise > Auditoría · **Rol:** admin · **Tipo:** negativo
- **Precondición:** copia de pruebas con un registro alterado a mano.
- **Pasos:**
  1. Ejecutar la verificación.
- **Esperado:**
  - Se señala el punto de rotura y se avisa a los administradores.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-FON-037 · Aplicar retención
- **Ruta:** /grc > Retención · **Rol:** admin · **Tipo:** auditoría
- **Precondición:** datos pasados de plazo.
- **Pasos:**
  1. Ejecutar la tarea de las 02:55.
- **Esperado:**
  - Se eliminan los datos vencidos y el resultado consta en auditoría.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-FON-038 · Retención respeta el bloqueo legal
- **Ruta:** /grc > Retención · **Rol:** admin · **Tipo:** seguridad
- **Precondición:** categoría con «Bloqueo legal» activo.
- **Pasos:**
  1. Ejecutar la retención.
- **Esperado:**
  - Los datos bloqueados no se eliminan.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-FON-039 · Purga de empresas caducadas
- **Ruta:** /organizations · **Rol:** superadmin · **Tipo:** auditoría
- **Precondición:** empresa en cuarentena vencida.
- **Pasos:**
  1. Ejecutar la tarea de las 02:40.
- **Esperado:**
  - La empresa se purga y consta en la auditoría de plataforma; una con bloqueo legal se conserva.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-FON-040 · Seguridad de cuentas diaria
- **Ruta:** /settings/seguridad-de-cuentas · **Rol:** admin · **Tipo:** funcional
- **Precondición:** cuentas con contraseña caducada o inactivas.
- **Pasos:**
  1. Ejecutar la tarea de las 06:40.
- **Esperado:**
  - Se aplican las políticas (caducidad, inactividad) y se avisa a los afectados.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-FON-041 · Caducidad de accesos externos
- **Ruta:** /subcontractors · **Rol:** admin · **Tipo:** seguridad
- **Precondición:** externo con fecha vencida.
- **Pasos:**
  1. Ejecutar la tarea de las 06:30.
- **Esperado:**
  - El acceso se retira y el externo ya no puede entrar.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-FON-042 · Rotación de claves
- **Ruta:** /settings (rotación de claves) · **Rol:** admin · **Tipo:** auditoría
- **Precondición:** política de rotación con plazo cumplido.
- **Pasos:**
  1. Ejecutar la tarea.
- **Esperado:**
  - Se rotan las claves afectadas, el servicio sigue funcionando y consta en auditoría.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-FON-043 · Caducidad de accesos privilegiados
- **Ruta:** /pam · **Rol:** admin · **Tipo:** seguridad
- **Precondición:** acceso privilegiado concedido con plazo corto.
- **Pasos:**
  1. Esperar al ciclo de 5 minutos tras el vencimiento.
- **Esperado:**
  - El privilegio se retira y la persona vuelve a su rol normal.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-FON-044 · Cierre de periodos y volcado de lecturas del superadmin
- **Ruta:** cierre y auditoría · **Rol:** admin · **Tipo:** auditoría
- **Precondición:** periodo de cierre vencido y lecturas de superadmin acumuladas.
- **Pasos:**
  1. Ejecutar las tareas de cierre y de volcado.
- **Esperado:**
  - Se cierra lo vencido y las lecturas del superadmin aparecen en el registro de la empresa.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-FON-045 · Vencimientos de certificaciones y relojes NIS2
- **Ruta:** /certificaciones · **Rol:** admin · **Tipo:** funcional
- **Precondición:** certificación a punto de vencer e incidente NIS2 abierto.
- **Pasos:**
  1. Ejecutar las dos tareas.
- **Esperado:**
  - Avisos de vencimiento y de plazos de notificación al responsable.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-FON-046 · Auditorías: planificar y escalar
- **Ruta:** /auditorias · **Rol:** admin · **Tipo:** funcional
- **Precondición:** auditoría recurrente y acciones vencidas.
- **Pasos:**
  1. Ejecutar planificar y escalar.
- **Esperado:**
  - Se crea la siguiente auditoría y se escalan las acciones vencidas.
- **Resultado:** ☐ OK ☐ KO — notas:

## Personas, ausencias y avisos

### UAT-FON-047 · Ausencias pasadas
- **Ruta:** /absences · **Rol:** hr (`rrhh@example.com`) · **Tipo:** funcional
- **Precondición:** ausencia ya terminada.
- **Pasos:**
  1. Ejecutar la tarea de las 07:10.
- **Esperado:**
  - Las ausencias pasadas se cierran y los saldos se ajustan.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-FON-048 · Resumen diario de avisos
- **Ruta:** correo del usuario · **Rol:** employee · **Tipo:** funcional
- **Precondición:** avisos sin leer.
- **Pasos:**
  1. Ejecutar el resumen diario.
- **Esperado:**
  - Llega un solo resumen con los avisos y respeta el idioma del usuario.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-FON-049 · Tareas de gestión de activos
- **Ruta:** /alm · **Rol:** admin · **Tipo:** funcional
- **Precondición:** licencias o garantías próximas a vencer.
- **Pasos:**
  1. Ejecutar las tareas de activos.
- **Esperado:**
  - Se generan los avisos de vencimiento.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-FON-050 · Revisiones post-incidente vencidas
- **Ruta:** service desk · **Rol:** pm · **Tipo:** funcional
- **Precondición:** revisión post-incidente vencida.
- **Pasos:**
  1. Ejecutar la tarea.
- **Esperado:**
  - El responsable recibe el aviso.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-FON-051 · Idempotencia de los avisos
- **Ruta:** campana · **Rol:** employee · **Tipo:** negativo
- **Precondición:** UAT-FON-009 hecho.
- **Pasos:**
  1. Ejecutar la tarea dos veces seguidas.
- **Esperado:**
  - No se duplican avisos.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-FON-052 · Aislamiento entre empresas en las tareas
- **Ruta:** campana · **Rol:** admin de dos empresas · **Tipo:** seguridad
- **Precondición:** dos empresas con datos.
- **Pasos:**
  1. Ejecutar una tarea de avisos y revisar los resultados de cada empresa.
- **Esperado:**
  - Cada empresa recibe solo sus avisos y datos.
- **Resultado:** ☐ OK ☐ KO — notas:

## Analítica, IA y mantenimiento

### UAT-FON-053 · Reentrenamiento de modelos
- **Ruta:** /semantic-engine · **Rol:** admin · **Tipo:** funcional
- **Precondición:** datos suficientes.
- **Pasos:**
  1. Ejecutar el reentrenamiento de modelos y de perfiles.
- **Esperado:**
  - Se actualiza la fecha de entrenamiento y las sugerencias siguen funcionando.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-FON-054 · Carga del almacén analítico
- **Ruta:** BI y analítica · **Rol:** pm · **Tipo:** funcional
- **Precondición:** datos nuevos.
- **Pasos:**
  1. Ejecutar la carga.
- **Esperado:**
  - Los paneles muestran los datos nuevos con la fecha de carga.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-FON-055 · Reindexado de mantenimiento semanal
- **Ruta:** /settings/db-growth · **Rol:** superadmin · **Tipo:** rendimiento
- **Precondición:** ninguna.
- **Pasos:**
  1. Ejecutar la tarea semanal y comparar tiempos de consultas.
- **Esperado:**
  - Termina sin errores y no empeoran los tiempos.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-FON-056 · Presupuesto de IA y tareas fallidas
- **Ruta:** /settings (IA) · **Rol:** admin · **Tipo:** negativo
- **Precondición:** presupuesto agotado.
- **Pasos:**
  1. Lanzar una tarea que use IA.
- **Esperado:**
  - Se rechaza con mensaje de presupuesto agotado y no queda trabajo a medias.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-FON-057 · Tarea que falla no detiene a las demás
- **Ruta:** registro del worker · **Rol:** operador · **Tipo:** negativo
- **Precondición:** forzar un error en una tarea de pruebas.
- **Pasos:**
  1. Provocar el error y observar las siguientes tareas.
- **Esperado:**
  - El error queda registrado y las demás tareas siguen ejecutándose.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-FON-058 · Cola atascada
- **Ruta:** Alertmanager · **Rol:** operador · **Tipo:** rendimiento
- **Precondición:** pila de observabilidad.
- **Pasos:**
  1. Encolar muchas tareas con el worker parado y esperar la regla.
- **Esperado:**
  - Salta la alerta de cola atascada y se vacía al arrancar el worker.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-FON-059 · Consulta del estado de las tareas
- **Ruta:** terminal · **Rol:** operador · **Tipo:** funcional
- **Precondición:** worker activo.
- **Pasos:**
  1. `celery -A app.worker.celery_app inspect active` y `inspect scheduled`.
- **Esperado:**
  - Se listan las tareas activas y programadas, sin procesos colgados.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-FON-060 · Auditoría de las tareas de fondo
- **Ruta:** /grc > Registro de auditoría · **Rol:** admin · **Tipo:** auditoría
- **Precondición:** varias tareas ejecutadas.
- **Pasos:**
  1. Buscar los cambios hechos por el sistema (retención, rotación, purga, facturas de iguala).
- **Esperado:**
  - Cada cambio de datos consta como hecho por el sistema, con hora y sin datos personales innecesarios.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-FON-061 · «Hoy» es el día de cada empresa
- **Ruta:** `/configuracion` y `/auditorias` · **Rol:** admin de dos empresas · **Tipo:** funcional
- **Precondición:** dos empresas con zonas horarias que estén en días distintos (p. ej. Tokio y Los Ángeles), cada una con un plan de auditoría diario activo, sin antelación y sin auditorías generadas.
- **Pasos:**
  1. Ejecutar la tarea de planificación de auditorías.
  2. Abrir la lista de auditorías en cada empresa.
- **Esperado:**
  - Cada empresa tiene una auditoría con la fecha de su día de hoy; pulsar después «Generar ahora» no crea ninguna más.
- **Resultado:** ☐ OK ☐ KO — notas:
