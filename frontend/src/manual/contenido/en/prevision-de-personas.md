---
titulo: Forecasting the coming weeks
resumen: Spot the weeks with no room, book people on a calendar and let the AI suggest who to assign.
---
## Before you start

[{{nav.resource_forecast}}](app:/resource-forecast) and [{{nav.resource_scheduler}}](app:/resource-scheduler) are for management, project managers and team leads. [{{nav.semantic_engine}}](app:/semantic-engine) is open to management, project managers and HR.

For the numbers to mean anything, each person needs their weekly capacity in their profile, and bookings or allocations in place. They are explained in [Team and capacity](manual:equipo-y-capacidad).

## Knowing which weeks will be tight

1. Open [{{nav.resource_forecast}}](app:/resource-forecast).
2. At the top, look at {{prevision_recursos_ui.kpi_semanas_riesgo}} and {{prevision_recursos_ui.kpi_personas_saturadas}}: if both are zero, nothing is urgent.
3. Choose how many weeks you want to see and, if needed, a {{prevision_recursos_ui.departamento}}.
4. In {{prevision_recursos_ui.vista_heatmap}}, look for the cells marked {{prevision_recursos_ui.estado_overloaded}}.
5. Press the person's name. The detail for each week opens below, with the projects taking up their hours.

![Load forecast for the coming weeks](captura:prevision-de-personas-mapa)

The {{prevision_recursos_ui.vista_resumen}} view puts the whole team into one bar per week. It helps you decide whether a new project fits next month.

Press a week or the figure of overloaded people to keep only those who need help. The projects in the detail open when you press them.

## Booking on the calendar

Example: Ana books Luis for two weeks on a project.

1. Open [{{nav.resource_scheduler}}](app:/resource-scheduler). The {{resource_scheduler.scheduler_mode}} tab is already selected.
2. On Luis's row, press the first week, drag to the second and release. {{resource_scheduler.new_booking}} opens.
3. Choose the {{resource_scheduler.project}} and enter 4 in {{resource_scheduler.hours_per_day}}.
4. In {{resource_scheduler.type}}, leave {{resource_scheduler.tentative}} if it is still to be confirmed or choose {{resource_scheduler.confirmed}}.
5. Press {{resource_scheduler.create}}. The booking appears as a bar in its project's colour.

![Visual scheduler with each person's bookings](captura:prevision-de-personas-planificador)

### Changing a booking

- **Moving its dates:** drag the bar. It moves in whole weeks.
- **Changing hours, project or type:** press the bar, make the change and press {{resource_scheduler.save}}.
- **Removing it:** press the bar and {{agenda_recursos_ui.eliminar}}, and confirm.

### Starting from the project

If you have a project with nobody on it, use the {{resource_scheduler.assign_mode}} tab. Drag a person from the list to the project's row: a four-week booking is prepared, and you can adjust it before creating it.

## Asking the AI for a suggestion

[{{nav.semantic_engine}}](app:/semantic-engine) compares a ticket or a task with what each person can do and with their load.

### Trying out who it would give it to

1. Open the {{semanticengine.tab_probar}} tab.
2. Choose {{semanticengine.ticket}} or {{semanticengine.tarea}}.
3. Enter the {{semanticengine.titulo}} and, if you can, a description: the more specific it is, the better the result.
4. Press {{semanticengine.sugerir_asignacion}}.

The suggested person appears, with the {{semanticengine.confianza}} and the {{semanticengine.top_candidatos}}. This test does not assign anything.

### Teaching it to get it right

1. In {{semanticengine.tab_perfiles}}, check that every person has a profile. If any are missing, management or HR create them all at once with {{semanticengine.auto_generar_perfiles}}.
2. If a profile falls short, management or HR press {{semanticengine.editar}} and describe in {{semanticengine.texto_del_perfil}} what the person can do.
3. In {{bucle_ia.cola}}, review the suggestions with the most doubt: press {{bucle_ia.confirmar}} if it got it right or {{bucle_ia.corregir}} to say who the right person was.

> [!consejo] Correcting ten doubtful cases teaches it more than writing very long profiles.

When it assigns on its own and when it asks is decided by the administrator in [Settings](app:/settings/ia-asignacion).

## If something goes wrong

| What you see | What to do |
|---|---|
| {{resource_scheduler.create_error}} | Either that person already has a booking on that project for those dates, or you exceed their capacity. Change it or make it tentative |
| The bar snaps back when you move it | It does not fit on the new dates: lower the hours or choose other weeks |
| {{resourceforecast.sin_datos_de_prevision}} | Check the department you chose and that people have weekly capacity |
| {{semanticengine.sin_candidato}} | Nobody fits that text: add detail or complete the profiles |
| {{semanticengine.sin_embedding}} next to a person | Ask management or HR to press {{semanticengine.reconstruir_embeddings}} |
