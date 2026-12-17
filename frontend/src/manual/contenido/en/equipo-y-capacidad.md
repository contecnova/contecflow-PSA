---
titulo: Team and capacity
resumen: Who is free, who is overloaded and how to share out the work for the coming weeks.
---
## Before you start

Each screen answers one question:

| Screen | What it is for | Who opens it |
|---|---|---|
| [{{nav.team_dashboard}}](app:/team-dashboard) | See people, absences, objectives and training at a glance | Management, project managers, team leads and HR |
| [{{nav.resources}}](app:/resources) | Find people and see their load, book them and add external staff | Management, project managers and HR |
| [{{nav.resource_planning}}](app:/resources/planning) | Load based on tasks, alerts and sharing out overload | Management, project managers, team leads and HR |
| [{{nav.capacity}}](app:/capacity) | Assign hours per week by dragging | Management, project managers and HR |

Each person's capacity comes from their weekly working hours, and approved absences reduce it. If a figure does not add up, check their profile and their absences first.

## Seeing who is free and who is loaded

1. Open [{{nav.resources}}](app:/resources). In {{resources_page.tab_equipo}}, each card shows a person's load, hours per week and projects.
2. Type a name, a job title or a department in {{resources.buscar_por_nombre_cargo_o_departamento}} or choose a department from the list.
3. Open {{resources_page.tab_heatmap}}. There is one row per person and one column per week: the heavier the load, the darker the cell.
4. In {{resourceheatmap.filtro_estado}}, choose {{resourceheatmap.solo_sobrecargados}} to keep only the people who need help, or {{resourceheatmap.infrautilizados}} to see who has room.

![Heatmap with each person's load per week](captura:equipo-y-capacidad-mapa)

The {{resources_page.tab_burnout}} tab warns you about anyone who has been overloaded for several weeks in a row. Press {{resources_page.recalcular}} if you have just changed assignments.

Press a person's name, on this or any other screen, to open their details: their job, this week's workload, their projects and their skills. {{fichas.ver_tareas}} takes you to what they are working on.

## Booking a person

Example: Ana books Luis for 4 hours a day on a project.

1. In {{resources_page.tab_heatmap}}, press {{resourceheatmap.nueva_reserva}}. If you press a person's cell, their name and the week are already filled in.
2. Choose Luis Vega and the project.
3. In {{alm.type}}, choose {{resourceheatmap.hard_confirmado}} if it is certain or {{resourceheatmap.soft_tentativo}} if it still depends on something.
4. Enter 4 in {{resourceheatmap.h_dia}} and the start and end dates.
5. Press {{resourceheatmap.crear_reserva}}. Luis's load goes up in those weeks.

To remove it, press {{resourceheatmap.ver_reservas}} and then {{resourceheatmap.eliminar_reserva}} on it.

> [!importante] A confirmed booking that exceeds the week's capacity is not saved. A tentative one is: use it to note down an intention.

## Finding the right person

1. In [{{nav.resources}}](app:/resources), open {{resources_page.tab_smartmatch}}.
2. Choose a skill in {{resources_page.skills_requeridos}} and press {{resources_page.anadir}}. Repeat for any others you need.
3. To narrow it down, fill in the role, {{resources_page.horas_necesarias}} and the dates.
4. Press {{resources_page.buscar_recursos}}.

People appear ranked by fit, with their free hours and the skills they lack. Everyone records their own skills in [Training and skills](manual:formacion-y-habilidades).

## Assigning hours per week

1. Open [{{nav.capacity}}](app:/capacity) and choose the {{capacity.horizonte}}.
2. Press the empty cell for the person and the week, or {{capacity.nueva_asignacion}}.
3. Choose the {{capacity.proyecto}} and the {{capacity.horas_planificadas}}, and press {{capacity.asignar}}. The allocation appears in the cell.
4. To move it to another week or person, drag it to another cell.

![Allocations by person and week](captura:equipo-y-capacidad-semanas)

To correct the hours or the project, press the allocation: {{capacity.editar_asignacion}} opens. You can also add another one in a cell that is already taken.

## Sharing out a project's overload

Done by management and project managers.

1. Open [{{nav.resource_planning}}](app:/resources/planning) and the {{planificador.pestana_nivelacion}} tab.
2. Choose the project. The table suggests which tasks to postpone, with their dates before and after.
3. Tick the ones you agree with and apply the ticked ones, or press {{planificador.aplicar_todo}}.

Only tasks that have float are moved: the project does not finish any later. Nothing changes until you apply it.

## Adding an external person

Done by management and project managers. The supplier must exist and be active in [Suppliers and subcontractors](manual:proveedores).

1. In [{{nav.resources}}](app:/resources), press {{externos.nuevo_externo}}.
2. Choose the {{externos.proveedor}}, type the {{externos.nombre}} and choose the {{externos.responsable_interno}}.
3. Turn on {{externos.con_acceso}} if they will sign in to the application to log their hours.
4. Press {{externos.dar_de_alta}}.

With access, their username and a {{externos.contrasena_temporal}} are shown. Copy them right then: the password is not shown again.

## If something goes wrong

| What you see | What to do |
|---|---|
| You cannot find the button to edit a person | Only management changes job title, capacity and rate from this screen |
| The booking says there is already one for those dates | The person is already booked on that project: change the existing one |
| The allocation warns of an absence conflict | That week has an approved absence: choose another week or another person |
| {{planificador.nivelacion_sin_margen}} | Reassign tasks to someone else or talk to the client about the dates |
| {{externos.sin_proveedores}} | Create the supplier first, or activate it |
