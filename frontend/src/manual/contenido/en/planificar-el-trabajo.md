---
titulo: Planning the work
resumen: Divide a project into epics and sprints, order the tasks, place them on the Gantt and check whether you will finish on time.
---
## Before you start

The whole team can see the planning. Management and project managers change it; team leads can run the sprints. The [tasks](manual:tareas) have to exist: here they are put in order.

| What for | Where |
|---|---|
| Grouping tasks into large blocks | [Epics](app:/epics) |
| Deciding what gets done in the coming weeks | [Sprints](app:/sprints) |
| Seeing the dates and moving the work | [Gantt](app:/gantt) |
| Saying what goes before what | [Dependencies](app:/dependencies) |

On all of them, the first thing to do is choose the project.

## Dividing the project into epics

Ana is planning Acme Industries' online shop.

1. Open [Epics](app:/epics), choose the project and press {{epics.new_epic}}.
2. Enter the {{epics.title_label}}: “Product catalogue”.
3. Set the {{epics.start_date}} and the {{epics.end_date}}, and save.
4. Press the epic and, with {{epics.enlazar}}, add its tasks.

The epic's progress comes from its finished tasks. {{epics.roadmap}} shows them all over time.

Press the name of an epic to read all of it, edit it and open its tasks.

## Preparing and starting a sprint

A sprint is a short period, almost always two weeks, with a closed set of work.

1. Open [Sprints](app:/sprints), choose the project and press {{sprints.nuevo_sprint}}.
2. Enter the name, the goal and the dates, and press {{sprints.crear_sprint}}.
3. In {{sprints.backlog}}, tick the tasks that go in and press the sprint button.
4. Press {{sprints.iniciar_sprint}}.

The sprint becomes {{sprints.status_active}} and its tasks appear on the {{sprints.board}}.

![The sprint board](captura:planificar-el-trabajo-sprint)

**Luis** moves his tasks from there: press the three dots on the card and choose the status.

When it ends, Ana presses {{sprints.cerrar_sprint}}. {{sprints.velocity}} shows how much the team does in each sprint: use it so you do not overfill the next one.

> [!consejo] In [Sprint Planning AI](app:/sprint-planning), the AI suggests which tasks fit. It changes nothing until you press {{sprint_planning.accept_btn}}.

If the goal or the dates change, use {{common.edit}}. Finished sprints can be opened too, with their tasks and what was said when they were closed.

To change the order of a sprint's tasks, open its card. In the task list, each one has two arrows, one up and one down (Move up and Move down). Click them to put it earlier or later. The first task cannot move up and the last cannot move down. They only appear if you can change the sprint.

## Saying what goes before what

The payment gateway cannot be tested without the catalogue.

1. Open [Dependencies](app:/dependencies), choose the project and press {{dependencies.nueva_dependencia}}.
2. In {{dependencies.from_task}}, choose the one that goes first: the catalogue.
3. In {{dependencies.to_task}}, choose the one that waits: the gateway.
4. Leave the type as {{pagina_deps.bloquea_fin_inicio}} and press {{pagina_deps.crear_dependencia}}.

To change the type or the waiting days, use {{dependencies.editar_dependencia}}.

## Placing the tasks in time

1. Open the [Gantt](app:/gantt) and choose the project.
2. Drag a bar to change its dates. They are saved when you let go.
3. Press {{pagina_gantt.auto_planificar}} to have it calculate the dates of all of them. It shows you the changes before applying them.
4. In {{planificador.pestana_plan}}, look at the {{planificador.fin_previsto}}. The tasks in that list are the ones that delay the project if they themselves are delayed.

![The project's Gantt](captura:planificar-el-trabajo-gantt)

> [!importante] Moving a task does not move the ones that depend on it. Schedule again to reposition them.

Press a task's name or bar to open it without leaving the plan.

## Saving the plan for comparison

1. In the Gantt, open {{planificador.pestana_lineas_base}}.
2. Enter a name, “Plan signed with Acme”, and press {{planificador.congelar_plan}}.

Later on, {{planificador.comparar}} will tell you how much each task has moved. The [Epic Gantt](app:/epic-gantt) gives the same view, but by blocks: it is useful for showing to management.

## If something goes wrong

| What you see | What to do |
|---|---|
| You cannot drag the bars | Choose a project. If it stays the same, you can only view it |
| A task has no bar | It has no dates. Set them or schedule again |
| It warns of a cycle in the dependencies | Two tasks are waiting for each other. Delete one of the two |
| {{sprints.no_hay_sprint_activo}} | It is created but not started. Press {{sprints.iniciar_sprint}} |
| Velocity comes out empty | You have not closed any sprint yet |
