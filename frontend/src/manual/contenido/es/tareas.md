---
titulo: Tus tareas
resumen: Encuentra lo que tienes que hacer, mueve cada tarea según avanza y comenta con tu equipo.
---
## Antes de empezar

Ves las tareas de los proyectos en los que participas. Las crea quien dirige: dirección, jefes de proyecto y jefes de equipo. Los demás pueden comentarlas, y avanzar y cambiar las que tienen asignadas.

## Ver solo lo tuyo

1. Abre [Tareas](app:/tasks). Sale el tablero, con una columna por estado.
2. Elige tu nombre en la lista {{tasks.all_assignees}}.
3. Si llevas varios proyectos, elige uno en {{tasks.all_projects}}.

Los filtros se guardan en la dirección de la página: si la copias y la abres otro día, verás lo mismo.

![El tablero de tareas](captura:tareas-tablero)

## Avanzar una tarea

Luis va a empezar una tarea que tiene en {{tasks.status_todo}}.

1. Arrastra la tarjeta a la columna {{tasks.status_in_progress}} y suéltala.
2. Cuando la termines, arrástrala a {{tasks.status_review}} o a {{tasks.status_done}}, según trabaje tu equipo.

La tarjeta se queda en su columna nueva. El cambio se guarda en la pestaña {{tasks.tab_historial}} de la tarea.

Si mueves una tarea ya cerrada, se te pide el {{tasks.motivo}}. Escríbelo: el equipo lo verá en el historial.

## Mirar los detalles y comentar

1. Pulsa la tarjeta. Se abre su ficha a un lado.
2. En {{tasks.tab_details}} tienes la descripción, las fechas y las horas previstas y reales.
3. Abre {{tasks.tab_comments}}, escribe tu mensaje y pulsa {{tasks.send_comment}}. Para avisar a alguien, escribe @ y su correo.

Las horas reales salen solas de lo que apuntas en [Registrar tus horas](manual:registrar-horas).

La ficha dice también a qué proyecto, épica y sprint pertenece la tarea. Con {{common.edit}} cambias la {{tasks.fase}} y el {{tasks.avance_pct}}. Si te equivocas al comentar, pulsa {{tasks.editar_comentario}} en tu mensaje.

## Avisar de que estás bloqueado

1. En la ficha, pulsa {{common.edit}}.
2. Cambia el {{common.status}} a {{tasks.status_blocked}}.
3. Explica en {{tasks.blocked_reason}} qué te impide avanzar.
4. Pulsa {{tasks.save_changes}}.

La tarea sale marcada en el tablero, con su motivo.

## Crear una tarea

**Lo hace Ana.**

1. Pulsa {{tasks.new_task}}.
2. Escribe el título y elige el proyecto. Son los dos datos obligatorios.
3. Elige la {{common.priority}} y a Luis en {{tasks.assignee}}.
4. Pon las {{tasks.estimated_hours}} y la {{tasks.due_date}}.
5. Pulsa {{tasks.create_task_btn}}.

La tarea aparece en el tablero con su código y Luis recibe un aviso.

![Una tarea nueva, a punto de crearse](captura:tareas-nueva)

> [!consejo] Con un proyecto elegido en el filtro, {{tasks.kanban_alta_rapida}} en una columna crea una tarea con solo escribir el título.

## Cambiar varias tareas a la vez

1. Pasa a la vista {{tasks.vista_lista}} y marca las tareas.
2. En la barra que aparece, elige el estado, la prioridad o el responsable nuevos.
3. Pulsa {{tasks.bulk_apply}}. Un mensaje dice cuántas han cambiado.

## Otras formas de ver el trabajo

| Vista | Para qué |
|---|---|
| {{tasks.vista_lista}} | Ordenar por fecha, prioridad u horas |
| {{planificador.vista_table}} | Editar directamente en las celdas |
| {{planificador.vista_timeline}} | Ver las tareas como barras entre su inicio y su fin |
| {{planificador.vista_calendar}} | Ver qué vence cada día |
| {{planificador.vista_workload}} | Saber quién va sobrado y quién no llega |

En las cuatro últimas puedes guardar tus filtros con {{planificador.guardar_vista}} para no repetirlos.

En cualquiera de ellas, pulsa una tarea para abrirla. A una vista tuya le cambias el nombre con {{planificador.renombrar_vista}}. Dirección y los jefes de proyecto pueden marcarla como {{planificador.compartir_vista}}.

## Si algo no sale

| Qué ves | Qué hacer |
|---|---|
| No está el botón {{tasks.new_task}} | Tu papel no crea tareas: pídesela a quien dirige el proyecto |
| {{tasks.error_mover}} | No puedes cambiar esa tarea o se cortó la conexión. Vuelve a probar y, si sigue, habla con el responsable del proyecto |
| {{common.no_results}} | Hay un filtro puesto. Pulsa {{tasks.limpiar_filtros_rapidos}} o vacía las listas |
| Un aviso dice que faltan tareas por mostrar | Hay demasiadas: filtra por proyecto o por persona |
