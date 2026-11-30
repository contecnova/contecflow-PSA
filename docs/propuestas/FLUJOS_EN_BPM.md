# Flujos en el BPM — paso 2: unificar los motores de ejecución (propuesta, SIN implementar)

Estado a 30-11-2026. El **paso 1** está hecho (migración `227_flujos_en_bpm`, [docs/BPM.md](../BPM.md) §12):
todo flujo definido en un editor aparece en el BPM como proceso de solo lectura, siempre sincronizado,
con sus cifras de uso medidas. Cada flujo **sigue ejecutándose en su propio motor**. Este documento
propone el paso 2 —que haya menos motores— con el inventario medido de solapes y un plan por fases.
**Nada de esto está implementado**; necesita las decisiones del §5.

## 1. Los motores que hay hoy (medido sobre el código el 30-11-2026)

| # | Motor | Definición (editor) | Ejecución y registro | Quién lo despierta |
|---|---|---|---|---|
| M1 | Motor BPMN (`app/services/bpmn_engine.py`, 2 064 líneas) | `bpmn_processes` (editor bpmn-js) | `bpmn_instances` + `bpmn_instance_steps` | beat `bpmn_vencer_temporizadores` cada minuto |
| M2 | Motor de aprobaciones (`app/services/approval_engine/`, 12 módulos) | `approval_workflows` + `approval_steps` | `approval_requests` + `approval_decisions` + `approval_request_steps` | beat `process_approval_timeouts` cada hora |
| M3 | Reglas de automatización (`automations_service/`, `automation_events.py`) | `automation_rules` | `automation_events` (bandeja) + `automation_executions` | beat cada minuto (eventos) y cada `AUTOMATIONS_SCAN_MINUTES` (barrido) |
| M4 | Flujos de automatización (`bookings_service/cola_de_flujos.py`) | `automation_workflows` + `workflow_steps` | `workflow_queue` + `workflow_executions` | **solo** `POST` del endpoint de reservas (`endpoints/bookings.py:287`) o `encolar`; ningún beat ni planificador lo llama (ver §4) |
| M5 | Diseñador del service desk (`service_desk/workflow_engine.py`) | `sd_workflow_blueprints` + versiones (grafo JSON) | `sd_workflow_runs` + `sd_workflow_run_steps` | `tick_waiting` desde el planificador de **colaboración** (`collaboration/_scheduler.py`, hilo de la API) |
| M6 | Motor de demanda (`app/services/demanda/`, 18 módulos) | `demand_flows` (JSON de fases) | `demand_requests` + `demand_step_states` + `demand_transitions` (hash encadenado) | beat `demanda_plazos` cada hora (:10) |
| M7 | Motor de políticas (`app/services/politicas/`) | `politicas` + `politica_reglas` | `politica_evaluaciones` | se llama desde M1, M2, M6 y los dominios (gastos, ausencias…) |
| M8 | Máquinas de estado | `workflow_states`/`_transitions` (proyecto) y `sd_ticket_lifecycles` (+ estados y transiciones) | el propio registro (tarea, ticket); no hay historial de estados de tareas | — (guardas al cambiar de estado) |

## 2. Solapes medidos

### 2.1 Cinco relojes distintos para «esperar»

| Motor | Cómo espera | Granularidad |
|---|---|---|
| M1 | `bpmn_instance_steps.due_at` / `sla_due_at` | 1 minuto (beat) |
| M2 | `approval_requests.step_started_at` + `timeout_hours` | 1 hora (beat) |
| M4 | `workflow_queue.execute_at` | ninguna automática (§4) |
| M5 | `sd_workflow_runs.wake_at` | la del planificador de colaboración (hilo en la API; con varias réplicas, cada una lo corre) |
| M6 | `demand_requests.sla_due_at` (avisos de plazo) | 1 hora (beat) |

### 2.2 Seis lenguajes de condición

| Motor | Evaluador | Forma |
|---|---|---|
| M1 | `bpmn_engine.cumple` | texto `variable op valor` con `and`/`or` |
| M2 | `approval_engine` (`step_condition`, reglas de auto-aprobación) | JSON `{"amount_gt": …}` |
| M3/M4 | `automations_service.catalogo.check_conditions` | JSON `{field, operator, value}` o grupos `match all/any` |
| M5 | `workflow_engine.evaluate_expression` | texto `campo op valor` (nueve operadores) |
| M6 | `demanda.definicion.cumple` / `evaluar_puerta` | JSON `{field, op, value}` con `match` |
| M7 | `politicas.condiciones.Evaluador` | árbol JSON de grupos, con traza, tablas de referencia y bandas de exceso |

El de M7 es el único con traza explicable, tipos, tablas de referencia y «no se pudo evaluar»
(indeterminado). Los otros cinco son subconjuntos.

### 2.3 Cinco formas de aprobar

M1 (tarea «es una aprobación» o acción `approval` → M2), M2, M5 (nodo `approval`, espera en
`sd_workflow_run_steps`), M6 (paso `mode: approval` con votos y quórum en `demand_step_states.votes`;
o asignado a un flujo de M2) y M3 (acción `create_approval` → M2). Solo M1-acción, M3 y M6-con-flujo
pasan por el motor de aprobaciones (segregación de funciones, delegación, correo, escalado); M5 y M6
con votos propios no.

### 2.4 Acciones repetidas

- **Avisar**: M1 (`notify`), M3 (`send_alert`, `notify_user`, `send_email`…), M4 (paso `notify`), M5
  (nodo `notify`), M6 (`notify` por evento de fase), M2 (recordatorios).
- **Crear ticket**: M1 (`ticket`), M5 (`create_ticket`).
- **Llamar a un webhook**: M4 (`webhook`), M5 (`http_call`, con `validate_outbound_url`).
- **Esperar**: M1 (temporizador), M4 (`wait`), M5 (`wait`).

### 2.5 Seis registros de ejecución con formas distintas

`bpmn_instance_steps` (paso a paso, con quién y cuándo), `approval_decisions`, `automation_executions`
(una fila, sin duración), `workflow_executions` (se escribe al terminar, con inicio = fin y siempre
`completed`), `sd_workflow_run_steps` (nodo a nodo, con espera) y `demand_transitions` (inmutable, con
hash). Por eso en el paso 1 las cifras de uso salen distintas por tipo y algunas son «sin datos»
([BPM.md](../BPM.md) §12.4).

## 3. Plan por fases (propuesto)

Principio: **un motor de ejecución (M1) con servicios comunes** (reloj, condiciones, aprobaciones,
acciones), y los editores de dominio que aportan algo propio (demanda, políticas, máquinas de estado)
se quedan como editores que generan la definición. Cada fase deja todo funcionando y se puede parar
ahí.

| Fase | Qué | Riesgo | Se mide con |
|---|---|---|---|
| **P0** | Arreglar lo que el inventario sacó (§4): M4 sin reloj y su registro de ejecución sin duración; M5 despertado desde el planificador de colaboración. Sin unificar nada aún. | bajo | las cifras de uso del paso 1 dejan de ser «sin datos» para M4 |
| **P1** | **Un reloj**: servicio común de esperas (`esperas.programar(origen, id, cuando)`) con un beat cada minuto; M2, M4, M5 y M6 lo usan en vez del suyo. | medio | una sola tabla o vista de vencimientos; los 5 mecanismos de §2.1 → 1 |
| **P2** | **Un lenguaje de condiciones**: el evaluador de M7 (con traza) como común; adaptadores de lectura para las formas viejas (se leen, no se reescriben); los editores nuevos guardan la forma común. | medio | 6 evaluadores → 1 (+ adaptadores); la traza llega a todos |
| **P3** | **Una forma de aprobar**: M5 (nodo `approval`) y los votos propios de M6 pasan por M2 (segregación, delegación, correo y escalado iguales en todas partes). | medio | 5 caminos → 1 motor |
| **P4** | **M5 y M4 ejecutan en M1**: el grafo del diseñador y los pasos de los flujos de automatización se compilan a BPMN ejecutable (los adaptadores del paso 1 ya hacen el 80 %: falta generar las acciones y las condiciones ejecutables). Los editores se quedan como vistas simplificadas que guardan BPMN, o se retiran con redirección (decisión D3). Las ejecuciones en curso terminan en su motor; las nuevas van a M1. | alto | 3 motores de pasos → 1; un registro de ejecución (`bpmn_instance_steps`) |
| **P5** | **Acciones comunes**: catálogo único de acciones (avisar, ticket, webhook, cambio, demanda, aprobación, política) que usan M1 y las reglas de M3. | medio | acciones repetidas de §2.4 → 1 implementación cada una |
| **P6** | Retirar lo duplicado (tablas de ejecución de M4 y M5 tras su retención, evaluadores viejos, planificadores sueltos) y medir: el BPM pasa a mostrar ejecuciones reales de todo lo que corre en M1. | medio | líneas y tablas retiradas; pantallas de uso con datos para todos los tipos |

Lo que **no** se propone mover a M1:

- **Demanda (M6)**: tiene lógica de dominio que BPMN no da gratis (versionado de campos del cliente,
  bloqueo de ficha, comité con resumen ejecutivo, portal del cliente, log con hash). Se queda como motor
  de dominio y adopta P1-P3 (reloj, condiciones y aprobaciones comunes).
- **Políticas (M7)**: es un motor de decisión, no de pasos; pasa a ser el servicio común de condiciones
  (P2).
- **Máquinas de estado (M8)**: son guardas sobre un registro, no ejecuciones; siguen documentadas en el
  BPM (paso 1).
- **Reglas de automatización (M3)**: «cuando pase X, haz Y» sin estado intermedio; se quedan, con el
  catálogo de acciones común (P5).

## 4. Problemas encontrados al medir (fuera del alcance del paso 1)

1. **M4 no tiene reloj**: los flujos de automatización con un paso `wait` solo avanzan cuando alguien
   llama a `POST` de la cola en `endpoints/bookings.py` (o se encola a mano). Ningún beat ni planificador
   llama a `process_workflow_queue_record` (búsqueda en todo `app/`: endpoint, `segundo_plano` y el
   propio servicio).
2. **`workflow_executions` no mide nada**: se escribe al terminar, con `started_at` = `completed_at` y
   siempre `status = "completed"`, también si el flujo quedó esperando (`cola_de_flujos.py`, comentario
   «es discutible… es el comportamiento actual»). El paso 1 muestra su duración como «sin datos».
3. **M5 se despierta desde el planificador de colaboración**, un hilo dentro de la API: con varias
   réplicas lo corren todas y, con la API parada, no corre.
4. **No hay historial de estados de tareas**: el atasco de los estados de proyecto se aproxima por la
   antigüedad de las tareas abiertas en cada estado (dicho en pantalla).

## 5. Decisiones que necesita el usuario

| # | Decisión | Recomendación |
|---|---|---|
| D1 | ¿Se hace el paso 2? ¿Hasta qué fase? | Sí, P0-P3 primero (valor alto, riesgo medio); P4 después de medir P0-P3 |
| D2 | P0: ¿arreglar M4 (reloj y registro) aunque luego P4 lo absorba? | Sí: hoy los `wait` no avanzan solos |
| D3 | P4: ¿los editores de M4 y M5 se quedan (guardando BPMN) o se retiran con redirección al BPM? | Se quedan como vistas simplificadas: son más fáciles que bpmn-js para quien no modela |
| D4 | P2: ¿las condiciones viejas se convierten en una migración o se leen con adaptadores para siempre? | Adaptadores de lectura en P2; conversión en P6 |
| D5 | P3: ¿los votos de la demanda (quórum por grupo o comité) pasan al motor de aprobaciones? | Sí, con el quórum y el comité como tipos de paso de M2 |
| D6 | ¿Retención de las tablas de ejecución retiradas (M4, M5) antes de borrarlas? | La de `bpmn_instances` (misma política) y bloqueo legal respetado |
