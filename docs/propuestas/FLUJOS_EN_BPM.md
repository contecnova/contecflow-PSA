# Flujos en el BPM — paso 2: unificar los motores de ejecución

Estado a 30-11-2026. El **paso 1** está hecho (migración `227_flujos_en_bpm`, [docs/BPM.md](../BPM.md) §12):
todo flujo definido en un editor aparece en el BPM como proceso de solo lectura, siempre sincronizado,
con sus cifras de uso medidas. El **paso 2** (D-01 y D-18 de [DUPLICADOS.md](DUPLICADOS.md)) está
**hecho el 30-11-2026 (sin probar todavía)** en todas sus fases: P0, P1, P2, P3, P5 y, en una segunda
ronda del mismo día, **P4** (M4 y M5 ejecutan en el motor BPMN común) y **P6 completa** (retirada del
motor viejo de M4 y M5 sin pérdida), §6.4. Núcleo común: `app/services/flujos_comunes/`; migraciones
`238_flujos_motor_comun` y `240_flujos_en_motor_bpmn`; pruebas `tests/test_flujos_comunes.py`,
`tests/test_flujos_comunes_paridad.py` y `tests/test_flujos_p4_paridad.py` (paridad tipo de paso a tipo
de paso entre el motor viejo y el BPMN).

Aprobado por el usuario el 30-11-2026: «hazlo como quieras pero que se haga todo completo y perfecto»
(decisiones D1-D6 del §5 tomadas como se recomendaban, con lo medido en §6).

## 1. Los motores que había (medido de nuevo el 30-11-2026, antes de tocar)

| # | Motor | Definición (editor) | Ejecución y registro | Quién lo despertaba |
|---|---|---|---|---|
| M1 | Motor BPMN (`app/services/bpmn_engine.py`, 2 064 líneas; acciones en `bpmn_acciones.py`) | `bpmn_processes` (editor bpmn-js) | `bpmn_instances` + `bpmn_instance_steps` | beat `bpmn-timers` cada minuto |
| M2 | Motor de aprobaciones (`app/services/approval_engine/`, 12 módulos, 3 405 l.) | `approval_workflows` + `approval_steps` | `approval_requests` + `approval_decisions` + `approval_request_steps` | beat `process-approval-timeouts` a las :00 |
| M3 | Reglas de automatización (`automations_service/`, `automation_events.py`) | `automation_rules` | `automation_events` (bandeja) + `automation_executions` | beat cada minuto (eventos) y cada `AUTOMATIONS_SCAN_MINUTES` (barrido) |
| M4 | Flujos de automatización (`bookings_service/cola_de_flujos.py`) | `automation_workflows` + `workflow_steps` | `workflow_queue` + `workflow_executions` | beat `automatizaciones-cola-de-flujos` cada minuto (D-24, ya hecho al medir) |
| M5 | Diseñador del service desk (`service_desk/workflow_engine.py`) | `sd_workflow_blueprints` + versiones (grafo JSON) | `sd_workflow_runs` + `sd_workflow_run_steps` | beat `sd-flujos-esperas` cada minuto (D-24: ya no el hilo de la API) |
| M6 | Motor de demanda (`app/services/demanda/`, 18 módulos) | `demand_flows` (JSON de fases) | `demand_requests` + `demand_step_states` + `demand_transitions` (hash encadenado) | beat `demanda-plazos` a las :10 |
| M7 | Motor de políticas (`app/services/politicas/`) | `politicas` + `politica_reglas` | `politica_evaluaciones` | lo llaman M1, M2, M6 y los dominios |
| M8 | Máquinas de estado | `workflow_states`/`_transitions` (proyecto) y `sd_ticket_lifecycles` | el propio registro | — (guardas al cambiar de estado) |

Al medir de nuevo, D-24 ya había puesto M4 y M5 en beat (el §4.1 y §4.3 de la propuesta estaban
arreglados); seguía pendiente el registro de M4 (§4.2).

## 2. Solapes medidos (antes del paso 2)

- **Cinco relojes** (M1 `due_at`; M2 `step_started_at` + `timeout_hours`; M4 `execute_at`; M5 `wake_at`;
  M6 `sla_due_at`), cada uno con su entrada de beat.
- **Seis lenguajes de condición**: M1 texto `variable op valor`; M2 JSON `{"amount_gt": …}` en dos
  variantes (elección de flujo y reglas/pasos); M3 `{field, operator, value}` y grupos; M4 su propia
  tabla de 4 operadores (distinta de M3: `float(a or 0)`); M5 texto con 9 operadores; M6 `{field, op,
  value}` con puerta `match`; M7 el árbol con traza. Además, fuera de los motores, el dialecto de los
  formularios (`formularios/evaluar.py` + su gemela TS) y el de certificaciones (`certificaciones/expresiones.py`).
- **Cinco formas de aprobar** y **dos CAB** (D-18): `cab_votes` (proyecto, sin segregación de funciones:
  quien pedía el cambio podía votarlo) y `sd_change_approvals` (ITIL, con segregación); quórum calculado
  tres veces (CAB ITIL, demanda, M2).
- **Acciones repetidas**: webhook ×3 (M3 con urllib, M4 y M5 con httpx), crear ticket ×2 (M1, M5; la
  demanda usa el alta del portal), crear tarea ×2 (M3, M6), avisar ×6 (ya sobre la mensajería única).
- **Registros de ejecución**: seis formas; `workflow_executions` se escribía al terminar con inicio = fin
  y siempre «completed», y las continuaciones tras un `wait` no lo actualizaban.

## 3. Plan por fases y estado

| Fase | Qué | Estado (30-11-2026) |
|---|---|---|
| **P0** | Arreglar lo que sacó el inventario | ✅ M4 abre su ejecución al empezar (`running`), pasa a `waiting` en las esperas (con `wait_until`), la comparte con sus continuaciones (`workflow_queue.execution_id`) y la cierra `completed`/`failed`/`cancelled` con su hora: **la duración es real** y el BPM la muestra. `run_count` cuenta ejecuciones, `success_count` las terminadas y `error_count` las fallidas (antes un flujo con un `wait` contaba dos ejecuciones y dos éxitos, y `error_count` no se sumaba nunca). M4/M5 ya estaban en beat (D-24). |
| **P1** | Un reloj | ✅ `flujos_comunes/reloj.py`: UN latido (beat `flujos-reloj`, cada minuto) con `RELOJES` (M1, M2, M4, M5, M6), cada uno en su cadencia de siempre; un motor que falla no para a los demás. Las 5 entradas sueltas salen de beat (las tareas siguen para lanzarlas a mano). `vencimientos()` lee todo lo que espera, de los cinco motores, **sin copiar** (cada espera sigue en su columna). `plazo()`/`horas_transcurridas()`: el único «desde + N horas» de los flujos, de reloj o laborable del motor SLA (calendario, días y festivos de la empresa) con el ajuste `FLUJOS_PLAZOS_EN_HORARIO_LABORAL` (apagado de serie): lo usan el vencimiento y los recordatorios de los pasos de aprobación y el plazo de las fases de demanda. |
| **P2** | Un lenguaje de condiciones | ✅ `flujos_comunes/condiciones.py`: el árbol de políticas (traza, tres valores) extendido a contextos sin dominio (`como`, `modo`, `si_falta`, `ruta`, constantes y 5 operadores que traían los motores). Adaptadores de lectura (D4: se leen, no se reescriben) para M1, M2 (dos variantes), M3, M4, M5 y M6; los seis evaluadores viejos se retiran y cada motor llama al núcleo. Con un dominio de políticas se evalúa exactamente como antes. Paridad: §6.2. |
| **P3** | Una forma de aprobar | ✅ `flujos_comunes/aprobaciones.py`: segregación de funciones (el registrador único de M2), quórum (`necesarias`, `recuento`, `mayoria`) y vocabulario de decisión comunes. Los usan el CAB ITIL, el CAB de proyecto (que **gana la segregación**: quien pidió no vota, 403 y registro SoD), los votos de la demanda y el nodo de aprobación del diseñador (que también **gana la segregación**: quien lanzó la ejecución no la aprueba). **D-18**: los votos de los dos CAB en una tabla (`votos_de_comite`, migración 238). Lo que no se mueve a M2: §6.3. |
| **P4** | M5 y M4 ejecutan en M1 | ✅ (segunda ronda del 30-11-2026, §6.4): acciones BPMN nuevas `flujo_paso` y `sd_nodo` (la misma función de paso de M4 y el mismo ejecutor de nodo de M5), traducción de cada definición a un proceso BPMN ejecutable que se regenera al guardar (con huella), convivencia con lo que está en curso en el motor viejo, interruptor por empresa `FLUJOS_EN_MOTOR_BPMN` y uso/duración del BPM leídos de las instancias. |
| **P5** | Acciones comunes | ✅ `flujos_comunes/acciones.py`: `llamar_webhook` (M3, M4, M5), `crear_ticket` (M1, M5), `crear_tarea` (M3, M6) y `CATALOGO` (avisar, aprobación, política y esperar ya eran una). Cada motor conserva su configuración y la forma de su resultado. |
| **P6** | Retirar lo duplicado y medir | ✅ en parte: 6 evaluadores, 5 entradas de beat, 3 implementaciones de webhook, 2 de ticket, 2 de tarea, 3 cálculos de quórum y 2 tablas de votos retirados. `flujos_comunes/ejecuciones.py`: lectura común de las ejecuciones de todos los motores con duración (sin ceros falsos). **Completa en la segunda ronda** (§6.4): las tablas de ejecución de M4 y M5 se retiran sin pérdida cuando el motor viejo se vacía (`flujos_comunes/retirada.py`: copia a las instancias con el mismo id, comprobación fila a fila, histórico de solo lectura y vuelta atrás). |

## 4. Problemas encontrados al medir (fuera del alcance del paso 1) — estado

1. M4 sin reloj: ✅ D-24 y ahora el reloj común.
2. `workflow_executions` no medía: ✅ P0.
3. M5 despertado desde el hilo de la API: ✅ D-24 y ahora el reloj común.
4. No hay historial de estados de tareas: sigue igual (M8 no es un motor de pasos; el atasco se aproxima
   por la antigüedad, dicho en pantalla).

## 5. Decisiones (tomadas el 30-11-2026)

| # | Decisión | Tomada |
|---|---|---|
| D1 | ¿Hasta qué fase? | P0-P3, P5 y P6; P4 medida y no forzada en la primera ronda; **hecha** en la segunda (el usuario: «no quiero recortar nada»), con P6 completa (§6.4) |
| D2 | P0: arreglar M4 aunque P4 lo absorba | Sí (hecho) |
| D3 | Editores de M4 y M5 | Se quedan como están (mismas pantallas y rutas) y delegan en el núcleo |
| D4 | Condiciones viejas | Adaptadores de lectura para siempre: los editores siguen guardando su forma (convertirlas exigiría reescribir los seis editores y no aporta nada que no dé el adaptador) |
| D5 | Votos de la demanda al motor de aprobaciones | Quórum y segregación comunes; el almacenamiento se queda (§6.3) |
| D6 | Retención de las tablas de ejecución retiradas | Las ejecuciones de M4 y M5 (nuevas y copiadas en la retirada) son `bpmn_instances`: la retención y el bloqueo legal de las instancias del BPM (`bloqueo_legal.TIPOS["bpmn_instances"]`, purga de `bpmn_gobierno`). Las tablas viejas quedan como histórico de solo lectura sin purga nueva (ninguna función purga en `RETENCIONES`). `votos_de_comite` hereda la vida de su cambio (`CASCADE`) y el votante es `RESTRICT` (registro GRC) |
| D7 | Interruptor y vuelta atrás de la P4 | Ajuste por empresa `FLUJOS_EN_MOTOR_BPMN` (encendido de serie) mientras el motor viejo conviva; retirado, la vuelta atrás es `retirada.deshacer` o bajar la migración 240 (borra las copias; las tablas viejas están intactas) |

## 6. Cómo quedó

### 6.1 El núcleo (`app/services/flujos_comunes/`)

| Módulo | Qué | Quién lo usa |
|---|---|---|
| `condiciones.py` | Lenguaje común + adaptadores `desde_texto_bpmn`, `desde_aprobacion`, `desde_automatizacion`, `desde_paso_de_flujo`, `desde_expresion_sd`, `desde_demanda`/`desde_puerta_demanda` | `bpmn_engine.cumple`, `approval_engine._matches_conditions`/`_condiciones_cumplidas`, `automations_service.check_conditions`, `cola_de_flujos._evaluar_condicion`, `workflow_engine.evaluate_expression`, `demanda.definicion.cumple` |
| `reloj.py` | `RELOJES`, `latido`, `plazo`, `horas_transcurridas`, `vencimientos` | `app.worker.flujos_reloj`, `approval_engine.timeouts`, `demanda.motor.entrar_en_fase` |
| `aprobaciones.py` | `exigir_segregacion`, `necesarias`, `recuento`, `mayoria`, vocabulario | `cab_service.cab`, `service_desk.cab_workflow_service`, `demanda.motor`, `workflow_engine.resume_run` |
| `acciones.py` | `llamar_webhook`, `crear_ticket`, `crear_tarea`, `CATALOGO` | `automations_service.acciones`, `cola_de_flujos`, `workflow_engine`, `bpmn_acciones`, `demanda.ejecucion` |
| `ejecuciones.py` | `ejecuciones()`: forma común (motor, estado común, inicio, fin, duración) | lectura común (BPM, informes) |
| `traduccion.py` (P4) | `traducir_flujo_de_automatizacion`, `traducir_disenador`, `ramas_de_aprobacion`, `ERRORES` | adaptadores del BPM (`automatizacion_flujo`, `disenador_sd`), `en_bpmn` |
| `en_bpmn.py` (P4) | interruptor, `asegurar_proceso`, arranque, acciones `flujo_paso`/`sd_nodo`, vistas, ganchos | `cola_de_flujos`, `workflow_designer_service`, `workflow_triggers`, `history_service`, `bpmn_acciones`, `bpmn_engine` |
| `retirada.py` (P6) | `retirado`, `en_curso`, `retirar`, `retirar_si_vacio`, `deshacer` | reloj `flujos_retirada`, adaptadores de uso, vistas, `ejecuciones` |

### 6.2 Paridad y diferencias deliberadas

`tests/test_flujos_comunes_paridad.py` copia cada evaluador tal como estaba y compara con el de ahora
sobre una tabla de casos. Iguales salvo, a favor del lenguaje común:

- **BPMN**: `x != 5` con un `x` que no es número ahora se cumple (antes la conversión fallaba y toda
  comparación daba falso); una variable presente pero `None` ya no se convierte en el texto «None».
- **Diseñador del SD**: un número que llega como texto (`"5"`) se compara como número (`x == 5`,
  `x > 3`, `x in [1, 5]`); antes `"5" == 5` era falso y `"5" > 3` no se cumplía por TypeError.
- **Flujos de automatización**: el campo que falta, vacío o `False` ya no vale 0 en `less_than`/
  `greater_than` (antes «0 < 6» se cumplía con el campo vacío); un texto en una comparación de orden ya
  no rompe el paso con un ValueError sin capturar: no se cumple.
- **Demanda**: el «sí» de `true`/`false` no distingue mayúsculas (`"TRUE"`). Ninguna otra diferencia.
- **Aprobaciones y reglas**: ninguna en los casos medidos (igualdad exacta como texto: `5` y `"5"` ahora
  son iguales, como ya pasaba en reglas y demanda).
- **No se fusiona** el dialecto de los formularios (`formularios/evaluar.py` y `lib/formularios/evaluar.ts`):
  corre también en el navegador sin conexión (PWA de auditorías) y su gemela TS debe dar el mismo resultado
  byte a byte; el evaluador común necesita base de datos (tipos de cambio, tablas de referencia). Tampoco
  el de certificaciones (`certificaciones/expresiones.py`), que es zona de Auditorías: queda anotado para
  su fase.

### 6.3 Lo que no se mueve al motor de aprobaciones (medido)

Los votos de la demanda (`demand_step_states.votes`, que entra en el registro con hash de la demanda), la
decisión del nodo del diseñador (en el paso del run) y los dos CAB (ahora `votos_de_comite`) **no** pasan
a `approval_requests`: hacerlo metería esos objetos en la bandeja de aprobaciones, sus correos, su
escalado por vencimiento y su decisión final sobre la entidad (`_apply_entity_final_decision`), que no
saben de cambios ITIL ni de fases de demanda; el CAB de proyecto admite abstención y cambiar el voto, que
M2 no tiene. Lo que importaba de M2 —segregación registrada, quórum, auditoría— ya es común.

### 6.4 P4 (M4 y M5 sobre el motor BPMN) y P6 completa — ✅ cerrado (30-11-2026, segunda ronda)

En la primera ronda se midió y no se forzó: el grafo del diseñador tiene nodos que BPMN no da hechos
(estado del ticket, ramas `success`/`failure` de una llamada, aprobación por rol), sus ejecuciones viven
ligadas al ticket y los flujos de automatización tienen reintentos por paso con política propia. El
usuario pidió hacerlo completo («no quiero recortar nada»); así quedó, sin tocar los editores:

**Medido antes de traducir, tipo a tipo** (lo que hace cada motor viejo):

| Motor | Paso / nodo | Qué hace el viejo | En BPMN |
|---|---|---|---|
| M4 | `action` | `_execute_step_action` con reintentos por paso (`retry`: 0-10, espera, *backoff*) | `serviceTask` acción `flujo_paso` → la MISMA `cola_de_flujos.resultado_del_paso` |
| M4 | `webhook` | llamada con el guardia común; sin URL o bloqueada → falla; no 2xx → no falla | igual (misma función) |
| M4 | `condition` | anota `condition_met` y **sigue en orden** (no sigue `next_step_yes/no`) | igual (misma función; el diagrama ya no dibuja ramas que nunca se seguían) |
| M4 | `wait` | encola la continuación (`duration` × unidad) | `intermediateCatchEvent` temporizador `PT{n}M` (reloj común) |
| M4 | otros (`notify`…) | pasa como correcto | igual (misma función) |
| M4 | fallo | el elemento de la cola se reintenta (3 intentos) y la ejecución queda `failed` (+1 error) | 2 reintentos BPMN del paso (3 intentos), borde de error → fin de error → instancia `failed` (+1 error) |
| M5 | `start`/`end` | pasa / termina | `startEvent` / `endEvent` |
| M5 | `state`, `decision`, `notify`, `http_call`, `create_ticket` | ejecutor de `_EJECUTORES`; la rama elige la arista (`_pick_next`) | `serviceTask` acción `sd_nodo` → el MISMO `workflow_engine._execute_node`; compuerta con una salida por rama posible (resuelta al traducir con `_pick_next`) |
| M5 | `approval` | espera; «reanudar» con rama; rol y segregación | compuerta de decisión manual (bandeja del BPM o «reanudar»), candidatos `role:<rol>`, segregación común en los dos caminos |
| M5 | `wait` | espera `wait_minutes` | temporizador `PT{n}M`; «reanudar» lo adelanta como antes |
| M5 | tipo no ejecutable (`action`) o excepción del ejecutor | error «executor … falló» | borde de error → fin `ejecutor_fallo` → instancia fallida con el mismo texto |
| M5 | rama sin arista | error «sin transición desde …» | salida por defecto → fin `sin_transicion` → el mismo texto |

**Piezas** (`app/services/flujos_comunes/`):

- `traduccion.py`: definición → `Grafo` ejecutable (ids estables `N_`/`G_`/`B_`, condiciones
  `__r_<nodo> == '<rama>'`, errores `ejecutor_fallo` y `sin_transicion`). `bpm/flujos/grafo.a_bpmn(...,
  ejecutable=True)` escribe las extensiones `contecflow:*`, las condiciones, la salida por defecto y los
  bordes. La huella del BPM incluye la traducción: **se regenera al guardar en el editor** (enganche de
  siempre) y, si el enganche aún no ha pasado, al arrancar (`en_bpmn.asegurar_proceso`). El diagrama del
  proceso del flujo en el BPM pasa a ser el que se ejecuta.
- `en_bpmn.py`: interruptor `FLUJOS_EN_MOTOR_BPMN` (por empresa, es/en/zh, encendido de serie);
  arranque de M4 desde la cola (que queda como **entrada** de los disparos, con su retraso; la
  ejecución es la instancia, `workflow_queue.bpmn_instance_id`) y de M5 desde la API o un evento de
  ticket (dentro de la transacción del ticket, sin confirmar, como el viejo: `ejecutar_trabajos(...,
  en_linea=True)`); vistas con la forma de siempre (historial de M4 y `VistaEjecucionSd` con los
  atributos de `WorkflowRun`): **las pantallas no cambian**; ganchos del motor (contadores de M4 y texto
  del fallo al terminar; segregación al decidir una aprobación desde la bandeja del BPM).
- `retirada.py` (P6): ver abajo.
- `bpmn_engine`: `ejecutar_trabajos(en_linea=True)` (puntos de guardado, sin `commit`), gancho al
  terminar y al completar, y la hora de cada paso puesta por el motor (con microsegundos: el historial
  ya no empata dentro de una transacción).
- `bpm/flujos/uso.py::de_instancias`: el uso y la duración de los dos tipos salen de
  `bpmn_instances` (`origen_tipo`/`origen_id`), más lo del motor viejo mientras conviva.

**Convivencia.** Lo que está en curso en el motor viejo termina allí: la continuación de la cola
(`execution_id`) sigue en `cola_de_flujos` y un `sd_workflow_runs` en espera se reanuda en
`workflow_engine`; lo nuevo arranca en BPMN. Con el interruptor apagado en una empresa, lo nuevo de esa
empresa vuelve al viejo (mientras no se haya retirado). Las listas (historial de M4, ejecuciones del
diseñador) mezclan los dos, las más recientes primero.

**P6 · retirada sin pérdida** (`retirada.py`, reloj común `flujos_retirada` cada hora). Cuando el motor
viejo no tiene nada en curso y ninguna empresa tiene el interruptor apagado: pone al día el BPM de cada
empresa, **copia** cada ejecución a `bpmn_instances` con el MISMO id (los enlaces siguen valiendo) y sus
pasos, **comprueba fila a fila** (empresa, estado, origen, inicio, fin y nº de pasos; si una no cuadra,
deshace todo y no retira), marca el motor como `retirado` (`flujos_motor_viejo`) y lo audita
(`FLUJOS_RETIRADA`). Las tablas viejas (`workflow_executions`, `sd_workflow_runs`,
`sd_workflow_run_steps`) quedan como **histórico de solo lectura** (ninguna ruta escribe ya en ellas).
Una ejecución cuyo flujo ya no existe no tiene proceso al que colgarse: queda solo en el histórico y se
anota en `flujos_motor_viejo.detalle`. **Vuelta atrás real**: `retirada.deshacer(db, motor)` o bajar la
migración 240 (borran las copias; el motor viejo vuelve a tenerlo todo porque nunca se tocó).

**Diferencias documentadas** (arreglos, a favor del motor común):

- M4: un paso que falla se reintenta él solo (antes se repetía el elemento entero de la cola, también los
  pasos anteriores ya hechos); el `duration` de una espera escrito como texto («5») se lee como número
  (antes repetía la cadena y el paso reventaba); el diagrama del BPM ya no dibuja las ramas sí/no ni la
  condición del disparador, que el motor nunca seguía.
- M5: el tope de 50 nodos automáticos seguidos se cuenta entre esperas (antes, por llamada); un
  blueprint desactivado cuyo proceso del BPM está archivado ya no arranca por la API.
- Las ejecuciones de M4 y M5 aparecen también en «Ejecución» del BPM y sus aprobaciones en la bandeja del
  BPM (con la misma segregación).

**Paridad** (`tests/test_flujos_p4_paridad.py`, escritas sin ejecutar): cada tipo de paso de M4 y de
nodo de M5 ejecutado en los dos motores con la misma definición y el mismo contexto da el mismo estado,
los mismos nodos con la misma rama, el mismo contexto, los mismos contadores y el mismo historial; más la
traducción (ejecutable y determinista), la convivencia, el interruptor y la retirada con su vuelta atrás.

### 6.5 Acciones que siguen aparte

La demanda crea sus tickets con el alta del portal (`build_internal_ticket`: SLA, enrutado, eventos) a
nombre de un solicitante real; BPMN y el diseñador crean un ticket «de sistema» sin esos efectos. No se
igualan: cambiaría el SLA y la asignación de los tickets que crean los flujos.

### 6.6 GRC

- Segregación de funciones: ahora también en el CAB de proyecto y en el nodo de aprobación del
  diseñador, con el registrador único (`grc_sod`).
- Auditoría: los votos siguen auditados (`CAB_VOTE`, `CAB_CLOSE`); la segregación deja `SOD` como en M2.
- RGPD: `votos_de_comite` tiene votante (persona): entra sola en la copia genérica (`rgpd_cobertura`).
- Retención: ninguna purga nueva; `votos_de_comite` vive lo que su cambio.
- BPM: proceso nuevo `workflow_common_core` y `cab_review` actualizado (es/en/zh).
- P4/P6 (segunda ronda): auditoría de cada arranque (`CREATE` de la instancia con su origen), paso
  automático, fallo y cancelación (las de `bpmn_instance`) y de la retirada (`FLUJOS_RETIRADA`,
  `FLUJOS_RETIRADA_DESHECHA`); segregación común en la aprobación del diseñador también desde la bandeja
  del BPM; RGPD: las instancias tienen el mismo trato que las demás del BPM (quien la lanza,
  `started_by_user_id`, entra en la copia genérica; el contexto del disparo o del ticket es el que ya
  guardaba el motor viejo, sin datos nuevos); retención: la de `bpmn_instances` (con bloqueo legal); el
  histórico viejo queda de solo lectura. `workflow_common_core` (es/en/zh) dice que M4 y M5 ejecutan en
  el motor BPMN y que el viejo se retira al vaciarse; `procesos_de_modulo` lo enlaza también desde
  `automation-workflows` y `bpmn-instances`.
