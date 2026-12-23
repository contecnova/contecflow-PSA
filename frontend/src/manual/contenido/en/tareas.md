---
titulo: Your tasks
resumen: Find what you have to do, move each task as it progresses and comment with your team.
---
## Before you start

You see the tasks of the projects you take part in. They are created by those who lead: management, project managers and team leads. Everyone else can comment on them, and progress and change the ones assigned to them.

## Seeing only what is yours

1. Open [Tasks](app:/tasks). The board appears, with one column per status.
2. Choose your name in the {{tasks.all_assignees}} list.
3. If you run several projects, choose one in {{tasks.all_projects}}.

The filters are saved in the page address: if you copy it and open it another day, you will see the same thing.

![The task board](captura:tareas-tablero)

## Moving a task forward

Luis is about to start a task that he has in {{tasks.status_todo}}.

1. Drag the card to the {{tasks.status_in_progress}} column and drop it.
2. When you finish it, drag it to {{tasks.status_review}} or to {{tasks.status_done}}, depending on how your team works.

The card stays in its new column. The change is saved in the task's {{tasks.tab_historial}} tab.

If you move a task that is already closed, you are asked for the {{tasks.motivo}}. Write it: the team will see it in the history.

## Looking at the details and commenting

1. Press the card. Its details open at the side.
2. In {{tasks.tab_details}} you have the description, the dates and the planned and actual hours.
3. Open {{tasks.tab_comments}}, write your message and press {{tasks.send_comment}}. To notify someone, type @ and their email.

The actual hours come by themselves from what you record in [Logging your hours](manual:registrar-horas).

The details also say which project, epic and sprint the task belongs to. With {{common.edit}} you change the {{tasks.fase}} and the {{tasks.avance_pct}}. If you make a mistake in a comment, press {{tasks.editar_comentario}} on your message.

## Saying you are blocked

1. In the details, press {{common.edit}}.
2. Change the {{common.status}} to {{tasks.status_blocked}}.
3. In {{tasks.blocked_reason}}, explain what is stopping you from moving on.
4. Press {{tasks.save_changes}}.

The task is marked on the board, with its reason.

## Creating a task

**Done by Ana.**

1. Press {{tasks.new_task}}.
2. Enter the title and choose the project. These are the two required fields.
3. Choose the {{common.priority}} and Luis in {{tasks.assignee}}.
4. Enter the {{tasks.estimated_hours}} and the {{tasks.due_date}}.
5. Press {{tasks.create_task_btn}}.

The task appears on the board with its code and Luis gets an alert.

![A new task, about to be created](captura:tareas-nueva)

> [!consejo] With a project chosen in the filter, {{tasks.kanban_alta_rapida}} on a column creates a task just by typing the title.

## Changing several tasks at once

1. Switch to the {{tasks.vista_lista}} view and tick the tasks.
2. In the bar that appears, choose the new status, priority or owner.
3. Press {{tasks.bulk_apply}}. A message says how many have changed.

## Other ways of viewing the work

| View | What it is for |
|---|---|
| {{tasks.vista_lista}} | Sorting by title, status, priority, person or estimated hours; brings the tasks 50 at a time as you scroll |
| {{planificador.vista_table}} | Editing directly in the cells |
| {{planificador.vista_timeline}} | Seeing the tasks as bars between their start and their end |
| {{planificador.vista_calendar}} | Seeing what is due each day |
| {{planificador.vista_workload}} | Knowing who has spare capacity and who cannot keep up |

On the last four you can save your filters with {{planificador.guardar_vista}} so you do not have to repeat them.

In any of them, press a task to open it. You change the name of a view of yours with {{planificador.renombrar_vista}}. Management and project managers can mark it as {{planificador.compartir_vista}}.

## Repeating a task automatically

Use it for work that always comes back, such as checking the backups every Monday. Only internal staff see it: people from outside the company do not get the tab.

1. Open [Tasks](app:/tasks) and click the {{tareas_recurrentes.pestana}} tab. It lists what repeats, with {{tareas_recurrentes.col_cada}}, {{tareas_recurrentes.col_desde}}, {{tareas_recurrentes.col_hasta}}, {{tareas_recurrentes.col_proxima}}, the project and the person in charge.
2. If you only want one project, choose it in {{tasks.all_projects}}.
3. Click {{tareas_recurrentes.nueva}}. Choose the {{tareas_recurrentes.campo_proyecto}}, type {{tareas_recurrentes.campo_titulo}} and choose the {{tareas_recurrentes.campo_frecuencia}}: every day, every week, every month or every N days. In the last case, fill in {{tareas_recurrentes.campo_intervalo}}.
4. Fill in {{tareas_recurrentes.campo_desde}} and, if it ends, {{tareas_recurrentes.campo_hasta}}. If it only applies to certain days, tick them in {{tareas_recurrentes.campo_dias_semana}}.
5. If you want, choose the {{tareas_recurrentes.campo_prioridad}}, the {{tareas_recurrentes.campo_responsable}}, the {{tareas_recurrentes.campo_plazo}} (the task is due that many days after each repetition), the {{tareas_recurrentes.campo_horas}} and the {{tareas_recurrentes.campo_puntos}}.
6. Click {{common.save}}.

The task appears on the board by itself each time it is due. To stop it without deleting it, edit it and turn off {{tareas_recurrentes.campo_activa}}: it stays as {{tareas_recurrentes.pausada}}.

Creating, editing and deleting is for people with permission to manage; everyone else only sees the list. If you delete a rule, the tasks it already created stay.

## If something goes wrong

| What you see | What to do |
|---|---|
| The {{tasks.new_task}} button is not there | Your role does not create tasks: ask whoever leads the project |
| {{tasks.error_mover}} | You cannot change that task or the connection was cut. Try again and, if it persists, talk to the project manager |
| {{common.no_results}} | A filter is on. Press {{tasks.limpiar_filtros_rapidos}} or empty the lists |
| A notice says there are more tasks to show | There are too many: filter by project or by person |
