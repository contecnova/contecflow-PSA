"""Núcleo común de los motores de flujo (paso 2 de docs/propuestas/FLUJOS_EN_BPM.md, D-01 y D-18).

Hasta el 30-11-2026 cada motor (BPMN, aprobaciones, reglas y flujos de automatización, diseñador
del Service Desk, demanda, políticas y máquinas de estado) traía su propio lenguaje de
condiciones, su propio reloj, su propia forma de aprobar y sus propias acciones. Este paquete
es lo que comparten; cada motor conserva su editor y sus pantallas y delega aquí:

- `condiciones`: UN lenguaje de condiciones (el árbol de políticas, con traza y lógica de tres
  valores) y los adaptadores que leen las formas antiguas sin reescribirlas.
- `reloj`: UN reloj (un solo latido de beat por minuto que despierta las esperas de todos los
  motores) y UN cálculo de plazos sobre el motor SLA (calendario laboral y festivos).
- `aprobaciones`: UNA forma de decidir un paso de aprobación fuera del motor de aprobaciones
  (comités de cambio, nodo de aprobación del diseñador, votos de la demanda): segregación de
  funciones, recuento de quórum y auditoría iguales en todas partes.
- `acciones`: UN catálogo de acciones (avisar, crear ticket, llamar a un webhook, crear tarea,
  cambiar estado…) con una sola implementación de cada una.
- `ejecuciones`: UNA forma de leer las ejecuciones de todos los motores, con su duración medida.
- `traduccion` (P4): los flujos de automatización y el diseñador del Service Desk traducidos a un
  proceso BPMN ejecutable (se regenera al guardar, con huella).
- `en_bpmn` (P4): M4 y M5 ejecutan en el motor BPMN común (interruptor por empresa, convivencia con
  el motor viejo, vistas con la forma de siempre y ganchos del motor).
- `retirada` (P6): retirada del motor viejo de M4 y M5 cuando no le queda nada en curso (copia de su
  historial a las instancias, comprobación fila a fila y vuelta atrás).

No importa nada de los motores al cargarse (cada función importa lo suyo al llamarse): así
cualquier motor puede usar el núcleo sin ciclos.
"""
